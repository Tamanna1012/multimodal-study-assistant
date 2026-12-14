"""Measure how good the answers are, using questions checked against the notes.

  python eval/evaluate.py run     ask every question and save the answers
  python eval/evaluate.py score   count the results after you mark the answers

questions.csv columns:
  id, document, question
  answerable       yes or no
  expected_answer  empty when answerable is no
  expected_pages   for example 4 or 4;5
  checked          yes if a person compared the row with the notes, ai if an AI did

The run adds the answers to results/answers.csv. Then fill in its "correct" column:
yes or no when a person marks the answer, "yes (ai)" or "no (ai)" when an AI does.
The report says how much was done by a person, so the two are never confused.
"""

import csv
import sys
import time
from datetime import date
from pathlib import Path

EVAL = Path(__file__).resolve().parent
sys.path.insert(0, str(EVAL.parent / "backend"))

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.config import settings
from app.db import create_tables
from app.errors import AppError
from app.models import Document, User
from app.routes.documents import save_document
from app.services.answer import answer_question
from app.services.pdf import extract_pages
from app.services.retrieval import search

QUESTIONS = EVAL / "questions.csv"
ANSWERS = EVAL / "results" / "answers.csv"
REPORT = EVAL / "results" / "report.md"
SECONDS_BETWEEN_QUESTIONS = 6  # Stays well under the free limit for each minute.
MARKS = ("yes", "no", "yes (ai)", "no (ai)")
ANSWER_FIELDS = [
    "id", "question", "answerable", "expected_answer", "answer", "found",
    "expected_pages", "searched_pages", "cited_pages", "top_similarity", "checked", "correct",
]  # fmt: skip


def read_csv(path: Path) -> list[dict]:
    # utf-8-sig also reads files that were saved by Excel.
    with path.open(encoding="utf-8-sig", newline="") as file:
        return [{key: (value or "").strip() for key, value in row.items()} for row in csv.DictReader(file)]


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, ANSWER_FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def check_questions(rows: list[dict]) -> None:
    """Stop if any question is not ready, so unchecked questions never count."""
    if len({row["id"] for row in rows}) != len(rows):
        sys.exit("Two questions have the same id.")
    for row in rows:
        name = f"Question {row['id']}"
        if row["checked"].lower() not in ("yes", "ai"):
            sys.exit(f"{name} is not checked yet. Compare it with the notes first.")
        if row["answerable"].lower() not in ("yes", "no"):
            sys.exit(f"{name} needs yes or no under answerable.")
        if row["answerable"].lower() == "yes" and not (row["expected_answer"] and row["expected_pages"]):
            sys.exit(f"{name} needs an expected answer and page.")


def load_notes(db: Session, names: set[str]) -> dict[str, int]:
    """Save each PDF once and return its document id."""
    if db.get(User, 1) is None:
        db.add(User(id=1, email="eval@example.com", password_hash="none"))
        db.commit()
    ids = dict(db.execute(select(Document.filename, Document.id)).all())
    for name in sorted(names - set(ids)):
        pages = extract_pages((EVAL / "notes" / name).read_bytes())
        ids[name] = save_document(db, 1, "pdf", name, dict(enumerate(pages, 1))).id
    return ids


def run() -> None:
    questions = read_csv(QUESTIONS)
    check_questions(questions)
    # Test one model only. If it is busy we stop, so a backup never mixes into the results.
    settings.gemini_backup_model = settings.gemini_model

    engine = create_engine(f"sqlite:///{EVAL / 'eval.db'}")
    create_tables(engine)
    done = read_csv(ANSWERS) if ANSWERS.exists() else []
    finished = {row["id"] for row in done}

    with Session(engine) as db:
        documents = load_notes(db, {row["document"] for row in questions})
        for row in questions:
            if row["id"] in finished:
                continue
            try:
                matches = search(db, 1, row["question"], documents[row["document"]])
                answer = answer_question(row["question"], matches)
            except AppError as error:
                sys.exit(f"Stopped at question {row['id']}: {error.message} Run again to continue.")
            done.append(
                {
                    "id": row["id"],
                    "question": row["question"],
                    "answerable": row["answerable"].lower(),
                    "expected_answer": row["expected_answer"],
                    "answer": answer.text,
                    "found": "yes" if answer.found else "no",
                    "expected_pages": row["expected_pages"],
                    "searched_pages": join_pages(matches),
                    "cited_pages": join_pages(answer.sources),
                    "top_similarity": round(matches[0].similarity, 3) if matches else "",
                    "checked": row["checked"].lower(),
                    "correct": "",
                }
            )
            write_csv(ANSWERS, done)  # Save every time, so a stop loses nothing.
            print(f"{len(done)} of {len(questions)} done")
            time.sleep(SECONDS_BETWEEN_QUESTIONS)
    print(f"Finished. Now fill in the correct column in {ANSWERS}")


def join_pages(matches) -> str:
    return ";".join(str(page) for page in sorted({match.page_number for match in matches}))


def make_report(rows: list[dict]) -> str:
    inside = [row for row in rows if row["answerable"] == "yes"]
    outside = [row for row in rows if row["answerable"] == "no"]
    unmarked = [row["id"] for row in inside if row["correct"].lower() not in MARKS]
    if unmarked:
        sys.exit(f"Write yes or no under correct for questions: {', '.join(unmarked)}")

    def shares_page(row: dict, column: str) -> bool:
        return bool(set(row["expected_pages"].split(";")) & set(row[column].split(";")))

    right = sum(row["correct"].lower().startswith("yes") for row in inside)
    refused = sum(row["found"] == "no" for row in outside)
    lines = [
        ("Right overall", right + refused, len(rows)),
        ("Answer is in the notes: right answer", right, len(inside)),
        ("Answer is in the notes: search found the right page", sum(shares_page(r, "searched_pages") for r in inside), len(inside)),
        ("Answer is in the notes: cited the right page", sum(shares_page(r, "cited_pages") for r in inside), len(inside)),
        ("Answer is not in the notes: app said so", refused, len(outside)),
    ]  # fmt: skip
    table = "\n".join(
        f"| {name} | {count} of {total} | {round(100 * count / total)}% |"
        for name, count, total in lines
        if total
    )
    checked = sum(row["checked"] == "yes" for row in rows)
    marked = sum(row["correct"].lower() in ("yes", "no") for row in inside)
    return (
        f"Scored on {date.today()} with {settings.gemini_model} and "
        f"{settings.gemini_embedding_model}.\n\n"
        f"A person checked {checked} of {len(rows)} questions and marked {marked} of "
        f"{len(inside)} answers. An AI assistant did the rest. Whether the app said "
        f"\"not found\" is counted by the script.\n\n"
        f"| Measure | Count | Percent |\n|---|---|---|\n{table}\n"
    )


def score() -> None:
    rows = read_csv(ANSWERS)
    if len(rows) != len(read_csv(QUESTIONS)):
        sys.exit("Some questions have no answer yet. Finish the run first.")
    report = make_report(rows)
    REPORT.write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    commands = {"run": run, "score": score}
    if len(sys.argv) != 2 or sys.argv[1] not in commands:
        sys.exit(__doc__)
    commands[sys.argv[1]]()
