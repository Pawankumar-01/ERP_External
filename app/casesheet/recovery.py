"""Recovery for casesheet jobs orphaned by a restart, crash or hang.

Pipeline jobs run as in-process background tasks, so a deploy or crash leaves
the session in PROCESSING forever. A periodic sweep moves sessions whose last
update is older than ``CASE_STALE_JOB_MINUTES`` into the same retryable state
the job's own failure handler would have produced:

* ``transcribing`` -> FAILED / ``transcription_failed`` (audio is re-uploadable)
* ``extracting``   -> TRANSCRIPT_REVIEW / ``extraction_failed`` (resubmittable)
* legacy batch jobs -> the batch is marked ``failed`` and the session reopens

``job_id`` is cleared/rotated so a job that was merely slow and finishes later
is discarded by the existing stale-job guards instead of clobbering the state.
"""
import asyncio
import logging
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import select

from app.casesheet.models import CasesheetSession, SessionStatus
from app.config.settings import settings

logger = logging.getLogger(__name__)

_INTERRUPTED = (
    "Processing was interrupted (server restart or timeout). Please retry."
)


def _recover_session(session: CasesheetSession) -> bool:
    """Mutate a stale PROCESSING session into a retryable state."""
    progress = dict(session.processing_progress or {})
    stage = progress.get("stage")

    if progress.get("workflow") == "consultation_v1":
        if progress.get("append") and stage == "transcribing":
            # Extra audio was being added to an existing transcript: the
            # transcript is intact, so return to review rather than failing.
            session.status = SessionStatus.TRANSCRIPT_REVIEW
            progress["stage"] = "append_failed"
            progress["append"] = False
        elif stage == "extracting":
            session.status = SessionStatus.TRANSCRIPT_REVIEW
            progress["stage"] = "extraction_failed"
        else:  # "transcribing" or an unknown stage: audio must be re-sent
            session.status = SessionStatus.FAILED
            progress["stage"] = "transcription_failed"
        progress["job_id"] = None
    else:
        changed = False
        for key, value in list(progress.items()):
            if (
                key.startswith("batch_")
                and isinstance(value, dict)
                and value.get("status") in {"queued", "transcribing", "extracting"}
            ):
                progress[key] = {
                    **value,
                    "status": "failed",
                    "error": _INTERRUPTED,
                    "job_id": f"abandoned:{value.get('job_id')}",
                }
                changed = True
        session.processing_progress = progress
        if changed:
            from app.casesheet.router import _refresh_session_processing_state

            _refresh_session_processing_state(session)
            progress = dict(session.processing_progress or {})
        else:
            session.status = SessionStatus.FAILED

    progress["error"] = _INTERRUPTED
    progress["recovered_at"] = datetime.now(timezone.utc).isoformat()
    session.processing_progress = progress
    session.last_error = _INTERRUPTED
    return True


async def recover_stale_sessions(
    stale_after: Optional[timedelta] = None,
    session_factory=None,
) -> int:
    """Recover stale PROCESSING sessions; returns how many were recovered."""
    if session_factory is None:
        from app.config.database import AsyncSessionLocal as session_factory
    stale_after = stale_after or timedelta(minutes=settings.CASE_STALE_JOB_MINUTES)
    cutoff = datetime.now(timezone.utc) - stale_after

    recovered = 0
    async with session_factory() as db:
        result = await db.execute(
            select(CasesheetSession)
            .where(
                CasesheetSession.status == SessionStatus.PROCESSING,
                CasesheetSession.updated_at < cutoff,
            )
            .with_for_update(skip_locked=True)
        )
        for session in result.scalars().all():
            logger.warning(
                "Recovering stale casesheet session=%s stage=%s last_update=%s",
                session.id,
                (session.processing_progress or {}).get("stage"),
                session.updated_at,
            )
            recovered += int(_recover_session(session))
        if recovered:
            await db.commit()
    return recovered


async def recovery_loop() -> None:
    interval = max(30, settings.CASE_RECOVERY_INTERVAL_SECONDS)
    while True:
        try:
            count = await recover_stale_sessions()
            if count:
                logger.warning("Recovered %d stale casesheet session(s)", count)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Casesheet recovery sweep failed")
        await asyncio.sleep(interval)
