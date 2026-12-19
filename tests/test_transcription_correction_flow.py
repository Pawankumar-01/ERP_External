import unittest
from unittest import mock

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.casesheet import router as casesheet_router
from app.casesheet.models import (
    CasesheetSession,
    CasesheetTranscriptRevision,
    SessionStatus,
)
from app.config.database import Base


class TranscriptionCorrectionFlowTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        self.factory = async_sessionmaker(self.engine, expire_on_commit=False)

    async def asyncTearDown(self):
        await self.engine.dispose()

    async def test_raw_kept_and_corrected_text_editable(self):
        async with self.factory() as db:
            s = CasesheetSession(
                patient_id="p", doctor_id="d", status=SessionStatus.PROCESSING,
                processing_progress={"workflow": "consultation_v1", "stage": "transcribing", "job_id": "j1"},
            )
            db.add(s)
            await db.commit()
            sid = s.id

        raw = "Ethralysin, one fourth twice daily. Sengen, half twice daily. Cures."
        with mock.patch.object(casesheet_router, "transcribe_audio_detailed", mock.AsyncMock(return_value=(raw, []))), \
             mock.patch("app.config.database.AsyncSessionLocal", self.factory):
            await casesheet_router._transcribe_consultation_background(
                session_id=sid, job_id="j1", audio_parts=[b"x"],
                segment_metadata=[{}], language=None,
            )

        async with self.factory() as db:
            rev = (await db.execute(select(CasesheetTranscriptRevision))).scalar_one()
            sess = await db.get(CasesheetSession, sid)
        self.assertEqual(rev.original_transcript, raw)
        self.assertIn("ATHEROLYZIN", rev.edited_transcript)
        self.assertIn("SYNGEN", rev.edited_transcript)
        self.assertEqual(sess.status, SessionStatus.TRANSCRIPT_REVIEW)
        self.assertEqual(len(sess.processing_progress["auto_corrections"]), 2)

    async def _run(self, parts, side_effect):
        async with self.factory() as db:
            s = CasesheetSession(
                patient_id="p", doctor_id="d", status=SessionStatus.PROCESSING,
                processing_progress={"workflow": "consultation_v1", "stage": "transcribing", "job_id": "j1"},
            )
            db.add(s)
            await db.commit()
            sid = s.id
        with mock.patch.object(casesheet_router, "transcribe_audio_detailed", side_effect=side_effect), \
             mock.patch("app.config.database.AsyncSessionLocal", self.factory):
            await casesheet_router._transcribe_consultation_background(
                session_id=sid, job_id="j1", audio_parts=parts,
                segment_metadata=[{} for _ in parts], language=None,
            )
        async with self.factory() as db:
            revs = (await db.execute(select(CasesheetTranscriptRevision))).scalars().all()
            sess = await db.get(CasesheetSession, sid)
        return sess, revs

    async def test_silent_segments_between_pauses_do_not_fail_the_transcript(self):
        texts = ["Patient has knee pain.", "", "Pulse is vata.", "", "Start APD."]

        async def fake(audio, **kw):
            self.assertTrue(kw.get("allow_empty"))
            return texts[int(audio.decode())], []

        sess, revs = await self._run([str(i).encode() for i in range(5)], fake)
        self.assertEqual(sess.status, SessionStatus.TRANSCRIPT_REVIEW)
        self.assertEqual(len(revs), 1)
        self.assertIn("knee pain", revs[0].edited_transcript)
        self.assertIn("Start APD", revs[0].edited_transcript)
        self.assertEqual(len(revs[0].segments), 5)
        self.assertEqual(sess.processing_progress["segments_done"], 5)

    async def test_all_silent_gives_clear_error(self):
        async def fake(audio, **kw):
            return "", []

        sess, _ = await self._run([b"a", b"b"], fake)
        self.assertEqual(sess.status, SessionStatus.FAILED)
        self.assertIn("No speech was detected", sess.last_error)

    async def test_real_error_names_the_failing_part(self):
        async def fake(audio, **kw):
            if audio == b"b":
                raise RuntimeError("decode error")
            return "ok", []

        sess, _ = await self._run([b"a", b"b", b"c"], fake)
        self.assertEqual(sess.status, SessionStatus.FAILED)
        self.assertIn("part 2 of 3", sess.last_error)

    async def test_tiny_wav_is_empty_not_an_error(self):
        from app.casesheet.transcription import transcribe_audio_detailed

        text, words = await transcribe_audio_detailed(b"RIFF" + b"\x00" * 40, allow_empty=True)
        self.assertEqual((text, words), ("", []))


if __name__ == "__main__":
    unittest.main()
