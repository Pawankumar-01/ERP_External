import json
import os
import unittest
from unittest import mock

import httpx
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

import app.casesheet.claude_service as cs
from app.casesheet import router as r
from app.casesheet import transcription
from app.casesheet.models import CasesheetDraft, CasesheetSession, SessionStatus
from app.config.database import Base

SCOPE = "assessment_and_plan.plan.diet_plan_weeks.0.diet_type"


class BuildTests(unittest.TestCase):
    def test_merges_structured_and_legacy_and_dedupes(self):
        items = r._build_clarifications(
            [{"section": "assessment_and_plan", "field_path": SCOPE, "question": "Which diet?",
              "spoken_phrase": "Pitta diet", "options": ["PPD"]}],
            {"assessment_and_plan": {"needs_doctor_confirmation": ["Which diet?", "Check weeks"]},
             "chief_complaint": {"needs_doctor_confirmation": []}},
            3,
        )
        self.assertEqual([i["question"] for i in items], ["Which diet?", "Which diet?", "Check weeks"][:3])
        # same text but different field_path is a distinct item; legacy has no path
        self.assertEqual(items[0]["field_path"], SCOPE)
        self.assertIsNone(items[1]["field_path"])
        self.assertTrue(all(i["status"] == "open" and i["draft_revision"] == 3 for i in items))


class ResolverScopeTests(unittest.IsolatedAsyncioTestCase):
    async def test_out_of_scope_and_invalid_updates_are_dropped(self):
        def handler(request):
            return httpx.Response(200, json={"content": [{
                "type": "tool_use", "name": "submit_resolution",
                "input": {
                    "updates": [
                        {"path": SCOPE, "value_json": '"PPD"'},
                        {"path": "pulse_diagnosis.summary", "value_json": '"hacked"'},
                        {"path": SCOPE + "x", "value_json": '"sneaky"'},
                        {"path": SCOPE, "value_json": "not json"},
                    ],
                    "summary": "Set diet", "needs_more_info": False,
                },
            }]})
        with mock.patch.object(cs.settings, "CASE_CLAUDE_ENABLED", True), \
             mock.patch.object(cs.settings, "ANTHROPIC_API_KEY", "k"), \
             mock.patch.object(cs.settings, "CASE_CLAUDE_MODEL", "m"):
            async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
                out = await cs.claude_casesheet_service.resolve_clarification(
                    question="q", spoken_phrase="p", scope=SCOPE, section_json={},
                    transcript="t", answer="Pitta pacifying", client=client,
                )
        self.assertEqual(out["updates"], {SCOPE: "PPD"})
        self.assertFalse(out["needs_more_info"])


class EndpointTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        self.factory = async_sessionmaker(self.engine, expire_on_commit=False)
        async with self.factory() as db:
            s = CasesheetSession(patient_id="p", doctor_id="d", status=SessionStatus.SECTION_REVIEW)
            db.add(s)
            await db.flush()
            db.add(CasesheetDraft(session_id=s.id, draft={
                "assessment_and_plan": {"plan": {"diet_plan_weeks": [
                    {"week_range": "1-2", "diet_type": None, "diet_items": "Pitta diet"}]}},
                "_clarifications": [
                    {"id": "c1", "section": "assessment_and_plan", "field_path": SCOPE,
                     "question": "Which diet?", "status": "open"},
                    {"id": "c2", "section": "chief_complaint", "field_path": None,
                     "question": "Which knee?", "status": "open"},
                ],
            }))
            await db.commit()
            self.sid = s.id

    async def asyncTearDown(self):
        await self.engine.dispose()

    async def _draft(self):
        async with self.factory() as db:
            return (await db.get(CasesheetSession, self.sid)).draft.draft

    async def test_apply_updates_value_and_closes_question(self):
        async with self.factory() as db:
            await r.apply_clarification(
                self.sid, "c1",
                r.ClarificationApplyRequest(answer="Pitta pacifying", updates={SCOPE: "PPD"}), db)
        draft = await self._draft()
        self.assertEqual(draft["assessment_and_plan"]["plan"]["diet_plan_weeks"][0]["diet_type"], "PPD")
        by_id = {c["id"]: c for c in draft["_clarifications"]}
        self.assertEqual(by_id["c1"]["status"], "resolved")
        self.assertEqual(by_id["c1"]["answer"], "Pitta pacifying")
        self.assertEqual(by_id["c2"]["status"], "open")  # other questions untouched

    async def test_apply_rejects_out_of_scope_and_bad_diet(self):
        async with self.factory() as db:
            with self.assertRaises(HTTPException) as ctx:
                await r.apply_clarification(
                    self.sid, "c1",
                    r.ClarificationApplyRequest(answer="x", updates={"pulse_diagnosis.summary": "y"}), db)
            self.assertEqual(ctx.exception.status_code, 400)
            with self.assertRaises(HTTPException) as ctx:
                await r.apply_clarification(
                    self.sid, "c1",
                    r.ClarificationApplyRequest(answer="x", updates={SCOPE: "Pitta diet"}), db)
            self.assertEqual(ctx.exception.status_code, 400)
        draft = await self._draft()
        self.assertIsNone(draft["assessment_and_plan"]["plan"]["diet_plan_weeks"][0]["diet_type"])

    async def test_cannot_apply_twice_and_dismiss(self):
        async with self.factory() as db:
            await r.apply_clarification(
                self.sid, "c1", r.ClarificationApplyRequest(answer="a", updates={SCOPE: "PAD"}), db)
        async with self.factory() as db:
            with self.assertRaises(HTTPException) as ctx:
                await r.apply_clarification(
                    self.sid, "c1", r.ClarificationApplyRequest(answer="a", updates={SCOPE: "VPD"}), db)
            self.assertEqual(ctx.exception.status_code, 409)
        async with self.factory() as db:
            await r.dismiss_clarification(self.sid, "c2", db)
        draft = await self._draft()
        self.assertEqual({c["id"]: c["status"] for c in draft["_clarifications"]},
                         {"c1": "resolved", "c2": "dismissed"})

    async def test_unknown_clarification_404(self):
        async with self.factory() as db:
            with self.assertRaises(HTTPException) as ctx:
                await r.dismiss_clarification(self.sid, "nope", db)
            self.assertEqual(ctx.exception.status_code, 404)

    async def test_list_splits_open_and_closed(self):
        async with self.factory() as db:
            await r.dismiss_clarification(self.sid, "c2", db)
        async with self.factory() as db:
            out = await r.list_clarifications(self.sid, db)
        self.assertEqual([i["id"] for i in out["open"]], ["c1"])
        self.assertEqual([i["id"] for i in out["resolved"]], ["c2"])


class SectionMarkerTests(unittest.IsolatedAsyncioTestCase):
    async def test_marker_lines_added_to_transcript(self):
        engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        factory = async_sessionmaker(engine, expire_on_commit=False)
        async with factory() as db:
            s = CasesheetSession(patient_id="p", doctor_id="d", status=SessionStatus.PROCESSING,
                                 processing_progress={"workflow": "consultation_v1", "job_id": "j"})
            db.add(s)
            await db.commit()
            sid = s.id
        outs = iter([("knee pain for a year", [{"word": "knee", "start": 0.1, "probability": 0.3}]),
                     ("pulse is mild vata", [])])
        with mock.patch.object(r, "transcribe_audio_detailed",
                               mock.AsyncMock(side_effect=lambda *a, **k: next(outs))), \
             mock.patch("app.config.database.AsyncSessionLocal", factory):
            await r._transcribe_consultation_background(
                session_id=sid, job_id="j", audio_parts=[b"a", b"b"],
                segment_metadata=[{"section": "chief_complaint"}, {}], language=None)
        async with factory() as db:
            from sqlalchemy import select
            from app.casesheet.models import CasesheetTranscriptRevision
            rev = (await db.execute(select(CasesheetTranscriptRevision))).scalar_one()
        await engine.dispose()
        self.assertTrue(rev.original_transcript.startswith("[Section: Chief Complaint]\nknee pain"))
        self.assertNotIn("[Section: None", rev.original_transcript)
        self.assertEqual(rev.segments[0]["low_confidence"][0]["word"], "knee")
        self.assertEqual(rev.segments[0]["section"], "chief_complaint")


class LowConfidenceTests(unittest.TestCase):
    def test_collects_low_probability_words_only_when_enabled(self):
        W = lambda w, p: mock.Mock(word=f" {w}", start=1.234, probability=p)
        seg = mock.Mock(text=" knee pain", words=[W("knee", 0.31), W("pain", 0.97)])
        model = mock.Mock()
        model.transcribe.return_value = ([seg], mock.Mock(duration=2.0, language="en", language_probability=0.99))
        with mock.patch.object(transcription, "_get_model", return_value=model), \
             mock.patch.dict(os.environ, {"WHISPER_WORD_CONFIDENCE": "1"}):
            text, low = transcription._transcribe_sync(b"x")
        self.assertEqual(text, "knee pain")
        self.assertEqual(low, [{"word": "knee", "start": 1.23, "probability": 0.31}])
        self.assertTrue(model.transcribe.call_args.kwargs["word_timestamps"])
        with mock.patch.object(transcription, "_get_model", return_value=model), \
             mock.patch.dict(os.environ, {"WHISPER_WORD_CONFIDENCE": "0"}):
            transcription._transcribe_sync(b"x")
        self.assertNotIn("word_timestamps", model.transcribe.call_args.kwargs)


if __name__ == "__main__":
    unittest.main()
