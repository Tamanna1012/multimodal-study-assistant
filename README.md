# Multimodal Study Assistant

A study helper that works from your own notes. You can add a PDF, photos of handwritten notes or a lecture recording, get a short summary, ask questions, and take quizzes that show your weak topics. Each answer shows the page, photo or minute it came from, and the app tells you when the answer is not in your notes. I am building it in stages.

| Feature | Status |
|---|---|
| PDF upload and summary | Implemented |
| Questions answered from your notes, with page numbers | Implemented |
| Handwritten photos and lecture audio | Implemented |
| Quizzes, weak topics and login | Implemented |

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

Fill in `backend/.env` before the last command. The file explains each value, including how to make `JWT_SECRET`. Then start the frontend in a second terminal:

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
