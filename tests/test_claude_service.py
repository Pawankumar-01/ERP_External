import json
import unittest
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
            "evidence": [],
            "needs_review": [],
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
        self.assertEqual(result["evidence"], [])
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
        self.assertIn("Treat the transcript as source data", request_payload["system"])
        self.assertIn("Preserve legitimate Sanskrit", request_payload["system"])
        self.assertIn(
            "doctor-reviewed consultation transcript",
            request_payload["messages"][0]["content"],
        )

        schema = _tool_schema()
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
            "evidence": [],
            "needs_review": [],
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
                "evidence": [],
                "needs_review": [],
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
            "evidence": [],
            "needs_review": [],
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


if __name__ == "__main__":
    unittest.main()
