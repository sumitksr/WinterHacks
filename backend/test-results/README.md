# Test results

Run on 2026-12-18 13:24 (local time) against the deployed API in `ap-south-1`.

**152 passed, 0 failed** in 40 s.

| File | Passed | Failed | What it covers |
|---|---|---|---|
| `test_api_cases.py` | 11 | 0 | Lambda routes and status codes (DynamoDB faked) |
| `test_extract_cases.py` | 60 | 0 | CSV parsing, surname/heading logic, 'family of N' and '+N' counts, AI rule validation (OpenAI faked) |
| `test_finder.py` | 18 | 0 | Guest finder: search, privacy (no ages/wheelchair/families), private vs public ids, QR survives a late RSVP |
| `test_live_photos.py` | 17 | 0 | LIVE: both sample photos through the deployed API and real AI, Hinglish rules, full plan |
| `test_solver.py` | 8 | 0 | Original solver checks (400-guest wedding, late RSVP, feuds, lonely guests, head counts) |
| `test_solver_cases.py` | 38 | 0 | Solver under many conditions: capacity, families, elders/warmth, wheelchairs, rules, late RSVPs, random weddings |

Full output: [`pytest-output.txt`](pytest-output.txt) · machine-readable: [`junit.xml`](junit.xml)

## Bugs these tests found (all fixed)

1. **"family of 3" became 4 people, "+1" guests went missing.** The AI now copies each written line and the code counts seats from it.
2. **"Nani aur Dadi saath baithengi" matched nobody.** Relation words (Nani, Dadi...) are kept next to real names and given to the rules step.
3. **Surnames after a title were lost** ("Nana Gupta", "Mrs Kapoor").
4. **A "together" rule glued two whole families to one table**, making small-table plans impossible. Now only the named guests are tied.
5. **The AI guessed a stranger was someone's unnamed +1** ("Keep Bobby Deol away from Rohan"). Such rules now go to "could not match" unless the wish mentions a guest or plus-one.

## Run them yourself

```bash
cd backend
pip install -r src/requirements.txt pytest
pytest                                   # offline tests (live ones are skipped)
SHAADI_LIVE_API=https://sgajrm0gf6.execute-api.ap-south-1.amazonaws.com pytest   # everything
```
