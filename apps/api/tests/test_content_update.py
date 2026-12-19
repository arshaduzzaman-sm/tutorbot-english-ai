"""`make content` (scripts/load_content.sh) re-runs the question lines of seed.sql on a live database."""

from pathlib import Path

import pytest
from sqlalchemy import text

from app.db.session import service_session

SEED = Path(__file__).resolve().parents[3] / "supabase" / "seed.sql"


def _line(external_id: str) -> str:
    return next(
        line
        for line in SEED.read_text().splitlines()
        if line.startswith("insert into public.questions ") and f"'{external_id}'" in line
    )


@pytest.mark.integration
async def test_content_updates_unedited_questions_but_keeps_staff_edits() -> None:
    line = _line("rts-0002")
    get = text("select explanation, version from public.questions where external_id = 'rts-0002'")
    async with service_session() as s:
        original = (await s.execute(get)).one()
        try:
            # Never edited by staff (version 1): content/ wins.
            await s.execute(text("update public.questions set explanation = 'old text' where external_id = 'rts-0002'"))
            await s.execute(text(line))
            assert (await s.execute(get)).one().explanation == original.explanation
            # Edited by staff (version 2): the edit is kept.
            await s.execute(
                text(
                    "update public.questions set explanation = 'staff edit', version = 2 where external_id = 'rts-0002'"
                )
            )
            await s.execute(text(line))
            assert (await s.execute(get)).one().explanation == "staff edit"
        finally:
            await s.execute(
                text("update public.questions set explanation = :e, version = :v where external_id = 'rts-0002'"),
                {"e": original.explanation, "v": original.version},
            )
