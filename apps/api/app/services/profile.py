"""Profile actions: onboarding, data export, starting over and account deletion."""

import json
import uuid
from datetime import UTC, date, datetime
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.services.evaluate import delete_user_recordings


def valid_time_zone(name: str) -> bool:
    if not name or len(name) > 64 or name.startswith(("/", ".")) or ".." in name:
        return False
    try:
        ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        return False
    return True


def local_today(time_zone: str) -> date:
    """Today's date in the learner's time zone (UTC when the stored name is not usable)."""
    return datetime.now(ZoneInfo(time_zone) if valid_time_zone(time_zone) else UTC).date()


async def time_zone(session: AsyncSession, user_id: str) -> str:
    row = (await session.execute(text("select time_zone from public.profiles where id = :u"), {"u": user_id})).first()
    tz = str(row[0]) if row else "UTC"
    return tz if valid_time_zone(tz) else "UTC"


async def set_time_zone(session: AsyncSession, user_id: str, name: str) -> str:
    if not valid_time_zone(name):
        raise AppError(422, "bad_time_zone", "Unknown time zone.")
    row = (
        await session.execute(
            text("update public.profiles set time_zone = :tz, updated_at = now() where id = :u returning time_zone"),
            {"tz": name, "u": user_id},
        )
    ).first()
    if row is None:
        raise AppError(404, "profile_not_found", "Profile not found.")
    return str(row[0])


EXPORT_TABLES = (
    "profiles",
    "user_roles",
    "attempts",
    "learning_progress",
    "review_items",
    "study_plans",
    "unit_progress",
    "test_sessions",
    "vocabulary_reviews",
    "pronunciation_progress",
    "consents",
    "recordings",
    "evaluations",
    "ai_usage",
    "tutor_messages",
)


async def save_onboarding(
    session: AsyncSession,
    user_id: str,
    level_code: int,
    target_score: int,
    exam_date: date | None,
    daily_goal_minutes: int,
) -> dict[str, Any]:
    level = (
        await session.execute(text("select id from public.learning_levels where code = :c"), {"c": level_code})
    ).scalar_one_or_none()
    if level is None:
        raise AppError(422, "unknown_level", "Unknown learning level.")
    row = (
        (
            await session.execute(
                text(
                    """update public.profiles
                   set learning_level_id = :level, target_score = :target, exam_date = :exam,
                       daily_goal_minutes = :goal,
                       onboarding_completed_at = coalesce(onboarding_completed_at, now())
                   where id = :uid
                   returning id, target_score, exam_date, daily_goal_minutes, onboarding_completed_at"""
                ),
                {"level": level, "target": target_score, "exam": exam_date, "goal": daily_goal_minutes, "uid": user_id},
            )
        )
        .mappings()
        .one_or_none()
    )
    if row is None:
        raise AppError(404, "profile_not_found", "Profile not found.")
    return {**row, "level_code": level_code}


def _jsonable(value: Any) -> Any:
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, uuid.UUID):
        return str(value)
    if hasattr(value, "__float__") and not isinstance(value, (int, float, bool)):
        return float(value)
    return value


async def export_user_data(session: AsyncSession, user_id: str) -> dict[str, Any]:
    """Everything stored about the user. Runs under RLS, so only own rows are visible."""
    data: dict[str, Any] = {"exported_at": datetime.now(UTC).isoformat(), "user_id": user_id}
    for table in EXPORT_TABLES:
        key = "id" if table == "profiles" else "user_id"
        rows = (
            (
                await session.execute(text(f"select * from public.{table} where {key} = :uid"), {"uid": user_id})  # noqa: S608
            )
            .mappings()
            .all()
        )
        data[table] = [{k: _jsonable(v) for k, v in r.items()} for r in rows]
    return data


def _as_json(value: object) -> str:
    """jsonb comes back as text or as decoded data depending on the driver settings."""
    return value if isinstance(value, str) else json.dumps(value)


async def _columns(service: AsyncSession, table: str) -> str:
    """The writable columns of an auth table (generated columns such as auth.users.confirmed_at are left out)."""
    rows = await service.execute(
        text(
            "select column_name from information_schema.columns where table_schema = 'auth' and table_name = :t "
            "and is_generated = 'NEVER' order by ordinal_position"
        ),
        {"t": table},
    )
    return ", ".join(f'"{name}"' for (name,) in rows)


async def reset_account(service: AsyncSession, user_id: str) -> None:
    """Deletes all of the learner's data but keeps the login, so the same account starts over.

    The auth row and its identities are copied, the user is deleted (every table that belongs to the learner
    cascades, sessions included) and the copies are put back unchanged, so the signup trigger builds a fresh
    profile. Staff roles are kept. Runs in the caller's transaction: if any step fails, nothing changes.
    """
    user = (
        await service.execute(text("select to_jsonb(u) from auth.users u where u.id = :uid"), {"uid": user_id})
    ).scalar()
    if user is None:
        raise AppError(404, "user_not_found", "Account not found.")
    identities = (
        await service.execute(
            text("select coalesce(jsonb_agg(to_jsonb(i)), '[]'::jsonb) from auth.identities i where i.user_id = :uid"),
            {"uid": user_id},
        )
    ).scalar()
    roles = (
        await service.execute(
            text("select coalesce(array_agg(role::text), '{}') from public.user_roles where user_id = :uid"),
            {"uid": user_id},
        )
    ).scalar()
    user_cols, identity_cols = await _columns(service, "users"), await _columns(service, "identities")
    await service.execute(text("delete from auth.users where id = :uid"), {"uid": user_id})
    await service.execute(
        text(
            f"insert into auth.users ({user_cols}) "  # noqa: S608 (column names come from the catalog)
            f"select {user_cols} from jsonb_populate_record(null::auth.users, cast(:row as jsonb))"
        ),
        {"row": _as_json(user)},
    )
    await service.execute(
        text(
            f"insert into auth.identities ({identity_cols}) "  # noqa: S608
            f"select {identity_cols} from jsonb_populate_recordset(null::auth.identities, cast(:rows as jsonb))"
        ),
        {"rows": _as_json(identities)},
    )
    await service.execute(
        text(
            "insert into public.user_roles (user_id, role) "
            "select :uid, cast(r as public.app_role) from unnest(cast(:roles as text[])) as r on conflict do nothing"
        ),
        {"uid": user_id, "roles": list(roles or [])},
    )
    await service.execute(
        text(
            "insert into public.audit_log (actor_id, action, target_table, target_id) "
            "values (:uid, 'account_reset', 'auth.users', :uid)"
        ),
        {"uid": user_id},
    )
    delete_user_recordings(user_id)


async def delete_account(service: AsyncSession, user_id: str) -> None:
    """Deletes the auth user (profile, attempts, recordings rows etc. cascade) and the recording files."""
    await service.execute(
        text(
            "insert into public.audit_log (actor_id, action, target_table, target_id) "
            "values (:uid, 'account_deleted', 'auth.users', :uid)"
        ),
        {"uid": user_id},
    )
    result = await service.execute(text("delete from auth.users where id = :uid"), {"uid": user_id})
    if result.rowcount == 0:  # type: ignore[attr-defined]
        raise AppError(404, "user_not_found", "Account not found.")
    delete_user_recordings(user_id)  # the audio files on disk; their rows went with the cascade
