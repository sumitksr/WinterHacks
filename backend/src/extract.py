"""Turn messy input into structured data. The AI reads; it never seats anyone.

- parse_csv: clean CSVs are parsed directly, no AI needed.
- extract_guests: a photo of a handwritten list, or a messy CSV -> guests (OpenAI vision).
- parse_rules: "keep Raj and Suresh apart" -> [{"type": "apart", "guests": [...]}].

The OpenAI key is read from the OPENAI_API_KEY environment variable on the
server (Lambda). It must never be sent to or stored in the frontend.
"""

from __future__ import annotations

import csv
import difflib
import io
import json
import os
import re
import urllib.error
import urllib.request

OPENAI_URL = "https://api.openai.com/v1/chat/completions"
# Reading handwriting needs a strong vision model; turning a typed wish into a rule does not.
PHOTO_MODEL = os.environ.get("OPENAI_PHOTO_MODEL", "gpt-6.1-terra")
RULES_MODEL = os.environ.get("OPENAI_RULES_MODEL", "gpt-6-luna")

GUEST_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["guests", "notes"],
    "properties": {
        "guests": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["name", "family", "age_group", "wheelchair", "relation", "line", "heading"],
                "properties": {
                    "name": {"type": "string"},
                    "family": {"type": "string", "description": "Surname or household the guest belongs to"},
                    "age_group": {"type": "string", "enum": ["elder", "adult", "child"]},
                    "wheelchair": {"type": "boolean"},
                    "relation": {"type": "string",
                                 "description": "Relation word written for this person (Nani, Dadi, Mama...), else ''"},
                    "line": {"type": "string",
                             "description": "The full written line this person appears on, copied exactly"},
                    "heading": {"type": "string",
                                "description": "The section heading this person is listed under, else ''"},
                },
            },
        },
        "notes": {"type": "array", "items": {"type": "string"},
                  "description": "Anything unreadable or guessed, so the host can check it"},
    },
}

RULE_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["rules", "unmatched"],
    "properties": {
        "rules": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["type", "guests", "source"],
                "properties": {
                    "type": {"type": "string", "enum": ["apart", "together"]},
                    "guests": {"type": "array", "items": {"type": "string"}, "description": "Guest ids"},
                    "source": {"type": "string", "description": "The sentence this rule came from"},
                },
            },
        },
        "unmatched": {"type": "array", "items": {"type": "string"},
                      "description": "Requests that could not be matched to guests or rule types"},
    },
}

TRUE = {"yes", "y", "true", "1", "wheelchair", "haan"}


def parse_csv(text: str) -> list[dict] | None:
    """Parse a clean CSV with a 'name' column. Returns None if it is too messy."""
    try:
        rows = list(csv.DictReader(io.StringIO(text.strip())))
    except csv.Error:
        return None
    if not rows or "name" not in {k.strip().lower() for k in rows[0] if isinstance(k, str)}:
        return None
    guests = []
    for i, row in enumerate(rows, 1):
        row = {k.strip().lower(): (v if isinstance(v, str) else "").strip()
               for k, v in row.items() if isinstance(k, str)}
        if not row.get("name"):
            continue
        age = row.get("age_group", "adult").lower()
        guests.append({
            "id": f"g{i}",
            "name": row["name"],
            "family": row.get("family") or row["name"].split()[-1],
            "age_group": age if age in ("elder", "adult", "child") else "adult",
            "wheelchair": row.get("wheelchair", "").lower() in TRUE,
        })
    return guests


_cached_key: str | None = None


def _openai_key() -> str:
    """Local: OPENAI_API_KEY env var. On AWS: a SecureString in SSM Parameter Store."""
    global _cached_key
    if _cached_key:
        return _cached_key
    key = os.environ.get("OPENAI_API_KEY")
    param = os.environ.get("OPENAI_KEY_PARAM")
    if not key and param:
        import boto3  # available in the Lambda runtime
        key = boto3.client("ssm").get_parameter(Name=param, WithDecryption=True)["Parameter"]["Value"]
    if not key:
        raise RuntimeError("No OpenAI key: set OPENAI_API_KEY locally, or the SSM parameter on AWS.")
    _cached_key = key
    return key


def _call_openai(messages: list[dict], schema: dict, name: str, model: str = RULES_MODEL) -> dict:
    key = _openai_key()
    body = {
        "model": model,
        "messages": messages,
        # No extra thinking: answers stay quick and, at temperature 0, steady between runs.
        "reasoning_effort": "none",
        "temperature": 0,
        "response_format": {"type": "json_schema",
                            "json_schema": {"name": name, "strict": True, "schema": schema}},
    }
    req = urllib.request.Request(OPENAI_URL, data=json.dumps(body).encode(), method="POST",
                                 headers={"Authorization": f"Bearer {key}",
                                          "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=27) as resp:  # API Gateway gives up at 30 s
            data = json.load(resp)
    except urllib.error.HTTPError as e:
        try:
            reason = json.load(e)["error"]["message"]
        except (ValueError, KeyError, TypeError):
            reason = e.reason
        # Never echo a key problem to the browser: OpenAI's text can include part of the key.
        raise RuntimeError("The AI service refused the API key." if e.code == 401
                           else f"The AI service said: {reason}") from e
    return json.loads(data["choices"][0]["message"]["content"])


def extract_guests(image_base64: str | None = None, image_type: str = "image/jpeg",
                   text: str | None = None) -> dict:
    """Read a guest list from a photo or messy text. Returns {"guests": [...], "notes": [...]}."""
    if text and not image_base64:
        clean = parse_csv(text)
        if clean:
            return {"guests": clean, "notes": [], "used_ai": False}

    instructions = (
        "You read Indian wedding guest lists, which may be handwritten, in Hindi, Hinglish or English. "
        "Extract every guest. Use relation words to set age_group: Dadi, Dada, Nani, Nana, Bua, Tauji, "
        "Taiji and similar elders are 'elder'; 'child' ONLY when the list says baby, beta, kid or a "
        "young age; everyone else, friends included, is 'adult'. Group people of one "
        "household under the same family. Mark wheelchair true only if the list says so. "
        "Make exactly one entry for every person who is named or addressed on the list, including "
        "'Verma ji', 'Kapoor ji', 'Raj Uncle' and 'Bua ji'. Do NOT make entries for the unnamed "
        "people behind counts like 'family of 4' or '+1': the app adds those seats itself by "
        "reading line. For every entry copy the whole written line it came from into line, "
        "exactly as written, and the section heading above it into heading. Examples: "
        "'Verma ji - family of 4' -> ONE entry, name 'Verma ji', line 'Verma ji - family of 4'. "
        "'Rohan + 1' -> ONE entry, name 'Rohan'. "
        "'Anil Mehta + wife Sunita' -> TWO entries, 'Anil Mehta' and 'Sunita', same line. "
        "'Meera aunty & Bua ji' -> TWO entries. 'Arjun, Neha, Zoya' -> THREE entries. "
        "Never drop a named person, and never merge two people into one entry. "
        "If a relation word is written for a person (Nani, Dadi, Dadaji, Mama, Bua, Chachi, aunty...), "
        "put it in relation and keep the real name in name ('Lakshmi Iyer (Nani)' is name 'Lakshmi "
        "Iyer', relation 'Nani'). If only the relation is written, use it as the name too. "
        "Set family to the household surname only, e.g. 'Sharma', not 'Sharma family'. A surname in "
        "the person's own name always sets the family, even under another family's heading "
        "('Kapoor ji' is Kapoor, 'Nana Gupta' is Gupta). Otherwise people under a heading like "
        "'Sharma family:' or 'Iyer side' are in that family; a wife or husband shares the spouse's "
        "family. A heading covers only the lines that clearly belong to that household; a line that "
        "starts a new person called Uncle, aunty or ji is not part of the heading above it. "
        "Under headings like 'Friends' or 'Office', people with no surname have no family: "
        "leave family as an empty string; never write 'Unknown'. "
        "Put anything you guessed or could not read in notes."
    )
    content: list[dict] = [{"type": "text", "text": "Extract the guest list."}]
    if image_base64:
        content.append({"type": "image_url",
                        "image_url": {"url": f"data:{image_type};base64,{image_base64}",
                                      "detail": "original"}})  # full size helps with handwriting
    if text:
        content.append({"type": "text", "text": text[:50_000]})

    result = _call_openai([{"role": "system", "content": instructions},
                           {"role": "user", "content": content}], GUEST_SCHEMA, "guest_list", PHOTO_MODEL)
    result["guests"] = _expand(result["guests"])
    result["used_ai"] = True
    return result


TITLES = {"ji", "uncle", "aunty", "auntie", "bhai", "didi", "bhabhi", "sir", "madam", "guest",
          "nana", "nani", "dada", "dadi", "dadaji", "bua", "mama", "mami", "chacha", "chachi", "mr.", "mrs.",
          "mr", "mrs", "dr.", "dr", "baby", "beta"}

ELDERS = {"nani", "nana", "nanaji", "naniji", "dadi", "dada", "dadaji", "dadiji", "bua", "buaji",
          "tauji", "taiji", "tau", "tai", "dadu", "amma", "appa", "paati", "thatha"}


def _surname(name: str) -> str:
    """'Verma ji' -> 'Verma', 'Nana Gupta' -> 'Gupta', 'Mrs Kapoor' -> 'Kapoor', 'Raj Uncle' -> ''."""
    parts = name.split()
    words = [w for w in parts if w.lower() not in TITLES]
    if len(words) >= 2:
        return words[-1]
    if len(words) == 1 and len(parts) >= 2:
        # A title before the word makes it a surname ('Nana Gupta'); 'Verma ji' is a surname too.
        # A title after it makes it a first name ('Raj Uncle', 'Ritu aunty').
        if parts[0].lower() in TITLES or parts[-1].lower() == "ji":
            return words[0]
    return ""


def _heading_family(heading: str) -> str:
    """'Mehta family (ladkewale)' -> 'Mehta', 'Iyer side' -> 'Iyer', 'Friends' -> ''."""
    h = re.sub(r"\(.*?\)", "", heading).strip(" :-").lower()
    m = re.match(r"^([a-z']+)\s+(family|side|parivar|ka parivar|ke log|wale)$", h) or re.match(r"^([a-z']+)$", h)
    if not m or m.group(1) in {"friends", "office", "colleagues", "others", "misc", "neighbours", "neighbors", "college", "school", "guests", "guest"}:
        return ""
    return m.group(1).capitalize()


def _as_written(name: str, relation: str, line: str) -> str:
    """Put a relation word back in the name when the list writes them as one.

    'Gopal Uncle' or 'Dadaji Gill' is how the family knows the guest, and some models
    return only 'Gopal'. 'Lakshmi Iyer (Nani)' keeps the plain name: the bracket is a note.
    """
    rel = relation.strip(" .,()").lower()
    if not name or rel in {"", "baby", "beta", "guest"} or rel not in TITLES | ELDERS | {"aunti"}:
        return name
    if rel in name.lower().split():
        return name
    n, r = re.escape(name), re.escape(rel)
    m = re.search(rf"(?<!\w)(?:{n}\s+{r}|{r}\s+{n})(?!\w)", line, re.I)
    return " ".join(m.group(0).split()) if m else name


def _expand(raw: list[dict]) -> list[dict]:
    """Clean AI entries and turn head counts into real seats.

    The model only lists named people and copies the line they came from; the
    code reads the counts on that line, so 'family of 3' always means 3 seats
    and 'Rohan + 1' always means 2.
    """
    guests: list[dict] = []
    seen_lines: set[str] = set()
    for g in raw:
        name = _as_written(g["name"].strip(), g.get("relation", ""), g.get("line", ""))
        words = {w.strip(".,()").lower() for w in f"{name} {g.get('relation', '')}".split()}
        age = "elder" if words & ELDERS else g["age_group"]
        family = g["family"].strip()
        if family.lower().endswith(" family"):
            family = family[:-7].strip()
        # A surname in the person's own name beats a heading ('Kapoor ji' under 'Mehta family').
        family = _surname(name) or family
        if family.lower() in ("", "unknown", "none", "n/a", "other"):
            family = _heading_family(g.get("heading", ""))
        if not _surname(name) and words & {"uncle", "aunty", "auntie", "aunti"}:
            # 'Raj Uncle' / 'Ritu aunty' are usually family friends, not part of the heading above.
            family = ""
        if family.lower() in ("", "unknown", "none", "n/a", "other"):
            # A guest with no known household sits as their own group, not lumped with strangers;
            # a guest bringing companions forms a group with them.
            family = f"{name} (own group)"
        line = " ".join(g.get("line", "").split()).lower()
        extra = 0
        if line and line not in seen_lines:
            seen_lines.add(line)
            named = sum(1 for r in raw if " ".join(r.get("line", "").split()).lower() == line)
            m = re.search(r"family of\s*(\d+)", line)
            if m:
                extra = int(m.group(1)) - named
            else:
                extra = sum(int(n) for n in re.findall(r"\+\s*(\d+)", line))
            extra = max(0, min(extra, 20))
        host = {"name": name, "family": family, "age_group": age,
                "wheelchair": bool(g["wheelchair"]), "relation": g.get("relation", "").strip()}
        guests.append(host)
        base = name[:-3].strip() if name.lower().endswith(" ji") else name
        for k in range(1, extra + 1):
            guests.append({"name": f"{base} guest {k}", "family": family, "age_group": "adult",
                           "wheelchair": False, "relation": ""})
    for i, g in enumerate(guests, 1):
        g["id"] = f"g{i}"
    return guests


PLACEHOLDER = re.compile(r"\bguest \d+$", re.I)
COMPANION_WORDS = re.compile(r"guest|\+\s*1|plus[- ]?one|saathi|companion|partner|date", re.I)


# Words that go with many names, so on their own they name nobody. Relation words
# such as Dadi or Chacha are not here: 'Dadaji' does name 'Dadaji Gill'.
HONORIFICS = {"ji", "uncle", "aunty", "auntie", "bhai", "didi", "bhabhi", "sir", "madam", "guest",
              "mr", "mrs", "ms", "dr", "baby", "beta"}


def _words(text: str) -> list[str]:
    """Lower-case words, with "Rohan's" -> "rohan" and "Dadaji" -> "dada"."""
    out = []
    for w in re.findall(r"[a-z0-9']+", text.lower()):
        w = w[:-2] if w.endswith("'s") else w
        out.append(w[:-2] if w.endswith("ji") and len(w) > 4 else w)
    return out


def _mentioned(guest: dict, text: str, roster: list[dict] | None = None) -> bool:
    """Is this guest named in the text, by a name word or their relation word?"""
    if any(ord(c) > 127 and c.isalpha() for c in text):
        return True  # Devanagari and other scripts: can't compare spellings, trust the model
    roster = roster or []
    words = _words(text)
    names = [w for w in _words(guest["name"]) if w not in HONORIFICS and not w.isdigit() and len(w) >= 2]
    relation = {w for w in _words(guest.get("relation") or "") if w not in HONORIFICS}
    titles = {w for w in _words(" ".join(TITLES | ELDERS)) if w not in HONORIFICS}
    if not names and not relation:
        return bool(set(_words(guest["name"])) & set(words))

    for i, w in enumerate(words):
        if w not in names and w not in relation:
            continue
        follow = next((x for x in words[i + 1:] if x != "ji"), "")
        if (w in titles or w in relation) and follow not in names:
            # 'Dadi Joshi' is not 'Dadi Kapoor' when both are on the list.
            if any(o is not guest and follow in _words(o["name"])
                   and w in _words(f"{o['name']} {o.get('relation') or ''}") for o in roster):
                continue
        return True

    # Handwriting is sometimes read one letter off (Bittu -> Bithu). Accept a close spelling
    # of the first name, unless the word is the real name of someone else on the list.
    known = {w for o in roster for w in _words(o["name"])}
    first = next((n for n in names if n not in titles), "")
    return len(first) >= 4 and any(
        w not in known and w[0] == first[0] and difflib.SequenceMatcher(None, w, first).ratio() >= 0.8
        for w in words)


def parse_rules(rules_text: str, guests: list[dict]) -> dict:
    """Turn plain-language seating wishes into rules the solver understands.

    Warmth and wheelchair needs are handled automatically by the solver, so
    only 'apart' and 'together' rules are produced here.
    """
    def line(g: dict) -> str:
        rel = f", called {g['relation']}" if g.get("relation") else ""
        return f"{g['id']}: {g['name']} (family {g.get('family', '')}, {g.get('age_group', '')}{rel})"
    roster = "\n".join(line(g) for g in guests)
    instructions = (
        "Convert a wedding host's seating wishes into rules. Only two rule types exist: "
        "'apart' (these guests must be at different tables) and 'together' (same table). "
        "Use ONLY guest ids from the roster. Hosts often use relation words (Nani, Dadi, Mama, "
        "aunty) or nicknames: match them to the roster's 'called' word or the closest clear name. "
        "Wishes may be in Hindi or Hinglish ('alag rakhna' = apart, 'saath baithenge' = together). "
        "Entries named like 'Rohan guest 1' are unnamed companions: never use them for a person "
        "the host names; a name not on the roster (e.g. 'Bobby') is missing, not a companion. "
        "If a name is ambiguous or missing, put the request "
        "in unmatched instead of guessing. Ignore wishes about warmth or wheelchairs; they are "
        "handled automatically."
    )
    result = _call_openai([
        {"role": "system", "content": instructions},
        {"role": "user", "content": f"Roster:\n{roster}\n\nWishes:\n{rules_text}"},
    ], RULE_SCHEMA, "seating_rules")

    valid = {g["id"] for g in guests}
    by_id = {g["id"]: g for g in guests}
    kept = []
    placeholder = {g["id"] for g in guests if PLACEHOLDER.search(g["name"])}
    for rule in result["rules"]:
        ids = [gid for gid in rule["guests"] if gid in valid]
        # The AI sometimes swaps similar names (Karthik -> Kabir). Every person in a rule
        # must be named, or called by their relation word, in the sentence it came from.
        strangers = [by_id[gid]["name"] for gid in ids if not _mentioned(by_id[gid], rule.get("source", ""), guests)]
        if strangers:
            result["unmatched"].append(f"{rule['source']} (the AI picked {', '.join(strangers)}, "
                                       "who isn't in this sentence; please check the names)")
            continue
        # An unnamed '+1' seat can only be meant if the wish talks about a guest or plus-one.
        if not COMPANION_WORDS.search(rule.get("source", "")):
            if any(gid in placeholder for gid in ids):
                result["unmatched"].append(rule["source"])
                continue
        if len(ids) >= 2:
            kept.append({**rule, "guests": ids})
        else:
            result["unmatched"].append(rule["source"])
    result["rules"] = kept
    return result
