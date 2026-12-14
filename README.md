# Multimodal Study Assistant

**Try it: https://multimodal-study-assistant.vercel.app** (the first visit can take about a minute, while the free server wakes up)

Study notes come in many forms: PDFs, notebook pages and lecture recordings. This app puts them in one place. It summarises them, answers questions from them, and makes quizzes that show which topics need more work.

Every answer shows the page, photo or minute it came from. If the answer is not in the notes, the app says so.

## What it does

| Feature | Status |
|---|---|
| Summaries of PDF notes | Built |
| Answers from your own notes, with page numbers | Built |
| Text from photos of handwritten notes | Built |
| Text and summaries from lecture audio | Built |
| Quizzes and weak topics | Built |
| Login, so each user sees only their own files | Built |
| Accuracy test with 50 questions | Run once, 50 of 50 right |
| Public website | [Live](https://multimodal-study-assistant.vercel.app) |

## How it works

```mermaid
flowchart LR
    U[Student] --> F[React page]
    F -->|login token| A[FastAPI server]
    A -->|PDF| P[Read text page by page]
    A -->|photo or audio| G[Gemini]
    P --> C[Split into chunks]
    G -->|text| C
    C -->|chunk text| E[Gemini embeddings]
    E -->|vectors| D[(Postgres with pgvector)]
    D -->|closest chunks| Q[Gemini writes the answer]
    Q -->|answer and chunk numbers| A
```

1. Each PDF page, photo or part of a recording is cut into small chunks. A chunk never crosses a page, so it always has one page number.
2. Gemini turns each chunk into 768 numbers that stand for its meaning, and Postgres stores them.
3. A question is turned into numbers the same way. The database finds the six closest chunks among that user's files.
4. Gemini answers using only those chunks and says which ones it used. The server looks up the page numbers itself, so the model cannot invent one.

## Tools

React and Vite, Python and FastAPI, Postgres with pgvector, and the Gemini API. Passwords are hashed with Argon2, and logins use signed tokens.

## Run it on your computer

You need Python 3.12, Node 24 and a free [Gemini API key](https://aistudio.google.com/apikey). A free [Neon](https://neon.com) database is optional. Without it, set `DATABASE_URL=sqlite:///local.db`.

Start the backend:

```powershell
cd backend
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
copy .env.example .env
```

Open `backend/.env` and fill in the values. The file explains each one. Then run:

```powershell
.venv\Scripts\python -m uvicorn app.main:app --reload
```

Start the frontend in a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open http://localhost:5173 and create an account.

## Tests

```powershell
cd backend
.venv\Scripts\python -m pytest
```

There are 110 automated tests. They cover the app's own code, such as page numbers, privacy, limits and errors. Gemini is replaced by a fake in these tests, so they say nothing about how good its answers are.

## Accuracy

Tested on 14 December 2026 with `gemini-3.5-flash-lite`, on 50 questions about two PDFs: a 31 page guide to digital image processing and a 3 page project note in Hinglish.

| Measure | Result |
|---|---|
| Right overall | 50 of 50 |
| Answer is in the notes, and the app got it right | 35 of 35 |
| Answer is in the notes, and the app cited a right page | 35 of 35 |
| Answer is not in the notes, and the app said so | 15 of 15 |

Please read this score with care:

* An AI assistant wrote the questions and marked the answers first. I then compared all of them with the notes myself.
* The questions were written while looking at the notes, so they are probably easier than what a student would ask.
* Two PDFs is a small test. It does not cover handwritten photos, audio or large collections of notes.

Every question and answer is in [eval/results/answers.csv](eval/results/answers.csv). The PDFs are not in this repository.

To run it yourself, put the PDFs in `eval/notes`, fill in `eval/questions.csv`, and use:

```powershell
backend\.venv\Scripts\python eval\evaluate.py run
backend\.venv\Scripts\python eval\evaluate.py score
```

## Put it online for free

1. Create a Neon database and copy its connection string.
2. In Render, create a Blueprint from this repository. It reads `render.yaml` and asks for the Gemini key, the database link and the frontend address.
3. In Vercel, import this repository, set the root directory to `frontend`, and add `VITE_API_URL` with the Render address.
4. Put the Vercel address in `FRONTEND_URL` on Render.

## Limits

* The free Render server sleeps after 15 minutes without visitors and takes about a minute to wake.
* PDFs can have 10 MB and 50 pages. Photos go up 5 at a time. Audio can be 20 MB.
* Each user gets 40 AI requests a day, and the whole app gets 200, because everyone shares one free Gemini quota.
* The main model is `gemini-3.5-flash-lite`. The larger `gemini-3.8-flash` is only the backup, because its free tier stopped at 20 requests a day and it took up to 73 seconds for a simple question. Lite took about 2 seconds.
* On the free Gemini tier, Google may use what you upload and people may review it. Do not upload private notes.
* Handwriting and speech can be misread. The app shows the text it read, so you can check it.
* Passwords cannot be reset yet.
