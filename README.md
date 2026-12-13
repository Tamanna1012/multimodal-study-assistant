# Multimodal Study Assistant

A study helper that works from your own notes. Right now you can upload a PDF, get a short summary, and ask questions. Each answer shows the page it came from, and the app tells you when the answer is not in your notes. I am building it in stages.

| Feature | Status |
|---|---|
| PDF upload and summary | Implemented |
| Questions answered from your notes, with page numbers | Implemented |
| Handwritten photos and lecture audio | Planned |
| Quizzes, weak topics and login | Planned |

There is no login yet, so run it only on your own computer.

## Run it

You need Python 3.12, Node 24, a free [Gemini API key](https://aistudio.google.com/apikey) and a free [Neon](https://neon.com) Postgres database. To try it without Neon, set `DATABASE_URL=sqlite:///local.db`.

Start the backend:

```powershell
cd backend
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
copy .env.example .env
.venv\Scripts\python -m uvicorn app.main:app --reload
```

Fill in `backend/.env` before the last command. Then start the frontend in a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open http://localhost:5173.

## Run the tests

```powershell
cd backend
.venv\Scripts\python -m pytest
```

The tests never call Gemini, so they use no quota.
