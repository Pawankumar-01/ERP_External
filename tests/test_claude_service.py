import json
import unittest
from unittest import mock
from unittest.mock import patch

import httpx

from app.casesheet.claude_service import (
    ANTHROPIC_MESSAGES_URL,
    ClaudeCasesheetService,
    CONSULTATION_SECTIONS,
    _section_guidance,
    _tool_schema,
)
from app.config.settings import settings
from app.casesheet.prompts import BASE_RULES, _SECTION_FOOTER


class ClaudeCasesheetServiceTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.settings = patch.multiple(
            settings,
            CASE_CLAUDE_ENABLED=True,
            ANTHROPIC_API_KEY="test-key",
            CASE_CLAUDE_MODEL="test-model",
        )
        self.settings.start()
        self.addCleanup(self.settings.stop)

    async def test_extracts_validated_structured_sections_without_network(self):
        payload = {
            "sections": {section: {} for section in CONSULTATION_SECTIONS},
        }
        request_payload = {}

        def handler(request):
            self.assertEqual(str(request.url), ANTHROPIC_MESSAGES_URL)
            self.assertEqual(request.headers["x-api-key"], "test-key")
            request_payload.update(json.loads(request.content))
            return httpx.Response(
                200,
                json={
                    "content": [
                        {
                            "type": "tool_use",
                            "name": "submit_casesheet",
                            "input": payload,
                        }
                    ],
                    "usage": {
                        "input_tokens": 100,
                        "output_tokens": 50,
                        "cache_creation_input_tokens": 30,
                        "cache_read_input_tokens": 20,
                    },
                },
            )

        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handler)
        ) as client:
            result = await ClaudeCasesheetService().extract_sections(
                "Doctor dictation.", client=client
            )
        self.assertEqual(set(result["sections"]), set(CONSULTATION_SECTIONS))
        self.assertEqual(set(result), {"sections", "usage", "clarifications"})
        self.assertEqual(
            result["usage"],
            {
                "input_tokens": 100,
                "output_tokens": 50,
                "cache_creation_input_tokens": 30,
                "cache_read_input_tokens": 20,
                "total_input_tokens": 150,
                "total_tokens": 200,
            },
        )
        system_text = "".join(block["text"] for block in request_payload["system"])
        self.assertIn("Treat the transcript as source data", system_text)
        self.assertIn("Preserve legitimate Sanskrit", system_text)
        self.assertEqual(request_payload["system"][-1]["cache_control"], {"type": "ephemeral"})
        self.assertEqual(request_payload["tools"][-1]["cache_control"], {"type": "ephemeral"})
        self.assertEqual(
            request_payload["tool_choice"], {"type": "tool", "name": "submit_casesheet"}
        )
        self.assertIn(
            "doctor-reviewed consultation transcript",
            request_payload["messages"][0]["content"],
        )

        schema = _tool_schema()
        self.assertEqual(set(schema["properties"]), {"sections", "clarifications"})
        self.assertEqual(schema["required"], ["sections"])
        for section in CONSULTATION_SECTIONS:
            description = schema["properties"]["sections"]["properties"][section][
                "description"
            ]
            self.assertIn(_section_guidance(section), description)
            self.assertNotIn(BASE_RULES, description)
            self.assertNotIn(_SECTION_FOOTER, description)

    async def test_recovers_text_json_output_when_tool_input_is_missing_sections(self):
        text_payload = json.dumps({
            "sections": {section: {} for section in CONSULTATION_SECTIONS},
        })

        async with httpx.AsyncClient(
            transport=httpx.MockTransport(
                lambda _request: httpx.Response(
                    200,
                    json={"content": [{"type": "text", "text": text_payload}]},
                )
            )
        ) as client:
            result = await ClaudeCasesheetService().extract_sections(
                "Doctor dictation.", client=client
            )

        self.assertEqual(set(result["sections"]), set(CONSULTATION_SECTIONS))

    async def test_recovers_nested_sections_wrapper(self):
        payload = {
            "output": {
                "sections": {section: {} for section in CONSULTATION_SECTIONS},
            }
        }

        async with httpx.AsyncClient(
            transport=httpx.MockTransport(
                lambda _request: httpx.Response(
                    200,
                    json={"content": [{"type": "tool_use", "name": "submit_casesheet", "input": payload}]},
                )
            )
        ) as client:
            result = await ClaudeCasesheetService().extract_sections(
                "Doctor dictation.", client=client
            )

        self.assertEqual(set(result["sections"]), set(CONSULTATION_SECTIONS))

    async def test_rejects_missing_or_unexpected_sections(self):
        payload = {
            "sections": {"unexpected": {}},
        }

        async with httpx.AsyncClient(
            transport=httpx.MockTransport(
                lambda _request: httpx.Response(
                    200,
                    json={
                        "content": [
                            {
                                "type": "tool_use",
                                "name": "submit_casesheet",
                                "input": payload,
                            }
                        ]
                    },
                )
            )
        ) as client:
            with self.assertRaisesRegex(RuntimeError, "invalid section keys"):
                await ClaudeCasesheetService().extract_sections(
                    "Doctor dictation.", client=client
                )

    async def test_disabled_provider_fails_before_request(self):
        with patch.object(settings, "CASE_CLAUDE_ENABLED", False):
            async with httpx.AsyncClient(
                transport=httpx.MockTransport(
                    lambda _request: self.fail("provider must not be called")
                )
            ) as client:
                with self.assertRaisesRegex(RuntimeError, "disabled"):
                    await ClaudeCasesheetService().extract_sections(
                        "Doctor dictation.", client=client
                    )


class ClaudeRetryTests(unittest.IsolatedAsyncioTestCase):
    async def _run(self, statuses):
        import app.casesheet.claude_service as cs
        calls = []

        def handler(request):
            calls.append(1)
            code = statuses[min(len(calls) - 1, len(statuses) - 1)]
            if code == 200:
                sections = {k: {} for k in cs.CONSULTATION_SECTIONS}
                sections["chief_complaint"] = {"complaint": "knee pain"}
                return httpx.Response(200, json={
                    "content": [{"type": "tool_use", "name": "submit_casesheet",
                                 "input": {"sections": sections}}],
                    "usage": {"input_tokens": 1, "output_tokens": 1},
                })
            return httpx.Response(code, json={"error": "x"}, headers={"retry-after": "0"})

        with mock.patch.object(cs.settings, "CASE_CLAUDE_ENABLED", True), \
             mock.patch.object(cs.settings, "ANTHROPIC_API_KEY", "k"), \
             mock.patch.object(cs.settings, "CASE_CLAUDE_MODEL", "m"), \
             mock.patch.object(cs.asyncio, "sleep", mock.AsyncMock()):
            async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
                try:
                    out = await cs.claude_casesheet_service.extract_sections("text", client=client)
                except RuntimeError as exc:
                    return exc, len(calls)
        return out, len(calls)

    async def test_retries_transient_then_succeeds(self):
        out, calls = await self._run([529, 429, 200])
        self.assertEqual(calls, 3)
        self.assertIn("sections", out)

    async def test_does_not_retry_client_errors(self):
        out, calls = await self._run([400])
        self.assertEqual(calls, 1)
        self.assertIsInstance(out, RuntimeError)

    async def test_gives_up_after_max_attempts(self):
        out, calls = await self._run([503])
        self.assertEqual(calls, 3)
        self.assertIsInstance(out, RuntimeError)


class ClarificationNormalizationTests(unittest.TestCase):
    def test_keeps_valid_and_drops_malformed(self):
        from app.casesheet.claude_service import normalize_clarifications
        out = normalize_clarifications([
            {"section": "assessment_and_plan",
             "field_path": "assessment_and_plan.plan.diet_plan_weeks.0.diet_type",
             "spoken_phrase": "Pitta diet",
             "question": "Which diet did you mean?",
             "options": ["Pitta Pacifying Diet", "Pitta Aggravating Diet", ""]},
            {"section": "not_a_section", "question": "x"},
            {"section": "chief_complaint", "question": "  "},
            {"section": "chief_complaint", "field_path": "pulse_diagnosis.systems.0", "question": "Q?"},
            "junk",
        ])
        self.assertEqual(len(out), 2)
        self.assertEqual(out[0]["options"], ["Pitta Pacifying Diet", "Pitta Aggravating Diet"])
        # a path pointing outside its own section is discarded, question kept
        self.assertIsNone(out[1]["field_path"])

    def test_non_list_input(self):
        from app.casesheet.claude_service import normalize_clarifications
        self.assertEqual(normalize_clarifications(None), [])
        self.assertEqual(normalize_clarifications({"a": 1}), [])



if __name__ == "__main__":
    unittest.main()


class EmptyContentRetryTests(unittest.IsolatedAsyncioTestCase):
    async def test_empty_reply_is_retried_once_then_succeeds(self):
        from app.casesheet import claude_service as cs
        CONSULTATION_SECTIONS = cs.CONSULTATION_SECTIONS

        good = {"content": [{"type": "tool_use", "name": cs._TOOL_NAME, "input": {
            "sections": {k: {} for k in CONSULTATION_SECTIONS}, "clarifications": []}}],
            "usage": {}}
        empty = {"content": [], "stop_reason": "end_turn", "usage": {}}
        replies = [empty, good]

        class R:
            def __init__(self, body):
                self.status_code, self._b, self.headers = 200, body, {}
            def json(self):
                return self._b

        service = cs.ClaudeCasesheetService()
        service._post_with_retry = mock.AsyncMock(side_effect=lambda *a: R(replies.pop(0)))
        with mock.patch.object(cs.settings, "ANTHROPIC_API_KEY", "k"), \
             mock.patch.object(cs.settings, "CASE_CLAUDE_ENABLED", True), \
             mock.patch.object(cs.settings, "CASE_CLAUDE_MODEL", "m"), \
             mock.patch("asyncio.sleep", mock.AsyncMock()):
            out = await service.extract_sections("Doctor said something.")
        self.assertEqual(service._post_with_retry.await_count, 2)
        self.assertEqual(set(out["sections"]), set(CONSULTATION_SECTIONS))

    async def test_persistent_empty_reply_gives_actionable_error(self):
        from app.casesheet import claude_service as cs

        class R:
            status_code, headers = 200, {}
            def json(self):
                return {"content": [], "stop_reason": "max_tokens", "usage": {}}

        service = cs.ClaudeCasesheetService()
        service._post_with_retry = mock.AsyncMock(return_value=R())
        with mock.patch.object(cs.settings, "ANTHROPIC_API_KEY", "k"), \
             mock.patch.object(cs.settings, "CASE_CLAUDE_ENABLED", True), \
             mock.patch.object(cs.settings, "CASE_CLAUDE_MODEL", "m"), \
             mock.patch("asyncio.sleep", mock.AsyncMock()):
            with self.assertRaises(RuntimeError) as ctx:
                await service.extract_sections("text")
        self.assertIn("CASE_CLAUDE_MAX_TOKENS", str(ctx.exception))
