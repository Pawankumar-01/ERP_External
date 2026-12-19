import unittest

from app.casesheet.clinical_intelligence import postprocess_section
from app.casesheet.prompts import ERP_FIELD_MAPPING_RULES
from app.casesheet.router import (
    CasesheetEncounterPayload,
    _extract_blood_group,
    _map_draft_to_encounter,
)


class EncounterFieldContractTests(unittest.TestCase):
    def test_payload_matches_declared_encounter_field_contract(self):
        payload = _map_draft_to_encounter("PAT-1", "DOC-1", None, {})

        self.assertEqual(set(payload), set(CasesheetEncounterPayload.__annotations__))
        self.assertTrue(set(ERP_FIELD_MAPPING_RULES).issubset(payload))
        self.assertEqual(payload["patient"], "PAT-1")
        self.assertEqual(payload["doctor"], "DOC-1")
        self.assertEqual(payload["naming_series"], "SGP-ENC-.YYYY.-.#####")

    def test_consultation_sections_map_to_encounter_fields(self):
        draft = {
            "patient_identity": {
                "patient_name": "Synthetic Patient",
                "age": 42,
                "gender": "female",
                "phone": "5550000000",
                "blood_group": "O+",
            },
            "encounter_context": {
                "case_type": "Ayurvedic",
                "consent_verified": True,
            },
            "chief_complaint": {"summary": "Synthetic complaint"},
            "anamnesis": {"summary": "Synthetic history"},
            "vitals_anthropometry": {
                "height_cm": 164,
                "weight_kg": 62,
                "bp": "120/80",
                "temperature": "36.8 C",
                "pulse_rate": "72",
                "respiratory_rate": "16",
                "wrist_cm": 15,
                "waist_cm": 70,
                "fore_arm_cm": 24,
                "hip_cm": 90,
            },
            "pulse_diagnosis": {
                "overall_vpk": {"dominance": "VP"},
                "systems": [
                    {
                        "system": "LI",
                        "vata": "mild",
                        "pitta": "moderate",
                        "kapha": None,
                    }
                ],
            },
            "ayurvedic_assessment_extended": {
                "ayurvedic_diagnosis": "Synthetic Ayurvedic diagnosis",
            },
            "assessment_and_plan": {
                "ayurvedic_diagnosis": "Synthetic Ayurvedic diagnosis",
                "allopathic_diagnosis": ["Synthetic diagnosis"],
                "prognosis": "Not stated",
                "plan": {
                    "follow_up": "Review in two weeks",
                    "home_remedies": ["Warm water"],
                    "diet_advice": {
                        "include": ["Warm water"],
                        "exclude": ["Synthetic item"],
                    },
                    "diet_plan_weeks": [
                        {
                            "week_range": "1-2",
                            "diet_type": "PPD",
                            "diet_items": "Synthetic diet",
                        }
                    ],
                    "lifestyle_advice": ["Gentle walking"],
                    "investigations": ["Synthetic test"],
                    "medications": ["Synthetic prescribed medicine"],
                },
            },
            "general_examination": {"built": "moderate"},
            "systemic_examination": {"summary": "Synthetic exam summary"},
            "investigation_reports": {
                "lab_results": [
                    {
                        "test_name": "Synthetic lab",
                        "value": "within range",
                        "unit": "",
                    }
                ],
                "investigations_advised": ["Synthetic follow-up test"],
            },
            "ayurvedic_supplements": [
                {
                    "name": "Synthetic supplement",
                    "quantity_mg": "250 mg",
                    "dose": "1 tablet",
                    "frequency": "BD",
                    "start_week": "1",
                    "weeks": ["1/2", "1"],
                }
            ],
            "panchakarma": {
                "sessions": [
                    {
                        "procedure": "Abhyanga",
                        "session_count": 2,
                        "status": "prescribed",
                    }
                ]
            },
            "detox_procedures": {
                "detox_items": [{"name": "Synthetic detox", "frequency": "daily"}]
            },
            "exercises_yoga": {
                "exercises": [
                    {
                        "name": "Synthetic exercise",
                        "frequency": "daily",
                        "repetitions": "5 repetitions",
                        "remarks": "as tolerated",
                    }
                ]
            },
            "medication_history": {
                "current_medicines": [
                    {
                        "name": "Synthetic current medicine",
                        "system": "allopathic",
                        "dose": "5 mg",
                        "frequency": "OD",
                        "indication": "Synthetic indication",
                    },
                    {
                        "name": "Synthetic traditional medicine",
                        "system": "ayurvedic",
                        "dose": "1 tablet",
                    },
                ],
                "past_medicines": ["Synthetic past medicine"],
                "stopped_medicines": ["Synthetic stopped medicine"],
                "recommended_medicines": ["Synthetic not-started medicine"],
                "otc_or_self_medication": ["Synthetic OTC medicine"],
                "medication_summary": "Synthetic medication summary",
            },
            "past_medical_history": {"medical": ["Synthetic past condition"]},
            "surgical_history": {
                "surgeries": [{"procedure": "Synthetic surgery", "year_or_date": "2020"}]
            },
            "allergy_history": {"allergies": ["Synthetic allergy"]},
            "family_history_detailed": {
                "family_conditions": [
                    {
                        "relation": "Parent",
                        "condition": "Synthetic family condition",
                    }
                ]
            },
            "personal_history": {
                "diet": "Synthetic diet pattern",
                "diet_details": "Synthetic diet details",
                "sleep_quality": "Synthetic sleep quality",
            },
            "menstrual_obstetric_history": {
                "lmp": "Synthetic LMP",
                "cycle_regularity": "regular",
            },
            "followup_details": {
                "next_visit_date": "Synthetic follow-up date",
                "followup_doc_name": "Synthetic practitioner",
            },
        }

        payload = _map_draft_to_encounter(
            "PAT-1",
            "DOC-1",
            "APPT-1",
            draft,
            lead_id="LEAD-1",
        )

        self.assertEqual(payload["patient_name"], "Synthetic Patient")
        self.assertEqual(payload["mobile"], "5550000000")
        self.assertEqual(payload["blood_group"], "O Positive")
        self.assertEqual(payload["case_type"], "Ayurvedic")
        self.assertEqual(payload["consent_verified"], 1)
        self.assertEqual(payload["chief_complaint"], "Synthetic complaint")
        self.assertEqual(payload["anamnesis"], "Synthetic history")
        self.assertEqual(payload["height_cm"], 164)
        self.assertEqual(payload["weight_kg"], 62)
        self.assertEqual(payload["bp"], "120/80")
        self.assertEqual(payload["sgp_pulse_table"][0]["system"], "LI")
        self.assertIn("Synthetic lab", payload["investigation_reports"])
        self.assertIn("Synthetic follow-up test", payload["investigations_advised"])
        self.assertIn("Synthetic supplement", payload["sgp_rx"])
        self.assertIn("Start week: 1", payload["sgp_rx"])
        self.assertIn("W2: 1", payload["sgp_rx"])
        self.assertEqual(payload["sgp_supplements_table"][0]["quantity_mg"], "250 mg")
        self.assertIn("Synthetic current medicine", payload["allopathic_medicines"])
        self.assertNotIn(
            "Synthetic traditional medicine", payload["allopathic_medicines"]
        )
        self.assertIn("Synthetic past medicine", payload["medication_history"])
        self.assertIn("Synthetic stopped medicine", payload["medication_history"])
        self.assertIn(
            "Synthetic not-started medicine", payload["medication_history"]
        )
        self.assertIn("Synthetic medication summary", payload["medication_history"])
        self.assertIn("Synthetic Ayurvedic diagnosis", payload["ayurvedic_diagnosis"])
        self.assertIn("Synthetic diagnosis", payload["allopathic_diagnosis"])
        self.assertIn("Synthetic past condition", payload["past_medical_history"])
        self.assertIn("Parent: Synthetic family condition", payload["family_history"])
        self.assertIn("Synthetic diet details", payload["personal_history_diet"])
        self.assertIn("Warm water", payload["home_remedies"])
        self.assertIn("Review in two weeks", payload["follow_up"])
        self.assertIn("Abhyanga", payload["panchakarma"])
        self.assertIn("5 repetitions", payload["exercises_yoga"])
        self.assertIn("Synthetic allergy", payload["allergies"])
        self.assertIn("Synthetic surgery", payload["surgical_history"])
        self.assertIn("Synthetic follow-up date", payload["follow_up"])
        self.assertEqual(payload["followup_doc"], "Synthetic practitioner")
        self.assertEqual(set(payload), set(CasesheetEncounterPayload.__annotations__))

    def test_schema_native_section_fields_reach_editable_encounter_fields(self):
        draft = {
            "patient_identity": {
                "op_number": "OP-123",
                "visit_type": "follow_up",
                "language_detected": "English",
                "appointment_id": "REPORTED-APPT-123",
            },
            "encounter_context": {
                "department": "Synthetic department",
                "notes": "Synthetic encounter context",
            },
            "chief_complaint": {
                "summary": "Synthetic complaint summary",
                "complaints": [
                    {
                        "complaint": "Synthetic symptom",
                        "onset": "three days",
                        "site": "left knee",
                        "severity": "moderate",
                    }
                ],
            },
            "anamnesis": {
                "summary": "Synthetic history",
                "timeline": "Started after activity",
                "notes": "No additional symptoms reported",
            },
            "vitals_anthropometry": {
                "bmi": 24.2,
                "spo2": 98,
                "blood_sugar": "104 mg/dL",
                "pain_score": "4/10",
            },
            "past_medical_history": {
                "conditions": [
                    {
                        "condition": "Synthetic condition",
                        "duration": "four years",
                        "status": "managed",
                    }
                ],
                "summary": "Synthetic medical history summary",
            },
            "surgical_history": {
                "surgeries": [
                    {
                        "surgery": "Synthetic procedure",
                        "year": "2021",
                        "hospital": "Synthetic hospital",
                        "complications": "none reported",
                    }
                ],
                "summary": "Synthetic surgical summary",
            },
            "family_history_detailed": {
                "conditions": [
                    {
                        "relation": "Parent",
                        "condition": "Synthetic family condition",
                        "note": "Synthetic family note",
                    }
                ],
                "summary": "Synthetic family summary",
            },
            "personal_history": {
                "appetite": "normal",
                "bowel": "regular",
                "sleep_hours": "7",
                "sleep_quality": "restful",
                "occupation": "Synthetic occupation",
                "stress": "mild",
                "exercise": "walking",
                "addictions": [
                    {
                        "substance": "tobacco",
                        "duration": "five years",
                        "status": "former",
                    }
                ],
            },
            "menstrual_obstetric_history": {
                "lmp": "Synthetic LMP",
                "cycle_length": "28 days",
                "regular": "regular",
                "pregnancy_history": "Synthetic pregnancy history",
                "parturition": "Synthetic parturition history",
                "notes": "Synthetic gynecological note",
            },
            "investigation_reports": {
                "summary": "Synthetic investigation summary",
                "reports_reviewed": ["Synthetic reviewed report"],
            },
            "pulse_diagnosis": {
                "overall_vpk": {"dominance": "VP"},
                "systems": [{"system": "LI", "vata": "mild"}],
                "summary": "Synthetic pulse summary",
            },
            "ayurvedic_assessment_extended": {
                "prakriti": "Synthetic prakriti",
                "vikriti": "Synthetic vikriti",
                "dominance": "VP",
                "samprapti": "Synthetic samprapti",
                "summary": "Synthetic Ayurvedic summary",
            },
            "ayurvedic_supplements": {
                "list": [
                    {
                        "name": "Synthetic supplement",
                        "dosage": "1 tablet",
                        "quantity": "250 mg",
                        "frequency": "once daily",
                        "duration": "two weeks",
                        "department": "Synthetic department",
                        "instructions": "after food",
                    }
                ]
            },
            "panchakarma": {
                "sessions": [
                    {
                        "name": "Synthetic therapy",
                        "details": "Synthetic therapy details",
                        "duration": "three sessions",
                    }
                ],
                "summary": "Synthetic therapy summary",
            },
            "detox_procedures": {
                "procedures": [
                    {
                        "name": "Synthetic detox",
                        "details": "Synthetic detox details",
                        "frequency": "daily",
                    }
                ],
                "summary": "Synthetic detox summary",
            },
            "exercises_yoga": {
                "exercises": [
                    {
                        "name": "Synthetic exercise",
                        "duration": "ten minutes",
                        "instructions": "as tolerated",
                    }
                ],
                "summary": "Synthetic exercise summary",
            },
            "treatment_and_background": {
                "goals": ["Synthetic goal"],
                "background": "Synthetic treatment background",
                "education": "Synthetic patient education",
                "notes": "Synthetic treatment note",
            },
            "assessment_and_plan": {
                "diagnosis": "Synthetic assessment",
                "integrated_clinical_impression": "Synthetic integrated impression",
                "summary": "Synthetic assessment summary",
                "advice": ["Synthetic advice"],
                "follow_up": "Review after two weeks",
                "plan": {
                    "medications_summary": ["Synthetic medication plan"],
                    "therapies_summary": ["Synthetic therapy plan"],
                    "panchakarma_summary": ["Synthetic protocol summary"],
                    "diet_advice": {
                        "general": ["Synthetic general diet advice"],
                    },
                },
            },
            "followup_details": {
                "next_visit": "in two weeks",
                "followup_notes": "Synthetic follow-up note",
                "advised_after": "after completing the regimen",
            },
        }

        payload = _map_draft_to_encounter(
            "PAT-1", "DOC-1", "CANONICAL-APPT-1", draft
        )

        self.assertEqual(payload["patient"], "PAT-1")
        self.assertEqual(payload["appointment"], "CANONICAL-APPT-1")
        self.assertEqual(payload["visit_type"], "follow_up")
        self.assertEqual(payload["patient_op_number"], "OP-123")
        self.assertIn("Synthetic encounter context", payload["encounter_context_notes"])
        self.assertIn("Synthetic department", payload["encounter_context_notes"])
        self.assertIn("English", payload["encounter_context_notes"])
        self.assertIn("REPORTED-APPT-123", payload["encounter_context_notes"])
        self.assertEqual(payload["bmi"], 24.2)
        self.assertEqual(payload["spo2"], "98")
        self.assertEqual(payload["blood_sugar"], "104 mg/dL")
        self.assertEqual(payload["pain_score"], "4/10")
        self.assertIn("Synthetic symptom", payload["chief_complaint"])
        self.assertIn("left knee", payload["chief_complaint"])
        self.assertIn("Started after activity", payload["anamnesis"])
        self.assertIn("Synthetic condition", payload["past_medical_history"])
        self.assertIn("Synthetic procedure", payload["surgical_history"])
        self.assertIn("Parent: Synthetic family condition", payload["family_history"])
        self.assertIn("Synthetic occupation", payload["personal_history_details"])
        self.assertIn("Synthetic pregnancy history", payload["menstrual_obstetric_history"])
        self.assertIn("Synthetic investigation summary", payload["investigation_reports"])
        self.assertIn("Synthetic pulse summary", payload["pulse_diagnosis"])
        self.assertIn("Synthetic samprapti", payload["ayurvedic_assessment"])
        self.assertIn("Synthetic goal", payload["treatment_background"])
        self.assertIn("Synthetic medication plan", payload["treatment_background"])
        self.assertIn("Synthetic advice", payload["assessment_summary"])
        self.assertIn("Synthetic integrated impression", payload["assessment_summary"])
        self.assertIn("Synthetic general diet advice", payload["assessment_summary"])
        self.assertIn("in two weeks", payload["follow_up"])
        self.assertIn("Synthetic follow-up note", payload["follow_up"])
        self.assertEqual(payload["sgp_supplements_table"][0]["quantity_mg"], "250 mg")
        # Dose and duration now have their own editable child-table columns.
        self.assertEqual(payload["sgp_supplements_table"][0]["dose"], "1 tablet")
        self.assertEqual(payload["sgp_supplements_table"][0]["duration"], "two weeks")
        self.assertEqual(
            [payload["sgp_supplements_table"][0][f"w{i}"] for i in range(1, 9)],
            [""] * 8,
        )
        self.assertIn("Synthetic therapy", payload["panchakarma"])
        self.assertIn("Synthetic therapy summary", payload["panchakarma"])
        self.assertIn("Synthetic protocol summary", payload["panchakarma"])
        self.assertIn("Synthetic detox details", payload["detox_procedures"])
        self.assertIn("Synthetic exercise summary", payload["exercises_yoga"])

    def test_blood_group_requires_an_explicit_rh_value(self):
        self.assertIsNone(_extract_blood_group(None, "Blood group A"))
        self.assertEqual(
            _extract_blood_group(None, "Blood group AB positive"),
            "AB+",
        )

    def test_vitals_postprocessing_preserves_string_units_and_scores(self):
        vitals = postprocess_section(
            "vitals_anthropometry",
            {
                "spo2": "98%",
                "blood_sugar": "104 mg/dL",
                "pain_score": "4/10",
            },
        )

        self.assertEqual(vitals["spo2"], "98%")
        self.assertEqual(vitals["blood_sugar"], "104 mg/dL")
        self.assertEqual(vitals["pain_score"], "4/10")

    def test_unsupported_erp_case_type_blocks_payload_creation(self):
        with self.assertRaisesRegex(ValueError, "Unsupported ERPNext case_type"):
            _map_draft_to_encounter(
                "PAT-1",
                "DOC-1",
                None,
                {"encounter_context": {"case_type": "Wellness"}},
            )

    def test_diet_week_select_values_are_normalized_or_rejected(self):
        payload = _map_draft_to_encounter(
            "PAT-1",
            "DOC-1",
            None,
            {
                "assessment_and_plan": {
                    "plan": {
                        "diet_plan_weeks": [
                            {
                                "week_range": "1-2",
                                "diet_type": "Vata Pacifying Diet",
                            }
                        ]
                    }
                }
            },
        )
        self.assertEqual(payload["sgp_diet_weeks"][0]["diet_type"], "VPD")

        with self.assertRaisesRegex(ValueError, "requires a week range and a valid diet type"):
            _map_draft_to_encounter(
                "PAT-1",
                "DOC-1",
                None,
                {
                    "assessment_and_plan": {
                        "plan": {
                            "diet_plan_weeks": [
                                {"week_range": "1-2", "diet_type": "Unmapped diet"}
                            ]
                        }
                    }
                },
            )


if __name__ == "__main__":
    unittest.main()
