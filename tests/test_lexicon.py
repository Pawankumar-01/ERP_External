import unittest

from app.casesheet.lexicon import correct_transcript

C1_MEDS = (
    "Medicines: APD, one fourth in the first week twice daily. Ethralysin, one fourth "
    "twice daily in the first week. Migrant, one-fourth twice daily in the first week. "
    "IMD, one-fourth twice daily. Bio, one-fourth twice daily from the first week. "
    "AP, one-fourth twice daily in the first week. Sengen, half twice daily in the third "
    "week. Detox, one-fourth twice daily in the first week."
)
C1_REMEDIES = (
    "Remedies: two liters of fluids. Nutex oil all over the body, Zandabarman and "
    "turmeric. Cures. Five sets of procedures. Nita virechana not required."
)
C1_EXAM = (
    "It is a moderately nourished, moderately built individual with no interest, no "
    "pallor, no lymphadenopathy. In the right brain you have moderate, vata and kafa."
)
C2 = (
    "Ethero one-eighth twice daily from the second week. Migranone half twice daily. "
    "Immunomodulin one-eighth twice daily. Singen half twice daily from the third week. "
    "Detox one-fourth twice daily. Kativasti in the third month. Gandusha, oil pulling, "
    "and Anu Thailam, two drops. She is on Tendobac, Rantac, Shalkal."
)


class LexiconTests(unittest.TestCase):
    def test_sgp_product_variants_are_canonicalised(self):
        out = correct_transcript(C1_MEDS).text
        for expected in ("ATHEROLYZIN,", "MIGRANONE,", "IMUMODULIN,", "BIOTIN,", "SYNGEN,", "D-TOX,"):
            self.assertIn(expected, out)
        self.assertIn("APD,", out)

    def test_ambiguous_ap_is_suggested_not_rewritten(self):
        res = correct_transcript(C1_MEDS)
        self.assertIn("AP, one-fourth", res.text)
        self.assertTrue(any(s["suggestion"] == "ALLOWYN" for s in res.suggestions))

    def test_cures_is_only_a_suggestion(self):
        res = correct_transcript(C1_REMEDIES)
        self.assertIn("Cures.", res.text)
        self.assertTrue(any(s["suggestion"] == "CISSUES" for s in res.suggestions))
        self.assertIn("Zandu Balm", res.text)
        self.assertIn("Nithya Virechana", res.text)

    def test_context_gated_rules(self):
        out = correct_transcript(C1_EXAM).text
        self.assertIn("no icterus", out)
        self.assertIn("In the RB you have", out)
        self.assertIn("kapha", out)
        self.assertNotIn("kafa", out)

    def test_consultation_2(self):
        out = correct_transcript(C2).text
        for expected in ("ATHEROLYZIN", "MIGRANONE", "IMUMODULIN", "SYNGEN", "D-TOX",
                         "Kati Vasthi", "Gandusham", "Anutailam", "Shelcal"):
            self.assertIn(expected, out)

    def test_ordinary_english_is_untouched(self):
        text = (
            "She has no interest in food. The migrant worker takes a detox diet and "
            "reads bio data. Recent issues with sleep. Reserve judgement."
        )
        res = correct_transcript(text)
        self.assertEqual(res.text, text)
        self.assertEqual(res.corrections, [])

    def test_canonical_text_is_idempotent(self):
        once = correct_transcript(C1_MEDS + C1_REMEDIES + C1_EXAM + C2).text
        twice = correct_transcript(once)
        self.assertEqual(twice.text, once)
        self.assertEqual(twice.corrections, [])

    def test_fuzzy_long_names(self):
        res = correct_transcript("Immunomodulene half twice daily. Neurotrophine one.")
        self.assertIn("IMUMODULIN", res.text)
        self.assertIn("NEUROTROPIN", res.text)

    def test_audit_trail_records_every_change(self):
        res = correct_transcript("Sengen half twice daily.")
        self.assertEqual(res.corrections[0]["from"], "Sengen")
        self.assertEqual(res.corrections[0]["to"], "SYNGEN")

    def test_empty(self):
        self.assertEqual(correct_transcript("").text, "")


if __name__ == "__main__":
    unittest.main()
