"""Casesheet -> SGP Encounter contract: every captured value must land in an
editable ERPNext field (never only in the hidden `notes` JSON), and nothing
may be invented on the way."""
import json
import unittest

from app.casesheet.router import _map_draft_to_encounter


def _draft():
    return {
        "encounter_context": {
            "department": "DEPT-ZQ", "specialty": "SPEC-ZQ",
            "payment_context": "PAY-ZQ", "appointment_context": "APPT-ZQ",
            "notes": "CTXNOTE-ZQ",
        },
        "vitals_anthropometry": {
            "height_cm": 160, "weight_kg": 60, "bp": "120/80", "pulse_rate": "72",
            "temperature": "98.4", "spo2": "98", "blood_sugar": "110",
            "pain_score": "3", "respiratory_rate": "16", "notes": "VNOTE-ZQ",
        },
        "personal_history": {
            "diet": "DIET-ZQ", "appetite": "APP-ZQ", "bowel": "BOWEL-ZQ",
            "occupation": "OCC-ZQ", "stress": "STRESS-ZQ", "exercise": "EXER-ZQ",
            "sleep_hours": "6", "sleep_quality": "SLEEPQ-ZQ",
        },
        "menstrual_obstetric_history": {
            "lmp": "LMP-ZQ", "cycle_length": "CYC-ZQ", "regular": "REG-ZQ",
            "pregnancy_history": "PREG-ZQ", "parturition": "PART-ZQ",
        },
        "systemic_examination": {
            "cardiovascular": "CVS-ZQ", "respiratory": "RESP-ZQ",
            "abdomen": "ABD-ZQ", "nervous_system": "NS-ZQ", "musculoskeletal": "MSK-ZQ",
        },
        "ayurvedic_assessment_extended": {
            "prakriti": "PRAK-ZQ", "vikriti": "VIK-ZQ",
            "samprapti": {"samprapti_summary": "SAMP-ZQ"},
        },
        "pulse_diagnosis": {"systems": [
            {"system": "LB", "vata": "3", "pitta": "1", "kapha": "2"}]},
        "ayurvedic_supplements": {"supplements": [{
            "name": "ATHEROLYZIN", "weeks": ["1/8", "1/4", "", "", "", "", "", ""],
            "dose_morning": "1/8", "frequency": "FREQ-ZQ", "timing": "TIME-ZQ",
            "duration": "DUR-ZQ", "instructions": "INSTR-ZQ", "remarks": "REM-ZQ",
            "department": "DEPT2-ZQ", "indication": "IND-ZQ",
        }]},
        "_clarifications": [
            {"status": "open", "section": "assessment_and_plan",
             "question": "QUESTION-ZQ", "spoken_phrase": "PHRASE-ZQ"},
            {"status": "resolved", "section": "assessment_and_plan",
             "question": "RESOLVED-ZQ"},
        ],
        "_raw_transcripts": {"chief_complaint": "SECRET-TRANSCRIPT-ZQ"},
        "_dictation_log": [{"text": "SECRET-DICTATION-ZQ"}],
    }


class ErpContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out = dict(_map_draft_to_encounter("PAT-1", "DOC-1", None, _draft()))

    def test_values_reach_dedicated_editable_fields(self):
        expected = {
            "department": "DEPT-ZQ", "specialty": "SPEC-ZQ",
            "payment_context": "PAY-ZQ", "appointment_context": "APPT-ZQ",
            "vitals_notes": "VNOTE-ZQ",
        }
        for field, marker in expected.items():
            self.assertIn(marker, self.out[field], field)

    def test_text_fields_keep_every_dictated_detail(self):
        for field, markers in {
            "personal_history_details": ["APP-ZQ", "BOWEL-ZQ", "OCC-ZQ", "STRESS-ZQ", "EXER-ZQ"],
            "menstrual_obstetric_history": ["LMP-ZQ", "CYC-ZQ", "REG-ZQ", "PREG-ZQ", "PART-ZQ"],
            "systemic_examination": ["CVS-ZQ", "RESP-ZQ", "ABD-ZQ", "NS-ZQ", "MSK-ZQ"],
            "ayurvedic_assessment": ["PRAK-ZQ", "VIK-ZQ", "SAMP-ZQ"],
            "encounter_context_notes": ["CTXNOTE-ZQ"],
        }.items():
            for marker in markers:
                self.assertIn(marker, self.out[field], f"{field} lost {marker}")

    def test_ayurvedic_assessment_is_not_a_python_dict_repr(self):
        self.assertNotIn("{'", self.out["ayurvedic_assessment"])

    def test_pulse_grid(self):
        row = self.out["sgp_pulse_table"][0]
        self.assertEqual((row["vata"], row["pitta"], row["kapha"]), ("3", "1", "2"))

    def test_supplement_row_has_a_column_for_each_dictated_detail(self):
        row = self.out["sgp_supplements_table"][0]
        self.assertEqual(row["w1"], "1/8")
        self.assertEqual(row["w2"], "1/4")
        for col, marker in {
            "frequency": "FREQ-ZQ", "timing": "TIME-ZQ", "duration": "DUR-ZQ",
            "instructions": "INSTR-ZQ", "remarks_instructions": "REM-ZQ",
            "department": "DEPT2-ZQ", "indication": "IND-ZQ",
        }.items():
            self.assertEqual(row[col], marker, col)
        self.assertEqual(row["dose"], "1/8 morning")

    def test_nothing_is_invented_for_undictated_values(self):
        row = self.out["sgp_supplements_table"][0]
        self.assertEqual(row["quantity_mg"], "")
        self.assertNotIn("1000", json.dumps(row))
        self.assertNotIn("BID", json.dumps(row))

    def test_only_open_questions_are_exposed_to_erp(self):
        pending = self.out["doctor_confirmation_pending"]
        self.assertIn("QUESTION-ZQ", pending)
        self.assertIn("PHRASE-ZQ", pending)
        self.assertNotIn("RESOLVED-ZQ", pending)

    def test_notes_do_not_leak_transcripts_or_duplicate_the_draft(self):
        notes = self.out["notes"]
        self.assertNotIn("SECRET-TRANSCRIPT-ZQ", notes)
        self.assertNotIn("SECRET-DICTATION-ZQ", notes)
        self.assertNotIn("raw_draft", notes)
        self.assertEqual(notes.count("SAMP-ZQ"), 1)


if __name__ == "__main__":
    unittest.main()


class DetoxPanchakarmaTests(unittest.TestCase):
    def _map(self, draft):
        return dict(_map_draft_to_encounter("PAT-1", "DOC-1", None, draft))

    def test_detox_items_keep_all_dictated_keys_and_name_only_items(self):
        out = self._map({"detox_procedures": {"detox_items": [
            {"item_name": "Gandusham", "volume_or_quantity": "1 tbsp",
             "frequency_and_schedule": "daily morning",
             "preparation_instructions": "Swish with sesame oil", "duration": "2 weeks"},
            {"item_name": "Enema", "frequency_and_schedule": "weekly"},
        ]}})
        text = out["detox_procedures"]
        for marker in ("Gandusham", "1 tbsp", "daily morning", "2 weeks", "Swish with sesame oil", "Enema", "weekly"):
            self.assertIn(marker, text)
        # the doctor's own instruction must not be replaced by the clinic template
        self.assertNotIn("do not swallow", text)

    def test_detox_line_does_not_repeat_itself(self):
        out = self._map({"detox_procedures": {"detox_items": [
            {"item_name": "Gandusham", "preparation_instructions": "Oil pulling", "remarks": "Oil pulling"}]}})
        self.assertEqual(out["detox_procedures"].casefold().count("oil pulling"), 1)

    def test_panchakarma_not_triplicated(self):
        out = self._map({
            "panchakarma": {"sessions": [{"name": "Kati Vasthi", "details": "Kati Vasti", "frequency": "x5"}],
                            "summary": "Kati Vasthi x5"},
            "assessment_and_plan": {"plan": {"panchakarma_summary": "Kati Vasthi x5"}},
        })
        self.assertEqual(out["panchakarma"].casefold().count("kati vast"), 1)

    def test_home_remedies_do_not_repeat_a_listed_detox_item(self):
        out = self._map({
            "detox_procedures": {"detox_items": [{"item_name": "Gandusham"}]},
            "assessment_and_plan": {"plan": {"home_remedies": ["Oil pulling with sesame oil", "Jeera water"]}},
        })
        self.assertEqual(out["home_remedies"], "Jeera water")

    def test_diet_and_lifestyle_items_are_not_dropped_by_keyword(self):
        out = self._map({"assessment_and_plan": {"plan": {
            "diet_advice": {"include": ["Ragi porridge", "Vegetable soup", "Rice"]},
            "lifestyle_advice": ["Sleep by 10 pm", "Walk 30 minutes"]}}})
        for item in ("Ragi porridge", "Vegetable soup", "Rice"):
            self.assertIn(item, out["diet_include"])
        self.assertIn("Walk 30 minutes", out["lifestyle_advice"])

    def test_long_followup_text_is_not_put_in_review_after(self):
        long_text = "Review after the reports come back and then decide on the next set of supplements " * 3
        out = self._map({"assessment_and_plan": {"follow_up": long_text}})
        self.assertLessEqual(len(out["review_after"]), 60)
        self.assertIn("Review after the reports", out["follow_up"])

    def test_short_dictated_review_is_kept(self):
        out = self._map({"followup_details": {"next_visit": "after 2 months"}})
        self.assertEqual(out["review_after"], "after 2 months")


class FinalizeDietGateTests(unittest.TestCase):
    def test_bare_diet_name_blocks_mapping_with_actionable_message(self):
        from app.casesheet.router import _finalize_error_detail

        draft = {
            "assessment_and_plan": {"plan": {"diet_plan_weeks": [
                {"week_range": "1-2", "diet_type": "Pitta diet"}]}},
            "_clarifications": [{"status": "open", "section": "assessment_and_plan",
                                 "field_path": "plan.diet_plan_weeks[0].diet_type",
                                 "question": "Which Pitta diet: pacifying or aggravating?"}],
        }
        with self.assertRaises(ValueError) as ctx:
            _map_draft_to_encounter("PAT-1", "DOC-1", None, draft)
        detail = _finalize_error_detail(str(ctx.exception), draft)
        self.assertIn("full diet name", detail)
        self.assertIn("pacifying or aggravating", detail)

    def test_other_errors_pass_through_unchanged(self):
        from app.casesheet.router import _finalize_error_detail

        self.assertEqual(_finalize_error_detail("Unsupported case_type", {}), "Unsupported case_type")


class NoRepeatedTextTests(unittest.TestCase):
    def _map(self, draft):
        return dict(_map_draft_to_encounter("PAT-1", "DOC-1", None, draft))

    def test_anamnesis_fields_that_restate_the_summary_are_not_printed_again(self):
        summary = (
            "Patient first came to the clinic about 18 months ago with irregular periods, "
            "palpitations, anxiety, insomnia and migraine for about 20 years."
        )
        out = self._map({"anamnesis": {
            "summary": summary,
            "onset": {"summary": summary},
            "relevant_context": summary.replace("first came", "came"),
            "duration_total": "Menstrual complaints at least 2 years",
            "associated_symptoms": ["Abdominal bloating"],
        }})
        text = out["anamnesis"]
        self.assertEqual(text.count("palpitations"), 1)
        self.assertNotIn("Onset", text)
        self.assertNotIn("Relevant Context", text)
        self.assertIn("Menstrual complaints at least 2 years", text)
        self.assertIn("Abdominal bloating", text)

    def test_new_information_in_other_fields_is_kept(self):
        out = self._map({"anamnesis": {
            "summary": "Knee pain for ten months.",
            "relevant_context": "Previously treated on the SGP protocol, now restarting.",
        }})
        self.assertIn("Previously treated on the SGP protocol", out["anamnesis"])

    def test_tests_advised_repeats_and_fragments_are_merged(self):
        out = self._map({
            "assessment_and_plan": {"plan": {"investigations": ["CBC", "TSH", "CBC"]}},
            "investigation_reports": {"investigations_advised": ["TSH", "ESR"]},
        })
        items = [i.strip() for i in out["investigations_advised"].split(",")]
        self.assertEqual(sorted(items), ["CBC", "ESR", "TSH"])
