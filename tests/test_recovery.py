import asyncio
import unittest
from datetime import datetime, timedelta, timezone

from sqlalchemy import update
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.casesheet.models import CasesheetSession, SessionStatus
from app.casesheet.recovery import recover_stale_sessions
from app.config.database import Base


class RecoveryTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        self.factory = async_sessionmaker(self.engine, expire_on_commit=False)

    async def asyncTearDown(self):
        await self.engine.dispose()

    async def _add(self, progress, age_minutes, status=SessionStatus.PROCESSING):
        async with self.factory() as db:
            s = CasesheetSession(
                patient_id="p", doctor_id="d", status=status, processing_progress=progress
            )
            db.add(s)
            await db.commit()
            await db.execute(
                update(CasesheetSession)
                .where(CasesheetSession.id == s.id)
                .values(updated_at=datetime.now(timezone.utc) - timedelta(minutes=age_minutes))
                .execution_options(synchronize_session=False)
            )
            await db.commit()
            return s.id

    async def _get(self, sid):
        async with self.factory() as db:
            return await db.get(CasesheetSession, sid)

    async def test_stale_transcribing_becomes_retryable_failure(self):
        sid = await self._add({"workflow": "consultation_v1", "stage": "transcribing", "job_id": "j"}, 60)
        n = await recover_stale_sessions(timedelta(minutes=20), self.factory)
        s = await self._get(sid)
        self.assertEqual(n, 1)
        self.assertEqual(s.status, SessionStatus.FAILED)
        self.assertEqual(s.processing_progress["stage"], "transcription_failed")
        self.assertIsNone(s.processing_progress["job_id"])
        self.assertTrue(s.last_error)

    async def test_stale_extracting_returns_to_transcript_review(self):
        sid = await self._add({"workflow": "consultation_v1", "stage": "extracting", "job_id": "j"}, 60)
        await recover_stale_sessions(timedelta(minutes=20), self.factory)
        s = await self._get(sid)
        self.assertEqual(s.status, SessionStatus.TRANSCRIPT_REVIEW)
        self.assertEqual(s.processing_progress["stage"], "extraction_failed")

    async def test_recent_and_non_processing_sessions_untouched(self):
        recent = await self._add({"workflow": "consultation_v1", "stage": "extracting", "job_id": "j"}, 1)
        review = await self._add({"stage": "section_review"}, 600, SessionStatus.SECTION_REVIEW)
        n = await recover_stale_sessions(timedelta(minutes=20), self.factory)
        self.assertEqual(n, 0)
        self.assertEqual((await self._get(recent)).status, SessionStatus.PROCESSING)
        self.assertEqual((await self._get(review)).status, SessionStatus.SECTION_REVIEW)

    async def test_stale_batch_job_marked_failed_and_session_reopens(self):
        sid = await self._add({"batch_1": {"status": "extracting", "job_id": "b"}}, 60)
        await recover_stale_sessions(timedelta(minutes=20), self.factory)
        s = await self._get(sid)
        self.assertEqual(s.status, SessionStatus.ACTIVE)
        self.assertEqual(s.processing_progress["batch_1"]["status"], "failed")
        self.assertNotEqual(s.processing_progress["batch_1"]["job_id"], "b")


if __name__ == "__main__":
    unittest.main()
