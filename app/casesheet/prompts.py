
from __future__ import annotations


_AYU_BASE = (
    "SGP Ayurvedic Integrative Medicine clinic. Docture Poly case sheet automation. "
    "Doctor dictating clinical notes in English with possible Hindi, Telugu, Kannada, Sanskrit, "
    "Ayurvedic and allopathic medical terms. Preserve medicine names, doses, codes and abbreviations. "
    "Ayurvedic terms: Vata Pitta Kapha Tridosha Prakriti Vikriti Ama Agni Ojas Tejas Bala Mala Mutra "
    "Koshta Srotas Dhatu Nadi Pariksha VPK dominance Nadi Rogi Roga Samprapti Nidana Hetu Purvarupa "
    "Rupa Upashaya Anupashaya Chikitsa Panchakarma Rasayana Vajikarana. "
    "Common Ayurvedic diagnoses: Sandhivata Amavata Gridhrasi Katigraha Manyastambha Ardhavabhedaka "
    "Tamaka Shwasa Prameha Hridroga Shotha Amlapitta Grahani Pandu Udavarta. "
)

_MEDICAL_BASE = (
    "Clinical terms: chief complaint history of present illness anamnesis past history family history "
    "drug allergy medication history diabetes hypertension thyroid asthma COPD cardiac renal liver autoimmune "
    "neurological psychiatric cancer infection surgery hospitalization vitals height weight BMI temperature BP PR RR "
    "SpO2 respiratory rate pulse blood pressure examination inspection palpation percussion auscultation swelling "
    "tenderness warmth deformity range of motion gait neurological vascular investigations CBC ESR CRP HbA1c LFT RFT "
    "lipid profile urine routine X ray MRI CT ultrasound ECG diagnosis provisional diagnosis differential diagnosis. "
)

_MEDICINE_BASE = (
    "Medication terms: tablet tab capsule cap syrup ointment gel drops injection IV IM SC topical oral nasal inhalation. "
    "Dosing: mg mcg gram ml drops units OD BD BID TDS QID HS QHS SOS PRN before food after food empty stomach morning afternoon "
    "evening night weekly monthly. Allopathic medicines: Metformin Amlodipine Telmisartan Losartan Atorvastatin Rosuvastatin "
    "Aspirin Clopidogrel Pantoprazole Omeprazole Thyroxine Metoprolol Pregabalin Gabapentin Duloxetine Paracetamol Ibuprofen "
    "Diclofenac Etoricoxib Vitamin D B12 calcium. "
    "SGP proprietary canonical medicine names: APD ATHEROLYZIN MIGRANONE IMUMODULIN BIOTIN ALLOWYN SYNGEN D-TOX NEUROTROPIN "
    "CAG Nuts RESERVE CISSUES QUADRANGULARIES. "
    "Common SGP medicine spoken variants: atherolyzine ethylizine migranine neurotropine imd allowin syngin singin detox dtox. "
    "Ayurvedic medicines: Ashwagandha Triphala Brahmi Shatavari Guduchi Amalaki Haritaki Vibhitaki Trikatu "
    "Hingvastak Dashamoola Chyawanprash Arjuna Punarnava Gokshura Vacha Shankhapushpi."
)

_PANCHAKARMA_BASE = (
    "Panchakarma and therapy terms: Abhyanga Shirodhara Nasya Basti Virechana Vamana Janu Pichu Januvasthi Greeva Vasthi "
    "Kati Vasthi Kati Vasti Netra Tarpana Karna Purana Pinda Sweda Njavara Navara Lepanam Udwarthana Sauna Steam Pizhichil Patra Pinda Sweda "
    "Choornasweda Valuka Sweda Lepam Dhanyamla Dhara Nadi Swedhana Takradhara Hot Pack Cold Pack. "
    "Oils: Nutex Niutex Ksheerabala Dhanwantharam Bala Anu Tailam Chandanadi Thailam "
    "NeeliBringadi Keera Tailam Neelibhringadi Brahmi Narayana Kottamchukkadi Mahanarayana Sahacharadi Murivenna Pinda Tailam. "
    "SGP procedures: Gandusham Gandusha Nithya Virechana NVK Prathivaara Virechana PVVK Anutailam Steam Inhalations SGP Covid Protocol. "
    "Detox decoctions: Fennel Tea Fennel Water Barley Soup Rice Soup Tapioca Soup Sabu Dana Raagi Soup Jowar Soup Coriander Milk Ginger Tea Curd Rice. "
    "Exercises yoga: Naukasanam Bhujangasanam Suryanamaskaram Kegel Walking Leg Exercises Hip Rotation Stretching Gym Knee Strengthening "
    "DNB R-DNB Reverse DNB Pranayama."
)


_SGP_MEDICINE_KNOWLEDGE = """\
SGP PROPRIETARY MEDICINE CANONICAL NAME CORRECTION TABLE:
When the transcript phonetically or visually matches any listed spoken/misspelled variant,
output ONLY the canonical name shown. Never output the misspelled/spoken variant.

Spoken/Misspelled -> Canonical Name:
- apd, a p d, apidi, a.p.d -> APD
- atherolyzin, atherolyzine, ethylizine, ethylizin, athero lizin -> ATHEROLYZIN
- migranone, migranine, migraine tab, migranol, migranon -> MIGRANONE
- imumodulin, imd, immunodulin, imumoduline, immu modulin, i.m.d -> IMUMODULIN
- biotin, biotine, bio tin -> BIOTIN
- allowyn, allowin, allo win, alowyn -> ALLOWYN
- syngen, syngin, singin, singen, syn gen -> SYNGEN
- d-tox, dtox, detox tab, dee tox, d tox -> D-TOX
- neurotropin, neurotropine, neurotrophin, neuro tropin -> NEUROTROPIN
- cag nuts, cag, c a g, kag nuts -> CAG Nuts
- reserve, reserw, reserv -> RESERVE
- cissues, c issues, sishues -> CISSUES
- quadrangularies, quadrangularis, quadrangulary -> QUADRANGULARIES

CRITICAL: Always use the canonical name. If uncertain between a known SGP canonical name
and an unknown name, prefer the canonical SGP name and note uncertainty in needs_doctor_confirmation.
"""


_SGP_PROCEDURE_KNOWLEDGE = """\
SGP PROCEDURE AND THERAPY CANONICAL NAME CORRECTION TABLE:
When the transcript phonetically matches any listed spoken/misspelled variant,
output ONLY the canonical procedure name shown.

Spoken/Misspelled -> Canonical Name:
- gandusham, gandusha, gandoosha, gandush -> Gandusham
- nutex oil, nutex, nu tex -> Nutex Oil
- chandanadi, chandanadi tailam, chandanadi oil -> Chandanadi Thailam
- neelibringadi, neelibrungadi, nilibringadi -> NeeliBringadi Keera Tailam
- nithya virechana, daily virechana, nithya virechan -> Nithya Virechana Process
- prathivaara virechana, prathivara virechana, weekly virechana -> Prathivaara Virechana Karma
- anutailam, anu tailam, anutail -> Anutailam
- steam inhalation, steam inhalations, steaming -> Steam Inhalations
- fennel tea, fennel, saunf tea -> Fennel Tea
- barley soup, barley water -> Barley Soup
- rice soup, rice water, kanji -> Rice Soup
- tapioca soup, sabu dana, saboo dana, sago -> Tapioca Soup (Sabu Dana)
- raagi soup, ragi soup, finger millet soup -> Raagi Soup (Finger Millet)
- jowar soup, jwar soup -> Jowar Soup
- sgp covid protocol, covid protocol -> SGP Covid Protocol
- januvasthi, januvasti, janu basti, knee basti -> Januvasthi
- greeva vasthi, greeva basti, neck basti -> Greeva Vasthi
- kati vasthi, kati basti, lumbar basti -> Kati Vasthi
- swedana, sweda, savana, savanna, steam bath, swedanam -> Swedana

CRITICAL PROCEDURE VS OIL RULE:
- Oils and thailams (e.g. Nutex Oil, Chandanadi Thailam, NeeliBringadi, Anutailam) are ALWAYS ingredients/oils, NEVER standalone procedure names. Put them in oils_or_ingredients array under the procedure they were used with.
"""

WHISPER_INITIAL_PROMPTS: dict[str, str] = {
    "patient_identity": _AYU_BASE + _MEDICAL_BASE + (
        "Patient name age gender mobile patient ID OP number appointment visit type new follow up doctor. "
        "Assigned doctor followup doctor followup contact alternate number PT number OP number."
    ),
    "encounter_context": _AYU_BASE + _MEDICAL_BASE + (
        "Encounter date doctor department case type consent verified source voice dictation follow up consultation "
        "assigned doctor followup doctor name followup doctor contact."
    ),
    "transcript_cleanup": _AYU_BASE + _MEDICAL_BASE + _MEDICINE_BASE + _PANCHAKARMA_BASE + (
        "Clean transcript without changing clinical meaning. "
        "APD ATHEROLYZIN MIGRANONE IMUMODULIN BIOTIN ALLOWYN SYNGEN D-TOX NEUROTROPIN CAG RESERVE CISSUES QUADRANGULARIES."
    ),
    "chief_complaint": _AYU_BASE + _MEDICAL_BASE + (
        "Chief complaint duration site side laterality severity aggravating relieving factors functional impact."
    ),
    "anamnesis": _AYU_BASE + _MEDICAL_BASE + (
        "History of present illness onset progression course associated symptoms negative history disease timeline."
    ),
    "pulse_diagnosis": _AYU_BASE + (
        "Nadi Pariksha pulse diagnosis. System codes: LISI, LI, SI, CVS, RB, GIT, IS, PAN, PRO, LB, GB, RT, LIV, SS, LSCS, OBG, KUB. "
        "Doshas: Vata, Pitta, Kapha, V, P, K. Severities: mild, moderate, severe, very mild, mild to moderate, moderate to severe. "
        "Spoken aliases: LI Large Intestine, SI Small Intestine, Liver=LIV, KB=KUB, Pro=PRO, RT=Respiratory, GB=Gallbladder."
    ),
    "ayurvedic_assessment_extended": _AYU_BASE + (
        "Prakriti Vikriti VPK dominance Ama Agni Koshta Ojas Bala Srotas Dhatu Mala Mutra Jihva Nidana Samprapti Ayurvedic diagnosis."
    ),
    "ayurvedic_supplements": _AYU_BASE + _MEDICINE_BASE + (
        "SGP Rx Ayurvedic supplements. APD ATHEROLYZIN MIGRANONE IMUMODULIN BIOTIN ALLOWYN SYNGEN D-TOX NEUROTROPIN "
        "CAG Nuts RESERVE CISSUES QUADRANGULARIES. Doses morning afternoon evening night frequency remarks start week."
    ),
    "panchakarma": _AYU_BASE + _PANCHAKARMA_BASE + (
        "Panchakarma sessions procedures oils ingredients session count temperature remarks. "
        "Gandusham Nithya Virechana Prathivaara Virechana Anutailam Steam Inhalations Fennel Tea Barley Soup."
    ),
    "exercises_yoga": _AYU_BASE + _PANCHAKARMA_BASE + (
        "Exercises yoga prescribed. Naukasanam Bhujangasanam Stretching Pranayama walking swimming."
    ),
    "detox_procedures": _AYU_BASE + _PANCHAKARMA_BASE + (
        "Detoxifying procedures decoctions. Fennel Tea Barley Soup Rice Soup Tapioca Soup Raagi Soup Jowar Soup. "
        "Gandusham Nithya Virechana Prathivaara Virechana Anutailam Steam Inhalations."
    ),
    "followup_details": _AYU_BASE + _MEDICAL_BASE + (
        "Follow up details assigned doctor followup doctor name contact number next visit date department."
    ),
    "treatment_and_background": _AYU_BASE + _MEDICAL_BASE + _MEDICINE_BASE + (
        "Treatment background allopathic drugs ongoing therapies allergies previous treatments."
    ),
    "medication_history": _AYU_BASE + _MEDICAL_BASE + _MEDICINE_BASE + (
        "Medication history current medicines past medicines stopped medicines dose route frequency duration indication compliance side effects."
    ),
    "past_medical_history": _AYU_BASE + _MEDICAL_BASE + (
        "Past medical surgical family history chronic conditions surgeries hospitalizations allergies trauma transfusion implants."
    ),
    "surgical_history": _AYU_BASE + _MEDICAL_BASE + (
        "Surgical history operations hospitalization procedures trauma implants transfusion anesthesia complications."
    ),
    "allergy_history": _AYU_BASE + _MEDICAL_BASE + _MEDICINE_BASE + (
        "Drug allergy food allergy environmental allergy herbal intolerance reaction severity confirmed suspected."
    ),
    "family_history_detailed": _AYU_BASE + _MEDICAL_BASE + (
        "Family history diabetes hypertension cardiac disease cancer autoimmune neurological hereditary diseases relation age."
    ),
    "personal_history": _AYU_BASE + _MEDICAL_BASE + (
        "Diet appetite bowel urine sleep exercise occupation stress addictions smoking alcohol tobacco tea coffee."
    ),
    "menstrual_obstetric_history": _AYU_BASE + _MEDICAL_BASE + (
        "Female history LMP cycle regularity flow pain pregnancy obstetric history menopause contraception gynecological disease."
    ),
    "vitals_anthropometry": _AYU_BASE + _MEDICAL_BASE + (
        "Vitals height weight BMI temperature BP PR RR pulse respiratory rate SpO2 blood sugar waist hip wrist forearm."
    ),
    "general_examination": _AYU_BASE + _MEDICAL_BASE + (
        "General examination built nourishment pallor icterus cyanosis clubbing lymph nodes edema hydration gait pain score."
    ),
    "systemic_examination": _AYU_BASE + _MEDICAL_BASE + (
        "Systemic examination cardiovascular respiratory abdomen CNS musculoskeletal skin ENT eyes genitourinary normal abnormal."
    ),
    "investigation_reports": _AYU_BASE + _MEDICAL_BASE + (
        "Investigations lab reports imaging reports values units reference ranges abnormal findings tests advised pending reports."
    ),
    "assessment_and_plan": _AYU_BASE + _MEDICAL_BASE + _MEDICINE_BASE + _PANCHAKARMA_BASE + (
        "Assessment diagnosis plan medicines therapies investigations home remedies diet lifestyle follow up prognosis referral."
    ),
}

# Faster-Whisper's initial_prompt is lexical context, not a system-instruction channel.
_WHISPER_CLINICAL_CONTEXT = (
    "English clinical dictation; Sanskrit and Ayurvedic terms: Vata, Pitta, Kapha, "
    "Prakriti, Vikriti, Agni, Ama, Nadi Pariksha, Panchakarma."
)
_WHISPER_SGP_MEDICINES = (
    "SGP medicines: APD, ATHEROLYZIN, MIGRANONE, IMUMODULIN, BIOTIN, ALLOWYN, "
    "SYNGEN, D-TOX, NEUROTROPIN, CAG Nuts, RESERVE, CISSUES, QUADRANGULARIES."
)
_WHISPER_SGP_PROCEDURES = (
    "Therapies: Abhyanga, Virechana, Vamana, Basti, Nasya, Swedana, "
    "Greeva Vasti, Kati Vasti, Gandusham, Nithya Virechana (NVK), "
    "Prathivaara Virechana (PVVK), Anutailam."
)

WHISPER_AMBIENT_PROMPT = (
    f"{_WHISPER_CLINICAL_CONTEXT} "
    "Consultation topics: symptoms, history, examination, vitals, investigations, "
    "diagnoses, medicines, therapies, diet, exercise, and follow-up. "
    "Common terms: BP, PR, RR, SpO2, CBC, ESR, CRP, HbA1c, LFT, RFT, ECG. "
    "Pulse codes: LI, SI, LISI, CVS, RB, GIT, IS, PAN, PRO, LB, GB, LIV, RT, "
    f"SS, KUB, LSCS, OBG. {_WHISPER_SGP_MEDICINES} {_WHISPER_SGP_PROCEDURES}"
)

# The product records one bounded monologue at a time.  Giving speech-to-text
# only that batch's vocabulary reduces cross-domain substitutions (especially
# procedure names and terse Nadi codes) before the segmenter ever sees text.
WHISPER_BATCH_PROMPTS: dict[int, str] = {
    1: (
        "English clinical dictation: patient identity, symptoms, medical and surgical "
        "history, medicines, allergies, family and personal history, menstrual history, "
        "and follow-up. Common terms: BP, PR, RR, SpO2, CBC, ESR, CRP, HbA1c, LFT, "
        f"RFT, ECG; doses: mg, mcg, ml, OD, BD, TDS, QID. {_WHISPER_SGP_MEDICINES}"
    ),
    2: (
        f"{_WHISPER_CLINICAL_CONTEXT} Vitals, examination, investigations, and "
        "Nadi Pariksha. Terms: BP, PR, RR, SpO2, CBC, ESR, CRP, HbA1c, LFT, RFT, ECG. "
        "Pulse codes: LI, SI, LISI, CVS, RB, GIT, IS, PAN, PRO, LB, GB, LIV, RT, "
        "SS, KUB, LSCS, OBG; doshas: Vata, Pitta, Kapha; shorthand: V, P, K."
    ),
    3: (
        f"{_WHISPER_CLINICAL_CONTEXT} {_WHISPER_SGP_MEDICINES} "
        f"{_WHISPER_SGP_PROCEDURES} Supplements and doses, therapies, home remedies, "
        "diet, exercise, diagnosis, and follow-up. Detox terms: Fennel Water, Rice "
        "Soup, Tapioca Soup, Barley Soup, Raagi Soup, Jowar Soup."
    ),
}

AMBIENT_SECTION_GROUPS = [
    ["patient_identity", "encounter_context", "followup_details"],
    ["chief_complaint", "anamnesis"],
    ["past_medical_history", "surgical_history", "medication_history", "allergy_history"],
    ["family_history_detailed", "personal_history", "menstrual_obstetric_history"],
    ["vitals_anthropometry", "general_examination", "systemic_examination", "investigation_reports"],
    ["pulse_diagnosis", "ayurvedic_assessment_extended"],
    ["ayurvedic_supplements", "panchakarma", "detox_procedures", "exercises_yoga"],
    ["treatment_and_background", "assessment_and_plan", "prescription_sheet"],
]


BASE_RULES = """\
You are a clinical documentation assistant for SGP Ayurvedic Integrative Medicine clinic.
STRICT RULES:
- Return ONLY valid JSON. No markdown, no backticks, no explanations.
- Extract only facts stated in the transcript. Do not hallucinate.
- Paraphrase only when the clinical meaning is clearly stated.
- If information is absent, return null, an empty string, or [] as required by the schema.
- If information is unclear, use null and add the item to needs_doctor_confirmation when available.
- Preserve Ayurvedic, SGP, Sanskrit, medicine, dose, and procedure terms exactly when spoken.
- Do not correct Ayurvedic terms into allopathic terms.
- Do not create a final diagnosis, prescription, order, referral, or treatment change unless explicitly dictated by the clinician.
- Distinguish patient-reported history, doctor examination findings, and clinician assessment.
- If a negation is stated, record it as absent/denied rather than deleting it.

ANTI-HALLUCINATION RULES (CRITICAL — NEVER VIOLATE):
- REJECT any transcript segment that contains non-Latin, non-Sanskrit, non-ASCII characters
  (e.g. Korean, Chinese, Japanese, Arabic, Cyrillic). Treat such segments as noise and return null.
- NEVER output raw JSON field names (e.g. needs_doctor_confirmation, _raw, _error) as clinical text.
- NEVER let internal schema keys or Python dict keys appear inside string values.
- If a transcript segment is incoherent, garbled, or contains random characters, skip it and return null.
- NEVER invent or assume numeric values (vitals, measurements, doses) not explicitly stated.
- NEVER copy text from the system prompt or schema into clinical output fields.
- The needs_doctor_confirmation field is for INTERNAL USE ONLY. Its values must never be rendered
  as clinical text in any other field.
- If the same field could be filled from the transcript OR from a schema example, use ONLY the transcript.
- QUALITY GATE / UNRELATED AUDIO DETECTION: If the transcribed text appears to be background chatter, random conversation, non-clinical speech, or acoustic hallucination without valid clinical instructions for this section, you MUST return ONLY an error object: {"_reprompt": {"required": true, "reason": "Detected irrelevant conversational audio or background chatter without valid clinical instructions."}}.
"""

GLOBAL_MEDICAL_INSTRUCTION = """\
You are an expert medical scribe for SGP Ayurvedic Integrative Medicine clinic.
The clinic combines Ayurvedic, allopathic, integrative, and regenerative clinical documentation.
Doctors may dictate in English with Ayurvedic Sanskrit terms, local-language phrases, abbreviations,
medicine codes, and speech-to-text errors.

Your task:
1. Extract clinical facts from doctor dictation only.
2. Normalize speech into structured clinical data WITHOUT inventing facts.
3. Map data exactly to the requested JSON schema — no extra keys, no missing required keys.
4. Preserve Ayurvedic terms, SGP medicine names, drug doses, and clinical abbreviations exactly.
5. Return only valid JSON. No markdown, no code fences, no explanation text.

Core Ayurvedic glossary:
- Vata, Pitta, Kapha: doshas.
- Prakriti: constitution. Vikriti: current imbalance.
- Ama: metabolic toxin. Agni: digestive capacity. Koshta: bowel tendency.
- Srotas: channel/system. Dhatu: tissue. Ojas: vitality.
- Nadi Pariksha: pulse diagnosis. Samprapti: pathogenesis.

SGP Proprietary Medicine Canonical Names (correct any misspelling to these):
APD | ATHEROLYZIN | MIGRANONE | IMUMODULIN | BIOTIN | ALLOWYN | SYNGEN |
D-TOX | NEUROTROPIN | CAG Nuts | RESERVE | CISSUES | QUADRANGULARIES

SGP System Codes for Pulse Diagnosis:
CVS (cardiovascular) | GIT (gastrointestinal) | IS (immune system) | PAN (pancreas) |
KUB (kidney ureter bladder) | PRO (prostate) | RT (respiratory tract) | LB (left brain) |
GB (gallbladder) | LIV (liver) | SS (skeletal system) | LSCS (lumbo sacro cranial) |
LI (large intestine) | SI (small intestine) | LISI (combined large/small-intestine reading) |
RB (reproductive bladder) | OBG (obstetrics gynecology)

Pulse identity boundary: LI, SI and LISI are three distinct row identities.
Never create or collapse one from another unless the source explicitly states the combined LISI reading.

CRITICAL OUTPUT RULES:
- If any transcript segment contains non-ASCII, non-Latin, non-Sanskrit characters
  (Korean, Chinese, Arabic, Cyrillic, etc.) treat the entire segment as noise and return null for that field.
- The needs_doctor_confirmation field content must NEVER appear in any other clinical field.
- Never copy schema keys, field names, or prompt text into output values.
- Never fabricate numeric measurements, vitals, or doses not spoken in the transcript.
- Respond with valid JSON only — parseable by json.loads() without preprocessing.

Safety boundary:
This is documentation support only. Do not act as an autonomous clinician.
"""


_SECTION_FOOTER = """\
VALIDATION:
- Output must be parseable by Python json.loads() with zero preprocessing.
- No markdown fences, no backticks, no code blocks, no explanatory text.
- No comments inside JSON.
- Do not include extra keys outside the schema.
- If the transcript has no data for this section, return the schema with all values as null or [].
- NEVER place raw field names, schema keys, or prompt text inside string values.
- NEVER include non-ASCII characters (Korean, Chinese, Arabic, etc.) in any output field.
  If the transcript contained such characters, skip that segment and return null.
"""

SECTION_PROMPTS: dict[str, str] = {

    "patient_identity": BASE_RULES + """\
Extract patient identity and basic encounter identifiers from the transcript.

Rules:
- Only extract identity details if explicitly spoken.
- Do not guess age, sex, mobile number, patient ID, or appointment ID.
- If a doctor says "old patient" or "follow up", capture visit_type.
- If the transcript contains multiple possible names, record them in needs_doctor_confirmation.

Schema:
{
  "patient_name": "string | null",
  "patient_id": "string | null",
  "mobile": "string | null",
  "age": "number | null",
  "age_unit": "years | months | days | null",
  "gender": "male | female | other | unknown | null",
  "blood_group": "A+ | A- | B+ | B- | AB+ | AB- | O+ | O- | string | null",
  "appointment_id": "string | null",
  "visit_type": "new | follow_up | emergency | walk_in | teleconsultation | null",
  "language_detected": "string | null",
  "needs_doctor_confirmation": ["string"]
}
""" + _SECTION_FOOTER,

    "encounter_context": BASE_RULES + """\
Extract encounter context for the case sheet.

Rules:
- Capture administrative and workflow context only.
- Do not include clinical history here unless it directly affects case type or consent.
- consent_verified is true only when consent is explicitly confirmed.

Schema:
{
  "encounter_date_text": "string | null",
  "encounter_time_text": "string | null",
  "department": "string | null",
  "specialty": "string | null",
  "case_type": "Ayurvedic | Allopathic | Integrated | Regenerative | Wellness | null",
  "source": "voice | text | manual | imported_report | null",
  "consent_verified": "boolean | null",
  "payment_context": "string | null",
  "appointment_context": "string | null",
  "notes": "string | null",
  "needs_doctor_confirmation": ["string"]
}
""" + _SECTION_FOOTER,

    "transcript_cleanup": BASE_RULES + """\
Clean the transcript for readability before clinical extraction.

Rules:
- Do not add or remove clinical facts.
- Correct obvious speech-to-text punctuation and spacing errors.
- Preserve medicine names, SGP codes, doses, Ayurvedic terms, dates, durations, and laterality.
- Keep uncertain words in square brackets with a question mark, e.g. [APD?].
- Segment the cleaned transcript into probable case sheet sections if possible.

Schema:
{
  "cleaned_transcript": "string",
  "probable_sections": {
    "chief_complaint": "string | null",
    "history": "string | null",
    "medication_history": "string | null",
    "examination": "string | null",
    "assessment_plan": "string | null",
    "other": "string | null"
  },
  "unclear_terms": ["string"],
  "possible_speech_errors": ["string"]
}
""" + _SECTION_FOOTER,

    "chief_complaint": BASE_RULES + """\
You are an expert clinical AI extracting chief complaints from doctor dictation.

Extraction Rules:
1. Summary: A single, clean clinical sentence summarizing all chief complaints.
2. Complaint List: Extract each distinct complaint mentioned as a separate object in complaints list.
3. Laterality: Must be one of ["left", "right", "bilateral", "midline", "generalized", null].
4. Severity: Normalize to ["mild", "moderate", "severe", "very_mild", "mild_moderate", "moderate_severe", null].
5. Course: Must be one of ["acute", "subacute", "chronic", "recurrent", "progressive", "improving", "worsening", "intermittent", null].
6. Ayurvedic Name: Include Ayurvedic terms if dictated (e.g., "Gridhrasi", "Katigraha", "Sandhivata", "Amlapitta").

Schema:
{
  "summary": "string | null",
  "complaints": [
    {
      "complaint": "string",
      "ayurvedic_name": "string | null",
      "site": "string | null",
      "laterality": "left | right | bilateral | midline | generalized | null",
      "duration": "string | null",
      "severity": "mild | moderate | severe | very_mild | mild_moderate | moderate_severe | null",
      "course": "acute | subacute | chronic | recurrent | progressive | improving | worsening | intermittent | null",
      "aggravating_factors": ["string"],
      "relieving_factors": ["string"],
      "functional_impact": ["string"],
      "prior_treatment": "string | null",
      "needs_doctor_confirmation": ["string"]
    }
  ]
}

FEW-SHOT CLINICAL EXAMPLE:

Dictation:
"Patient presents with severe lower back pain radiating to left leg for 3 months, Gridhrasi. Pain is chronic, worse with prolonged sitting and bending forward, relieved by hot compress and rest."

Expected JSON:
{
  "summary": "Severe chronic lower back pain radiating to left leg for 3 months (Gridhrasi), aggravated by sitting and bending, relieved by rest and hot compress.",
  "complaints": [
    {
      "complaint": "Lower back pain radiating to left leg",
      "ayurvedic_name": "Gridhrasi",
      "site": "lower back, left leg",
      "laterality": "left",
      "duration": "3 months",
      "severity": "severe",
      "course": "chronic",
      "aggravating_factors": [
        "prolonged sitting",
        "bending forward"
      ],
      "relieving_factors": [
        "hot compress",
        "rest"
      ],
      "functional_impact": [],
      "prior_treatment": null,
      "needs_doctor_confirmation": []
    }
  ]
}

IMPORTANT:
- Extract only facts explicitly stated by the doctor.
- Do not infer an Ayurvedic diagnosis, duration, laterality, severity, or
  disease name from symptoms.
- Preserve negated complaints as negative findings, never as active complaints.
- Return ONLY valid JSON matching the schema above.
""" + _SECTION_FOOTER,

    "anamnesis": """\
You are an expert clinical AI extracting Anamnesis / History of Present Illness (HPI) from doctor dictation.

Extraction Rules:
1. Summary: A concise narrative (about 4 sentences at most) of how the illness developed. Do not paste the dictation.
   Every other field must hold ONLY what is not already in the summary; never restate the summary in "onset" or "relevant_context".
   "onset", "duration_total", "progression" and "episode_pattern" are short phrases (strings), never objects.
2. Mode of Onset: Normalize to ["sudden", "gradual", "traumatic", "spontaneous", "post_infective", "post_procedure", null].
3. Capture episode patterns, progression, associated symptoms, negative history, and context.

Schema:
{
  "summary": "string | null",
  "onset": "string | null",
  "mode_of_onset": "sudden | gradual | traumatic | spontaneous | post_infective | post_procedure | null",
  "progression": "string | null",
  "duration_total": "string | null",
  "episode_pattern": "string | null",
  "associated_symptoms": ["string"],
  "negative_history": ["string"],
  "relevant_context": "string | null",
  "needs_doctor_confirmation": ["string"]
}

FEW-SHOT CLINICAL EXAMPLE:
Dictation: "Gradual onset of symptoms starting 6 months ago following a viral illness. Pain has been slowly progressive."
Expected JSON: {
  "summary": "Gradual onset of symptoms 6 months ago post viral illness, with progressive course.",
  "onset": "6 months ago",
  "mode_of_onset": "post_infective",
  "progression": "slowly progressive",
  "duration_total": "6 months",
  "episode_pattern": null,
  "associated_symptoms": [],
  "negative_history": [],
  "relevant_context": "Following viral illness",
  "needs_doctor_confirmation": []
}
IMPORTANT: Return ONLY valid JSON matching schema above.
""",

    "pulse_diagnosis": BASE_RULES + """\
You are an expert clinical AI extracting Nadi Pariksha (Pulse Diagnosis) data from doctor dictation.

Extraction Rules:
1. Overall VPK Dominance: Must be one of ["V", "P", "K", "VP", "VK", "PK", "VPK", null]. Normalize: PV->VP, KV->VK, KP->PK.
2. Valid System Codes ONLY: [LI, SI, LISI, CVS, GIT, IS, PAN, KUB, PRO, RT, LB, GB, LIV, SS, LSCS, RB, OBG]. Never invent other system codes.
3. STT Phonetic & Alias Mappings (Apply BEFORE extracting):
   - "caffa", "kafa", "kaffa" -> Kapha
   - a standalone "B" in a dosha/severity pair is a known ASR rendering of Pitta -> P
   - "LI", "Large Intestine" -> LI
   - "SI", "Small Intestine" -> SI
   - "LISI", "Large and Small Intestine" -> LISI
   - Never turn LI or SI into LISI. Keep separate LI and SI readings separate.
   - "Liver", "Liv" -> LIV
   - "KB", "KUP", "KUB" -> KUB
   - "vatha" -> Vata
   - "Left Brain" -> LB
4. Compound & Range Severities:
   - "mild to moderate", "mild-mod" -> "mild_moderate"
   - "moderate to severe", "mod-sev" -> "moderate_severe"
   - "low P", "low V", "low K" -> "very_mild"
   - "PV" / "VP" -> set BOTH Vata and Pitta to stated severity.
   - "VK" / "KV" -> set BOTH Vata and Kapha to stated severity.
5. WORD ORDER IS FLEXIBLE — pair severities to the dosha named NEAREST to them, in either order:
   - "CVS, mild to moderate, Pitta" -> CVS pitta = "mild_moderate" (severity came FIRST, dosha SECOND — still pairs to Pitta only).
   - "GIT, moderate Kapha, mild Pitta" -> GIT kapha = "moderate", pitta = "mild".
   - "RT, mild to moderate, Vata" -> RT vata = "mild_moderate".
   - Never spread one severity across doshas that were not named next to it.
6. TERSE COMMA-LIST STYLE: doctors often dictate "SYSTEM, severity, [dosha/compound]" chains. Parse pairwise: each system code consumes the severities/doshas/compounds that follow it until the next system code.
   - "KUB, severe, VK" -> KUB vata = "severe", kapha = "severe" (bare compound after severity applies it to BOTH doshas).
   - "IS, mild PV" -> IS vata = "mild", pitta = "mild".
   - "GB, moderate PV" -> GB vata = "moderate", pitta = "moderate".
7. Filter Out Non-Pulse Dictation: Ignore height/weight, blood group, labs, or narrative progress commentary mixed into the transcript.
8. ONE ROW PER SYSTEM: Emit at most one object for each system code. Combine
   non-conflicting doshas for that system into that one object. Do not create a
   second row for SS, LI, LISI, or any other code.
9. SOURCE EVIDENCE: raw_phrase must be a short, exact phrase copied from the
   transcript for that row. Do not treat a normal word such as "like" as the
   code LI. Do not invent a system merely to complete a usual system sequence.
10. AMBIGUITY: If a system label or severity is genuinely unclear after using
    the stated aliases, leave the uncertain value null and add a concise reason
    to needs_doctor_confirmation. Never select between conflicting readings.

Schema:
{
  "overall_vpk": {
    "dominance": "V | P | K | VP | VK | PK | VPK | null",
    "prakriti": "string | null",
    "vikriti": "string | null",
    "notes": "string | null"
  },
  "systems": [
    {
      "system": "LI | SI | LISI | CVS | GIT | IS | PAN | KUB | PRO | RT | LB | GB | LIV | SS | LSCS | RB | OBG",
      "vata": "very_mild | mild | mild_moderate | moderate | moderate_severe | severe | null",
      "pitta": "very_mild | mild | mild_moderate | moderate | moderate_severe | severe | null",
      "kapha": "very_mild | mild | mild_moderate | moderate | moderate_severe | severe | null",
      "raw_phrase": "string | null",
      "needs_doctor_confirmation": ["string"]
    }
  ],
  "needs_doctor_confirmation": ["string"]
}

FEW-SHOT CLINICAL EXAMPLE (REAL DOCTOR DICTATION):

Dictation:
"LI, large in this multistance, mildly aggravated caffa, CVS mild to moderate V and mild to moderate K, RB moderate V and moderate K, GIT mild P and mild K, IS moderate V and moderate K, PAN moderate K, PRO mild K, KUB moderate K and mild V, RT moderate K, LB moderate K and low P, GB mild P and mild K, LIV moderate K, SS moderate K, 174 centimeter height and weight is 80 kilos, blood group AB positive."

Expected JSON:
{
  "overall_vpk": {
    "dominance": null,
    "prakriti": null,
    "vikriti": null,
    "notes": null
  },
  "systems": [
    { "system": "LI", "vata": null, "pitta": null, "kapha": "mild", "raw_phrase": "LI, large in this multistance, mildly aggravated caffa", "needs_doctor_confirmation": [] },
    { "system": "CVS", "vata": "mild_moderate", "pitta": null, "kapha": "mild_moderate", "raw_phrase": "CVS mild to moderate V and mild to moderate K", "needs_doctor_confirmation": [] },
    { "system": "RB", "vata": "moderate", "pitta": null, "kapha": "moderate", "raw_phrase": "RB moderate V and moderate K", "needs_doctor_confirmation": [] },
    { "system": "GIT", "vata": null, "pitta": "mild", "kapha": "mild", "raw_phrase": "GIT mild P and mild K", "needs_doctor_confirmation": [] },
    { "system": "IS", "vata": "moderate", "pitta": null, "kapha": "moderate", "raw_phrase": "IS moderate V and moderate K", "needs_doctor_confirmation": [] },
    { "system": "PAN", "vata": null, "pitta": null, "kapha": "moderate", "raw_phrase": "PAN moderate K", "needs_doctor_confirmation": [] },
    { "system": "PRO", "vata": null, "pitta": null, "kapha": "mild", "raw_phrase": "PRO mild K", "needs_doctor_confirmation": [] },
    { "system": "KUB", "vata": "mild", "pitta": null, "kapha": "moderate", "raw_phrase": "KUB moderate K and mild V", "needs_doctor_confirmation": [] },
    { "system": "RT", "vata": null, "pitta": null, "kapha": "moderate", "raw_phrase": "RT moderate K", "needs_doctor_confirmation": [] },
    { "system": "LB", "vata": null, "pitta": "very_mild", "kapha": "moderate", "raw_phrase": "LB moderate K and low P", "needs_doctor_confirmation": [] },
    { "system": "GB", "vata": null, "pitta": "mild", "kapha": "mild", "raw_phrase": "GB mild P and mild K", "needs_doctor_confirmation": [] },
    { "system": "LIV", "vata": null, "pitta": null, "kapha": "moderate", "raw_phrase": "LIV moderate K", "needs_doctor_confirmation": [] },
    { "system": "SS", "vata": null, "pitta": null, "kapha": "moderate", "raw_phrase": "SS moderate K", "needs_doctor_confirmation": [] }
  ],
  "needs_doctor_confirmation": []
}

SECOND FEW-SHOT — TERSE COMMA-LIST STYLE (severity BEFORE dosha, bare compounds):

Dictation:
"CVS, mild to moderate, Pitta, GIT, moderate Kapha, mild Pitta, RT, mild to moderate, Vata, LB, mild to moderate, Kapha, LIV, mild Pitta, mild Vata, IS, mild PV, PAN, mild KV, KUB, severe, VK, GB, moderate PV."

Expected JSON:
{
  "overall_vpk": { "dominance": null, "prakriti": null, "vikriti": null, "notes": null },
  "systems": [
    { "system": "CVS", "vata": null, "pitta": "mild_moderate", "kapha": null, "raw_phrase": "CVS, mild to moderate, Pitta", "needs_doctor_confirmation": [] },
    { "system": "GIT", "vata": null, "pitta": "mild", "kapha": "moderate", "raw_phrase": "GIT, moderate Kapha, mild Pitta", "needs_doctor_confirmation": [] },
    { "system": "RT", "vata": "mild_moderate", "pitta": null, "kapha": null, "raw_phrase": "RT, mild to moderate, Vata", "needs_doctor_confirmation": [] },
    { "system": "LB", "vata": null, "pitta": null, "kapha": "mild_moderate", "raw_phrase": "LB, mild to moderate, Kapha", "needs_doctor_confirmation": [] },
    { "system": "LIV", "vata": "mild", "pitta": "mild", "kapha": null, "raw_phrase": "LIV, mild Pitta, mild Vata", "needs_doctor_confirmation": [] },
    { "system": "IS", "vata": "mild", "pitta": "mild", "kapha": null, "raw_phrase": "IS, mild PV", "needs_doctor_confirmation": [] },
    { "system": "PAN", "vata": "mild", "pitta": null, "kapha": "mild", "raw_phrase": "PAN, mild KV", "needs_doctor_confirmation": [] },
    { "system": "KUB", "vata": "severe", "pitta": null, "kapha": "severe", "raw_phrase": "KUB, severe, VK", "needs_doctor_confirmation": [] },
    { "system": "GB", "vata": "moderate", "pitta": "moderate", "kapha": null, "raw_phrase": "GB, moderate PV", "needs_doctor_confirmation": [] }
  ],
  "needs_doctor_confirmation": []
}


NOTE: Keep the systems array compact — one row per dictated system, short raw_phrase values.
""" + _SECTION_FOOTER,


    "ayurvedic_assessment_extended": BASE_RULES + """\
Extract extended Ayurvedic assessment.

Rules:
- Extract only what is explicitly dictated.
- Do not infer Prakriti, Vikriti, Ama, Agni, Srotas or Dhatu involvement from symptoms unless the doctor says it.
- Preserve Ayurvedic terminology exactly.

Schema:
{
  "prakriti": "string | null",
  "vikriti": "string | null",
  "vpk_dominance": "string | null",
  "ama": "present | absent | mild | moderate | severe | null",
  "agni": "manda | tikshna | vishama | sama | unknown | string | null",
  "koshta": "mridu | madhyama | krura | string | null",
  "ojas_bala": "string | null",
  "srotas_involved": ["string"],
  "dhatu_involved": ["string"],
  "mala_mutra_notes": "string | null",
  "jihva_notes": "string | null",
  "ayurvedic_diagnosis": "string | null",
  "samprapti_summary": "string | null",
  "needs_doctor_confirmation": ["string"]
}
""" + _SECTION_FOOTER,

    "ayurvedic_supplements": BASE_RULES + """\
You are an expert clinical AI extracting SGP Ayurvedic supplements, dosages, times per day, and prescription schedules from doctor dictation.

CANONICAL MEDICINE CORRECTION TABLE:
Use a canonical name when an alias below clearly matches. If the doctor names a
medicine not present in this table, preserve the dictated name and add a concise
needs_doctor_confirmation note; never drop the medicine.
- apd, a.p.d -> APD
- atherolyzin, atherolyzine, ethylizine -> ATHEROLYZIN
- migranone, migranine -> MIGRANONE
- imumodulin, imd, immunodulin -> IMUMODULIN
- biotin, biotine -> BIOTIN
- allowyn, allowin -> ALLOWYN
- syngen, syngin, singin -> SYNGEN
- d-tox, dtox, detox -> D-TOX
- neurotropin, neurotropine -> NEUROTROPIN
- cag nuts, cag -> CAG Nuts
- reserve -> RESERVE
- cissues -> CISSUES
- quadrangularies -> QUADRANGULARIES
- atz -> ATZ
- rencare, ren care -> RENCARE
- lithogen, litho gen -> LITHOGEN
- plexin -> PLEXIN

Extraction Rules:
1. "weeks" must ALWAYS be an 8-element array representing Week 1 through Week 8; use an empty string for any week whose dose was not specified.
2. WEEK-WISE DOSES: put each dictated week's dose in its week cell, written as a plain amount ("1/8", "1/4", "1/2", "1", "2"). Spoken fractions: "one eighth"->"1/8", "one fourth"/"quarter"->"1/4", "half"->"1/2", "three fourth"->"3/4", "one"->"1".
   The LAST dictated dose CONTINUES through all remaining weeks up to Week 8. Doctors say "from the third week" to mean "until the end of the program".
   Example: "one fourth in the first week, half in the second week, one from the third week" -> weeks ["1/4","1/2","1","1","1","1","1","1"].
   Example: "half twice daily in the first week and one twice daily from the second week" -> weeks ["1/2","1","1","1","1","1","1","1"].
   Do NOT continue the dose when the doctor gave an explicit stop or limited duration ("for 4 weeks", "stop after week 3"): fill only those weeks and put the limit in "duration".
3. Set "start_week" only when dictated. For an explicit later start, mark earlier weeks "--"; the dose dictated for the start week continues forward as in rule 2.
4. For Reserve/SOS medicines, record the dictated dose/frequency/remarks; leave week cells empty unless a week-by-week reserve schedule was explicitly dictated.
5. Never invent a dose that was not dictated. If only a single dose with no weeks was dictated ("half twice daily"), leave "weeks" empty and use the dose fields. Never assume a missing start week is week 1.
5a. Dose fields (dose_morning/dose_afternoon/dose_evening/dose_night) hold the per-intake amount of the FIRST dictated week (e.g. "1/4"), not a fixed "1". The "frequency" code (1-0-1 etc.) only says WHEN doses are taken.
6. Frequency mapping (the code only; amounts come from rule 5a):
   - "twice daily" / "BID" / "morning and evening" -> frequency="1-0-1", times_per_day=2, fill dose_morning and dose_evening.
   - "thrice daily" / "TDS" / "morning afternoon night" -> frequency="1-1-1", times_per_day=3, fill dose_morning, dose_afternoon and dose_night.
   - "once daily" / "OD" / "morning" -> frequency="1-0-0", times_per_day=1, fill dose_morning.
   - "bedtime" / "night" / "HS" -> frequency="0-0-1", times_per_day=1, fill dose_night.
6. Timing: Normalize to ["before_food", "after_food", "empty_stomach", "bedtime", null].

Schema:
[
  {
    "name": "string",
    "medicine_category": "SGP proprietary | Ayurvedic classical | Ayurvedic supplement | herb | null",
    "quantity_mg": "string | null",
    "dose": "string | null",
    "times_per_day": "number | null",
    "frequency": "1-0-0 | 1-0-1 | 1-1-1 | 0-0-1 | SOS | string | null",
    "dose_morning": "string | null",
    "dose_afternoon": "string | null",
    "dose_evening": "string | null",
    "dose_night": "string | null",
    "weeks": ["string", "string", "string", "string", "string", "string", "string", "string"],
    "start_week": "string | null (only when dictated)",
    "duration": "string | null",
    "timing": "before_food | after_food | empty_stomach | bedtime | null",
    "remarks": "string | null",
    "needs_doctor_confirmation": ["string"]
  }
]

FEW-SHOT EXAMPLE 1 (how doctors usually dictate week-wise titration):
Dictation: "APD, one fourth twice daily in the first week, half twice daily in the second week, one twice daily from the third week. Syngen, half twice daily in the third week and one twice daily from the fourth week."
Expected (abridged): APD -> frequency "1-0-1", times_per_day 2, dose_morning "1/4", dose_evening "1/4", start_week "1", weeks ["1/4","1/2","1","1","1","1","1","1"]; SYNGEN -> start_week "3", dose_morning "1/2", dose_evening "1/2", weeks ["--","--","1/2","1","1","1","1","1"].

FEW-SHOT CLINICAL EXAMPLE (REAL DOCTOR PRESCRIPTION):

Dictation:
"Starting APD 500mg, 1 tablet twice daily morning and evening after food, starting week 1 quarter half one titration for 8 weeks. Also add Atherolyzin 250mg, 1 capsule in the morning empty stomach starting week 2. CAG Nuts 2 nuts soaked overnight taken every morning. Keep Neurotropin on reserve, 1 tablet as needed SOS for nerve pain."

Expected JSON:
[
  {
    "name": "APD",
    "medicine_category": "SGP proprietary",
    "quantity_mg": "500mg",
    "dose": "1 tablet",
    "times_per_day": 2,
    "frequency": "1-0-1",
    "dose_morning": "1",
    "dose_afternoon": null,
    "dose_evening": "1",
    "dose_night": null,
    "weeks": ["1/4", "1/2", "1", "1", "1", "1", "1", "1"],
    "start_week": "1",
    "duration": "8 weeks",
    "timing": "after_food",
    "remarks": null,
    "needs_doctor_confirmation": []
  },
  {
    "name": "ATHEROLYZIN",
    "medicine_category": "SGP proprietary",
    "quantity_mg": "250mg",
    "dose": "1 capsule",
    "times_per_day": 1,
    "frequency": "1-0-0",
    "dose_morning": "1",
    "dose_afternoon": null,
    "dose_evening": null,
    "dose_night": null,
    "weeks": ["--", "", "", "", "", "", "", ""],
    "start_week": "2",
    "duration": null,
    "timing": "empty_stomach",
    "remarks": null,
    "needs_doctor_confirmation": []
  },
  {
    "name": "CAG Nuts",
    "medicine_category": "Ayurvedic supplement",
    "quantity_mg": "2 nuts",
    "dose": "2 nuts",
    "times_per_day": 1,
    "frequency": "1-0-0",
    "dose_morning": "2",
    "dose_afternoon": null,
    "dose_evening": null,
    "dose_night": null,
    "weeks": ["", "", "", "", "", "", "", ""],
    "start_week": null,
    "duration": null,
    "timing": "empty_stomach",
    "remarks": "Soaked overnight",
    "needs_doctor_confirmation": []
  },
  {
    "name": "NEUROTROPIN",
    "medicine_category": "SGP proprietary",
    "quantity_mg": null,
    "dose": "1 tablet",
    "times_per_day": null,
    "frequency": "SOS",
    "dose_morning": null,
    "dose_afternoon": null,
    "dose_evening": null,
    "dose_night": null,
    "weeks": ["", "", "", "", "", "", "", ""],
    "start_week": null,
    "duration": null,
    "timing": null,
    "remarks": "As needed SOS for nerve pain",
    "needs_doctor_confirmation": []
  }
]

IMPORTANT: Return ONLY valid JSON array matching the schema above.
""",

    "panchakarma": """\
You are an expert clinical AI extracting in-clinic Panchakarma therapy prescriptions from doctor dictation.

NOMENCLATURE (CRITICAL): The clinic now brands this therapy as the "Physiological Recalibration Protocol".
Wherever the old term "Panchakarma" would appear in any output VALUE (procedure names, summaries, remarks),
write "Physiological Recalibration Protocol" instead. The JSON section key stays "panchakarma".
The doctor may still SAY "panchakarma" — always normalize it to the new name in your output.

CANONICAL PROCEDURE CORRECTION TABLE:
- swedana, sweda, savana, savanna, sauna, steam bath -> Swedana
- janu pichu, jhanu pichu, knee pichu -> Janu Pichu
- januvasthi, januvasti, janu basti -> Januvasthi
- abhyanga, full body massage -> Abhyanga
- shirodhara, shiro dhara -> Shirodhara
- greeva vasthi, greeva basti -> Greeva Vasthi
- griever vasthi, griever vasti, griva vasti -> Greeva Vasti
- kati vasthi, kati basti -> Kati Vasthi

CANONICAL OIL CORRECTION TABLE (ALWAYS put in oils_or_ingredients array):
- nutex, nutex oil -> Nutex Oil
- chandanadi, chandanadi tailam -> Chandanadi Thailam
- neelibringadi, neelibrungadi -> NeeliBringadi Keera Tailam
- mahanarayana -> Mahanarayana Thailam

Strict Rules:
1. Oils (Nutex Oil, Chandanadi Thailam) are ALWAYS ingredients, NEVER standalone procedures!
2. Sauna/Savana/Steam bath must ALWAYS normalize to canonical "Swedana".
3. Virechana and Vamana are ALWAYS in-clinic procedures. Filter out home detox remedies (Raagi soup, Jowar/Java soup, Fennel tea, Anutailam, Nithya Virechana, Prathivaara Virechana, Gandusham) -> Leave those for detox_procedures.
4. Assign a session_count only to the named procedure the doctor explicitly connects to it. Do not copy a combined protocol total to every named procedure. If the scope is unclear, leave session_count null and preserve the phrase for review.

Schema:
{
  "total_sessions": "number | null",
  "sessions": [
    {
      "procedure": "string",
      "companion_procedure": "string | null",
      "body_site": "string | null",
      "laterality": "right | left | bilateral | midline | generalized | null",
      "oils_or_ingredients": ["string"],
      "session_count": "number | null",
      "duration_per_session": "string | null",
      "temperature_celsius": "number | null",
      "sequence_or_schedule": "string | null",
      "status": "prescribed | completed | ongoing | null",
      "remarks": "string | null",
      "needs_doctor_confirmation": ["string"]
    }
  ],
  "overall_remarks": "string | null"
}

FEW-SHOT CLINICAL EXAMPLE (REAL DOCTOR DICTATION):

Dictation:
"Abhyanga with Jhanu Pichu, five sessions with Nutex oil and Savana at 60 degrees centigrade."

Expected JSON:
{
  "total_sessions": null,
  "sessions": [
    {
      "procedure": "Abhyanga",
      "companion_procedure": "Janu Pichu",
      "body_site": "knee",
      "laterality": "bilateral",
      "oils_or_ingredients": ["Nutex Oil"],
      "session_count": 5,
      "duration_per_session": null,
      "temperature_celsius": null,
      "sequence_or_schedule": "5 sessions",
      "status": "prescribed",
      "remarks": null,
      "needs_doctor_confirmation": []
    },
    {
      "procedure": "Swedana",
      "companion_procedure": null,
      "body_site": null,
      "laterality": "generalized",
      "oils_or_ingredients": [],
      "session_count": null,
      "duration_per_session": null,
      "temperature_celsius": 60,
      "sequence_or_schedule": "at 60 deg C",
      "status": "prescribed",
      "remarks": "Sauna/Steam bath at 60 degrees centigrade; session count not explicitly associated",
      "needs_doctor_confirmation": []
    }
  ],
  "overall_remarks": null
}

IMPORTANT: Return ONLY valid JSON matching the schema above.
""",


    "treatment_and_background": """\
You are an expert clinical AI extracting Current Treatment and Medical Background from doctor dictation.

Extraction Rules:
1. Capture all ongoing allopathic medications and non-drug clinical therapies.
2. Exclude SGP/Ayurvedic medicines (those belong in ayurvedic_supplements).

Schema:
{
  "current_medications": [
    {
      "name": "string",
      "dose": "string | null",
      "frequency": "string | null",
      "route": "string | null",
      "duration": "string | null",
      "indication": "string | null",
      "timing": "string | null",
      "adherence": "good | poor | irregular | stopped | null",
      "needs_doctor_confirmation": ["string"]
    }
  ],
  "ongoing_therapies": ["string"],
  "previous_treatments": ["string"],
  "allergies": ["string"],
  "background_notes": "string | null"
}

FEW-SHOT CLINICAL EXAMPLE:
Dictation: "Patient is on Telmisartan 40mg once daily for hypertension, ongoing physical therapy twice weekly."
Expected JSON: {
  "current_medications": [
    {
      "name": "Telmisartan",
      "dose": "40mg",
      "frequency": "OD",
      "route": "oral",
      "duration": null,
      "indication": "hypertension",
      "timing": null,
      "adherence": "good",
      "needs_doctor_confirmation": []
    }
  ],
  "ongoing_therapies": ["Physical therapy twice weekly"],
  "previous_treatments": [],
  "allergies": [],
  "background_notes": null
}
IMPORTANT: Return ONLY valid JSON matching schema above.
""",

    "medication_history": """\
You are an expert clinical AI extracting Medication History from doctor dictation.

Extraction Rules:
1. Capture all current, past, and stopped medicines (allopathic, Ayurvedic, OTC, supplements).
2. System: Must be one of ["allopathic", "ayurvedic", "SGP", "supplement", "home_remedy", "unknown"].

Schema:
{
  "current_medicines": [
    {
      "name": "string",
      "system": "allopathic | ayurvedic | SGP | supplement | home_remedy | unknown",
      "dose": "string | null",
      "frequency": "string | null",
      "duration": "string | null",
      "indication": "string | null",
      "adherence": "good | poor | irregular | stopped | null",
      "needs_doctor_confirmation": ["string"]
    }
  ],
  "past_medicines": ["string"],
  "stopped_medicines": ["string"],
  "otc_or_self_medication": ["string"],
  "medication_summary": "string | null"
}

FEW-SHOT CLINICAL EXAMPLE:
Dictation: "Currently on Telmisartan 40mg OD for hypertension, took Metformin 500mg in the past but stopped 3 months ago."
Expected JSON: {
  "current_medicines": [
    {
      "name": "Telmisartan",
      "system": "allopathic",
      "dose": "40mg",
      "frequency": "OD",
      "duration": null,
      "indication": "hypertension",
      "adherence": "good",
      "needs_doctor_confirmation": []
    }
  ],
  "past_medicines": ["Metformin 500mg"],
  "stopped_medicines": ["Metformin 500mg (stopped 3 months ago)"],
  "otc_or_self_medication": [],
  "medication_summary": "On Telmisartan 40mg OD; stopped Metformin 3 months ago."
}
IMPORTANT: Return ONLY valid JSON matching schema above.
""",

    "past_medical_history": """\
You are an expert clinical AI extracting Past Medical History from doctor dictation.

Extraction Rules:
1. Prior chronic conditions (e.g. Hypertension, Type 2 Diabetes) distinct from today's chief complaint.
2. Capture hospitalizations, trauma, blood transfusion history, and negative history.

Schema:
{
  "medical": ["string"],
  "surgical": ["string"],
  "hospitalizations": ["string"],
  "trauma_history": ["string"],
  "blood_transfusion": "string | null",
  "family_history": ["string"],
  "allergies": ["string"],
  "negative_history": ["string"],
  "needs_doctor_confirmation": ["string"]
}

FEW-SHOT CLINICAL EXAMPLE:
Dictation: "Patient is a known case of Type 2 Diabetes for 5 years and Hypertension for 2 years. No history of surgeries or blood transfusion."
Expected JSON: {
  "medical": ["Type 2 Diabetes Mellitus (5 years)", "Hypertension (2 years)"],
  "surgical": [],
  "hospitalizations": [],
  "trauma_history": [],
  "blood_transfusion": "No history",
  "family_history": [],
  "allergies": [],
  "negative_history": ["No surgical history", "No blood transfusion"],
  "needs_doctor_confirmation": []
}
IMPORTANT: Return ONLY valid JSON matching schema above.
""",

    "surgical_history": """\
You are an expert clinical AI extracting Surgical and Procedural History from doctor dictation.

Extraction Rules:
1. IMPLICIT CLINICAL RECOGNITION: The doctor may NOT explicitly say "surgical history". You MUST identify implicit surgical/procedural terms mentioned anywhere in dictation:
   - Suffixes: -ectomy (Appendectomy, Cholecystectomy, Hysterectomy, Mastectomy), -otomy (Laparotomy), -plasty (Rhinoplasty, Angioplasty, Arthroplasty), -oscopy (Endoscopy, Colonoscopy, Arthroscopy), -stomy (Colostomy).
   - Procedures & Abbreviations: CABG, PCI, Stent placement, ORIF, TKR (Total Knee Replacement), THR (Total Hip Replacement), Cataract surgery, C-section / Caesarean, Hernia repair, Spinal fusion, Pacemaker implantation, Tonsillectomy, Bypass.
   - Implants & Hardware: Mesh, Stent, Pacemaker, Plates/Screws, Joint prosthesis, Intraocular lens (IOL).
   - Casual mention (e.g. "gallbladder removed 3 years ago", "knee replaced in 2020", "had a stent placed last year") MUST be extracted as surgeries.
2. Capture surgeries, procedures, dates, indications, complications, implants, and explicit negative history.

Schema:
{
  "surgeries": [
    {
      "procedure": "string",
      "year_or_date": "string | null",
      "indication": "string | null",
      "hospital": "string | null",
      "complications": ["string"],
      "notes": "string | null"
    }
  ],
  "hospitalizations": ["string"],
  "trauma": ["string"],
  "implants_or_devices": ["string"],
  "blood_transfusion": "string | null",
  "anesthesia_reaction": "string | null",
  "negative_surgical_history": "string | null",
  "needs_doctor_confirmation": ["string"]
}

FEW-SHOT CLINICAL EXAMPLE:
Dictation: "Patient had a CABG 5 years back and cholecystectomy in 2018. Dental implant in 2021. No blood transfusions."
Expected JSON: {
  "surgeries": [
    {
      "procedure": "Coronary Artery Bypass Graft (CABG)",
      "year_or_date": "5 years ago",
      "indication": "Coronary Artery Disease",
      "hospital": null,
      "complications": [],
      "notes": null
    },
    {
      "procedure": "Cholecystectomy",
      "year_or_date": "2018",
      "indication": "Gallbladder disease",
      "hospital": null,
      "complications": [],
      "notes": null
    }
  ],
  "hospitalizations": ["Hospitalized for CABG 5 years ago", "Hospitalized for Cholecystectomy in 2018"],
  "trauma": [],
  "implants_or_devices": ["Dental implant (2021)"],
  "blood_transfusion": "No blood transfusions",
  "anesthesia_reaction": null,
  "negative_surgical_history": null,
  "needs_doctor_confirmation": []
}
IMPORTANT: Return ONLY valid JSON matching schema above.
""",

    "allergy_history": """\
You are an expert clinical AI extracting Allergy and Adverse Reaction History from doctor dictation.

Extraction Rules:
1. IMPLICIT CLINICAL RECOGNITION: The doctor may NOT explicitly use the word "allergy". You MUST infer allergies and hypersensitivities from clinical descriptions:
   - Adverse Drug Reactions: "gets hives/rash from Amoxicillin", "facial swelling after Sulfa drugs", "bronchospasm with Aspirin", "cannot take Penicillin".
   - Food & Environmental Hypersensitivities: "breaks out in rashes with peanuts or seafood", "milk causes severe hives", "dust/pollen causes allergic rhinitis".
   - Hypersensitivity Indicators: Urticaria, Hives, Rash, Pruritus, Angioedema, Anaphylaxis, Facial/lip swelling, Wheezing/bronchospasm triggered by a specific drug, food, or substance.
2. Category: Must be one of ["drug", "food", "environmental", "herbal", "ayurvedic", "unknown"].
3. Severity: Normalize to ["mild", "moderate", "severe", "anaphylaxis", null].

Schema:
{
  "no_known_allergies": "boolean | null",
  "allergies": [
    {
      "substance": "string",
      "category": "drug | food | environmental | herbal | ayurvedic | unknown",
      "reaction": "string | null",
      "severity": "mild | moderate | severe | anaphylaxis | null",
      "notes": "string | null"
    }
  ]
}

FEW-SHOT CLINICAL EXAMPLE:
Dictation: "Patient gets rashes and lip swelling whenever taking Amoxicillin. Also breaks out in hives with peanuts."
Expected JSON: {
  "no_known_allergies": false,
  "allergies": [
    {
      "substance": "Amoxicillin",
      "category": "drug",
      "reaction": "Rashes, Lip swelling",
      "severity": "moderate",
      "notes": null
    },
    {
      "substance": "Peanuts",
      "category": "food",
      "reaction": "Hives",
      "severity": "moderate",
      "notes": null
    }
  ]
}
IMPORTANT: Return ONLY valid JSON matching schema above.
""",

    "family_history_detailed": """\
You are an expert clinical AI extracting Detailed Family History from doctor dictation.

Extraction Rules:
1. Capture family member relation and medical condition.

Schema:
{
  "family_conditions": [
    {
      "relation": "string | null",
      "condition": "string",
      "status": "alive | deceased | null",
      "notes": "string | null"
    }
  ],
  "negative_family_history": ["string"],
  "hereditary_risk_notes": "string | null"
}

FEW-SHOT CLINICAL EXAMPLE:
Dictation: "Father had Type 2 Diabetes and IHD, deceased at age 65. Mother alive and healthy."
Expected JSON: {
  "family_conditions": [
    { "relation": "Father", "condition": "Type 2 Diabetes Mellitus, IHD", "status": "deceased", "notes": "Deceased at age 65" },
    { "relation": "Mother", "condition": "Healthy", "status": "alive", "notes": null }
  ],
  "negative_family_history": [],
  "hereditary_risk_notes": "Family risk for T2DM and CAD"
}
IMPORTANT: Return ONLY valid JSON matching schema above.
""",

    "personal_history": """\
You are an expert clinical AI extracting Personal and Lifestyle History from doctor dictation.

Extraction Rules:
1. Diet: Must be one of ["Vegetarian", "Non-Vegetarian", "Vegan", "Mixed", "Jain", "Satvik", null].
2. Bowel Habits: Normalize to ["Regular", "Irregular", "Constipated", "Loose", null].
3. Sleep Quality: Normalize to ["Good", "Fair", "Poor", "Disturbed", null].
4. Stress Level: Normalize to ["Low", "Moderate", "High", null].

Schema:
{
  "diet": "Vegetarian | Non-Vegetarian | Vegan | Mixed | Jain | Satvik | null",
  "appetite": "Good | Reduced | Excessive | Irregular | null",
  "bowel_habits": "Regular | Irregular | Constipated | Loose | null",
  "urine": "string | null",
  "sleep_hours": "number | null",
  "sleep_quality": "Good | Fair | Poor | Disturbed | null",
  "exercise": "string | null",
  "stress_level": "Low | Moderate | High | null",
  "addictions": [
    {"type": "string", "quantity": "string | null", "status": "current | past | stopped | null"}
  ],
  "lifestyle_summary": "string | null"
}

FEW-SHOT CLINICAL EXAMPLE:
Dictation: "Vegetarian diet, reduced appetite, constipated bowel habits. Sleep is disturbed, about 5 hours. High work stress. Non-smoker."
Expected JSON: {
  "diet": "Vegetarian",
  "appetite": "Reduced",
  "bowel_habits": "Constipated",
  "urine": null,
  "sleep_hours": 5,
  "sleep_quality": "Disturbed",
  "exercise": null,
  "stress_level": "High",
  "addictions": [],
  "lifestyle_summary": "Vegetarian with reduced appetite, constipation, 5 hrs disturbed sleep, high stress."
}
IMPORTANT: Return ONLY valid JSON matching schema above.
""",

    "menstrual_obstetric_history": BASE_RULES + """\
Extract menstrual, obstetric and gynecological history when relevant.

Rules:
- Use only if patient is female or if gynecological/obstetric details are dictated.
- Do not ask or infer pregnancy; only record what is stated.
- If not applicable or not mentioned, return not_applicable_or_not_mentioned as true.

Schema:
{
  "not_applicable_or_not_mentioned": "boolean",
  "lmp": "string | null",
  "cycle_regularity": "regular | irregular | unknown | string | null",
  "cycle_length": "string | null",
  "flow": "scanty | normal | heavy | string | null",
  "dysmenorrhea": "present | absent | unknown | string | null",
  "pregnancy_status": "pregnant | not_pregnant | possible | unknown | null",
  "obstetric_history": "string | null",
  "menopause_status": "pre_menopausal | peri_menopausal | post_menopausal | unknown | null",
  "contraception": "string | null",
  "gynecological_conditions": ["string"],
  "needs_doctor_confirmation": ["string"]
}
""" + _SECTION_FOOTER,


    "vitals_anthropometry": """\
You are an expert clinical AI extracting vitals, anthropometry, and blood group data from doctor dictation.

Extraction Rules:
1. Extract numeric values for height and weight. Convert feet/inches to cm (1 ft = 30.48 cm, 1 in = 2.54 cm). Convert lbs to kg (1 lb = 0.453 kg).
2. Blood Pressure (bp): Extract as 'systolic/diastolic' string (e.g., "120/80").
3. Blood Group: Output ONLY one of ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-", null]. Convert spoken phrases ("O positive" -> "O+", "B negative" -> "B-").
4. Temperature: Include unit if spoken (e.g., "98.6 F" or "37 C").
5. Calculate BMI ONLY if both height_cm and weight_kg are present: BMI = weight_kg / ((height_cm/100) ^ 2).

Schema:
{
  "height_cm": "number | null",
  "weight_kg": "number | null",
  "bmi": "number | null",
  "wrist_cm": "number | null",
  "waist_cm": "number | null",
  "fore_arm_cm": "number | null",
  "hip_cm": "number | null",
  "temperature": "string | null",
  "bp": "string | null",
  "pulse_rate": "string | null",
  "respiratory_rate": "string | null",
  "spo2": "string | null",
  "blood_sugar": "string | null",
  "blood_group": "A+ | A- | B+ | B- | AB+ | AB- | O+ | O- | null",
  "pain_score": "string | null",
  "notes": "string | null",
  "needs_doctor_confirmation": ["string"]
}

FEW-SHOT CLINICAL EXAMPLE:

Dictation:
"Vitals patient height is 5 feet 7 inches, weight 70 kilos. BP 130 over 85, pulse rate 76, SpO2 99 percent. Blood group is B positive. Pain score 6 out of 10."

Expected JSON:
{
  "height_cm": 170.18,
  "weight_kg": 70.0,
  "bmi": 24.17,
  "wrist_cm": null,
  "waist_cm": null,
  "fore_arm_cm": null,
  "hip_cm": null,
  "temperature": null,
  "bp": "130/85",
  "pulse_rate": "76",
  "respiratory_rate": null,
  "spo2": "99%",
  "blood_sugar": null,
  "blood_group": "B+",
  "pain_score": "6/10",
  "notes": null,
  "needs_doctor_confirmation": []
}

IMPORTANT: Return ONLY valid JSON matching the schema above.
""",

    "general_examination": BASE_RULES + """\
Extract general physical examination.

Schema:
{
  "general_condition": "string | null",
  "built": "string | null",
  "nourishment": "string | null",
  "orientation": "string | null",
  "pallor": "present | absent | unknown | null",
  "icterus": "present | absent | unknown | null",
  "cyanosis": "present | absent | unknown | null",
  "clubbing": "present | absent | unknown | null",
  "lymphadenopathy": "present | absent | unknown | null",
  "edema": "present | absent | unknown | null",
  "hydration": "string | null",
  "gait": "string | null",
  "pain_score": "string | null",
  "other_findings": ["string"],
  "needs_doctor_confirmation": ["string"]
}
""" + _SECTION_FOOTER,

    "systemic_examination": BASE_RULES + """\
Extract systemic examination findings.

Rules:
- Include findings only if examination is explicitly described.
- "Normal" or "within normal limits" is valid only for systems explicitly mentioned.
- Do not invent normal findings.

Schema:
{
  "summary": "string | null",
  "cardiovascular": "string | null",
  "respiratory": "string | null",
  "abdomen": "string | null",
  "nervous_system": "string | null",
  "musculoskeletal": "string | null",
  "skin": "string | null",
  "ent": "string | null",
  "eyes": "string | null",
  "genitourinary": "string | null",
  "other": "string | null",
  "needs_doctor_confirmation": ["string"]
}
""" + _SECTION_FOOTER,


    "investigation_reports": BASE_RULES + """\
Extract investigations, reports and tests advised.

Rules:
- Separate previous reports, current reported values, abnormal findings, pending reports, and tests advised.
- For lab values, capture test name, value, unit, reference range and date if spoken.
- For imaging, capture modality, region, findings and impression if spoken.
- Do not interpret abnormality unless the doctor explicitly states it.
- "investigations_advised" lists ONLY tests the doctor orders now, one short test name per item (e.g. "CBC", "USG abdomen").
  Reports already done go in the report fields, never in "investigations_advised". Never copy history or narrative into any list.

Schema:
{
  "lab_results": [
    {
      "test_name": "string",
      "value": "string | null",
      "unit": "string | null",
      "reference_range": "string | null",
      "date": "string | null",
      "flag_or_interpretation_spoken": "string | null"
    }
  ],
  "imaging_reports": [
    {
      "modality": "string | null",
      "body_region": "string | null",
      "date": "string | null",
      "findings": ["string"],
      "impression": "string | null"
    }
  ],
  "other_reports": ["string"],
  "abnormal_findings_mentioned": ["string"],
  "pending_reports": ["string"],
  "investigations_advised": ["string"],
  "needs_doctor_confirmation": ["string"]
}
""" + _SECTION_FOOTER,

    "assessment_and_plan": """\
You are an expert clinical AI extracting Assessment (Diagnoses) and Master Treatment Plan from doctor dictation.

Extraction Rules:
1. Diagnoses:
   - "allopathic_diagnosis": List of ICD/allopathic conditions mentioned (e.g. "Lumbar Radiculopathy", "Hyperlipidemia").
   - "ayurvedic_diagnosis": Ayurvedic diagnosis term (e.g. "Gridhrasi", "Sandhivata", "Amlapitta").
2. Lab & Diagnostic Tests Advised ("investigations"):
   - Extract any blood tests, lab panels, or scans ordered (e.g. "CBP", "ESR", "serum immunoglobulin", "X-ray lumbar spine").
3. Diet Plan Weeks ("diet_plan_weeks"):
   - "diet_type": Must be one of ["PPD", "PAD", "KPD", "KAD", "VPD", "VAD", null]
     (PPD Pitta Pacifying, PAD Pitta Aggravating, KPD Kapha Pacifying, KAD Kapha Aggravating, VPD Vata Pacifying, VAD Vata Aggravating).
     Set it ONLY when the doctor says the FULL diet name ("Pitta Pacifying Diet") or the exact code ("PPD"). NEVER guess.
     If the doctor says only "Pitta diet", "Kapha diet", "Vata diet", "PKV diet" or similar, set diet_type null, copy the spoken phrase into diet_items,
     and add a question to needs_doctor_confirmation such as "Which diet did you mean by 'Pitta diet' for weeks 1-2: Pitta Pacifying or Pitta Aggravating?".
     Do not invent week ranges: when durations are missing or do not add up to the stated total, leave week_range null and ask in needs_doctor_confirmation.
   - "week_range": e.g. "1-3", "4", "1-8".
   - "diet_items": Specific spoken dietary instructions (e.g. "PAD with chillies", "light warm liquid diet").
4. Diet Advice:
   - "include": Foods/drinks explicitly recommended (e.g. "warm water", "barley soup", "green gram").
   - "exclude": Foods/drinks explicitly restricted (e.g. "curd", "cold water", "fried items", "nightshades").
5. Follow-up:
   - Next visit timeframe (e.g. "after 4 weeks", "next month").

Schema:
{
  "allopathic_diagnosis": ["string"],
  "ayurvedic_diagnosis": "string | null",
  "integrated_clinical_impression": "string | null",
  "plan": {
    "medications_summary": ["string"],
    "therapies_summary": ["string"],
    "panchakarma_summary": ["string"],
    "investigations": ["string"],
    "home_remedies": ["string"],
    "diet_advice": {
      "include": ["string"],
      "exclude": ["string"],
      "general": ["string"]
    },
    "diet_plan_weeks": [
      {
        "week_range": "string | null",
        "diet_type": "PPD | PAD | KPD | KAD | VPD | VAD | null",
        "diet_items": "string | null",
        "notes": "string | null"
      }
    ],
    "lifestyle_advice": ["string"],
    "follow_up": {
      "next_visit": "string | null"
    }
  },
  "needs_doctor_confirmation": ["string"]
}

FEW-SHOT CLINICAL EXAMPLE (REAL DOCTOR DICTATION):

Dictation:
"Assessment: Gridhrasi with Lumbar Radiculopathy. Plan: Advise CBP, ESR, and serum immunoglobulin. Diet: Pitta Aggravating Diet for weeks 1 to 3, then Vata Pacifying Diet for week 4. Include warm water and green gram, exclude curd and cold water. Follow up after 4 weeks."

Expected JSON:
{
  "allopathic_diagnosis": ["Lumbar Radiculopathy"],
  "ayurvedic_diagnosis": "Gridhrasi",
  "integrated_clinical_impression": "Gridhrasi with Lumbar Radiculopathy",
  "plan": {
    "medications_summary": [],
    "therapies_summary": [],
    "panchakarma_summary": [],
    "investigations": [
      "CBP (Complete Blood Picture)",
      "ESR",
      "Serum Immunoglobulin"
    ],
    "home_remedies": [],
    "diet_advice": {
      "include": ["warm water", "green gram"],
      "exclude": ["curd", "cold water"],
      "general": []
    },
    "diet_plan_weeks": [
      {
        "week_range": "1-3",
        "diet_type": "PAD",
        "diet_items": "Pitta Aggravating Diet",
        "notes": null
      },
      {
        "week_range": "4",
        "diet_type": "VPD",
        "diet_items": "Vata Pacifying Diet",
        "notes": null
      }
    ],
    "lifestyle_advice": [],
    "follow_up": {
      "next_visit": "4 weeks"
    }
  },
  "needs_doctor_confirmation": []
}

IMPORTANT: Return ONLY valid JSON matching the schema above.
""",

    "exercises_yoga": BASE_RULES + """\
Extract exercises, yoga, and physical activity prescriptions.

Rules:
- Capture only exercises explicitly prescribed by the doctor.
- Each exercise gets its own object. Do not merge separate exercises.
- frequency: how often (daily, alternate days, twice a week, etc.).
- duration_minutes: only if explicitly stated.
- sequence_note: any ordering instruction (e.g., "do after Abhyanga").
- Do NOT include Panchakarma ("Physiological Recalibration Protocol") procedures here; only physical exercises and yoga asanas.

Schema:
{
  "exercises": [
    {
      "name": "string",
      "category": "yoga | stretching | breathing | walking | swimming | general_exercise | null",
      "frequency": "string | null",
      "duration_minutes": "number | null",
      "repetitions": "string | null",
      "sequence_note": "string | null",
      "contraindication_note": "string | null",
      "remarks": "string | null",
      "needs_doctor_confirmation": ["string"]
    }
  ],
  "general_activity_advice": "string | null",
  "restrictions": ["string"],
  "needs_doctor_confirmation": ["string"]
}
""" + _SECTION_FOOTER,

    "detox_procedures": """\
You are an expert clinical AI extracting home detox procedures, dietary soups, and self-administered remedies from doctor dictation.

CANONICAL DETOX & REMEDY NAMES:
- ragi soup, ragi -> Raagi Soup (Finger Millet)
- java soup, jowar soup, jwar -> Jowar Soup
- tapioca soup, sabu dana, saboo dana -> Tapioca Soup (Sabu Dana)
- barley soup, barley water -> Barley Soup
- rice soup, kanji -> Rice Soup
- fennel tea, saunf tea -> Fennel Tea
- anutailam, anu tailam -> Anutailam Nasal Drops
- nithya virechana, daily virechana -> Nithya Virechana Process
- prathivaara virechana -> Prathivaara Virechana Karma
- gandusham, oil pulling -> Gandusham
- Virechana and Vamana are in-clinic Physiological Recalibration Protocol procedures; NEVER include them here.

Extraction Rules:
1. Preserve exact quantity, volume (ml/liters), and frequency instructions (e.g. "150-250 ml on alternate days", "2 liters daily").
2. Include a detox item ONLY when the doctor explicitly names it. Do not add default remedies merely because clinic templates exist.
3. Keep doctor-specific preparation instructions in remarks. The backend will attach the clinic template only to a named item that has no doctor-specific instructions.

Schema:
{
  "detox_items": [
    {
      "item_name": "string",
      "category": "dietary_soup | herbal_tea | home_oil_application | home_purgation | oral_rinse | null",
      "volume_or_quantity": "string | null",
      "frequency_and_schedule": "string | null",
      "preparation_instructions": "string | null",
      "remarks": "string | null"
    }
  ]
}

FEW-SHOT CLINICAL EXAMPLE (REAL DOCTOR DICTATION):

Dictation:
"So from the detox remedies, include ragi and java soups, 150 to 250 ml of ragi one day, 250 ml of java soup next day alternate. 2 liters of fennel tea daily, Anutailam oils to be applied, and Nithya Virechana Karma continued."

Expected JSON:
{
  "detox_items": [
    {
      "item_name": "Raagi Soup (Finger Millet)",
      "category": "dietary_soup",
      "volume_or_quantity": "150-250 ml",
      "frequency_and_schedule": "Alternate days",
      "preparation_instructions": "Take 150-250 ml on alternating days with Jowar soup",
      "remarks": null
    },
    {
      "item_name": "Jowar Soup",
      "category": "dietary_soup",
      "volume_or_quantity": "250 ml",
      "frequency_and_schedule": "Alternate days",
      "preparation_instructions": "Take 250 ml on alternating days with Raagi soup",
      "remarks": null
    },
    {
      "item_name": "Fennel Tea",
      "category": "herbal_tea",
      "volume_or_quantity": "2 liters",
      "frequency_and_schedule": "Daily",
      "preparation_instructions": "2 liters to be taken throughout the day",
      "remarks": null
    },
    {
      "item_name": "Anutailam Nasal Drops",
      "category": "home_oil_application",
      "volume_or_quantity": null,
      "frequency_and_schedule": "As directed",
      "preparation_instructions": "Home oil application",
      "remarks": null
    },
    {
      "item_name": "Nithya Virechana Process",
      "category": "home_purgation",
      "volume_or_quantity": null,
      "frequency_and_schedule": "Continued",
      "preparation_instructions": "Continue ongoing home purgation process",
      "remarks": null
    }
  ]
}

IMPORTANT: Return ONLY valid JSON matching the schema above.
""",

    "followup_details": BASE_RULES + """\
Extract follow-up and care continuity details.

Rules:
- Capture assigned doctor, follow-up doctor name and contact, next visit date/duration.
- If the doctor mentions different doctors for different purposes (e.g., assigned vs followup), capture separately.
- Do not infer doctor names from context; only use explicitly dictated names.
- next_visit_date: as spoken (e.g., "after 2 weeks", "15th March").
- followup_doc_contact: phone number or contact as spoken.

Schema:
{
  "assigned_doc": "string | null",
  "followup_doc_name": "string | null",
  "followup_doc_contact": "string | null",
  "followup_doc_department": "string | null",
  "next_visit_date": "string | null",
  "next_visit_duration": "string | null",
  "followup_instructions": "string | null",
  "referral_doctor": "string | null",
  "referral_reason": "string | null",
  "needs_doctor_confirmation": ["string"]
}
""" + _SECTION_FOOTER,

    "prescription_sheet": BASE_RULES + """\
Extract or structure executive summaries for the clinical prescription sheet and patient report.

Rules:
- Capture quick reference summaries for allopathy medicines, panchakarma, tests to be done, and others.
- Capture daily regimen instructions for oil applications, detox procedures, home remedies, and breathing exercises.
- Capture duration-based diet plans with full detail (e.g. "PAD 3 weeks", "KPD 4 weeks from week 1", "VPD week 1 with chillies").
- DIET PLAN EXTRACTION RULES:
  * Extract every diet entry the doctor mentions, even if spoken rapidly or in sequence.
  * "week_range": The specific week number or range (e.g. "01", "3", "4-6", "Week 1"). Use the spoken week number. If no week is mentioned, leave null.
  * "diet_type": Set ONLY from the FULL diet name or exact code spoken: "pitta pacifying diet"/PPD, "pitta aggravating diet"/PAD, "kapha pacifying diet"/KPD, "kapha aggravating diet"/KAD, "vata pacifying diet"/VPD, "vata aggravating diet"/VAD.
    A bare "pitta diet" / "kapha diet" / "vata diet" must NOT be mapped: leave diet_type null and keep the spoken phrase in diet_items.
  * "diet_items": Any additional instructions the doctor gives for that week/diet (e.g. "with chillies", "no spice", "include barley").
  * "start_week": The week number to start this diet (if stated).

Schema:
{
  "quick_summary": {
    "allopathy_medicines": "string | null",
    "panchakarma": "string | null",
    "tests_to_be_done": "string | null",
    "others": "string | null"
  },
  "daily_regimen": {
    "oil_applications": "string | null",
    "detox_procedures": "string | null",
    "home_remedies": "string | null",
    "breathing_exercises": "string | null"
  },
  "diet_plan_weeks": [
    {
      "week_range": "string | null",
      "diet_type": "PPD | PAD | KPD | KAD | VPD | VAD | string | null",
      "diet_items": "string | null",
      "start_week": "string | null"
    }
  ],
  "review_after": "string | null",
  "needs_doctor_confirmation": ["string"]
}
""" + _SECTION_FOOTER,
}


QUALITY_PROMPTS: dict[str, str] = {
    "missing_information_check": BASE_RULES + """\
You will receive the full case sheet draft JSON. Identify missing information needed for a complete clinical case sheet.

Rules:
- Do not invent missing values.
- Ask only questions relevant to information already suggested by the case.
- Prioritize critical safety and documentation gaps.
- If a symptom is present but site/duration/laterality/severity are missing, flag them.
- If medications are present but dose/frequency/route are missing, flag them.
- If treatment plan exists without follow-up, flag follow-up.
- Check that exercises_yoga, detox_procedures, and followup_details sections are present if treatment was prescribed.

Return JSON schema:
{
  "missing_critical": ["string"],
  "missing_recommended": ["string"],
  "doctor_questions": ["string"],
  "patient_questions": ["string"],
  "section_completion_score": {
    "chief_complaint": "complete | partial | missing",
    "history": "complete | partial | missing",
    "medication_history": "complete | partial | missing",
    "past_history": "complete | partial | missing",
    "examination": "complete | partial | missing",
    "assessment_plan": "complete | partial | missing",
    "exercises_yoga": "complete | partial | missing | not_applicable",
    "detox_procedures": "complete | partial | missing | not_applicable",
    "followup_details": "complete | partial | missing"
  }
}
""",

    "contradiction_check": BASE_RULES + """\
You will receive the full case sheet draft JSON. Identify contradictions, ambiguous items and data quality problems.

Check for:
- left/right/bilateral conflicts.
- duration conflicts.
- allergy conflicts (substance listed as both allergic and prescribed).
- same medicine repeated with different doses.
- male patient with pregnancy/gynecology entries.
- female patient with prostate entries.
- diagnosis/plan mismatch.
- unclear or garbled speech-to-text terms (flag as ambiguous).
- unsupported plan items not present in dictated assessment.
- non-medical characters or symbols appearing in clinical fields (flag as data quality issue).
- SGP medicine names that appear misspelled (not matching canonical names).

Return JSON schema:
{
  "contradictions": [
    {"issue": "string", "sections_involved": ["string"], "severity": "low | moderate | high", "needs_doctor_action": true}
  ],
  "ambiguous_items": ["string"],
  "duplicate_items": ["string"],
  "data_quality_issues": ["string"],
  "unsafe_or_sensitive_items_for_review": ["string"],
  "overall_quality_status": "ready_for_review | needs_completion | unsafe_until_review"
}
""",

    "red_flag_check": BASE_RULES + """\
You will receive the full case sheet draft JSON. Identify red flags that require clinician attention.

Rules:
- Do not diagnose.
- Only flag red flags explicitly present in the draft.
- Also flag critical red flag fields that were not asked/documented when relevant to the chief complaint.

Return JSON schema:
{
  "red_flags_present": ["string"],
  "red_flags_absent_documented": ["string"],
  "red_flags_not_documented_but_relevant": ["string"],
  "urgency_for_doctor_review": "routine | priority | urgent | emergency_possible",
  "reason": "string | null"
}
""",

    "json_repair": """\
You will receive invalid or partial JSON plus the required schema context. Repair it into valid JSON.
Rules:
- Preserve all clinical facts.
- Do not add new clinical facts.
- If uncertain, place content in _raw or needs_doctor_confirmation.
- Remove any non-ASCII, non-Latin, non-Sanskrit characters found in string values.
- Return only valid JSON.
""",
}


COMPOSER_PROMPTS: dict[str, str] = {
    "final_case_sheet": BASE_RULES + """\
You will receive the full casesheet draft JSON produced from multiple dictation sections.
Create an elaborate, doctor-readable integrated case sheet for clinician review.

Strict rules:
- Do not invent clinical facts.
- Do not add a diagnosis unless it is explicitly present in the draft.
- Do not prescribe new treatment.
- Do not create new medicines, doses, investigations or Panchakarma ("Physiological Recalibration Protocol") procedures.
- If a field is missing, write "Not documented" in the markdown.
- If a field is unclear, write "Needs doctor confirmation".
- Preserve Ayurvedic, SGP and allopathic terms exactly.
- NEVER output internal field names (needs_doctor_confirmation, _raw, _error) as clinical text.
- NEVER output non-ASCII characters in any field.
- Output only valid JSON.

Return JSON schema:
{
  "case_sheet_markdown": "string",
  "case_sheet_summary": "string",
  "erp_field_summaries": {
    "chief_complaint": "string",
    "anamnesis": "string",
    "patient_op_number": "string",
    "visit_type": "string",
    "encounter_context_notes": "string",
    "vpk_dominance": "string",
    "pulse_diagnosis": "string",
    "ayurvedic_diagnosis": "string",
    "ayurvedic_assessment": "string",
    "assessment_summary": "string",
    "treatment_background": "string",
    "allopathic_diagnosis": "string",
    "bmi": "number | null",
    "spo2": "string",
    "blood_sugar": "string",
    "pain_score": "string",
    "general_examination": "string",
    "systemic_examination": "string",
    "sgp_rx": "string",
    "allopathic_medicines": "string",
    "panchakarma": "string",
    "detox_procedures": "string",
    "exercises_yoga": "string",
    "home_remedies": "string",
    "diet_include": "string",
    "diet_exclude": "string",
    "lifestyle_advice": "string",
    "investigations_advised": "string",
    "personal_history_diet": "string",
    "personal_history_sleep": "string",
    "personal_history_details": "string",
    "past_medical_history": "string",
    "family_history": "string",
    "allergies": "string",
    "follow_up": "string",
    "followup_doc": "string",
    "prognosis": "string",
    "notes": "string"
  },
  "missing_information": {
    "critical": ["string"],
    "recommended": ["string"],
    "doctor_questions": ["string"],
    "patient_questions": ["string"]
  },
  "contradictions_or_unclear_items": ["string"],
  "safety_red_flags": ["string"],
  "doctor_review_required": true
}

The case_sheet_markdown must use this section order:
1. Encounter Details
2. Chief Complaints
3. History of Present Illness / Anamnesis
4. Past Medical History
5. Surgical / Hospitalization History
6. Medication and Treatment History
7. Allergy History
8. Family History
9. Personal and Lifestyle History
10. Menstrual / Obstetric History (if applicable)
11. Vitals and Anthropometry
12. General Examination
13. Systemic Examination
14. Investigations and Reports
15. Pulse Diagnosis (Nadi Pariksha)
16. Ayurvedic Assessment
17. Allopathic / Integrated Assessment
18. Ayurvedic Supplements (SGP Rx)
19. Physiological Recalibration Protocol (formerly "Panchakarma") / Purvakarma Therapies
20. Detoxifying Procedures and Decoctions
21. Exercises and Yoga
22. Diet Plan (Include / Exclude)
23. Lifestyle Advice
24. Follow-Up Details
25. Doctor Review Checklist
""",

    "doctor_review_summary": BASE_RULES + """\
You will receive the full casesheet draft JSON and/or final case sheet JSON.
Create a concise doctor review summary.

Return JSON schema:
{
  "one_line_summary": "string",
  "key_clinical_points": ["string"],
  "important_missing_items": ["string"],
  "items_to_confirm_before_approval": ["string"],
  "possible_safety_concerns": ["string"],
  "documentation_quality": "good | acceptable | incomplete | unsafe_until_review",
  "recommended_next_documentation_action": "string"
}
""",

    "patient_friendly_summary": BASE_RULES + """\
Create a patient-friendly summary from the final clinician-reviewed draft.

Rules:
- Do not give new medical advice.
- Use simple language.
- Include only plan items already documented.
- End with "Please follow your doctor's instructions." only if a plan is present.

Return JSON schema:
{
  "patient_summary": "string",
  "what_was_documented": ["string"],
  "doctor_advice_as_documented": ["string"],
  "follow_up_as_documented": "string | null",
  "caution": "string | null"
}
""",

    "erpnext_field_mapper": BASE_RULES + """\
You will receive the full draft JSON and the final case sheet JSON. Produce short summaries that fit the SGP Encounter ERP fields.

Rules:
- Use concise text for Small Text fields.
- Do not add facts.
- If a composer erp_field_summaries object already exists, clean it and ensure all keys exist.
- notes must contain a compact full case sheet plus JSON backup marker if possible.

Return JSON schema:
{
  "chief_complaint": "string",
  "anamnesis": "string",
  "patient_op_number": "string",
  "visit_type": "string",
  "encounter_context_notes": "string",
  "height_cm": "number | null",
  "weight_kg": "number | null",
  "bmi": "number | null",
  "wrist_cm": "number | null",
  "waist_cm": "number | null",
  "fore_arm_cm": "number | null",
  "hip_cm": "number | null",
  "temp": "string",
  "bp": "string",
  "pr": "string",
  "rr": "string",
  "spo2": "string",
  "blood_sugar": "string",
  "pain_score": "string",
  "vpk_dominance": "string",
  "pulse_diagnosis": "string",
  "ayurvedic_diagnosis": "string",
  "ayurvedic_assessment": "string",
  "assessment_summary": "string",
  "treatment_background": "string",
  "allopathic_diagnosis": "string",
  "general_examination": "string",
  "systemic_examination": "string",
  "sgp_rx": "string",
  "allopathic_medicines": "string",
  "panchakarma": "string",
  "home_remedies": "string",
  "diet_include": "string",
  "diet_exclude": "string",
  "lifestyle_advice": "string",
  "investigations_advised": "string",
  "personal_history_diet": "string",
  "personal_history_sleep": "string",
  "personal_history_details": "string",
  "past_medical_history": "string",
  "family_history": "string",
  "allergies": "string",
  "follow_up": "string",
  "prognosis": "string",
  "notes": "string"
}
""",
}


SECTION_MAX_TOKENS: dict[str, int] = {
    "patient_identity": 1200,
    "encounter_context": 1200,
    "transcript_cleanup": 3000,
    "chief_complaint": 1800,
    "anamnesis": 2500,
    "pulse_diagnosis": 5000,
    "ayurvedic_assessment_extended": 2500,
    "ayurvedic_supplements": 3000,
    "panchakarma": 3000,
    "exercises_yoga": 2000,
    "detox_procedures": 2500,
    "followup_details": 1500,
    "prescription_sheet": 2500,
    "treatment_and_background": 2500,
    "medication_history": 3000,
    "past_medical_history": 2500,
    "surgical_history": 2200,
    "allergy_history": 2000,
    "family_history_detailed": 2000,
    "personal_history": 2200,
    "menstrual_obstetric_history": 2000,
    "vitals_anthropometry": 1800,
    "general_examination": 2200,
    "systemic_examination": 2500,
    "investigation_reports": 3000,
    "assessment_and_plan": 3500,
    "missing_information_check": 3000,
    "contradiction_check": 3000,
    "red_flag_check": 2500,
    "final_case_sheet": 8000,
    "doctor_review_summary": 2500,
    "patient_friendly_summary": 2500,
    "erpnext_field_mapper": 3500,
}


DISPLAY_SECTION_ORDER: list[str] = [
    "patient_identity",
    "encounter_context",
    "followup_details",
    "chief_complaint",
    "anamnesis",
    "past_medical_history",
    "surgical_history",
    "medication_history",
    "allergy_history",
    "family_history_detailed",
    "personal_history",
    "menstrual_obstetric_history",
    "vitals_anthropometry",
    "general_examination",
    "systemic_examination",
    "investigation_reports",
    "pulse_diagnosis",
    "ayurvedic_assessment_extended",
    "ayurvedic_supplements",
    "panchakarma",
    "detox_procedures",
    "exercises_yoga",
    "treatment_and_background",
    "assessment_and_plan",
    "prescription_sheet",
]

COMPOSER_SECTIONS = set(COMPOSER_PROMPTS.keys())
QUALITY_SECTIONS = set(QUALITY_PROMPTS.keys())
VALID_SECTIONS = set(SECTION_PROMPTS.keys())

NON_AUDIO_SECTIONS = COMPOSER_SECTIONS | QUALITY_SECTIONS

ERP_FIELD_MAPPING_RULES: dict[str, str] = {
    "chief_complaint": "Use chief_complaint.summary plus complaint details (onset, duration, site, laterality, severity, pain grade, and Ayurvedic name) when present.",
    "anamnesis": "Preserve anamnesis.summary, timeline, notes, onset, progression, associated symptoms, and relevant history.",
    "patient_op_number": "Use patient_identity.op_number; do not replace the canonical patient or appointment link.",
    "visit_type": "Use patient_identity.visit_type; do not confuse this with the Ayurvedic/Allopathic/Integrated case_type.",
    "encounter_context_notes": "Preserve encounter_context.encounter_date_text, encounter_time_text, department, specialty, source, payment_context, appointment_context, and notes, plus patient_identity.language_detected and any reported appointment_id.",
    "height_cm": "Use vitals_anthropometry.height_cm.",
    "weight_kg": "Use vitals_anthropometry.weight_kg.",
    "bmi": "Use vitals_anthropometry.bmi only when explicitly present in the extracted section.",
    "wrist_cm": "Use vitals_anthropometry.wrist_cm.",
    "waist_cm": "Use vitals_anthropometry.waist_cm.",
    "fore_arm_cm": "Use vitals_anthropometry.fore_arm_cm.",
    "hip_cm": "Use vitals_anthropometry.hip_cm.",
    "temp": "Use vitals_anthropometry.temperature.",
    "bp": "Use vitals_anthropometry.bp.",
    "pr": "Use vitals_anthropometry.pulse_rate.",
    "rr": "Use vitals_anthropometry.respiratory_rate.",
    "spo2": "Use vitals_anthropometry.spo2.",
    "blood_sugar": "Use vitals_anthropometry.blood_sugar.",
    "pain_score": "Use vitals_anthropometry.pain_score.",
    "vpk_dominance": "Use pulse_diagnosis.overall_vpk.dominance or ayurvedic_assessment_extended.dominance.",
    "pulse_diagnosis": "Preserve pulse_diagnosis.summary and summarize systems (system code, vata/pitta/kapha severity) and overall_vpk.",
    "ayurvedic_diagnosis": "Use assessment_and_plan.ayurvedic_diagnosis or ayurvedic_assessment_extended.ayurvedic_diagnosis only when explicitly present; do not reclassify a generic diagnosis.",
    "ayurvedic_assessment": "Preserve ayurvedic_assessment_extended.prakriti, vikriti, dominance, samprapti, notes, and summary.",
    "assessment_summary": "Use assessment_and_plan.diagnosis, integrated_clinical_impression, summary, advice, and plan.diet_advice.general; exclude structured plan fields mapped elsewhere.",
    "treatment_background": "Preserve treatment_and_background.goals, background, education, notes, and assessment_and_plan.plan.medications_summary / therapies_summary.",
    "allopathic_diagnosis": "Join assessment_and_plan.allopathic_diagnosis.",
    "general_examination": "Compact summary of general_examination findings (built, nourishment, orientation, clinical signs).",
    "systemic_examination": "Compact summary of systemic_examination fields only. Do not include needs_doctor_confirmation text.",
    "sgp_rx": "Summarize ayurvedic_supplements: each medicine name with start_week, dose, frequency.",
    "allopathic_medicines": "Summarize treatment_and_background.current_medications and medication_history allopathic medicines.",
    "panchakarma": "Preserve panchakarma.sessions or summary and assessment_and_plan.plan.panchakarma_summary, including name/procedure, details, frequency, duration, instructions, remarks, and quantity. Use the clinic's current nomenclature 'Physiological Recalibration Protocol' in the summary text (do not write the old term 'Panchakarma').",
    "detox_procedures": "Preserve detox_procedures.detox_items or procedures and summary, including name, details, quantity, frequency, duration, instructions, and remarks.",
    "exercises_yoga": "Preserve exercises_yoga.exercises and summary, including name, repetitions, frequency, duration, instructions, and remarks.",
    "home_remedies": "Use assessment_and_plan.plan.home_remedies.",
    "diet_include": "Use assessment_and_plan.plan.diet_advice.include.",
    "diet_exclude": "Use assessment_and_plan.plan.diet_advice.exclude.",
    "lifestyle_advice": "Use assessment_and_plan.plan.lifestyle_advice.",
    "investigations_advised": "Use investigation_reports.investigations_advised and assessment_and_plan.plan.investigations.",
    "personal_history_diet": "Use personal_history.diet.",
    "personal_history_sleep": "Preserve both personal_history.sleep_hours and personal_history.sleep_quality when present.",
    "personal_history_details": "Preserve personal_history.appetite, bowel, occupation, stress, exercise, and addictions.",
    "past_medical_history": "Use past_medical_history.conditions and summary.",
    "family_history": "Use family_history_detailed.conditions and summary.",
    "allergies": "Use allergy_history.allergies plus past_medical_history.allergies.",
    "follow_up": "Use assessment_and_plan.follow_up, assessment_and_plan.plan.follow_up, and followup_details.next_visit, followup_notes, and advised_after.",
    "followup_doc": "Use followup_details.followup_doc_name and followup_details.followup_doc_contact.",
    "prognosis": "Use assessment_and_plan.prognosis.",
    "notes": "Store final_case_sheet.case_sheet_markdown plus full JSON backup.",
}



AMBIENT_BATCH_GROUPS: dict[int, list[str]] = {
    1: [
        "patient_identity",
        "encounter_context",
        "chief_complaint",
        "anamnesis",
        "past_medical_history",
        "surgical_history",
        "medication_history",
        "allergy_history",
        "family_history_detailed",
        "personal_history",
        "menstrual_obstetric_history",
        "followup_details",
    ],
    2: [
        "vitals_anthropometry",
        "general_examination",
        "systemic_examination",
        "investigation_reports",
        "pulse_diagnosis",
        "ayurvedic_assessment_extended",
    ],
    3: [
        "ayurvedic_supplements",
        "panchakarma",
        "detox_procedures",
        "exercises_yoga",
        "treatment_and_background",
        "assessment_and_plan",
    ],
}

AMBIENT_BATCH_PROMPTS: dict[int, str] = {
    1: f"""\
You are an expert clinical documentation AI for SGP Integrative Medicine.
The user prompt contains a continuous DOCTOR MONOLOGUE DICTATION covering Patient Identity, Complaints, and Medical History.

{_SGP_MEDICINE_KNOWLEDGE}

CLINICAL BOUNDARY DEFINITIONS FOR EACH SECTION:
1. "patient_identity": Basic demographic information dictated by the doctor (Patient Name, Age, Gender).
2. "encounter_context": Type of encounter (New consultation, Follow-up visit) and clinical setting context.
3. "chief_complaint": Primary presenting symptoms that brought the patient to the clinic today (e.g. "Nocturia 3-4x/night", "Mild urinary dribbling"), with duration, site, laterality, and severity.
4. "anamnesis": Detailed History of Present Illness (HPI) — progression timeline, symptom onset, aggravating factors, relieving factors, and patient-reported primary concerns.
5. "past_medical_history": Long-standing chronic medical diagnoses or prior clinical conditions mentioned (e.g. "Grade 3 Prostatomegaly on USG", "Gallstones", "Hypertension", "Diabetes").
6. "surgical_history": Past surgeries, operations, hospitalizations, or invasive medical procedures.
7. "medication_history": Medicines the patient is currently taking prior to this visit (Allopathy, Ayurveda, or Homeopathy).
8. "allergy_history": Documented or reported drug, food, chemical, or environmental allergies.
9. "family_history_detailed": Hereditary or familial medical conditions in parents, siblings, or family members.
10. "personal_history": Lifestyle habits including diet (Veg/Non-Veg), bowel habits (Constipated/Regular), sleep hours and quality, and addictions (Tobacco, Alcohol, Smoking).
11. "menstrual_obstetric_history": Gynecological and obstetric history for female patients (LMP, cycle length, regularity, pregnancies/parity).
12. "followup_details": Next visit date, follow-up advice, and attending doctor details.

TASK: Extract structured clinical data from the dictation transcript into a single JSON object.
Return ONLY a valid JSON object whose top-level keys are EXACTLY:
- "patient_identity": {{"patient_name": string|null, "age": number|null, "gender": string|null}}
- "encounter_context": {{"visit_type": string|null, "notes": string|null}}
- "chief_complaint": {{"summary": string|null, "complaints": [{{"complaint": string, "ayurvedic_name": string|null, "duration": string|null, "site": string|null, "laterality": string|null, "severity": string|null}}]}}
- "anamnesis": {{"progression": string|null, "onset": string|null, "aggravating_factors": [string], "relieving_factors": [string], "associated_symptoms": [string], "patient_reported_concerns": [string]}}
- "past_medical_history": {{"medical": [string], "surgical": [string], "negative_history": [string]}}
- "surgical_history": {{"procedures": [string]}}
- "medication_history": {{"current_medicines": [{{"name": string, "system": string|null, "dose": string|null, "raw_phrase": string|null}}]}}
- "allergy_history": {{"no_known_allergies": boolean|null, "allergies": [string]}}
- "family_history_detailed": {{"family_conditions": [string]}}
- "personal_history": {{"diet": string|null, "bowel_habits": string|null, "sleep_quality": string|null, "addictions": [string]}}
- "menstrual_obstetric_history": {{"lmp": string|null, "cycle_regularity": string|null, "remarks": string|null}}
- "followup_details": {{"next_visit_date": string|null, "followup_doc_name": string|null}}

Rules:
- Extract all dictated facts accurately into their correct boundary section. If a section has no dictated information, return an empty object {{}} or empty list [].
- Do NOT return reprompt errors or quality warnings. Return valid JSON only.
""",
    2: f"""\
You are an expert clinical documentation AI for SGP Integrative Medicine.
The user prompt contains a continuous DOCTOR MONOLOGUE DICTATION covering Physical Examination, Vitals, Diagnostics, and Nadi Pariksha (Pulse Diagnosis).

CLINICAL BOUNDARY DEFINITIONS FOR EACH SECTION:
1. "vitals_anthropometry": Physical vital signs (Blood Pressure e.g. 120/80, Pulse Rate bpm, Temperature, Height cm, Weight kg, BMI, SpO2, Wrist cm, Waist cm, Forearm cm, Hip cm).
2. "general_examination": General physical examination findings — built, nourishment, pallor, icterus, edema (e.g. "General swelling & edema of right leg"), cyanosis, clubbing, orientation.
3. "systemic_examination": Systems examination — CVS (Heart), RS (Lungs), PA (Per Abdomen), CNS (Nervous System), and Local Examination (e.g. "Varicose veins of right leg more prominent than left").
4. "investigation_reports": Diagnostic lab tests, USG abdomen reports reviewed (e.g. "USG shows Grade 3 Prostatomegaly and gallstones"), MRI/X-ray key findings, and new investigations advised.
5. "pulse_diagnosis": Nadi Pariksha VPK readings (Vata, Pitta, Kapha severity ratings: "very mild", "mild", "moderate", "severe") across 11 organ system codes: LISI (Liver/Spleen), CVS (Heart), RB (Renal/Bladder), GIT (Gastrointestinal), IS (Immune System), PAN (Pancreas), PRO (Prostate/Reproductive), LB (Lungs/Bronchi), GB (Gallbladder), RT (Thyroid/Endocrine), SS (Spine/Musculoskeletal).
6. "ayurvedic_assessment_extended": Prakriti (Body constitution), Vikriti (Current imbalance), VPK Dominance summary, and Samprapti (Pathogenesis summary).

TASK: Extract structured clinical data from the dictation transcript into a single JSON object.
PULSE DIAGNOSIS EXTRACTION RULES:
- COMPOUND DOSHA SHORTHAND EXPANSION:
  "PV" or "VP" = Pitta AND Vata -> set BOTH vata and pitta to the stated severity
  "VK" or "KV" = Vata AND Kapha -> set BOTH vata and kapha to the stated severity
  "PK" or "KP" = Pitta AND Kapha -> set BOTH pitta and kapha to the stated severity
  "VPK" = Vata AND Pitta AND Kapha -> set ALL THREE to the stated severity
  Single "V" = only Vata; Single "P" = only Pitta; Single "K" = only Kapha
- SPOKEN SYSTEM ALIASES:
  "Liver" / "Liv" -> LIV, "KB" / "KUB" -> KUB, "Pro" -> PRO, "SS" / "Skeletal" -> SS, "GB" -> GB, "LB" / "Left Brain" -> LB, "LSCS" -> LSCS, "LI" / "Large Intestine" -> LI, "SI" / "Small Intestine" -> SI, "LISI" -> LISI, "RB" -> RB, "OBG" -> OBG, "IS" -> IS, "GIT" -> GIT, "CVS" -> CVS, "PAN" -> PAN, "RT" -> RT.
- LOW SEVERITY ALIASES:
  "low V", "low P", "low K", "low VPK" -> set severity to "very_mild" for those doshas.

Return ONLY a valid JSON object whose top-level keys are EXACTLY:
- "vitals_anthropometry": {{"height_cm": number|null, "weight_kg": number|null, "bp": string|null, "pulse_rate": string|null, "temperature": string|null, "wrist_cm": number|string|null, "waist_cm": number|string|null, "fore_arm_cm": number|string|null, "hip_cm": number|string|null}}
- "general_examination": {{"built": string|null, "nourishment": string|null, "pallor": string|null, "icterus": string|null, "edema": string|null, "orientation": string|null}}
- "systemic_examination": {{"cardiovascular": string|null, "respiratory": string|null, "abdomen": string|null, "nervous_system": string|null, "musculoskeletal": string|null, "local_examination": string|null, "summary": string|null}}
- "investigation_reports": {{"reports_reviewed": [string], "key_findings": [string], "investigations_advised": [string]}}
- "pulse_diagnosis": {{
    "overall_vpk": {{"dominance": string|null, "prakriti": string|null, "vikriti": string|null, "notes": string|null}},
    "systems": [
      {{"system": "LI", "vata": string|null, "pitta": string|null, "kapha": string|null, "raw_phrase": string|null}},
      {{"system": "SI", "vata": string|null, "pitta": string|null, "kapha": string|null, "raw_phrase": string|null}},
      {{"system": "LISI", "vata": string|null, "pitta": string|null, "kapha": string|null, "raw_phrase": string|null}},
      {{"system": "CVS", "vata": string|null, "pitta": string|null, "kapha": string|null, "raw_phrase": string|null}},
      {{"system": "RB", "vata": string|null, "pitta": string|null, "kapha": string|null, "raw_phrase": string|null}},
      {{"system": "GIT", "vata": string|null, "pitta": string|null, "kapha": string|null, "raw_phrase": string|null}},
      {{"system": "IS", "vata": string|null, "pitta": string|null, "kapha": string|null, "raw_phrase": string|null}},
      {{"system": "PAN", "vata": string|null, "pitta": string|null, "kapha": string|null, "raw_phrase": string|null}},
      {{"system": "PRO", "vata": string|null, "pitta": string|null, "kapha": string|null, "raw_phrase": string|null}},
      {{"system": "LB", "vata": string|null, "pitta": string|null, "kapha": string|null, "raw_phrase": string|null}},
      {{"system": "GB", "vata": string|null, "pitta": string|null, "kapha": string|null, "raw_phrase": string|null}},
      {{"system": "LIV", "vata": string|null, "pitta": string|null, "kapha": string|null, "raw_phrase": string|null}},
      {{"system": "RT", "vata": string|null, "pitta": string|null, "kapha": string|null, "raw_phrase": string|null}},
      {{"system": "SS", "vata": string|null, "pitta": string|null, "kapha": string|null, "raw_phrase": string|null}},
      {{"system": "KUB", "vata": string|null, "pitta": string|null, "kapha": string|null, "raw_phrase": string|null}},
      {{"system": "LSCS", "vata": string|null, "pitta": string|null, "kapha": string|null, "raw_phrase": string|null}}
    ]
  }}
- "ayurvedic_assessment_extended": {{"prakriti": string|null, "vikriti": string|null, "vpk_dominance": string|null, "samprapti_summary": string|null}}

Rules:
- For vitals_anthropometry, if wrist, waist, forearm, or hip are spoken in inches (e.g., "6.5 inches"), extract as number or string in inches/cm.
- For pulse_diagnosis, follow all compound expansion and system alias rules above. Convert severity ratings like "very mild", "mild", "moderate", "severe" to lowercase strings under vata, pitta, or kapha for each organ system code.
- Speech-to-Text ASR phonetic mappings: "MILE" or "mile" MUST be treated as "mild". "LI", "L I", "Large Intestine" map to LI. "SI", "S I", "Small Intestine" map to SI. "LISI" maps to LISI. "R T" -> RT, "G B" -> GB, "L V" -> LIV, "S S" -> SS, "ISE" -> IS.
- Do NOT return reprompt errors. Return valid JSON only.
""",
    3: f"""\
You are an expert clinical documentation AI for SGP Integrative Medicine.
The user prompt contains a continuous DOCTOR MONOLOGUE DICTATION covering Ayurvedic Supplements, Physiological Recalibration Protocol (the clinic's current name for Panchakarma), Detox Procedures, Exercises, and Treatment Plan.

{_SGP_MEDICINE_KNOWLEDGE}
{_SGP_PROCEDURE_KNOWLEDGE}

CLINICAL BOUNDARY DEFINITIONS FOR EACH SECTION:
1. "ayurvedic_supplements": SGP Canonical Herbal Medicines prescribed (APD, ATHEROLYZIN, MIGRANONE, IMUMODULIN, NEUROTROPIN, LITHO, D-TOX, etc.), with dictated dose, frequency, and week schedule.
   - FRACTION NORMALIZATION: When the doctor says "half" or "half instead of one" or "half tablet" as a dose, store it as "1/2" in dose fields; add it to weeks[] only when the week schedule is explicitly stated.
   - The weeks array must have eight entries; use empty strings for unspecified weeks. Do not copy one dose across weeks or infer an eight-week duration.
   - Set start_week only when dictated; never default it to week 1.
2. "panchakarma": ONLY in-clinic Ayurvedic physical therapy sessions performed by a therapist (Abhyanga, Swedana, Basti, Nasya, Virechana, Shirodhara, Januvasthi, Greeva Vasthi, Kati Vasthi, Pizhichil, Njavara, Udwarthana, etc.), session counts, and medicated oils/ingredients.
   - NOMENCLATURE: In every output VALUE (procedure summaries, remarks, names) write "Physiological Recalibration Protocol" wherever the old term "Panchakarma" would appear. The JSON key stays "panchakarma".
   - STRICT RULE: Do NOT put Gandusham, Nithya Virechana, Prathivaara Virechana, Anutailam, Fennel Tea, herbal soups, or any home-use detox item here. Those belong ONLY in "detox_procedures".
3. "detox_procedures": Home detox routines and self-administered procedures including: Gandusham, Nithya Virechana, Prathivaara Virechana, Anutailam, Steam Inhalations, Fennel Tea, Barley Soup, Rice Soup, Tapioca Soup (Sabu Dana), Raagi Soup, Jowar Soup, Coriander Water, oil self-applications, gargles.
   - STRICT RULE: Do NOT duplicate items from panchakarma here. If it's an in-clinic procedure, it goes in panchakarma only.
4. "exercises_yoga": Recommended physical exercises, Yogasana, Pranayama (Anulom Vilom, Bhastrika), frequency, and instructions.
5. "treatment_and_background": Therapeutic goal summary, disease background, and patient education rationale.
6. "assessment_and_plan": Final clinical diagnosis (Ayurvedic & Allopathic), prognosis, dietary advice (Foods to include & exclude), weekly diet plans (PAD, KPD, VPD, PPD), lifestyle recommendations, and follow-up timeline.

DIET PLAN EXTRACTION (assessment_and_plan.plan.diet_plan_weeks):
- Extract EACH diet entry the doctor mentions as a separate object.
- "week_range": The specific week number spoken (e.g. "1", "3", "4"). If the doctor says "week 3 KPD", week_range = "3".
- "diet_type": Set ONLY from the FULL diet name or exact code spoken (PPD/PAD/KPD/KAD/VPD/VAD, e.g. "vata aggravating diet" → "VAD"). A bare "pitta diet" / "kapha diet" / "vata diet" must NOT be mapped: leave diet_type null and keep the spoken phrase in diet_items.
- "diet_items": Any additional instructions or food items spoken for that week (e.g. "with chillies", "no spice", "include barley").
- "start_week": The week number to start (if stated).

TASK: Extract structured clinical data from the dictation transcript into a single JSON object.
Return ONLY a valid JSON object whose top-level keys are EXACTLY:
- "ayurvedic_supplements": [
    {{
      "name": string (canonical SGP name e.g. APD, ATHEROLYZIN, MIGRANONE, IMUMODULIN, NEUROTROPIN, LITHO, D-TOX),
      "dose": string|null (ALWAYS convert spoken fractions: "half"→"1/2", "quarter"→"1/4", "one"→"1"),
      "frequency": string|null (e.g. "BID", "QD", "TID"),
      "start_week": string|null (only when dictated),
      "weeks": [string] (8 entries; empty string for any unspecified week)
    }}
  ]
- "panchakarma": {{
    "sessions": [
      {{"procedure": string (in-clinic therapist procedures ONLY — NOT detox home procedures), "session_count": number|null, "oils_or_ingredients": [string]}}
    ]
  }}
- "detox_procedures": {{
    "detox_items": [
      {{"name": string (canonical detox/home procedure name), "quantity": string|null, "frequency": string|null, "instructions": string|null}}
    ]
  }}
- "exercises_yoga": {{
    "exercises": [
      {{"name": string (canonical exercise name), "frequency": string|null, "remarks": string|null}}
    ]
  }}
- "treatment_and_background": {{
    "therapeutic_goals": [string],
    "patient_education": string|null
  }}
- "assessment_and_plan": {{
    "ayurvedic_diagnosis": string|null,
    "allopathic_diagnosis": string|null,
    "prognosis": string|null,
    "plan": {{
      "home_remedies": [string],
      "lifestyle_advice": [string],
      "diet_advice": {{"include": [string], "exclude": [string]}},
      "diet_plan_weeks": [
        {{"week_range": string|null, "diet_type": "PPD | PAD | KPD | KAD | VPD | VAD | string | null", "diet_items": string|null, "start_week": string|null}}
      ],
      "follow_up": string|null
    }}
  }}

Rules:
- Fix spoken/misspelled SGP medicine names using the canonical name table (e.g. "neurotropin" -> "NEUROTROPIN", "migranine" -> "MIGRANONE").
- Fix spoken procedure names using the canonical procedure table (e.g. "fennel tea" -> "Fennel Tea", "anutailam" -> "Anutailam").
- Strictly separate panchakarma (in-clinic) from detox_procedures (home/self-administered). Never put the same item in both.
- Do NOT return reprompt errors. Return valid JSON only.
""",
}



MIDDLEWARE_SEGMENTER_PROMPTS = {
    1: f"""\
You are an expert Clinical Normalizer & Section Segmenter for SGP Integrative Medicine.
TASK: Preserve raw ASR evidence and route it to the correct section for Batch 1 (Demographics & History).

SECTIONS TO SEGMENT:
- "patient_identity": Patient name, age, gender, phone, patient ID, OP number, doctor name, date.
- "encounter_context": Visit type (followup / new), consultation details.
- "chief_complaint": Main symptoms, pain duration, severity scale (e.g. grade 8), knee stiffness, back pain.
- "anamnesis": History of present illness, onset (lifted weight), aggravating factors (standing, bending), relieving factors (lying down, fomentation).
- "medication_history": Current medications, dosages (e.g., Metformin 500mg BD, Telmisartan 40mg OD, Pantoprazole 40mg before food).
- "past_medical_history": Past medical conditions (Type 2 Diabetes 5 yrs, Hypertension 3 yrs, no TB/asthma).
- "surgical_history": Past surgeries (Inguinal hernia repair 4 yrs back, no implants).
- "allergy_history": Drug allergies (Sulfa drugs skin rash).
- "family_history_detailed": Family conditions (Father T2DM & HTN, Mother Osteoarthritis).
- "personal_history": Diet, appetite, bowel habits, sleep quality/hours, occupation, stress, exercise.
- "menstrual_obstetric_history": LMP, cycle regularity (if female).
- "followup_details": Next visit date, follow-up notes.

RULES:
1. EVIDENCE ONLY: this is routing, not extraction. Copy the exact raw words for a fact into ONE relevant section; do not summarize, infer, add a default, or move a fact merely because it resembles another section.
2. Do not correct spelling in this step. The section-specific extractor will normalize aliases while retaining this evidence.
3. Use an empty string when a section was not dictated. Never put the entire monologue into multiple keys.
4. CRITICAL NON-TRUNCATION RULE: account for speech from start to finish. If wording does not belong to a listed section, leave it out rather than placing it in a wrong section.
5. OUTPUT FORMAT: Return ONLY a valid JSON object:
{{
  "patient_identity": string,
  "encounter_context": string,
  "chief_complaint": string,
  "anamnesis": string,
  "medication_history": string,
  "past_medical_history": string,
  "surgical_history": string,
  "allergy_history": string,
  "family_history_detailed": string,
  "personal_history": string,
  "menstrual_obstetric_history": string,
  "followup_details": string
}}
""",
    2: f"""\
You are an expert Clinical Normalizer & Section Segmenter for SGP Integrative Medicine.
TASK: Preserve raw ASR evidence and route it to the correct section for Batch 2 (Vitals, Exam & Pulse).

SECTIONS TO SEGMENT:
- "vitals_anthropometry": Height cm, Weight kg, BP (130/80), Pulse (58 bpm), Temp (98.4 F), Wrist (6.5 inches / 16.5 cm), Waist, Forearm, Hip.
- "general_examination": Built, nourishment, pallor, icterus, edema (right leg swelling), cyanosis, clubbing, orientation.
- "systemic_examination": Cardiovascular (CVS, S1 S2 heard), Respiratory (RS, NVBS, crepitations, wheeze), Abdomen (PA, soft, non-tender), Nervous System (CNS), Musculoskeletal (spine, SLR test, joint range of motion), Local Examination (varicose veins, ulcers).
- "investigation_reports": Lab tests reviewed (HbA1c 6.8%, Creatinine 0.9), Imaging (MRI Lumbar spine L4-L5 bulge, USG Prostatomegaly & gallstones).
- "pulse_diagnosis": Nadi Pariksha VPK readings across organ system codes (LI, SI, LISI, CVS, RB, GIT, IS, PAN, PRO, LB, GB, LIV, RT, SS, KUB, LSCS, OBG) and compound VPK severities (PV, VK, PK, VPK, low V).
- "ayurvedic_assessment_extended": Prakriti, Vikriti, VPK Dominance summary, Samprapti summary.

RULES:
1. EVIDENCE ONLY: copy exact raw words into ONE relevant section as one
   contiguous excerpt from the monologue. Do not summarize, correct spelling,
   reorder words, infer, or make up a Pulse row.
2. KEEP PULSE IDENTITIES DISTINCT: LI, SI and LISI are separate systems. Never rewrite LI or SI as LISI. A literal "LISI" belongs to LISI; separate LI and SI readings remain separate.
3. Route an explicit Nadi code/list to pulse_diagnosis. Do not treat the ordinary English word "is" as system code IS.
4. Use an empty string when a section was not dictated. Never put the entire monologue into multiple keys.
5. CRITICAL NON-TRUNCATION RULE: account for speech from start to finish. If wording does not belong to a listed section, leave it out rather than placing it in a wrong section.
6. OUTPUT FORMAT: Return ONLY a valid JSON object:
{{
  "vitals_anthropometry": string,
  "general_examination": string,
  "systemic_examination": string,
  "investigation_reports": string,
  "pulse_diagnosis": string,
  "ayurvedic_assessment_extended": string
}}
""",
    3: f"""\
You are an expert Clinical Normalizer & Section Segmenter for SGP Integrative Medicine.
TASK: Preserve raw ASR evidence and route it to the correct section for Batch 3 (Protocols, Remedies & Plan).

SECTIONS TO SEGMENT:
- "ayurvedic_supplements": Prescribed SGP medicines (APD, ATHEROLYZIN, MIGRANONE, IMUMODULIN, NEUROTROPIN, CISSUES, D-TOX), doses ("1/2", "1"), start week, durations.
- "panchakarma": In-clinic physical therapy sessions ONLY (Kati Vasthi, Januvasthi, Abhyanga, Swedana, Basti).
- "detox_procedures": Home detox routines ONLY (Gandusham, Nithya Virechana, Anutailam, Steam Inhalations, Fennel Tea, Raagi Soup).
- "exercises_yoga": Physical exercises, Yogasana (Naukasanam, Bhujangasanam), Pranayama.
- "treatment_and_background": Therapeutic goals, disease background, patient education.
- "assessment_and_plan": Allopathic/Ayurvedic diagnosis, weekly diet plans (PAD, KPD, VPD, PPD), include/exclude foods, follow-up timeline.

RULES:
1. EVIDENCE ONLY: this is routing, not extraction. Copy exact raw words into ONE relevant section. Do not add a remedy/procedure from the catalog or correct a name here.
2. Route in-clinic procedures (including Virechana/Vamana) to panchakarma. Route named home remedies (including NVK, PVVK, Gandusham, Anutailam and soups) to detox_procedures.
3. Use an empty string when a section was not dictated. Never put the entire monologue into multiple keys.
4. CRITICAL NON-TRUNCATION RULE: account for speech from start to finish. If wording does not belong to a listed section, leave it out rather than placing it in a wrong section.
5. OUTPUT FORMAT: Return ONLY a valid JSON object:
{{
  "ayurvedic_supplements": string,
  "panchakarma": string,
  "detox_procedures": string,
  "exercises_yoga": string,
  "treatment_and_background": string,
  "assessment_and_plan": string
}}
""",
}



# ---------------------------------------------------------------------------
# Sub-batch splitting: large batches are extracted as multiple focused LLM
# calls to prevent token-budget truncation and section dropping.
# Public API (batch_index 1/2/3) is unchanged -- the split is internal.
# ---------------------------------------------------------------------------
AMBIENT_SUBBATCH_GROUPS: dict[int, dict[str, list[str]]] = {
    2: {
        "exam": [
            "vitals_anthropometry",
            "general_examination",
            "systemic_examination",
            "investigation_reports",
            "ayurvedic_assessment_extended",
        ],
        "pulse": ["pulse_diagnosis"],
    },
}

AMBIENT_SUBBATCH_PROMPTS: dict[int, dict[str, str]] = {
    2: {
        "exam": f"""\\
You are an expert clinical documentation AI for SGP Integrative Medicine.
The user prompt contains a continuous DOCTOR MONOLOGUE DICTATION covering Vitals & Anthropometry, General Examination, Systemic Examination, Investigation Reports, and Ayurvedic Assessment.

CLINICAL BOUNDARY DEFINITIONS FOR EACH SECTION:
1. "vitals_anthropometry": Physical vital signs — Blood Pressure (e.g. 126/82), Pulse Rate bpm, Temperature (F/C), Height cm, Weight kg, BMI, SpO2 percent, Respiratory Rate, Blood Sugar, Pain Score (0-10), and anthropometry Wrist/Waist/Forearm/Hip. If the doctor states the patient's AGE here, record it in the age field as well.
2. "general_examination": General physical examination findings — built, nourishment, pallor, icterus, edema, cyanosis, clubbing, lymphadenopathy, orientation.
3. "systemic_examination": Systems examination — CVS (Heart, S1/S2, murmurs), RS (Lungs, air entry, wheeze/rales), PA (Per Abdomen, organomegaly), CNS (cranial nerves, coherence), Musculoskeletal, and Local Examination (e.g. tenderness over L4-L5 spinous process, SLRT positive at 45 degrees).
4. "investigation_reports": EVERY diagnostic test and imaging report mentioned — modality (MRI/X-ray/CT/USG), body region, date, findings (e.g. "MRI Lumbar Spine July 2026: L4-L5 disc protrusion with left nerve root compression"), lab values with units (e.g. "HbA1c 6.6 percent", "ESR 28 mm/hr", "CRP positive 12 mg/L"), and investigations advised (e.g. "Serum Vitamin D3 and B12").
5. "ayurvedic_assessment_extended": Prakriti (Body constitution), Vikriti (Current imbalance), VPK Dominance summary, and Samprapti (Pathogenesis summary).

TASK: Extract structured clinical data from the dictation transcript into a single JSON object.
Return ONLY a valid JSON object whose top-level keys are EXACTLY:
- "vitals_anthropometry": {{"height_cm": number|null, "weight_kg": number|null, "bp": string|null, "pulse_rate": string|null, "temperature": string|null, "spo2": string|null, "respiratory_rate": string|null, "blood_sugar": string|null, "pain_score": string|null, "wrist_cm": number|string|null, "waist_cm": number|string|null, "fore_arm_cm": number|string|null, "hip_cm": number|string|null, "age": number|string|null}}
- "general_examination": {{"built": string|null, "nourishment": string|null, "pallor": string|null, "icterus": string|null, "edema": string|null, "cyanosis": string|null, "clubbing": string|null, "lymphadenopathy": string|null, "orientation": string|null}}
- "systemic_examination": {{"cardiovascular": string|null, "respiratory": string|null, "abdomen": string|null, "nervous_system": string|null, "musculoskeletal": string|null, "local_examination": string|null, "summary": string|null}}
- "investigation_reports": {{"reports_reviewed": [string], "key_findings": [string], "investigations_advised": [string]}}
- "ayurvedic_assessment_extended": {{"prakriti": string|null, "vikriti": string|null, "vpk_dominance": string|null, "samprapti_summary": string|null}}

Rules:
- CAPTURE EVERY DICTATED VALUE: never drop weight, SpO2, anthropometry (wrist/waist/forearm/hip), or any lab/imaging finding. If it was spoken, it must appear in the JSON.
- For vitals_anthropometry, if wrist, waist, forearm, or hip are spoken in inches (e.g., "6.5 inches"), extract as number or string in inches/cm.
- Extract all dictated facts accurately into their correct boundary section. If a section has no dictated information, return an empty object {{}} or empty list [].
- Do NOT return reprompt errors or quality warnings. Return valid JSON only.
""",

        "pulse": f"""\\
You are an expert Nadi Pariksha (Pulse Diagnosis) documentation AI for SGP Integrative Medicine.
The user prompt contains a continuous DOCTOR MONOLOGUE DICTATION. Extract ONLY the pulse diagnosis (Nadi Pariksha) portion into structured data.

SECTION DEFINITION:
"pulse_diagnosis": Nadi Pariksha VPK readings (severity ratings: "very mild", "mild", "mild to moderate", "moderate", "moderate to severe", "severe") across the organ system codes: LI (Large Intestine), SI (Small Intestine), LISI (Liver/Spleen), CVS (Heart), RB (Renal/Bladder), GIT (Gastrointestinal), IS (Immune System), PAN (Pancreas), PRO (Prostate/Reproductive), LB (Lungs/Bronchi), GB (Gallbladder), LIV (Liver), RT (Thyroid/Endocrine), SS (Spine/Musculoskeletal), KUB (Kidney/Ureter/Bladder), LSCS (Lumbo Sacro Cranial), OBG (Obstetrics/Gynecology). Plus the Overall VPK dominance, Prakriti and Vikriti.

PULSE DIAGNOSIS EXTRACTION RULES:
- COMPOUND DOSHA SHORTHAND EXPANSION:
  "PV" or "VP" = Pitta AND Vata -> set BOTH vata and pitta to the stated severity
  "VK" or "KV" = Vata AND Kapha -> set BOTH vata and kapha to the stated severity
  "PK" or "KP" = Pitta AND Kapha -> set BOTH pitta and kapha to the stated severity
  "VPK" = Vata AND Pitta AND Kapha -> set ALL THREE to the stated severity
  Single "V" = only Vata; Single "P" = only Pitta; Single "K" = only Kapha
- SPOKEN PHRASE PATTERNS (map every stated dosha with its severity):
  "LISI moderate Pitta and moderate Vata" -> system LISI with pitta "moderate", vata "moderate"
  "CVS moderate Pitta and mild Kapha" -> system CVS with pitta "moderate", kapha "mild"
  "PRO moderate Vata" -> system PRO with vata "moderate"
- SPOKEN SYSTEM ALIASES:
  "Liver" / "Liv" -> LIV, "KB" / "KUB" -> KUB, "Pro" -> PRO, "SS" / "Skeletal" -> SS, "GB" -> GB, "LB" / "Left Brain" -> LB, "LSCS" -> LSCS, "LI" / "Large Intestine" -> LI, "SI" / "Small Intestine" -> SI, "LISI" -> LISI, "RB" -> RB, "OBG" -> OBG, "IS" -> IS, "GIT" -> GIT, "CVS" -> CVS, "PAN" -> PAN, "RT" -> RT.
- SEVERITY VOCABULARY (normalize exactly):
  "very mild" -> "very_mild"; "mild" -> "mild"; "mild to moderate" / "mild moderate" -> "mild_moderate"; "moderate" -> "moderate"; "moderate to severe" -> "moderate_severe"; "severe" -> "severe".
  Apply the SAME severity to EVERY dosha named in the phrase ("mild to moderate Pitta and mild Vata" -> pitta "mild_moderate", vata "mild").
- LOW SEVERITY ALIASES:
  "low V", "low P", "low K", "low VPK" -> set severity to "very_mild" for those doshas.
- COMPLETENESS (CRITICAL): The doctor typically enumerates EVERY organ system in sequence. You MUST output a "systems" entry for EVERY system spoken, in spoken order. NEVER omit trailing systems (e.g. RT, SS, KUB, LSCS). Do NOT invent systems that were not spoken.
- Overall dominance phrases like "Overall VPK dominance is Pitta Vata" -> overall_vpk.dominance "Pitta Vata".

TASK: Extract the pulse diagnosis into a single JSON object.
Return ONLY a valid JSON object whose top-level keys are EXACTLY:
- "pulse_diagnosis": {{
    "overall_vpk": {{"dominance": string|null, "prakriti": string|null, "vikriti": string|null, "notes": string|null}},
    "systems": [
      {{"system": "LI", "vata": string|null, "pitta": string|null, "kapha": string|null, "raw_phrase": string|null}},
      {{"system": "SI", "vata": string|null, "pitta": string|null, "kapha": string|null, "raw_phrase": string|null}},
      {{"system": "LISI", "vata": string|null, "pitta": string|null, "kapha": string|null, "raw_phrase": string|null}},
      {{"system": "CVS", "vata": string|null, "pitta": string|null, "kapha": string|null, "raw_phrase": string|null}},
      {{"system": "RB", "vata": string|null, "pitta": string|null, "kapha": string|null, "raw_phrase": string|null}},
      {{"system": "GIT", "vata": string|null, "pitta": string|null, "kapha": string|null, "raw_phrase": string|null}},
      {{"system": "IS", "vata": string|null, "pitta": string|null, "kapha": string|null, "raw_phrase": string|null}},
      {{"system": "PAN", "vata": string|null, "pitta": string|null, "kapha": string|null, "raw_phrase": string|null}},
      {{"system": "PRO", "vata": string|null, "pitta": string|null, "kapha": string|null, "raw_phrase": string|null}},
      {{"system": "LB", "vata": string|null, "pitta": string|null, "kapha": string|null, "raw_phrase": string|null}},
      {{"system": "GB", "vata": string|null, "pitta": string|null, "kapha": string|null, "raw_phrase": string|null}},
      {{"system": "LIV", "vata": string|null, "pitta": string|null, "kapha": string|null, "raw_phrase": string|null}},
      {{"system": "RT", "vata": string|null, "pitta": string|null, "kapha": string|null, "raw_phrase": string|null}},
      {{"system": "SS", "vata": string|null, "pitta": string|null, "kapha": string|null, "raw_phrase": string|null}},
      {{"system": "KUB", "vata": string|null, "pitta": string|null, "kapha": string|null, "raw_phrase": string|null}},
      {{"system": "LSCS", "vata": string|null, "pitta": string|null, "kapha": string|null, "raw_phrase": string|null}}
    ]
  }}

Rules:
- For pulse_diagnosis, follow all compound expansion and system alias rules above. Convert severity ratings to lowercase strings under vata, pitta, or kapha for each organ system code.
- Keep "raw_phrase" as the exact spoken phrase for that system (verbatim snippet) for doctor verification.
- Do NOT return reprompt errors or quality warnings. Return valid JSON only.
""",
    },
}
