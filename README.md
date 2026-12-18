# Shaadi Seating Solver

[![tests](https://github.com/sumitksr/WinterHacks/actions/workflows/tests.yml/badge.svg)](https://github.com/sumitksr/WinterHacks/actions/workflows/tests.yml)
![AWS](https://img.shields.io/badge/runs%20on-AWS-ff9900)
![License: MIT](https://img.shields.io/badge/license-MIT-blue)

**Live app:** https://winterhacks.sumitksr.xyz
**Built for:** WeMakeDevs Winter Hacks (Bharat Builds Tour with AWS Builder Center) · Team Codesprint

![Seating plan for a 400-guest wedding, with the "why here" panel open](docs/screenshots/3-plan.png)

Seat 400 wedding guests in seconds: elders by the heaters, wheelchair users at accessible
tables, feuding uncles apart. When a family RSVPs at the last minute, re-plan while moving
as few people as possible.

**AI reads, the solver seats.** AI turns a photo of a handwritten guest list, or wishes typed
in Hinglish ("Raj Uncle aur Suresh Uncle ko door rakhna"), into structured data. An OR-Tools
CP-SAT solver then does the seating, so every hard rule is guaranteed to hold, and every
guest gets a plain-language "why am I here?" explanation.

## The problem

At an Indian winter wedding the seating chart is made by hand, late at night, from a
WhatsApp photo of a notebook page. Dadi needs the table by the heater and a ramp, two
uncles must not sit together, families want to stay together, and three more people RSVP
the morning of the wedding. Getting it wrong is noticed by everyone.

## How it works

1. **Upload the guest list.** A clean CSV is read directly. A photo or messy text goes to an
   OpenAI vision model (GPT-6.1 Terra, at full image detail) with a strict JSON schema. The model only lists the people it can see
   and copies the line each came from; **the code** then counts seats ("Kapoor ji - family of 3"
   is always 3, "Karthik + 1" is always 2) and fixes families and elders. So counting never
   depends on the model's arithmetic.
2. **Describe the hall:** tables, seats, which are warm (near heaters), draughty (by the
   door) and wheelchair accessible.
3. **Type wishes in any language.** A smaller model (GPT-6 Luna) reads them. "Nani aur Dadi saath baithengi" becomes a *together* rule
   for Lakshmi Iyer and Kamla Mehta (relation words are kept next to real names). Names the AI
   cannot match safely are shown as "could not match", never guessed.
4. **Generate the plan.** The solver seats everyone. Click any guest to see why they're
   there. Add late RSVPs and re-plan: people already seated stay put where possible. Every plan is kept as a
   draft, and you choose which one is final.
5. **Share with guests.** One click makes a QR code and a printable poster for the venue gate.
   A guest scans it, types their name and sees their table and who they're sitting with, on
   their own phone, with no app or login. Pick another
   draft later, and the same QR code shows the new tables.

| Guest list | Share with guests | What a guest sees |
|---|---|---|
| ![Guest list read from a CSV](docs/screenshots/2-guests.png) | ![QR code and link](docs/screenshots/4-share.png) | ![Guest finder on a phone](docs/screenshots/5-guest-finder.png) |

## Guest finder and privacy

The QR poster hangs in public, so the link it opens must not leak the guest list.

- Saving creates two ids: a **private plan id** (full plan, kept by the planner) and a separate
  **finder id** (the QR link).
- The finder stores only names and table names. Ages, wheelchair needs, families and rules
  are never in it.
- It answers one search at a time: at least 2 letters, at most 5 matches. Nobody can download
  the whole list, and the finder id can't open the private plan.
- Updating needs both ids, so only the planner can change where people sit.


## Architecture

![Architecture: Amplify, API Gateway, Lambda, DynamoDB and SSM Parameter Store in ap-south-1](docs/architecture.svg)

| Route | What it does |
|---|---|
| `POST /extract` | Photo, CSV or text → guests (OpenAI vision with a strict JSON schema; counting done in code) |
| `POST /rules` | "Raj Uncle aur Suresh Uncle ko door rakhna" → apart / together rules |
| `POST /solve` | OR-Tools CP-SAT seating plan with a reason for every seat |
| `POST /plans` | Save or update a plan and its guest finder in DynamoDB |
| `GET /plans/{id}` | Load a plan (private id) |
| `GET /find/{id}?q=name` | Guest finder lookup (public QR link) |

Infrastructure is defined in [`template.yaml`](template.yaml) (AWS SAM).

## The algorithm

- **Hard rules (never broken):** one seat per guest, table capacity, wheelchair users at
  accessible tables, "apart" and "together" rules.
- **Soft rules (scored):** elder at a warm table +10, elder at a draughty table −15, family
  split −20, guest moved from the previous plan −8, each table in use −6 (so nobody sits
  alone at an empty table), each guest at a draughty table −1 (so spare seats end up by the door).
- **Speed:** guests are grouped by family (400 people → about 100 units). Guests in an
  "apart" rule with a relative, or a "together" rule with another family, get their own unit,
  so a rule about two people never drags whole families along. If whole families still cannot fit,
  it splits as few people off as it can before saying no plan exists.
- **Two-step solve:** a quick pass optimises warmth, families and rules; a second pass starts
  from that answer and also packs guests onto fewer, fuller tables. 400 guests take about
  8.5 s on Lambda (33 of 49 elders at warm tables); small weddings take under a second.
- **Late RSVP:** the previous plan is passed in, so moving anyone costs points. Adding a
  family of 6 to the 400-guest sample moved 0 to 6 seated guests in five live runs, depending on
  whether a table still had six free seats.
- **Impossible plans** are explained in plain words ("5 wheelchair users but only 4
  accessible seats"), and conflicting rules are named.

## Try it yourself

**[5 ready-made tests](try-it/README.md)** for checking the app by hand: 3 handwriting-style photos and 2 CSVs.
Each comes with the table numbers to type, 5 rules that work and 5 impossible rules, with the result to expect.

## Tests

**256 tests, all passing**, including 47 that run real photos, CSVs and rules through the live API and
real AI, and 18 for the guest finder and its privacy rules. The offline tests run on every push
with GitHub Actions. See [`backend/test-results/`](backend/test-results/README.md) for the full results
and the 9 bugs the tests caught.

```bash
cd backend
pip install -r src/requirements.txt pytest
pytest                                   # offline (live tests skipped)
SHAADI_LIVE_API=https://sgajrm0gf6.execute-api.ap-south-1.amazonaws.com pytest   # everything
```

Sample inputs: [`sample/guests.csv`](sample/guests.csv) (400 guests),
[`sample/handwritten-list.jpg`](sample/handwritten-list.jpg) and
[`sample/priya-guest-list.jpg`](sample/priya-guest-list.jpg) (handwritten photos).

## Run locally

```bash
pip install -r backend/src/requirements.txt
python backend/local_server.py             # API on http://localhost:8000
cd frontend && npm install && npm run dev  # app on http://localhost:5173
```

For photo and rule extraction, set `OPENAI_API_KEY` in your shell before starting the API.

## Deploy to AWS

Needs the AWS CLI and AWS SAM CLI, signed in with `aws login`.

Store the OpenAI key once in SSM Parameter Store (never in code):

```powershell
$k = Read-Host "Paste OpenAI key"; aws ssm put-parameter --name /shaadi-seating/openai-key --type SecureString --value $k --region ap-south-1 --overwrite; Remove-Variable k
```

API (Lambda + API Gateway + DynamoDB):

```bash
python backend/build_lambda.py
sam deploy --template-file template.yaml --stack-name shaadi-seating --resolve-s3 --capabilities CAPABILITY_IAM --region ap-south-1
```

Website (Amplify Hosting): put the `ApiUrl` output in `frontend/.env.production` as
`VITE_API_URL=...`, then:

```bash
python frontend/deploy_amplify.py
```


## AWS services used

AWS Lambda · Amazon API Gateway · Amazon DynamoDB · AWS Amplify Hosting · AWS Certificate
Manager · AWS Systems Manager Parameter Store · AWS SAM / CloudFormation
