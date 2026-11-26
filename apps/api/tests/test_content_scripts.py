"""Content tooling: shared question rules and the import script (scripts/)."""

import csv
import json
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[3] / "scripts"
sys.path.insert(0, str(SCRIPTS))

import content_rules  # noqa: E402
import import_content  # noqa: E402

CATS = {"listen_choose_response", "complete_the_words", "build_sentence", "read_daily_life", "listen_and_repeat"}
BASE = {"difficulty": "beginner", "instructions": "Do it.", "explanation": "Because.", "learning_objective": "Learn."}


def mcs(ext: str = "t-mcs-1", correct: str = "B") -> dict:  # type: ignore[type-arg]
    return {
        **BASE,
        "external_id": ext,
        "category": "listen_choose_response",
        "content": {"audio_script": "Where is the library?", "question": "q"},
        "options": [{"label": x, "body": x, "is_correct": x == correct} for x in "ABC"],
        "answer": {"correct": [correct]},
    }


def test_rules_accept_valid_and_explain_problems() -> None:
    assert content_rules.check_question(mcs(), CATS) == []
    bad = {**mcs(), "answer": {"correct": ["A"]}}
    assert "answer.correct does not match" in content_rules.check_question(bad, CATS)[0]
    letters = {
        **BASE,
        "external_id": "t-c",
        "category": "complete_the_words",
        "content": {"text": "I li{{1}} tea.", "prefixes": {"1": "li"}},
        "answer": {"blanks": {"1": "ke", "2": "x"}},
    }
    assert any("same keys" in p for p in content_rules.check_question(letters, CATS))
    order = {
        **BASE,
        "external_id": "t-o",
        "category": "build_sentence",
        "content": {"prompt": "Hi?", "paragraphs": [{"id": "a"}, {"id": "b"}, {"id": "c"}, {"id": "d"}]},
        "answer": {"order": ["a", "b", "c", "d"]},
    }
    assert any("shuffle" in p for p in content_rules.check_question(order, CATS))
    one_q = [{"key": "1", "question": "q", "options": [{"label": x, "text": x} for x in "ABC"]}]
    qset = {
        **BASE,
        "external_id": "t-s",
        "category": "read_daily_life",
        "content": {"passage": "p", "questions": one_q},
        "answer": {"answers": {"1": "Z"}},
    }
    problems = content_rules.check_question(qset, CATS)
    assert any("2 to 5 questions" in p for p in problems) and any("not one of its options" in p for p in problems)
    lr = {
        **BASE,
        "external_id": "t-r",
        "category": "listen_and_repeat",
        "content": {"audio_script": "Welcome."},
        "answer": {"reference_text": "Hello."},
    }
    assert any("reference_text must equal" in p for p in content_rules.check_question(lr, CATS))


@pytest.fixture
def content_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    q = tmp_path / "questions"
    q.mkdir()
    (q / "reading.json").write_text(json.dumps({"questions": [mcs("taken-1")]}))
    cats = tmp_path / "cats.json"
    cats.write_text(json.dumps({"categories": [{"code": c} for c in CATS]}))
    monkeypatch.setattr(import_content, "QUESTIONS", q)
    monkeypatch.setattr(import_content, "CATEGORIES", cats)
    return q


def test_import_csv_defaults_to_draft_and_replaces_by_id(content_dir: Path, tmp_path: Path) -> None:
    src = tmp_path / "new.csv"
    with src.open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(
            [
                "external_id",
                "category",
                "difficulty",
                "instructions",
                "explanation",
                "learning_objective",
                "content",
                "answer",
                "options",
                "scoring_criteria",
                "key_points",
                "status",
            ]
        )
        w.writerow(
            [
                "new-1",
                "listen_choose_response",
                "beginner",
                "Listen.",
                "Why.",
                "Goal.",
                '{"audio_script": "Hi there!", "question": "q"}',
                '{"correct": ["A"]}',
                "A|one|true;B|two|false;C|three|false",
                "Reading",
                "",
                "",
            ]
        )
    assert import_content.main([str(src), "--dry-run"]) == 0
    assert not (content_dir / "imported.json").exists()
    assert import_content.main([str(src)]) == 0
    saved = json.loads((content_dir / "imported.json").read_text())["questions"]
    assert saved[0]["status"] == "draft" and saved[0]["options"][0] == {"label": "A", "body": "one", "is_correct": True}
    assert import_content.main([str(src), "--status", "ai_generated"]) == 0  # same id: replaced, not duplicated
    saved = json.loads((content_dir / "imported.json").read_text())["questions"]
    assert len(saved) == 1 and saved[0]["status"] == "ai_generated"


def test_import_refuses_invalid_or_taken_ids(
    content_dir: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    src = tmp_path / "new.json"
    src.write_text(json.dumps([mcs("taken-1"), {**mcs("bad-1"), "difficulty": "hard"}]))
    assert import_content.main([str(src)]) == 1
    err = capsys.readouterr().err
    assert "taken-1: already used in reading.json" in err and "bad-1: bad difficulty" in err
    assert not (content_dir / "imported.json").exists()
