import io
import json
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

import httpx
from fastapi import BackgroundTasks, HTTPException, UploadFile
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

import app.casesheet.claude_service as cs
from app.casesheet import router as r
from app.casesheet.models import (
    CasesheetDraft,
    CasesheetSession,
    CasesheetTranscriptRevision,
    SessionStatus,
)
from app.casesheet.recovery import recover_stale_sessions
from app.config.database import Base


class PerSectionPromptTests(unittest.TestCase):
    def test_every_section_has_its_own_distinct_prompt(self):
        guidance = {s: cs._section_guidance(s) for s in cs.CONSULTATION_SECTIONS}
        for section, text in guidance.items():
            self.assertGreater(len(text), 150, f"{section} prompt is missing or tiny")
        self.assertEqual(len(set(guidance.values())), len(guidance), "two sections share a prompt")

    def test_full_extraction_schema_carries_each_sections_prompt(self):
        props = cs._tool_schema()["properties"]["sections"]["properties"]
        for section in cs.CONSULTATION_SECTIONS:
            self.assertIn(cs._section_guidance(section)[:120], props[section]["description"])


class SingleSectionClaudeTests(unittest.IsolatedAsyncioTestCase):
    async def _call(self, section, reply):
        seen = {}

        def handler(request):
            seen["payload"] = json.loads(request.content)
            return httpx.Response(200, json={"content": [{
                "type": "tool_use", "name": "submit_section", "input": reply}],
                "usage": {"input_tokens": 1, "output_tokens": 1}})

        with mock.patch.object(cs.settings, "CASE_CLAUDE_ENABLED", True), \
             mock.patch.object(cs.settings, "ANTHROPIC_API_KEY", "k"), \
             mock.patch.object(cs.settings, "CASE_CLAUDE_MODEL", "m"):
            async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
                out = await cs.claude_casesheet_service.extract_single_section(
                    section=section, dictation="knee pain since a year",
                    existing_section={"x": 1}, client=client)
        return out, seen["payload"]

    async def test_uses_only_that_sections_prompt(self):
        out, payload = await self._call("chief_complaint", {"section_data": {"complaint": "knee pain"}})
        system_text = "".join(b["text"] for b in payload["system"])
        self.assertIn(cs._section_guidance("chief_complaint")[:150], system_text)
        self.assertNotIn(cs._section_guidance("pulse_diagnosis")[:150], system_text)
        self.assertIn("SUPPLEMENTARY DICTATION MODE", system_text)
        self.assertEqual(payload["tool_choice"], {"type": "auto"})
        self.assertIn("submit_section tool", payload["messages"][0]["content"])
        self.assertEqual(out["section_data"], {"complaint": "knee pain"})

    async def test_foreign_clarifications_dropped_and_bad_shape_rejected(self):
        out, _ = await self._call("chief_complaint", {
            "section_data": {"a": 1},
            "clarifications": [
                {"section": "chief_complaint", "question": "Which knee?"},
                {"section": "pulse_diagnosis", "question": "other section"}]})
        self.assertEqual([c["question"] for c in out["clarifications"]], ["Which knee?"])
        with self.assertRaises(RuntimeError):
            await self._call("chief_complaint", {"nope": 1})

    async def test_unknown_section(self):
        with self.assertRaises(ValueError):
            await cs.claude_casesheet_service.extract_single_section(
                section="bogus", dictation="x", existing_section=None)


class _DbCase(unittest.IsolatedAsyncioTestCase):
    status = SessionStatus.SECTION_REVIEW
    draft = {}

    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        self.factory = async_sessionmaker(self.engine, expire_on_commit=False)
        async with self.factory() as db:
            s = CasesheetSession(patient_id="p", doctor_id="d", status=self.status,
                                 processing_progress={"workflow": "consultation_v1"})
            db.add(s)
            await db.flush()
            db.add(CasesheetDraft(session_id=s.id, draft=json.loads(json.dumps(self.draft))))
            await db.commit()
            self.sid = s.id

    async def asyncTearDown(self):
        await self.engine.dispose()


class SectionDictationEndpointTests(_DbCase):
    draft = {"chief_complaint": {"complaint": "knee pain", "duration": "1 year"}}

    async def _preview(self, section_data, text="also back pain"):
        fake = mock.AsyncMock(return_value={"section_data": section_data, "clarifications": [
            {"section": "chief_complaint", "field_path": None, "spoken_phrase": None,
             "question": "Which side?", "options": []}]})
        with mock.patch.object(r.settings, "CASE_CLAUDE_ENABLED", True), \
             mock.patch.object(r.claude_casesheet_service, "extract_single_section", fake):
            async with self.factory() as db:
                return await r.preview_section_dictation(
                    self.sid, "chief_complaint", r.SectionDictationRequest(text=text), db), fake

    async def test_preview_merges_without_losing_existing_data(self):
        out, fake = await self._preview({"complaint": "knee pain", "site": "lower back"})
        self.assertEqual(out["current"]["duration"], "1 year")
        self.assertEqual(out["proposed"]["duration"], "1 year")      # kept
        self.assertEqual(out["proposed"]["site"], "lower back")      # added
        self.assertFalse(out["nothing_found"])
        self.assertEqual(fake.call_args.kwargs["section"], "chief_complaint")
        async with self.factory() as db:                              # preview must not save
            d = (await db.get(CasesheetSession, self.sid)).draft.draft
        self.assertNotIn("site", d["chief_complaint"])

    async def test_nothing_found_flagged(self):
        out, _ = await self._preview({})
        self.assertTrue(out["nothing_found"])

    async def test_apply_saves_logs_and_queues_questions(self):
        out, _ = await self._preview({"site": "lower back"})
        async with self.factory() as db:
            await r.apply_section_dictation(
                self.sid, "chief_complaint",
                r.SectionDictationApply(text="also back pain", section_data=out["proposed"],
                                        clarifications=out["clarifications"]), db)
        async with self.factory() as db:
            d = (await db.get(CasesheetSession, self.sid)).draft.draft
        self.assertEqual(d["chief_complaint"]["site"], "lower back")
        self.assertEqual(d["_dictation_log"][0]["section"], "chief_complaint")
        self.assertEqual(d["_clarifications"][0]["question"], "Which side?")
        self.assertEqual(d["_clarifications"][0]["status"], "open")

    async def test_invalid_section_and_disabled_claude(self):
        async with self.factory() as db:
            with self.assertRaises(HTTPException) as ctx:
                await r.preview_section_dictation(self.sid, "nope", r.SectionDictationRequest(text="x"), db)
            self.assertEqual(ctx.exception.status_code, 400)
            with mock.patch.object(r.settings, "CASE_CLAUDE_ENABLED", False):
                with self.assertRaises(HTTPException) as ctx:
                    await r.preview_section_dictation(
                        self.sid, "chief_complaint", r.SectionDictationRequest(text="x"), db)
                self.assertEqual(ctx.exception.status_code, 503)


class AppendAudioTests(_DbCase):
    status = SessionStatus.TRANSCRIPT_REVIEW

    async def asyncSetUp(self):
        await super().asyncSetUp()
        async with self.factory() as db:
            sess = await db.get(CasesheetSession, self.sid)
            sess.processing_progress = {"workflow": "consultation_v1", "stage": "transcript_review",
                                        "job_id": "old", "auto_corrections": [{"from": "a", "to": "b"}]}
            db.add(CasesheetTranscriptRevision(
                session_id=self.sid, revision=1, original_transcript="raw one",
                edited_transcript="doctor edited one",
                segments=[{"segment_index": 0, "text": "raw one"}]))
            await db.commit()

    def _upload(self):
        return [UploadFile(file=io.BytesIO(b"abc"), filename="a.wav")]

    async def test_endpoint_requires_review_state(self):
        async with self.factory() as db:
            sess = await db.get(CasesheetSession, self.sid)
            sess.status = SessionStatus.ACTIVE
            await db.commit()
        async with self.factory() as db:
            with self.assertRaises(HTTPException) as ctx:
                await r.append_consultation_audio(self.sid, BackgroundTasks(), self._upload(), "[]", None, db)
            self.assertEqual(ctx.exception.status_code, 409)

    async def test_endpoint_queues_job_and_marks_processing(self):
        bg = BackgroundTasks()
        async with self.factory() as db:
            out = await r.append_consultation_audio(self.sid, bg, self._upload(), "[]", None, db)
        self.assertEqual(out["status"], "transcribing")
        self.assertEqual(len(bg.tasks), 1)
        async with self.factory() as db:
            sess = await db.get(CasesheetSession, self.sid)
        self.assertEqual(sess.status, SessionStatus.PROCESSING)
        self.assertTrue(sess.processing_progress["append"])

    async def _run_job(self, transcribe):
        bg = BackgroundTasks()
        async with self.factory() as db:
            out = await r.append_consultation_audio(
                self.sid, bg, self._upload(), json.dumps([{"section": "pulse_diagnosis"}]), None, db)
        with mock.patch.object(r, "transcribe_audio_detailed", transcribe), \
             mock.patch("app.config.database.AsyncSessionLocal", self.factory):
            await r._transcribe_consultation_background(
                session_id=self.sid, job_id=out["job_id"], audio_parts=[b"abc"],
                segment_metadata=[{"section": "pulse_diagnosis"}], language=None, append=True)

    async def test_new_audio_is_appended_to_the_edited_transcript(self):
        await self._run_job(mock.AsyncMock(return_value=("pulse mild vata. Sengen half twice daily", [])))
        async with self.factory() as db:
            revs = (await db.execute(select(CasesheetTranscriptRevision)
                    .order_by(CasesheetTranscriptRevision.revision))).scalars().all()
            sess = await db.get(CasesheetSession, self.sid)
        self.assertEqual([x.revision for x in revs], [1, 2])
        new = revs[1]
        self.assertTrue(new.edited_transcript.startswith("doctor edited one\n\n[Pause]\n\n[Section: Pulse Diagnosis]"))
        self.assertIn("SYNGEN", new.edited_transcript)          # lexicon applied to new part
        self.assertTrue(new.original_transcript.startswith("raw one\n\n[Pause]"))
        self.assertIn("Sengen", new.original_transcript)
        self.assertEqual([s["segment_index"] for s in new.segments], [0, 1])
        self.assertEqual(sess.status, SessionStatus.TRANSCRIPT_REVIEW)
        self.assertEqual(sess.processing_progress["stage"], "transcript_review")
        self.assertEqual(sess.processing_progress["transcript_revision"], 2)
        self.assertGreaterEqual(len(sess.processing_progress["auto_corrections"]), 2)  # old + new

    async def test_failure_keeps_transcript_and_stays_in_review(self):
        await self._run_job(mock.AsyncMock(side_effect=RuntimeError("whisper down")))
        async with self.factory() as db:
            revs = (await db.execute(select(CasesheetTranscriptRevision))).scalars().all()
            sess = await db.get(CasesheetSession, self.sid)
        self.assertEqual(len(revs), 1)
        self.assertEqual(revs[0].edited_transcript, "doctor edited one")
        self.assertEqual(sess.status, SessionStatus.TRANSCRIPT_REVIEW)
        self.assertEqual(sess.processing_progress["stage"], "append_failed")

    async def test_stale_append_recovers_to_review(self):
        bg = BackgroundTasks()
        async with self.factory() as db:
            await r.append_consultation_audio(self.sid, bg, self._upload(), "[]", None, db)
            await db.execute(update(CasesheetSession).where(CasesheetSession.id == self.sid)
                .values(updated_at=datetime.now(timezone.utc) - timedelta(hours=1)))
            await db.commit()
        self.assertEqual(await recover_stale_sessions(timedelta(minutes=20), self.factory), 1)
        async with self.factory() as db:
            sess = await db.get(CasesheetSession, self.sid)
        self.assertEqual(sess.status, SessionStatus.TRANSCRIPT_REVIEW)
        self.assertEqual(sess.processing_progress["stage"], "append_failed")


if __name__ == "__main__":
    unittest.main()
