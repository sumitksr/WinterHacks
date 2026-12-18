# Shaadi Seating Solver

**Live app:** https://winterhacks.sumitksr.xyz
**Built for:** WeMakeDevs Winter Hacks (Bharat Builds Tour with AWS Builder Center) · Team Codesprint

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
   OpenAI vision model with a strict JSON schema. The model only lists the people it can see
   and copies the line each came from; **the code** then counts seats ("Kapoor ji - family of 3"
   is always 3, "Karthik + 1" is always 2) and fixes families and elders. So counting never
   depends on the model's arithmetic.
2. **Describe the hall:** tables, seats, which are warm (near heaters), draughty (by the
   door) and wheelchair accessible.
3. **Type wishes in any language.** "Nani aur Dadi saath baithengi" becomes a *together* rule
   for Lakshmi Iyer and Kamla Mehta (relation words are kept next to real names). Names the AI
   cannot match safely are shown as "could not match", never guessed.
4. **Generate the plan.** The solver seats everyone. Click any guest to see why they're
   there. Add late RSVPs and re-plan: people already seated stay put.
5. **Save** the plan to DynamoDB and get a plan id (`GET /plans/{id}` returns it).

## Architecture

```
React (Vite) on AWS Amplify Hosting  ── winterhacks.sumitksr.xyz (ACM certificate)
        │
Amazon API Gateway (HTTP API)
        │
AWS Lambda (Python 3.13, 3 GB)
  ├─ POST /extract   photo / CSV / text → guests   (OpenAI vision, structured output)
  ├─ POST /rules     "keep Raj and Suresh apart" → rules
  ├─ POST /solve     OR-Tools CP-SAT plan + explanations
  └─ /plans          save / load plans → Amazon DynamoDB
        │
AWS Systems Manager Parameter Store (OpenAI key as SecureString)
```

Infrastructure is defined in [`template.yaml`](template.yaml) (AWS SAM).

## The algorithm

- **Hard rules (never broken):** one seat per guest, table capacity, wheelchair users at
  accessible tables, "apart" and "together" rules.
- **Soft rules (scored):** elder at a warm table +10, elder at a draughty table −15, family
  split −20, guest moved from the previous plan −8, each table in use −6 (so nobody sits
  alone at an empty table), each guest at a draughty table −1 (so spare seats end up by the door).
- **Speed:** guests are grouped by family (400 people → about 100 units). Guests in an
  "apart" rule with a relative, or a "together" rule with another family, get their own unit,
  so a rule about two people never drags whole families along.
- **Two-step solve:** a quick pass optimises warmth, families and rules; a second pass starts
  from that answer and also packs guests onto fewer, fuller tables. 400 guests take about
  8.5 s on Lambda (33 of 49 elders at warm tables); small weddings take under a second.
- **Late RSVP:** the previous plan is passed in, so moving anyone costs points. Adding a
  family of 6 to the 400-guest sample moved nobody already seated.
- **Impossible plans** are explained in plain words ("5 wheelchair users but only 4
  accessible seats"), and conflicting rules are named.

## Tests

**134 tests, all passing**, including 17 that run both sample photos through the live API and
real AI. See [`backend/test-results/`](backend/test-results/README.md) for the full results
and the 5 bugs the tests caught.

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
