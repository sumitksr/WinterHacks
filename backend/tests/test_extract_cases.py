"""CSV parsing, AI post-processing and rule validation. No real OpenAI calls."""

import json
import io
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import extract  # noqa: E402
from extract import _expand, _heading_family, _surname, parse_csv  # noqa: E402


def E(name, line="", family="", heading="", relation="", age="adult", wheelchair=False):
    return {"name": name, "family": family, "age_group": age, "wheelchair": wheelchair,
            "relation": relation, "line": line or name, "heading": heading}


# ---------- clean CSV, no AI ----------

def test_csv_basic_columns():
    g = parse_csv("name,family,age_group,wheelchair\nDadi,Sharma,elder,yes\nRohan,Sharma,adult,no")
    assert g == [
        {"id": "g1", "name": "Dadi", "family": "Sharma", "age_group": "elder", "wheelchair": True},
        {"id": "g2", "name": "Rohan", "family": "Sharma", "age_group": "adult", "wheelchair": False},
    ]


def test_csv_family_defaults_to_surname():
    assert parse_csv("name\nAmit Gupta")[0]["family"] == "Gupta"


def test_csv_headers_are_case_and_space_insensitive():
    g = parse_csv(" Name , FAMILY \nNeha, Iyer ")
    assert g[0]["name"] == "Neha" and g[0]["family"] == "Iyer"


@pytest.mark.parametrize("word", ["yes", "Y", "true", "1", "wheelchair", "haan"])
def test_csv_wheelchair_truthy_words(word):
    assert parse_csv(f"name,wheelchair\nDadi,{word}")[0]["wheelchair"] is True


def test_csv_unknown_age_becomes_adult():
    assert parse_csv("name,age_group\nX Y,teen")[0]["age_group"] == "adult"


def test_csv_blank_rows_are_skipped():
    g = parse_csv("name\nA B\n\n ,\nC D")
    assert [x["name"] for x in g] == ["A B", "C D"]


@pytest.mark.parametrize("text", ["", "just some notes\nDadi, Rohan", "family,age\nSharma,elder"])
def test_not_a_clean_csv_returns_none(text):
    assert parse_csv(text) is None


def test_clean_csv_never_calls_the_ai(monkeypatch):
    monkeypatch.setattr(extract, "_call_openai", lambda *a, **k: pytest.fail("AI was called"))
    res = extract.extract_guests(text="name,family\nA B,B")
    assert res["used_ai"] is False and len(res["guests"]) == 1


# ---------- surname and heading helpers ----------

@pytest.mark.parametrize("name,expected", [
    ("Verma ji", "Verma"), ("Nana Gupta", "Gupta"), ("Ramesh Mehta", "Mehta"),
    ("Raj Uncle", ""), ("Ritu aunty", ""), ("Dadi", ""), ("Mr. D'Souza", "D'Souza"), ("Bua ji", ""),
    ("Mrs Kapoor", "Kapoor"), ("Kapoor ji", "Kapoor"),
])
def test_surname(name, expected):
    assert _surname(name) == expected


@pytest.mark.parametrize("heading,expected", [
    ("Mehta family (ladkewale)", "Mehta"), ("Iyer side", "Iyer"), ("Sharma family:", "Sharma"),
    ("Gupta", "Gupta"), ("Friends", ""), ("Office", ""), ("", ""),
])
def test_heading_family(heading, expected):
    assert _heading_family(heading) == expected


# ---------- head counts ----------

def test_family_of_n_counts_named_people_on_the_line():
    line = "Kapoor ji - family of 3"
    g = _expand([E("Kapoor ji", line), E("Mrs Kapoor", line)])
    assert [x["name"] for x in g] == ["Kapoor ji", "Kapoor guest 1", "Mrs Kapoor"]
    assert {x["family"] for x in g} == {"Kapoor"}


def test_family_of_n_with_everyone_named_adds_nobody():
    line = "Shah family of 2: Om, Jaya"
    g = _expand([E("Om", line, "Shah"), E("Jaya", line, "Shah")])
    assert len(g) == 2


def test_plus_two_adds_two_seats_in_same_family():
    g = _expand([E("Rohan", "Rohan + 2", "Sharma")])
    assert [x["name"] for x in g] == ["Rohan", "Rohan guest 1", "Rohan guest 2"]
    assert {x["family"] for x in g} == {"Sharma"}


def test_plus_word_is_not_a_count():
    line = "Anil Mehta + wife Sunita"
    assert len(_expand([E("Anil Mehta", line), E("Sunita", line, "Mehta")])) == 2


def test_huge_count_is_capped():
    assert len(_expand([E("Bade ji", "Bade ji - family of 500")])) == 21


def test_same_line_counted_once_even_with_spacing_differences():
    g = _expand([E("A", "X  +  1", "F"), E("B", "x + 1", "F")])
    assert len(g) == 3


def test_ids_are_sequential_after_expansion():
    g = _expand([E("A", "A + 1", "F"), E("B", "B", "F")])
    assert [x["id"] for x in g] == ["g1", "g2", "g3"]


# ---------- families and ages ----------

@pytest.mark.parametrize("bad", ["", "Unknown", "none", "N/A", "other"])
def test_unknown_family_becomes_own_group(bad):
    assert _expand([E("Zoya", family=bad)])[0]["family"] == "Zoya (own group)"


def test_family_suffix_is_stripped():
    assert _expand([E("Sunita", family="Sharma family")])[0]["family"] == "Sharma"


def test_own_surname_beats_heading_family():
    assert _expand([E("Kapoor ji", family="Mehta", heading="Mehta family")])[0]["family"] == "Kapoor"


def test_heading_used_when_model_gives_no_family():
    assert _expand([E("Karthik", heading="Iyer side")])[0]["family"] == "Iyer"


def test_uncle_is_not_folded_into_heading_family():
    assert _expand([E("Raj Uncle", family="Sharma", heading="Sharma family")])[0]["family"] == "Raj Uncle (own group)"


@pytest.mark.parametrize("name,relation", [("Bua ji", ""), ("Lakshmi Iyer", "Nani"), ("Dadaji", "")])
def test_relation_words_mean_elder(name, relation):
    assert _expand([E(name, relation=relation)])[0]["age_group"] == "elder"


def test_wheelchair_kept_from_model():
    assert _expand([E("Ritu aunty", wheelchair=True)])[0]["wheelchair"] is True


# ---------- photo extraction with a fake model ----------

def test_photo_extraction_expands_model_output(monkeypatch):
    fake = {"guests": [E("Verma ji", "Verma ji - family of 4")], "notes": []}
    monkeypatch.setattr(extract, "_call_openai", lambda *a, **k: fake)
    res = extract.extract_guests(image_base64="AAAA")
    assert res["used_ai"] is True and len(res["guests"]) == 4


# ---------- rules validation with a fake model ----------

GUESTS = [{"id": "g1", "name": "Anil", "family": "Mehta"},
          {"id": "g2", "name": "Kapoor ji", "family": "Kapoor"},
          {"id": "g3", "name": "Lakshmi Iyer", "family": "Iyer", "relation": "Nani"}]


def fake_rules(rules, unmatched=()):
    return lambda *a, **k: {"rules": rules, "unmatched": list(unmatched)}


def test_rules_with_valid_ids_are_kept(monkeypatch):
    monkeypatch.setattr(extract, "_call_openai", fake_rules([{"type": "apart", "guests": ["g1", "g2"], "source": "Anil and Kapoor ji apart"}]))
    res = extract.parse_rules("Anil and Kapoor apart", GUESTS)
    assert res["rules"][0]["guests"] == ["g1", "g2"] and res["unmatched"] == []


def test_invented_ids_are_dropped(monkeypatch):
    monkeypatch.setattr(extract, "_call_openai",
                        fake_rules([{"type": "together", "guests": ["g1", "g99", "g3"], "source": "Anil sits with Nani"}]))
    assert extract.parse_rules("x", GUESTS)["rules"][0]["guests"] == ["g1", "g3"]


def test_rule_left_with_one_guest_goes_to_unmatched(monkeypatch):
    monkeypatch.setattr(extract, "_call_openai",
                        fake_rules([{"type": "apart", "guests": ["g1", "g77"], "source": "Anil vs Bobby"}]))
    res = extract.parse_rules("x", GUESTS)
    assert res["rules"] == [] and res["unmatched"] == ["Anil vs Bobby"]


def test_roster_sent_to_model_includes_relation_words(monkeypatch):
    seen = {}

    def capture(messages, *a, **k):
        seen["text"] = messages[1]["content"]
        return {"rules": [], "unmatched": []}

    monkeypatch.setattr(extract, "_call_openai", capture)
    extract.parse_rules("Nani ko garam table", GUESTS)
    assert "g3: Lakshmi Iyer" in seen["text"] and "called Nani" in seen["text"]


def test_missing_openai_key_gives_clear_error(monkeypatch):
    monkeypatch.setattr(extract, "_cached_key", None)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_KEY_PARAM", raising=False)
    with pytest.raises(RuntimeError, match="No OpenAI key"):
        extract._openai_key()


GUESTS_WITH_PLUS_ONE = GUESTS + [{"id": "g4", "name": "Anil guest 1", "family": "Mehta"}]


def test_unnamed_plus_one_not_used_for_a_stranger(monkeypatch):
    monkeypatch.setattr(extract, "_call_openai", fake_rules(
        [{"type": "apart", "guests": ["g4", "g2"], "source": "Keep Bobby away from Kapoor ji"}]))
    res = extract.parse_rules("x", GUESTS_WITH_PLUS_ONE)
    assert res["rules"] == [] and res["unmatched"][0].startswith("Keep Bobby away from Kapoor ji")


def test_plus_one_allowed_when_the_wish_mentions_it(monkeypatch):
    monkeypatch.setattr(extract, "_call_openai", fake_rules(
        [{"type": "together", "guests": ["g1", "g4"], "source": "Anil sits with his +1"}]))
    assert extract.parse_rules("x", GUESTS_WITH_PLUS_ONE)["rules"][0]["guests"] == ["g1", "g4"]


def test_ai_name_swap_is_caught(monkeypatch):
    # Seen live: "Karthik ... Arjun and Neha" came back as Arjun, Kabir, Neha.
    guests = [{"id": "a", "name": "Arjun"}, {"id": "k", "name": "Kabir"},
              {"id": "n", "name": "Neha"}, {"id": "t", "name": "Karthik"}]
    monkeypatch.setattr(extract, "_call_openai", fake_rules([{"type": "together", "guests": ["a", "k", "n"],
                        "source": "Karthik should sit with his friends Arjun and Neha"}]))
    res = extract.parse_rules("x", guests)
    assert res["rules"] == [] and "picked Kabir" in res["unmatched"][0]


@pytest.mark.parametrize("guest,text", [
    ({"name": "Lakshmi Iyer", "relation": "Nani"}, "Nani aur Dadi saath baithengi"),
    ({"name": "Kapoor ji"}, "Anil & Kapoor ji ko alag rakhna"),
    ({"name": "Mr. D'Souza"}, "Mr. D'Souza sits with Venkat"),
    ({"name": "Dadi", "relation": "Dadi"}, "Dadi near Rohan"),
    ({"name": "Rohan guest 1"}, "Rohan's +1 sits with Neha"),
    ({"name": "Raj Uncle"}, "राज अंकल को अलग रखना"),
])
def test_names_and_relation_words_count_as_mentioned(guest, text):
    assert extract._mentioned(guest, text)


def test_other_name_is_not_mentioned():
    assert not extract._mentioned({"name": "Kabir"}, "Karthik should sit with Arjun")


ROSTER = [{"id": "1", "name": "Dadaji Gill"}, {"id": "2", "name": "Bithu Uncle"}, {"id": "3", "name": "Dadi Joshi"},
          {"id": "4", "name": "Dadi Kapoor"}, {"id": "5", "name": "Karthik"}, {"id": "6", "name": "Kabir"},
          {"id": "7", "name": "Chacha Verma"}, {"id": "8", "name": "Raj Uncle"}, {"id": "9", "name": "Suresh Uncle"},
          {"id": "10", "name": "Anita"}, {"id": "11", "name": "Amita"}, {"id": "12", "name": "Rohan"}]


@pytest.mark.parametrize("picked,text,kept", [
    ("1", "Dadaji aur Rohan saath baithenge", True),       # relation word is part of the name
    ("1", "Dada ji sits with Rohan", True),
    ("7", "Chacha ko Rohan se door rakhna", True),
    ("2", "Bittu Uncle sits with Rohan", True),            # one letter misread from handwriting
    ("3", "Dadi Joshi sits with Rohan", True),
    ("4", "Dadi Joshi sits with Rohan", False),            # a different Dadi
    ("4", "Dadi Rohan ke saath", True),
    ("6", "Karthik sits with Rohan", False),
    ("8", "Suresh Uncle sits with Rohan", False),          # 'Uncle' alone names nobody
    ("11", "Anita sits with Rohan", False),                # close spelling, but Anita is a real guest
])
def test_name_check(monkeypatch, picked, text, kept):
    monkeypatch.setattr(extract, "_call_openai",
                        fake_rules([{"type": "together", "guests": [picked, "12"], "source": text}]))
    res = extract.parse_rules(text, ROSTER)
    assert bool(res["rules"]) is kept and bool(res["unmatched"]) is not kept


# ---------- which model does what ----------

class FakeReply:
    def __init__(self, body):
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def read(self, *a):
        return json.dumps({"choices": [{"message": {"content": json.dumps(self.body)}}]}).encode()


def test_photos_use_the_vision_model_at_full_detail_and_wishes_the_small_one(monkeypatch):
    sent = []

    def fake_open(req, timeout):
        sent.append(json.loads(req.data))
        return FakeReply({"guests": [], "notes": []} if len(sent) == 1 else {"rules": [], "unmatched": []})
    monkeypatch.setenv("OPENAI_API_KEY", "test-value")
    monkeypatch.setattr(extract, "_cached_key", None)
    monkeypatch.setattr(extract.urllib.request, "urlopen", fake_open)
    extract.extract_guests(image_base64="AAAA")
    extract.parse_rules("x", GUESTS)
    assert [b["model"] for b in sent] == [extract.PHOTO_MODEL, extract.RULES_MODEL]
    image = next(c for c in sent[0]["messages"][1]["content"] if c["type"] == "image_url")
    assert image["image_url"]["detail"] == "original"


@pytest.mark.parametrize("code,shown,hidden", [(401, "refused the API key", "sk-part"), (429, "Too many", "zzz")])
def test_ai_errors_are_readable_and_never_show_the_key(monkeypatch, code, shown, hidden):
    def fail(req, timeout):
        text = {"error": {"message": "Incorrect key sk-part" if code == 401 else "Too many requests"}}
        raise extract.urllib.error.HTTPError("u", code, "bad", {}, io.BytesIO(json.dumps(text).encode()))
    monkeypatch.setenv("OPENAI_API_KEY", "test-value")
    monkeypatch.setattr(extract, "_cached_key", None)
    monkeypatch.setattr(extract.urllib.request, "urlopen", fail)
    with pytest.raises(RuntimeError) as e:
        extract.parse_rules("x", GUESTS)
    assert shown in str(e.value) and hidden not in str(e.value)


@pytest.mark.parametrize("name,relation,line,want", [
    ("Gopal", "Uncle", "- Gopal Uncle", "Gopal Uncle"),
    ("Gill", "Dadaji", "Dadaji Gill (wheelchair)", "Dadaji Gill"),
    ("Ritu", "aunty", "Ritu aunty - wheelchair", "Ritu aunty"),
    ("Meera", "aunty", "Meera aunty & Bua ji", "Meera aunty"),
    ("Lakshmi Iyer", "Nani", "Lakshmi Iyer (Nani)", "Lakshmi Iyer"),   # a note, not the name
    ("Sunita", "wife", "Anil Mehta + wife Sunita", "Sunita"),
    ("Gopal Uncle", "Uncle", "Gopal Uncle", "Gopal Uncle"),
    ("Rhea Bose", "Baby", "Baby Rhea Bose (2 yrs)", "Rhea Bose"),
])
def test_relation_word_goes_back_into_the_name_as_written(name, relation, line, want):
    assert _expand([E(name, line=line, relation=relation)])[0]["name"] == want


def test_restored_uncle_is_still_his_own_group():
    g = _expand([E("Gopal", line="Gopal Uncle", relation="Uncle", heading="Bose family")])[0]
    assert g["name"] == "Gopal Uncle" and g["family"] == "Gopal Uncle (own group)"
