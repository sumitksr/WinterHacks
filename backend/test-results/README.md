# Test results

Run on 2026-12-18 15:31 (local time) against the deployed API in `ap-south-1`.

**256 passed, 0 failed**, run as 8 parallel parts in under a minute.

| File | Passed | Failed | What it covers |
|---|---|---|---|
| `test_api_cases.py` | 11 | 0 | Lambda routes and status codes (DynamoDB faked) |
| `test_extract_cases.py` | 90 | 0 | CSV parsing, surname/heading logic, 'family of N' and '+N' counts, AI rule validation (OpenAI faked); AI name swaps caught |
| `test_finder.py` | 18 | 0 | Guest finder: search, privacy (no ages/wheelchair/families), private vs public ids, QR survives a late RSVP |
| `test_live_photos.py` | 17 | 0 | LIVE: both sample photos through the deployed API and real AI, Hinglish rules, full plan |
| `test_solver.py` | 8 | 0 | Original solver checks (400-guest wedding, late RSVP, feuds, lonely guests, head counts) |
| `test_solver_cases.py` | 49 | 0 | Solver under many conditions: capacity, families, elders/warmth, wheelchairs, rules, late RSVPs, random weddings; impossible and clashing rules named instantly |
| `test_try_it.py` | 63 | 0 | The evaluator kit in [`try-it/`](../../try-it/README.md): 5 lists, 25 passing and 25 failing rules; 30 of these run LIVE |

Full output: [`pytest-output.txt`](pytest-output.txt) · machine-readable: [`junit.xml`](junit.xml)

## Bugs these tests found (all fixed)

1. **"family of 3" became 4 people, "+1" guests went missing.** The AI now copies each written line and the code counts seats from it.
2. **"Nani aur Dadi saath baithengi" matched nobody.** Relation words (Nani, Dadi...) are kept next to real names and given to the rules step.
3. **Surnames after a title were lost** ("Nana Gupta", "Mrs Kapoor").
4. **A "together" rule glued two whole families to one table**, making small-table plans impossible. Now only the named guests are tied.
5. **The AI guessed a stranger was someone's unnamed +1** ("Keep Bobby Deol away from Rohan"). Such rules now go to "could not match" unless the wish mentions a guest or plus-one.

6. **Impossible rules got a vague message.** With several clashing wishes, no single rule was to blame,
   so the app said only "the rules conflict". Now a too-big 'together' wish and an 'apart' wish that a
   'together' wish contradicts are named in plain words, before solving.
7. **The AI swapped similar names** ("Karthik ... Arjun and Neha" became Arjun, Kabir, Neha). A rule
   that includes someone its sentence never mentions now goes to "could not match".

8. **Some possible plans were refused.** Families always moved as one block, so two families that each had a
   wheelchair user and shared the only accessible table could never have one relative kept apart. Now a family
   splits when that is the only way, moving as few people as possible.
9. **Correct names were rejected.** "Dadaji" did not match "Dadaji Gill", and one misread letter
   ("Bithu" for "Bittu") sent the wish to "could not match". Both are accepted now; "Dadi Joshi" still never
   matches "Dadi Kapoor".

## Run them yourself

```bash
cd backend
pip install -r src/requirements.txt pytest
pytest                                   # offline tests (live ones are skipped)
SHAADI_LIVE_API=https://sgajrm0gf6.execute-api.ap-south-1.amazonaws.com pytest   # everything
```
