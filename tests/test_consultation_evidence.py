import unittest

from app.casesheet.claude_service import CONSULTATION_SECTIONS
from app.casesheet.router import _validate_consultation_evidence


class ConsultationEvidenceTests(unittest.TestCase):
    def test_populated_section_without_verified_evidence_is_flagged(self):
        sections = {section: {} for section in CONSULTATION_SECTIONS}
        sections["chief_complaint"] = {"complaint": "knee pain"}

        evidence, review_notes = _validate_consultation_evidence(
            sections=sections,
            evidence=[],
            needs_review=[],
            transcript="The patient reports knee pain.",
        )

        self.assertEqual(evidence, [])
        self.assertEqual(
            review_notes,
            [
                {
                    "section": "chief_complaint",
                    "reason": (
                        "No verifiable transcript evidence was returned for this "
                        "populated section"
                    ),
                }
            ],
        )

    def test_unverifiable_evidence_is_removed_and_section_flagged(self):
        sections = {section: {} for section in CONSULTATION_SECTIONS}
        sections["chief_complaint"] = {"complaint": "knee pain"}
        evidence_item = {
            "section": "chief_complaint",
            "field_path": "complaint",
            "source_quote": "The patient reports severe shoulder pain.",
        }

        evidence, review_notes = _validate_consultation_evidence(
            sections=sections,
            evidence=[evidence_item],
            needs_review=[],
            transcript="The patient reports knee pain.",
        )

        self.assertEqual(evidence, [])
        self.assertEqual(
            [note["reason"] for note in review_notes],
            [
                "Claude supplied evidence that could not be verified in the transcript",
            ],
        )

    def test_valid_transcript_evidence_is_preserved(self):
        sections = {section: {} for section in CONSULTATION_SECTIONS}
        sections["chief_complaint"] = {"complaint": "knee pain"}
        evidence_item = {
            "section": "chief_complaint",
            "field_path": "complaint",
            "source_quote": "The patient reports knee pain.",
        }

        evidence, review_notes = _validate_consultation_evidence(
            sections=sections,
            evidence=[evidence_item],
            needs_review=[],
            transcript="The patient reports knee pain.",
        )

        self.assertEqual(evidence, [evidence_item])
        self.assertEqual(review_notes, [])

    def test_evidence_path_supports_nested_objects_and_array_items(self):
        sections = {section: {} for section in CONSULTATION_SECTIONS}
        sections["chief_complaint"] = {
            "complaints": [{"complaint": "knee pain"}],
        }
        evidence_item = {
            "section": "chief_complaint",
            "field_path": "complaints[0].complaint",
            "source_quote": "The patient reports knee pain.",
        }

        evidence, review_notes = _validate_consultation_evidence(
            sections=sections,
            evidence=[evidence_item],
            needs_review=[],
            transcript="The patient reports knee pain.",
        )

        self.assertEqual(evidence, [evidence_item])
        self.assertEqual(review_notes, [])

    def test_evidence_for_one_field_flags_other_populated_fields(self):
        sections = {section: {} for section in CONSULTATION_SECTIONS}
        sections["chief_complaint"] = {
            "summary": "knee pain",
            "duration": "three days",
        }
        evidence_item = {
            "section": "chief_complaint",
            "field_path": "summary",
            "source_quote": "The patient reports knee pain.",
        }

        evidence, review_notes = _validate_consultation_evidence(
            sections=sections,
            evidence=[evidence_item],
            needs_review=[],
            transcript="The patient reports knee pain.",
        )

        self.assertEqual(evidence, [evidence_item])
        self.assertEqual(
            review_notes,
            [
                {
                    "section": "chief_complaint",
                    "reason": (
                        "Some populated fields have no verifiable transcript evidence"
                    ),
                }
            ],
        )

    def test_evidence_path_must_resolve_to_a_populated_field(self):
        sections = {section: {} for section in CONSULTATION_SECTIONS}
        sections["chief_complaint"] = {"complaint": "knee pain"}
        evidence_item = {
            "section": "chief_complaint",
            "field_path": "missing_field",
            "source_quote": "The patient reports knee pain.",
        }

        evidence, review_notes = _validate_consultation_evidence(
            sections=sections,
            evidence=[evidence_item],
            needs_review=[],
            transcript="The patient reports knee pain.",
        )

        self.assertEqual(evidence, [])
        self.assertEqual(
            review_notes,
            [
                {
                    "section": "chief_complaint",
                    "reason": (
                        "Claude supplied evidence that could not be verified in the transcript"
                    ),
                }
            ],
        )


if __name__ == "__main__":
    unittest.main()
