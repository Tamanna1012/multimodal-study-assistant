"""The accuracy tool must count correctly and never use unchecked rows."""

import importlib.util
from pathlib import Path

import pytest

path = Path(__file__).resolve().parents[2] / "eval" / "evaluate.py"
spec = importlib.util.spec_from_file_location("evaluate", path)
evaluate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(evaluate)


def question(**changes):
    row = {"id": "1", "document": "a.pdf", "question": "Q", "answerable": "yes",
           "expected_answer": "A", "expected_pages": "4", "checked": "yes"}  # fmt: skip
    return row | changes


def result(answerable="yes", found="yes", correct="yes", searched="4;7", cited="4"):
    return {"id": "1", "checked": "yes", "answerable": answerable, "found": found, "correct": correct,
            "expected_pages": "4;5", "searched_pages": searched, "cited_pages": cited}  # fmt: skip


@pytest.mark.parametrize(
    "changes", [{"checked": ""}, {"answerable": ""}, {"expected_answer": ""}, {"expected_pages": ""}]
)
def test_questions_that_are_not_ready_stop_the_run(changes):
    with pytest.raises(SystemExit):
        evaluate.check_questions([question(**changes)])


def test_same_id_stops_the_run():
    with pytest.raises(SystemExit):
        evaluate.check_questions([question(), question()])


def test_report_counts():
    report = evaluate.make_report(
        [
            result(),
            result(correct="no", cited="7"),
            result(found="no", correct="no", searched="14", cited=""),
            result(answerable="no", found="no", correct="", searched="", cited=""),
            result(answerable="no", found="yes", correct="", cited="4"),
        ]
    )
    assert "Right overall | 2 of 5 | 40%" in report
    assert "right answer | 1 of 3 | 33%" in report
    assert "search found the right page | 2 of 3 | 67%" in report
    assert "cited the right page | 1 of 3 | 33%" in report
    assert "app said so | 1 of 2 | 50%" in report


def test_report_says_what_an_ai_did():
    rows = [result(), result(correct="yes (ai)") | {"checked": "ai"}, result(correct="no (ai)")]
    report = evaluate.make_report(rows)
    assert "A person checked 2 of 3 questions and marked 1 of 3 answers" in report
    assert "right answer | 2 of 3 | 67%" in report


def test_unmarked_answers_give_no_report():
    with pytest.raises(SystemExit):
        evaluate.make_report([result(correct="")])
