"""Objective practice: marking rules, answers hidden in GraphQL, attempts recorded and counted."""

import json
from pathlib import Path
from typing import Any

import pytest
from httpx import AsyncClient

from app.core.errors import AppError
from app.services.practice import AUTO_MARKED, mark, mark_blanks, mark_choices, mark_order, mark_set
from tests.helpers import auth


def test_blanks_partial_credit_ignores_case_and_spaces() -> None:
    m = mark_blanks({"1": "mind", "2": "sleep"}, {"1": " Mind ", "2": "slept"})
    assert m.score_ratio == 0.5 and m.is_correct is False
    assert [p["correct"] for p in m.parts] == [True, False]
    assert mark_blanks({"1": "a"}, {}).score_ratio == 0


def test_choices_single_and_multiple() -> None:
    assert mark_choices(["B"], ["B"], single=True).is_correct is True
    assert mark_choices(["B"], ["A", "B"], single=True).score_ratio == 0
    m = mark_choices(["A", "C"], ["A", "D"], single=False)
    assert m.score_ratio == 0 and m.is_correct is False  # +1 -1, never below 0
    assert mark_choices(["A", "C"], ["A"], single=False).score_ratio == 0.5
    assert mark_choices(["A", "C"], ["C", "A"], single=False).is_correct is True


def test_order_is_all_or_nothing_with_pair_feedback() -> None:
    want = ["w1", "w2", "w3", "w4"]
    assert mark_order(want, want).score_ratio == 1
    m = mark_order(want, ["w1", "w2", "w4", "w3"])
    assert m.score_ratio == 0 and m.is_correct is False  # ETS: 1 point only for the exact sentence
    assert [p["correct"] for p in m.parts] == [True, False, False]
    assert mark_order(want, []).score_ratio == 0


def test_question_set_one_point_per_question() -> None:
    m = mark_set({"1": "A", "2": "C", "3": "B"}, {"1": "A", "2": "B", "3": "B"})
    assert round(m.score_ratio, 3) == round(2 / 3, 3) and m.is_correct is False
    assert m.correct_answer == {"answers": {"1": "A", "2": "C", "3": "B"}}


def test_unsupported_and_bad_shapes() -> None:
    with pytest.raises(AppError):
        mark("academic_discussion", {}, {})
    with pytest.raises(AppError):
        mark("listen_choose_response", {"correct": ["A"]}, {"selected": 5})


CONTENT = Path(__file__).resolve().parents[3] / "content" / "questions"


def content_item(ext: str) -> dict[str, Any]:
    for f in CONTENT.glob("*.json"):
        for q in json.loads(f.read_text())["questions"]:
            if q["external_id"] == ext:
                return q  # type: ignore[no-any-return]
    raise KeyError(ext)


def wrong_letter(right: str) -> str:
    return "B" if right == "A" else "A"


QUESTIONS_Q = """query($c: String!) { practiceQuestions(categoryCode: $c) {
  id externalId categoryCode instructions learningObjective content options { label body } } }"""


async def _questions(client: AsyncClient, token: str, code: str) -> list[dict]:  # type: ignore[type-arg]
    r = await client.post("/graphql", json={"query": QUESTIONS_Q, "variables": {"c": code}}, headers=auth(token))
    assert "is_correct" not in r.text and "isCorrect" not in r.text and '"answer"' not in r.text
    return r.json()["data"]["practiceQuestions"]  # type: ignore[no-any-return]


@pytest.mark.integration
async def test_every_reading_type_has_questions_without_answers(client: AsyncClient, make_user) -> None:  # type: ignore[no-untyped-def]
    u = await make_user()
    r = await client.post(
        "/graphql",
        json={"query": '{ practiceTypes(section: "reading") { category { code } questionCount autoMarked attempts } }'},
        headers=auth(u.token),
    )
    types = r.json()["data"]["practiceTypes"]
    assert len(types) == 3 and all(t["questionCount"] >= 2 and t["autoMarked"] and t["attempts"] == 0 for t in types)
    for t in types:
        qs = await _questions(client, u.token, t["category"]["code"])
        assert len(qs) >= 2
    bad = await client.post(
        "/graphql", json={"query": '{ practiceTypes(section: "x") { questionCount } }'}, headers=auth(u.token)
    )
    assert bad.json()["data"]["practiceTypes"] == []


@pytest.mark.integration
async def test_answer_each_reading_type_and_stats_update(client: AsyncClient, make_user) -> None:  # type: ignore[no-untyped-def]
    u = await make_user()
    h = auth(u.token)
    by_ext = {}
    for code in sorted(AUTO_MARKED):
        for q in await _questions(client, u.token, code):
            by_ext[q["externalId"]] = q["id"]

    ctw = content_item("ctw-0001")["answer"]["blanks"]
    half_ctw = {k: (v if int(k) <= 5 else "zz") for k, v in ctw.items()}
    rdl = content_item("rdl-0002")["answer"]["answers"]
    rap = content_item("rap-0001")["answer"]["answers"]
    rap_one_wrong = {**rap, "1": wrong_letter(rap["1"])}
    cases = [
        ("ctw-0001", {"blanks": half_ctw}, 0.5),
        ("ctw-0002", {"blanks": content_item("ctw-0002")["answer"]["blanks"]}, 1.0),
        ("rdl-0002", {"answers": rdl}, 1.0),
        ("rap-0001", {"answers": rap_one_wrong}, 0.8),
        ("bs-0001", {"order": content_item("bs-0001")["answer"]["order"]}, 1.0),
    ]
    for ext, response, expected in cases:
        r = await client.post(
            f"/api/v1/practice/questions/{by_ext[ext]}/answer",
            json={"response": response, "mode": "learn", "duration_seconds": 30},
            headers=h,
        )
        body = r.json()
        assert r.status_code == 200, body
        assert body["score_ratio"] == expected and body["explanation"] and body["correct_answer"]
        assert "not an official TOEFL score" in body["note"]

    r = await client.post(
        "/graphql",
        json={
            "query": '{ practiceTypes(section: "reading") { category { code } attempts averageScore } '
            "viewer { recentAttempts(limit: 10) { scoreRatio } } }"
        },
        headers=h,
    )
    d = r.json()["data"]
    stats = {t["category"]["code"]: t for t in d["practiceTypes"]}
    assert stats["complete_the_words"] == {
        "category": {"code": "complete_the_words"},
        "attempts": 2,
        "averageScore": 0.75,
    }
    assert len(d["viewer"]["recentAttempts"]) == 5


@pytest.mark.integration
async def test_practice_errors(client: AsyncClient, make_user) -> None:  # type: ignore[no-untyped-def]
    u = await make_user()
    h = auth(u.token)
    url = "/api/v1/practice/questions/00000000-0000-0000-0000-000000000000/answer"
    assert (await client.post(url, json={"response": {}}, headers=h)).status_code == 404
    assert (await client.post(url, json={"response": {}})).status_code == 401
    assert (await client.post(url, json={"response": {}, "mode": "exam"}, headers=h)).status_code == 422
    q = await client.post("/graphql", json={"query": '{ practiceQuestion(id: "nope") { id } }'}, headers=h)
    assert q.json()["data"]["practiceQuestion"] is None


@pytest.mark.integration
async def test_listening_types_marking_and_speech(client: AsyncClient, make_user) -> None:  # type: ignore[no-untyped-def]
    u = await make_user()
    h = auth(u.token)
    r = await client.post(
        "/graphql",
        json={"query": '{ practiceTypes(section: "listening") { category { code } questionCount autoMarked } }'},
        headers=h,
    )
    types = {t["category"]["code"]: t for t in r.json()["data"]["practiceTypes"]}
    assert len(types) == 4 and all(t["autoMarked"] for t in types.values())

    ids = {}
    for code in types:
        rr = await client.post("/graphql", json={"query": QUESTIONS_Q, "variables": {"c": code}}, headers=h)
        assert "audio_script" not in rr.text and "Do you know where the library is" not in rr.text
        for q in rr.json()["data"]["practiceQuestions"]:
            ids[q["externalId"]] = q["id"]

    sp = (await client.get(f"/api/v1/practice/questions/{ids['lcr-0001']}/speech", headers=h)).json()
    assert sp["parts"] == ["Do you know where the library is?"]
    conv = (await client.get(f"/api/v1/practice/questions/{ids['lc-0001']}/speech", headers=h)).json()
    assert len(conv["parts"]) == 4 and conv["transcript"].startswith("Woman: Hi,")
    reading_id = (await _questions(client, u.token, "read_daily_life"))[0]["id"]
    assert (await client.get(f"/api/v1/practice/questions/{reading_id}/speech", headers=h)).status_code == 404

    lcr = content_item("lcr-0001")["answer"]["correct"][0]
    talk = content_item("lat-0001")["answer"]["answers"]
    cases = [
        ("lcr-0001", {"selected": [lcr]}, 1.0),
        ("lcr-0001", {"selected": [wrong_letter(lcr)]}, 0.0),
        ("lat-0001", {"answers": {**talk, "1": wrong_letter(talk["1"])}}, 0.75),
        ("la-0001", {"answers": content_item("la-0001")["answer"]["answers"]}, 1.0),
    ]
    for ext, response, expected in cases:
        res = await client.post(f"/api/v1/practice/questions/{ids[ext]}/answer", json={"response": response}, headers=h)
        assert res.status_code == 200 and res.json()["score_ratio"] == expected, (ext, res.json())
