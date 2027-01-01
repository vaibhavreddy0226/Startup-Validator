# Pakka: a voice-first business partner for first-time entrepreneurs

English, हिन्दी, తెలుగు. Built for GHCI 27 Hackathon, Problem Statement 1: Founder's Edge.

## How it works
1. The founder speaks or types the whole idea.
2. An interviewer agent asks follow-up questions based on that idea and the earlier answers.
3. A team of agents analyses it:

| Order | Agent | Job |
|---|---|---|
| 1 | Finance analyst | Turns the founder's words into a cost model with ranges and conditions |
| 2 (in parallel) | Market, competition, operations, licences, sales | One report each |
| 3 | Stress tester | Writes "what goes wrong" situations for this idea |
| 4 | Auditor | Looks for unsupported claims and contradictions |
| 5 | Chief partner | Verdict, conditions, 4-week plan, pitch |

The AI proposes figures; **code does all the arithmetic**. A cost is marked "you said" only if the quoted words appear
in the founder's own text, and the final verdict cannot be more optimistic than the calculator's.

Also: editable figures, 12-month cash flow, standard stress tests, tax pointers, government schemes, partner chat with
what-if, one-page bank plan, daily sales and spending, and customer message drafts.

## Run it
Python 3.11+ and Node 20+.

Add your Gemini key (required) and Sarvam key (optional). Do not put quotes around the values.

```bash
cd frontend
npm install
npm run build

cd ../backend
pip install -r requirements.txt
cp .env.example .env        # Windows: copy .env.example .env  (then add keys)
python check_keys.py 
uvicorn app.main:app --env-file .env
```
Open http://localhost:8000.

## Run with Docker (alternative)
From the project's root folder (the one with `Dockerfile`), run:

```bash
cp .env.example backend/.env        # Windows: copy .env.example .env  (then add keys)
docker build -t Startup-Validator .
docker run -p 8000:8000 --env-file backend/.env Startup-Validator
```

Open http://localhost:8000

Data saved inside the container is lost when the container is removed.

| Setting | Meaning |
|---|---|
| `GEMINI_API_KEY` | Required |
| `GEMINI_MODEL` | Default `gemini-3.5-flash-lite` |
| `SARVAM_API_KEY` | Optional. Better Telugu and Hindi listening and speaking |
| `GEMINI_GROUNDING` | Set to 1 only with a paid Gemini key, for web search in the competition agent |
| `PAKKA_PARALLEL` | Agents calling the AI at once (default 3; lower it if you hit rate limits) |
| `PAKKA_QUESTIONS` | Interview length target (default 14) |

## Tests (no API keys needed)
```bash
cd backend
pip install pytest
python -m pytest
```

## Privacy and responsible AI
- Consent before anything is saved; one button deletes all of it.
- Phone and ID-like numbers are masked before text is sent to the AI.
- On Google's free tier, data sent to Gemini may be used by Google. Use a paid key for real users.
- Typed town names go to OpenStreetMap for the competitor search. Voice goes to Sarvam, or to the browser's speech service.
- Estimates are labelled. This is not loan approval or professional advice.


