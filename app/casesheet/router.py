import difflib

import hashlib
import json
import logging
import re
import time
import uuid
from copy import deepcopy
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Literal, Optional, TypedDict

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Query, UploadFile
from pydantic import BaseModel
from sqlalchemy import or_, select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.database import get_db
from app.config.settings import settings
from app.casesheet.models import (
    CasesheetSession,
    CasesheetDraft,
    CasesheetTranscriptRevision,
    SessionStatus,
)
from app.casesheet.lexicon import correct_transcript
from app.casesheet.transcription import transcribe_audio, transcribe_audio_detailed
from app.casesheet.claude_service import (
    CONSULTATION_SECTIONS,
    claude_casesheet_service,
)
from app.casesheet.llm_service import llm_service
from app.casesheet.evaluation_capture import (
    begin_llm_trace,
    end_llm_trace,
    evaluation_capture,
)
from app.casesheet.prompts import (
    VALID_SECTIONS,
    WHISPER_INITIAL_PROMPTS,
    WHISPER_AMBIENT_PROMPT,
    WHISPER_BATCH_PROMPTS,
    AMBIENT_BATCH_GROUPS,
)
from app.casesheet.clinical_intelligence import (
    merge_section_data,
    apply_nomenclature_to_section,
    apply_protocol_boundaries,
    normalize_pulse_diagnosis,
    salvage_cross_section_fields,
)
from app.erp_bridge.service import erp_bridge_service
from app.events.logger import event_logger, EventType

router = APIRouter()
logger = logging.getLogger(__name__)



class StartSessionRequest(BaseModel):
    mobile:             str
    doctor_id:          str
    skip_payment_check: bool = False

class StartSessionResponse(BaseModel):
    session_id:       str
    patient_id:       str
    doctor_id:        str
    appointment_id:   Optional[str]
    status:           str
    payment_verified: bool
    payment_entry:    Optional[str]
    paid_amount:      Optional[float]


class SessionListItem(BaseModel):
    session_id:       str
    patient_id:       str
    doctor_id:        str
    appointment_id:   Optional[str]
    status:           str
    erp_encounter_id: Optional[str]
    created_at:       str
    model_config = {"from_attributes": True}


class PendingSessionItem(BaseModel):
    session_id:              str
    patient_id:              str
    patient_name:            Optional[str]
    doctor_id:               str
    status:                  str
    workflow:                Optional[str] = None
    processing_stage:        Optional[str] = None
    last_error:              Optional[str]
    completed_sections_count: int
    total_sections:          int
    created_at:              str
    updated_at:              str


class DraftPatchRequest(BaseModel):
    updates: Dict[str, Any]


class RetranscribeRequest(BaseModel):
    transcript: str


class TranscriptEditRequest(BaseModel):
    expected_revision: int
    edited_transcript: str


class SubmitTranscriptRequest(BaseModel):
    expected_revision: int


class ConsultationReviewRequest(BaseModel):
    expected_draft_revision: int
    reviewed_sections: List[str]


class FinalizeResponse(BaseModel):
    session_id:         str
    erp_encounter_id:   Optional[str]
    appointment_closed: bool
    payment_linked:     bool
    status:             str
    message:            str


class SGPEncounterPulseRow(TypedDict):
    system: str
    vata: str
    pitta: str
    kapha: str


SGPDietType = Literal["VPD", "VAD", "PPD", "PAD", "KPD", "KAD"]


class SGPEncounterDietWeek(TypedDict):
    week_range: str
    diet_type: SGPDietType
    diet_items: str
    notes: str


ERP_CASE_TYPE_OPTIONS = ("Ayurvedic", "Allopathic", "Integrated")
ERP_ENCOUNTER_NAMING_SERIES = "SGP-ENC-.YYYY.-.#####"
ERP_DIET_TYPE_OPTIONS: tuple[SGPDietType, ...] = (
    "VPD",
    "VAD",
    "PPD",
    "PAD",
    "KPD",
    "KAD",
)
ERP_DIET_TYPE_ALIASES: Dict[str, SGPDietType] = {
    **{diet_type.casefold(): diet_type for diet_type in ERP_DIET_TYPE_OPTIONS},
    "vata pacifying diet": "VPD",
    "vata aggravating diet": "VAD",
    "pitta pacifying diet": "PPD",
    "pitta aggravating diet": "PAD",
    "kapha pacifying diet": "KPD",
    "kapha aggravating diet": "KAD",
}
ERP_BLOOD_GROUP_LABELS = {
    "A+": "A Positive",
    "A-": "A Negative",
    "AB+": "AB Positive",
    "AB-": "AB Negative",
    "B+": "B Positive",
    "B-": "B Negative",
    "O+": "O Positive",
    "O-": "O Negative",
}


class SGPEncounterSupplement(TypedDict):
    supplement_name: str
    quantity_mg: str
    start_week: str
    w1: str
    w2: str
    w3: str
    w4: str
    w5: str
    w6: str
    w7: str
    w8: str
    frequency: str
    dose: str
    timing: str
    duration: str
    department: str
    indication: str
    instructions: str
    remarks_instructions: str


class CasesheetEncounterPayload(TypedDict):
    patient: str
    patient_name: Optional[str]
    age: Optional[str]
    gender: Optional[str]
    mobile: Optional[str]
    blood_group: Optional[str]
    patient_op_number: str
    visit_type: str
    encounter_context_notes: str
    doctor: str
    appointment: Optional[str]
    lead: Optional[str]
    naming_series: str
    encounter_date: str
    status: str
    case_type: str
    consent_verified: int
    chief_complaint: Optional[str]
    anamnesis: Optional[str]
    height_cm: Optional[float]
    weight_kg: Optional[float]
    bmi: Optional[float]
    wrist_cm: Optional[float]
    waist_cm: Optional[float]
    fore_arm_cm: Optional[float]
    hip_cm: Optional[float]
    temp: str
    bp: str
    pr: str
    rr: str
    spo2: str
    blood_sugar: str
    pain_score: str
    vpk_dominance: str
    pulse_diagnosis: str
    ayurvedic_diagnosis: str
    ayurvedic_assessment: str
    assessment_summary: str
    treatment_background: str
    allopathic_diagnosis: str
    review_of_systems: str
    general_examination: str
    systemic_examination: str
    sgp_pulse_table: List[SGPEncounterPulseRow]
    sgp_diet_weeks: List[SGPEncounterDietWeek]
    sgp_supplements_table: List[SGPEncounterSupplement]
    sgp_rx: str
    allopathic_medicines: str
    home_remedies: Optional[str]
    diet_include: str
    diet_exclude: str
    lifestyle_advice: str
    investigations_advised: str
    personal_history_diet: str
    personal_history_sleep: str
    personal_history_details: str
    past_medical_history: str
    family_history: str
    allergies: str
    follow_up: str
    review_after: str
    prognosis: str
    notes: str
    medication_history: str
    surgical_history: str
    menstrual_obstetric_history: str
    investigation_reports: str
    panchakarma: Optional[str]
    detox_procedures: Optional[str]
    oil_applications: Optional[str]
    breathing_exercises: Optional[str]
    exercises_yoga: str
    rx_quick_summary: Optional[str]
    rx_daily_regimen: Optional[str]
    followup_doc: Optional[str]
    vitals_notes: str
    department: str
    specialty: str
    payment_context: str
    appointment_context: str
    doctor_confirmation_pending: str



@router.get("/", response_model=List[SessionListItem])
async def list_sessions(
    doctor_id:  Optional[str] = Query(None),
    patient_id: Optional[str] = Query(None),
    status:     Optional[str] = Query(None),
    limit:      int           = Query(50, le=200),
    db: AsyncSession = Depends(get_db),
):
    query = select(CasesheetSession).order_by(desc(CasesheetSession.created_at)).limit(limit)
    if doctor_id:
        query = query.where(CasesheetSession.doctor_id == doctor_id)
    if patient_id:
        query = query.where(CasesheetSession.patient_id == patient_id)
    if status:
        query = query.where(CasesheetSession.status == status)
    result = await db.execute(query)
    sessions = result.scalars().all()
    return [
        SessionListItem(
            session_id=s.id,
            patient_id=s.patient_id,
            doctor_id=s.doctor_id,
            appointment_id=s.appointment_id,
            status=s.status,
            erp_encounter_id=s.erp_encounter_id,
            created_at=s.created_at.isoformat(),
        )
        for s in sessions
    ]


class ClarificationAnswerRequest(BaseModel):
    answer: str


class ClarificationApplyRequest(BaseModel):
    answer: str
    updates: Dict[str, Any]


_ALLOWED_DIET_TYPES = {"PPD", "PAD", "KPD", "KAD", "VPD", "VAD"}


def _build_clarifications(model_items: Any, raw_sections: Dict[str, Any], revision: int) -> List[Dict[str, Any]]:
    """Merge Claude's structured questions with legacy free-text doubts."""
    now = datetime.now(timezone.utc).isoformat()
    items: List[Dict[str, Any]] = []
    seen: set = set()

    def add(section: str, field_path: Optional[str], question: str, **extra: Any) -> None:
        key = (section, field_path, question.strip().lower())
        if key in seen:
            return
        seen.add(key)
        items.append({
            "id": uuid.uuid4().hex[:12],
            "section": section,
            "field_path": field_path,
            "question": question.strip(),
            "spoken_phrase": extra.get("spoken_phrase"),
            "options": extra.get("options") or [],
            "status": "open",
            "draft_revision": revision,
            "created_at": now,
        })

    for entry in model_items if isinstance(model_items, list) else []:
        add(entry["section"], entry.get("field_path"), entry["question"],
            spoken_phrase=entry.get("spoken_phrase"), options=entry.get("options"))
    for section, data in (raw_sections or {}).items():
        notes = data.get("needs_doctor_confirmation") if isinstance(data, dict) else None
        if isinstance(notes, list):
            for note in notes:
                if isinstance(note, str) and note.strip():
                    add(section, None, note[:400])
    return items[:60]


def _clarification_scope(item: Dict[str, Any]) -> str:
    return item.get("field_path") or item["section"]


async def _load_draft_for_clarification(db: AsyncSession, session_id: str, *, lock: bool):
    session = await _get_session(db, session_id)
    if session.status in (SessionStatus.FINALIZING, SessionStatus.FINALIZED):
        raise HTTPException(status_code=409, detail="Session is finalized")
    query = select(CasesheetDraft).where(CasesheetDraft.session_id == session_id)
    if lock:
        query = query.with_for_update()
    draft_row = (await db.execute(query)).scalar_one_or_none()
    if not draft_row:
        raise HTTPException(status_code=404, detail="Draft not found")
    return draft_row


def _find_clarification(draft: Dict[str, Any], clarification_id: str) -> Dict[str, Any]:
    for item in draft.get("_clarifications") or []:
        if isinstance(item, dict) and item.get("id") == clarification_id:
            return item
    raise HTTPException(status_code=404, detail="Clarification not found")


class SectionDictationRequest(BaseModel):
    text: str


class SectionDictationApply(BaseModel):
    text: str
    section_data: Dict[str, Any]
    clarifications: List[Dict[str, Any]] = []


async def _transcribe_short_upload(audio: UploadFile, limit_mb: int) -> Dict[str, Any]:
    """Transcribe a brief spoken clip; nothing is applied by this."""
    limit = limit_mb * 1024 * 1024
    contents = await audio.read(limit + 1)
    if not contents:
        raise HTTPException(status_code=400, detail="Audio must not be empty")
    if len(contents) > limit:
        raise HTTPException(status_code=413, detail=f"Audio exceeds {limit_mb} MB")
    try:
        # Clips under ~3 MB skip the queue behind long consultation jobs.
        text = await transcribe_audio(
            contents, initial_prompt=WHISPER_AMBIENT_PROMPT, short=len(contents) < 3 * 1024 * 1024
        )
    except ValueError:
        raise HTTPException(status_code=422, detail="No speech was detected. Please try again.")
    result = correct_transcript(text) if settings.CASE_LEXICON_CORRECTION else None
    return {
        "text": result.text if result else text,
        "raw_text": text,
        "corrections": result.corrections if result else [],
    }


def _require_valid_section(section: str) -> None:
    if section not in CONSULTATION_SECTIONS:
        raise HTTPException(status_code=400, detail=f"Invalid section '{section}'")


@router.post("/{session_id}/sections/{section}/transcribe")
async def transcribe_section_dictation(
    session_id: str,
    section: str,
    audio: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    """Speech to text for a per-section dictation (applies nothing)."""
    _require_valid_section(section)
    await _get_session(db, session_id)
    return await _transcribe_short_upload(audio, 25)


@router.post("/{session_id}/sections/{section}/map-preview")
async def preview_section_dictation(
    session_id: str,
    section: str,
    req: SectionDictationRequest,
    db: AsyncSession = Depends(get_db),
):
    """Map a dictation to ONE section with that section's own prompt, merged
    into what is already there. Returns the result for confirmation."""
    from app.casesheet.clinical_intelligence import merge_section_data

    _require_valid_section(section)
    text = req.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Dictation must not be empty")
    if len(text) > 20_000:
        raise HTTPException(status_code=413, detail="Dictation is too long")
    if not settings.CASE_CLAUDE_ENABLED:
        raise HTTPException(status_code=503, detail="Claude extraction is disabled")

    draft_row = await _load_draft_for_clarification(db, session_id, lock=False)
    draft = dict(draft_row.draft or {})
    existing = draft.get(section)
    try:
        result = await claude_casesheet_service.extract_single_section(
            section=section, dictation=text, existing_section=existing,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception:
        logger.exception("Section dictation mapping failed: session=%s section=%s", session_id, section)
        raise HTTPException(status_code=502, detail="Could not map the dictation. Please try again.")

    added = _finalize_section_output(section, result["section_data"], text)
    nothing_found = not _has_clinical_content(added)
    if isinstance(existing, (dict, list)) and existing:
        proposed = merge_section_data(existing, added) if isinstance(added, (dict, list)) else existing
    else:
        proposed = added
    return {
        "section": section,
        "text": text,
        "current": existing,
        "added": added,
        "proposed": proposed,
        "clarifications": result["clarifications"],
        "nothing_found": nothing_found,
    }


@router.post("/{session_id}/sections/{section}/apply-dictation")
async def apply_section_dictation(
    session_id: str,
    section: str,
    req: SectionDictationApply,
    db: AsyncSession = Depends(get_db),
):
    """Save the confirmed merge, log the dictation, and queue any new questions."""
    _require_valid_section(section)
    draft_row = await _load_draft_for_clarification(db, session_id, lock=False)
    draft = dict(draft_row.draft or {})
    now = datetime.now(timezone.utc).isoformat()
    log = list(draft.get("_dictation_log") or [])
    log.append({"section": section, "text": req.text.strip()[:20_000], "at": now})
    clarifications = list(draft.get("_clarifications") or []) + _build_clarifications(
        [c for c in req.clarifications if isinstance(c, dict) and c.get("section") == section
         and str(c.get("question") or "").strip()],
        {}, _draft_revision(draft) + 1,
    )
    return await patch_draft(
        session_id,
        DraftPatchRequest(updates={
            section: req.section_data,
            "_dictation_log": log[-100:],
            "_clarifications": clarifications[:100],
        }),
        db,
    )


@router.get("/schema")
async def get_casesheet_schema():
    """Section order and field-type descriptors so the app can render forms."""
    from app.casesheet.clinical_intelligence import SECTION_SCHEMA

    def normalize(value: Any) -> Any:
        if isinstance(value, dict):
            return {k: normalize(v) for k, v in value.items()}
        if isinstance(value, (set, frozenset)):
            return sorted(normalize(v) for v in value)
        if isinstance(value, (list, tuple)):
            return [normalize(v) for v in value]
        return value

    return {
        "sections": [
            {
                "key": section,
                "label": section.replace("_", " ").title(),
                "schema": normalize(SECTION_SCHEMA.get(section, {})),
            }
            for section in CONSULTATION_SECTIONS
        ],
        "diet_types": sorted(_ALLOWED_DIET_TYPES),
    }


@router.get("/{session_id}/clarifications")
async def list_clarifications(session_id: str, db: AsyncSession = Depends(get_db)):
    session = await _get_session(db, session_id)
    draft = session.draft.draft if session.draft else {}
    items = [i for i in (draft or {}).get("_clarifications") or [] if isinstance(i, dict)]
    return {
        "session_id": session_id,
        "open": [i for i in items if i.get("status") == "open"],
        "resolved": [i for i in items if i.get("status") != "open"],
    }


@router.post("/{session_id}/clarifications/transcribe-answer")
async def transcribe_clarification_answer(
    session_id: str,
    audio: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    """Transcribe a short spoken answer; nothing is applied until confirmed."""
    await _get_session(db, session_id)
    return await _transcribe_short_upload(audio, 10)


@router.post("/{session_id}/clarifications/{clarification_id}/preview")
async def preview_clarification(
    session_id: str,
    clarification_id: str,
    req: ClarificationAnswerRequest,
    db: AsyncSession = Depends(get_db),
):
    """Ask Claude what the answer changes, restricted to this question's field."""
    draft_row = await _load_draft_for_clarification(db, session_id, lock=False)
    draft = dict(draft_row.draft or {})
    item = _find_clarification(draft, clarification_id)
    if item.get("status") != "open":
        raise HTTPException(status_code=409, detail="Clarification is already closed")
    answer = req.answer.strip()
    if not answer:
        raise HTTPException(status_code=400, detail="Answer must not be empty")
    if len(answer) > 2000:
        raise HTTPException(status_code=413, detail="Answer is too long")

    scope = _clarification_scope(item)
    transcript_res = await db.execute(
        select(CasesheetTranscriptRevision)
        .where(CasesheetTranscriptRevision.session_id == session_id)
        .order_by(desc(CasesheetTranscriptRevision.revision))
        .limit(1)
    )
    latest = transcript_res.scalar_one_or_none()
    transcript = latest.edited_transcript if latest else (
        (draft.get("_raw_transcripts") or {}).get("consultation", "")
    )
    try:
        resolution = await claude_casesheet_service.resolve_clarification(
            question=item["question"],
            spoken_phrase=item.get("spoken_phrase"),
            scope=scope,
            section_json=draft.get(item["section"]),
            transcript=transcript,
            answer=answer,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception:
        logger.exception("Clarification preview failed: session=%s", session_id)
        raise HTTPException(status_code=502, detail="Could not interpret the answer. Please try again.")

    current_values = {
        path: _draft_value_at_path(draft, path)[1] for path in resolution["updates"]
    }
    return {
        "clarification_id": clarification_id,
        "proposed_updates": resolution["updates"],
        "current_values": current_values,
        "summary": resolution["summary"],
        "needs_more_info": resolution["needs_more_info"],
    }


@router.post("/{session_id}/clarifications/{clarification_id}/apply")
async def apply_clarification(
    session_id: str,
    clarification_id: str,
    req: ClarificationApplyRequest,
    db: AsyncSession = Depends(get_db),
):
    """Apply the confirmed update(s) and close the question, atomically."""
    draft_row = await _load_draft_for_clarification(db, session_id, lock=False)
    draft = dict(draft_row.draft or {})
    item = _find_clarification(draft, clarification_id)
    if item.get("status") != "open":
        raise HTTPException(status_code=409, detail="Clarification is already closed")
    if not req.updates:
        raise HTTPException(status_code=400, detail="No updates supplied")
    scope = _clarification_scope(item)
    for path, value in req.updates.items():
        if path != scope and not path.startswith(scope + "."):
            raise HTTPException(status_code=400, detail=f"Update '{path}' is outside this question's scope")
        if path.endswith(".diet_type") and value is not None and value not in _ALLOWED_DIET_TYPES:
            raise HTTPException(
                status_code=400,
                detail=f"diet_type must be one of {sorted(_ALLOWED_DIET_TYPES)}",
            )
    now = datetime.now(timezone.utc).isoformat()
    updated_items = [
        {**i, "status": "resolved", "answer": req.answer.strip()[:2000], "resolved_at": now}
        if isinstance(i, dict) and i.get("id") == clarification_id else i
        for i in draft.get("_clarifications") or []
    ]
    return await patch_draft(
        session_id,
        DraftPatchRequest(updates={**req.updates, "_clarifications": updated_items}),
        db,
    )


@router.post("/{session_id}/clarifications/{clarification_id}/dismiss")
async def dismiss_clarification(
    session_id: str,
    clarification_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Doctor accepts the case sheet as is; the question is closed."""
    draft_row = await _load_draft_for_clarification(db, session_id, lock=True)
    draft = dict(draft_row.draft or {})
    _find_clarification(draft, clarification_id)
    now = datetime.now(timezone.utc).isoformat()
    draft["_clarifications"] = [
        {**i, "status": "dismissed", "resolved_at": now}
        if isinstance(i, dict) and i.get("id") == clarification_id else i
        for i in draft.get("_clarifications") or []
    ]
    draft_row.draft = draft
    await db.commit()
    return {"status": "dismissed", "clarification_id": clarification_id}


@router.get("/practitioners")
async def list_practitioners(db: AsyncSession = Depends(get_db)):
    practitioners: List[Dict[str, Any]] = []
    seen_ids = set()

    try:
        erp_list = await erp_bridge_service.get_practitioners()
        for doc in erp_list:
            if isinstance(doc, dict):
                p_id = str(doc.get("name") or "").strip()
                p_name = str(doc.get("practitioner_name") or doc.get("title") or p_id).strip()

                if p_id and p_id not in seen_ids:
                    seen_ids.add(p_id)
                    practitioners.append({
                        "id": p_id,
                        "name": p_name,
                        "department": doc.get("department") or "",
                        "designation": doc.get("designation") or "",
                    })
    except Exception as err:
        logger.warning(f"Error fetching ERPNext practitioners: {err}")

    if not practitioners:
        try:
            result = await db.execute(select(CasesheetSession.doctor_id).distinct())
            local_ids = result.scalars().all()
            for doc_id in local_ids:
                doc_id_str = str(doc_id or "").strip()
                if not doc_id_str or doc_id_str in seen_ids:
                    continue
                is_junk = (
                    doc_id_str.isdigit()
                    or len(doc_id_str) < 4
                    or doc_id_str.lower() in {"snnnds", "usuueueu", "ir8r84", "4748", "63773", "8483", "doc"}
                )
                if not is_junk:
                    seen_ids.add(doc_id_str)
                    practitioners.append({
                        "id": doc_id_str,
                        "name": doc_id_str,
                        "department": "",
                        "designation": "Practitioner",
                    })
        except Exception as err:
            logger.warning(f"Error querying local doctor_ids: {err}")

    return practitioners


@router.get("/pending", response_model=List[PendingSessionItem])
async def list_pending_sessions(
    doctor_id: str = Query(..., description="Practitioner ID to fetch unsubmitted drafts for"),
    db: AsyncSession = Depends(get_db),
):
    query = (
        select(CasesheetSession)
        .where(CasesheetSession.doctor_id == doctor_id)
        .where(or_(
            CasesheetSession.status == SessionStatus.ACTIVE,
            CasesheetSession.status == SessionStatus.PAUSED,
            CasesheetSession.status == SessionStatus.PROCESSING,
            CasesheetSession.status == SessionStatus.TRANSCRIPT_REVIEW,
            CasesheetSession.status == SessionStatus.SECTION_REVIEW,
            CasesheetSession.status == SessionStatus.FAILED,
        ))
        .order_by(desc(CasesheetSession.updated_at))
        .limit(100)
    )
    result = await db.execute(query)
    sessions = result.scalars().all()

    total_sections = len(VALID_SECTIONS)
    items: List[PendingSessionItem] = []
    for s in sessions:
        progress = (
            s.processing_progress
            if isinstance(s.processing_progress, dict)
            else {}
        )
        workflow = progress.get("workflow")
        if workflow is None and any(key.startswith("batch_") for key in progress):
            workflow = "batch"
        draft_data = {}
        if s.draft:
            draft_data = s.draft.draft or {}
        filled = sum(
            1 for k, v in draft_data.items()
            if k in VALID_SECTIONS
            and isinstance(v, dict)
            and not v.get("_error")
            and (
                v.get("status") == "completed"
                or (
                    "status" not in v
                    and any(
                        val is not None and val != "" and val != [] and val != {}
                        for val in v.values()
                    )
                )
            )
        )
        items.append(PendingSessionItem(
            session_id=s.id,
            patient_id=s.patient_id,
            patient_name=s.patient_name,
            doctor_id=s.doctor_id,
            status=s.status,
            workflow=workflow,
            processing_stage=progress.get("stage"),
            last_error=s.last_error,
            completed_sections_count=filled,
            total_sections=total_sections,
            created_at=s.created_at.isoformat(),
            updated_at=s.updated_at.isoformat(),
        ))

    return items


@router.get("/patient-lookup")
async def lookup_patient(mobile: str):
    patient = await erp_bridge_service.get_patient_by_mobile(mobile)
    if not patient:
        raise HTTPException(status_code=404, detail="No patient found with this mobile number.")
    return patient


@router.post("/start", response_model=StartSessionResponse, status_code=201)
async def start_session(
    req: StartSessionRequest,
    db: AsyncSession = Depends(get_db),
):
    doctor_id        = req.doctor_id
    payment_verified = False
    payment_entry_id = None
    paid_amount      = None

    patient = await erp_bridge_service.get_patient_by_mobile(req.mobile)
    if not patient:
        raise HTTPException(
            status_code=404,
            detail=f"No patient found with mobile {req.mobile}."
        )
    patient_id   = patient.get("name")
    patient_name = patient.get("patient_name")
    logger.info(f"Patient found: {patient_id} ({patient_name})")

    if not doctor_id:
        raise HTTPException(status_code=400, detail="doctor_id is required.")

    if not req.skip_payment_check:
        payment = await erp_bridge_service.get_payment_for_patient(patient_id)
        if not payment:
            logger.warning(f"No payment found for {patient_id} — allowing free consultation")
            payment_verified = False
        else:
            payment_verified = True
            payment_entry_id = payment.get("name")
            paid_amount      = payment.get("paid_amount")
            await event_logger.log(
                entity_type="casesheet",
                entity_id=patient_id,
                event_type=EventType.PAYMENT_VERIFIED,
                payload={"patient_id": patient_id, "payment_entry": payment_entry_id, "paid_amount": paid_amount},
                triggered_by="api",
            )
            logger.info(f"Payment verified: {payment_entry_id} amount={paid_amount}")
    else:
        payment_verified = True

    session = CasesheetSession(
        id=str(uuid.uuid4()),
        patient_id=patient_id,
        patient_name=patient_name,
        doctor_id=doctor_id,
        appointment_id=None,
        lead_id=patient.get("custom_sgp_lead"),
        status=SessionStatus.ACTIVE,
    )
    draft = CasesheetDraft(session_id=session.id, draft={})
    db.add(session)
    db.add(draft)
    await db.commit()

    await event_logger.log(
        entity_type="casesheet",
        entity_id=session.id,
        event_type=EventType.CASESHEET_STARTED,
        payload={"patient_id": patient_id, "doctor_id": doctor_id, "payment_verified": payment_verified},
        triggered_by="api",
    )
    logger.info(f"Session {session.id} started | patient={patient_id} | doctor={doctor_id}")

    return StartSessionResponse(
        session_id=session.id,
        patient_id=session.patient_id,
        doctor_id=session.doctor_id,
        appointment_id=session.appointment_id,
        lead_id=session.lead_id,
        status=session.status,
        payment_verified=payment_verified,
        payment_entry=payment_entry_id,
        paid_amount=paid_amount,
    )


@router.post("/{session_id}/audio", status_code=202)
async def upload_audio(
    session_id: str,
):
    """Retired: clinical recording is deliberately batch-only."""
    raise HTTPException(
        status_code=410,
        detail=(
            "Section-level audio is retired. Record the relevant Batch 1, 2, "
            "or 3 dictation through /process-batch-audio, then use Edit for "
            "a doctor correction."
        ),
    )


@router.post("/{session_id}/process-full-audio", status_code=202)
async def process_full_consultation_audio(
    session_id: str,
):
    """Retired: a full monologue must not be fanned out into all batches."""
    raise HTTPException(
        status_code=410,
        detail=(
            "Full-consultation audio is retired. Submit one of the three "
            "purpose-specific recordings through /process-batch-audio."
        ),
    )


def _parse_segment_metadata(audio_segments: List[UploadFile], segment_metadata: str) -> List[dict]:
    """Validate and clean the per-segment metadata sent with consultation audio."""
    if not audio_segments:
        raise HTTPException(status_code=400, detail="At least one audio segment is required")
    if len(audio_segments) > 100:
        raise HTTPException(status_code=400, detail="A consultation may contain at most 100 audio segments")
    try:
        if len(segment_metadata) > 16_384:
            raise HTTPException(status_code=413, detail="segment_metadata is too large")
        metadata = json.loads(segment_metadata)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail="segment_metadata must be valid JSON") from exc
    if not isinstance(metadata, list) or (metadata and len(metadata) != len(audio_segments)):
        raise HTTPException(
            status_code=400,
            detail="segment_metadata must be a list matching the uploaded audio segments",
        )
    if metadata and any(not isinstance(item, dict) for item in metadata):
        raise HTTPException(status_code=400, detail="Each segment metadata item must be an object")

    def _clean(item: dict) -> dict:
        cleaned = {
            key: value
            for key, value in item.items()
            if key in {"duration_ms", "started_at_ms", "ended_at_ms"}
            and isinstance(value, (int, float))
            and 0 <= value <= 24 * 60 * 60 * 1000
        }
        # Optional doctor-tapped section marker (a soft hint for mapping).
        if item.get("section") in CONSULTATION_SECTIONS:
            cleaned["section"] = item["section"]
        return cleaned

    return [_clean(item) for item in (metadata or [{} for _ in audio_segments])]


async def _read_segment_bytes(audio_segments: List[UploadFile]) -> tuple[List[bytes], int]:
    """Read uploads with a hard total-size cap."""
    max_bytes = max(1, settings.CASE_AUDIO_MAX_MB) * 1024 * 1024
    audio_parts: List[bytes] = []
    total_bytes = 0
    for upload in audio_segments:
        contents = await upload.read(max_bytes - total_bytes + 1)
        total_bytes += len(contents)
        if total_bytes > max_bytes:
            raise HTTPException(
                status_code=413,
                detail=f"Consultation audio exceeds the {settings.CASE_AUDIO_MAX_MB} MB limit",
            )
        if not contents:
            raise HTTPException(status_code=400, detail="Audio segments must not be empty")
        audio_parts.append(contents)
    return audio_parts, total_bytes


@router.post("/{session_id}/consultation-audio", status_code=202)
async def upload_consultation_audio(
    session_id: str,
    background_tasks: BackgroundTasks,
    audio_segments: List[UploadFile] = File(...),
    segment_metadata: str = Form("[]"),
    language: Optional[str] = Form(None),
    db: AsyncSession = Depends(get_db),
):
    metadata = _parse_segment_metadata(audio_segments, segment_metadata)

    session_res = await db.execute(
        select(CasesheetSession)
        .where(CasesheetSession.id == session_id)
        .with_for_update()
    )
    session = session_res.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail=f"Session {session_id} not found")
    if session.status in (SessionStatus.FINALIZING, SessionStatus.FINALIZED):
        raise HTTPException(status_code=409, detail="Session can no longer accept consultation audio")
    progress = dict(session.processing_progress or {})
    if session.status == SessionStatus.PROCESSING:
        raise HTTPException(status_code=409, detail="Session processing is already in progress")
    if (
        progress.get("workflow") == "consultation_v1"
        and progress.get("stage") != "transcription_failed"
    ):
        raise HTTPException(
            status_code=409,
            detail="Consultation audio has already been accepted for this session",
        )

    audio_parts, total_bytes = await _read_segment_bytes(audio_segments)

    job_id = str(uuid.uuid4())
    session.status = SessionStatus.PROCESSING
    session.last_error = None
    session.processing_progress = {
        "workflow": "consultation_v1",
        "stage": "transcribing",
        "job_id": job_id,
        "segment_count": len(audio_parts),
        "total_bytes": total_bytes,
        "error": None,
    }
    await db.commit()

    background_tasks.add_task(
        _transcribe_consultation_background,
        session_id=session_id,
        job_id=job_id,
        audio_parts=audio_parts,
        segment_metadata=metadata or [{} for _ in audio_parts],
        language=language,
    )
    return {
        "status": "transcribing",
        "session_id": session_id,
        "job_id": job_id,
        "segment_count": len(audio_parts),
    }


@router.post("/{session_id}/consultation-audio/append", status_code=202)
async def append_consultation_audio(
    session_id: str,
    background_tasks: BackgroundTasks,
    audio_segments: List[UploadFile] = File(...),
    segment_metadata: str = Form("[]"),
    language: Optional[str] = Form(None),
    db: AsyncSession = Depends(get_db),
):
    """Add more dictation to a transcript that is still in review.

    The new audio is transcribed and appended to the latest (doctor-edited)
    transcript as a new revision; nothing already in the transcript is lost.
    """
    metadata = _parse_segment_metadata(audio_segments, segment_metadata)
    session_res = await db.execute(
        select(CasesheetSession)
        .where(CasesheetSession.id == session_id)
        .with_for_update()
    )
    session = session_res.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail=f"Session {session_id} not found")
    if session.status != SessionStatus.TRANSCRIPT_REVIEW:
        raise HTTPException(
            status_code=409,
            detail="More audio can only be added while the transcript is in review",
        )
    audio_parts, total_bytes = await _read_segment_bytes(audio_segments)

    progress = dict(session.processing_progress or {})
    job_id = str(uuid.uuid4())
    session.status = SessionStatus.PROCESSING
    session.last_error = None
    session.processing_progress = {
        "workflow": "consultation_v1",
        "stage": "transcribing",
        "job_id": job_id,
        "append": True,
        "segment_count": len(audio_parts),
        "total_bytes": total_bytes,
        "auto_corrections": progress.get("auto_corrections", []),
        "error": None,
    }
    await db.commit()

    background_tasks.add_task(
        _transcribe_consultation_background,
        session_id=session_id,
        job_id=job_id,
        audio_parts=audio_parts,
        segment_metadata=metadata,
        language=language,
        append=True,
    )
    return {
        "status": "transcribing",
        "session_id": session_id,
        "job_id": job_id,
        "segment_count": len(audio_parts),
    }


@router.get("/{session_id}/transcript")
async def get_consultation_transcript(
    session_id: str,
    db: AsyncSession = Depends(get_db),
):
    session = await _get_session(db, session_id)
    progress = session.processing_progress if isinstance(session.processing_progress, dict) else {}
    result = await db.execute(
        select(CasesheetTranscriptRevision)
        .where(CasesheetTranscriptRevision.session_id == session_id)
        .order_by(desc(CasesheetTranscriptRevision.revision))
        .limit(1)
    )
    transcript = result.scalar_one_or_none()
    if not transcript:
        raise HTTPException(status_code=404, detail="Consultation transcript is not ready")
    return {
        "auto_corrections": progress.get("auto_corrections", []),
        "correction_suggestions": progress.get("correction_suggestions", []),
        "session_id": session_id,
        "revision": transcript.revision,
        "original_transcript": transcript.original_transcript,
        "edited_transcript": transcript.edited_transcript,
        "segments": transcript.segments,
        "submitted": transcript.submitted_at is not None,
        "created_at": transcript.created_at.isoformat(),
    }


@router.patch("/{session_id}/transcript")
async def edit_consultation_transcript(
    session_id: str,
    req: TranscriptEditRequest,
    db: AsyncSession = Depends(get_db),
):
    session_res = await db.execute(
        select(CasesheetSession)
        .where(CasesheetSession.id == session_id)
        .with_for_update()
    )
    session = session_res.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail=f"Session {session_id} not found")
    if session.status != SessionStatus.TRANSCRIPT_REVIEW:
        raise HTTPException(status_code=409, detail="Transcript cannot be edited in the current session state")
    edited = req.edited_transcript.strip()
    if not edited:
        raise HTTPException(status_code=400, detail="edited_transcript must not be empty")

    result = await db.execute(
        select(CasesheetTranscriptRevision)
        .where(CasesheetTranscriptRevision.session_id == session_id)
        .order_by(desc(CasesheetTranscriptRevision.revision))
        .limit(1)
        .with_for_update()
    )
    latest = result.scalar_one_or_none()
    if not latest:
        raise HTTPException(status_code=409, detail="Consultation transcript is not ready")
    if latest.revision != req.expected_revision:
        raise HTTPException(
            status_code=409,
            detail=f"Transcript revision changed; latest revision is {latest.revision}",
        )
    revision = CasesheetTranscriptRevision(
        session_id=session_id,
        revision=latest.revision + 1,
        original_transcript=latest.original_transcript,
        edited_transcript=edited,
        segments=latest.segments,
    )
    db.add(revision)
    session.status = SessionStatus.TRANSCRIPT_REVIEW
    session.last_error = None
    await db.commit()
    return {
        "status": "updated",
        "session_id": session_id,
        "revision": revision.revision,
    }


@router.post("/{session_id}/submit-transcript", status_code=202)
async def submit_consultation_transcript(
    session_id: str,
    req: SubmitTranscriptRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    if not settings.CASE_CLAUDE_ENABLED:
        raise HTTPException(
            status_code=503,
            detail="Claude extraction is disabled pending configuration and data-processing approval",
        )
    if not settings.ANTHROPIC_API_KEY.strip() or not settings.CASE_CLAUDE_MODEL.strip():
        raise HTTPException(
            status_code=503,
            detail="Claude extraction requires ANTHROPIC_API_KEY and CASE_CLAUDE_MODEL",
        )

    session_res = await db.execute(
        select(CasesheetSession)
        .where(CasesheetSession.id == session_id)
        .with_for_update()
    )
    session = session_res.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail=f"Session {session_id} not found")
    if session.status != SessionStatus.TRANSCRIPT_REVIEW:
        raise HTTPException(status_code=409, detail="Session is not ready for transcript submission")

    transcript_res = await db.execute(
        select(CasesheetTranscriptRevision)
        .where(CasesheetTranscriptRevision.session_id == session_id)
        .order_by(desc(CasesheetTranscriptRevision.revision))
        .limit(1)
        .with_for_update()
    )
    transcript = transcript_res.scalar_one_or_none()
    if not transcript:
        raise HTTPException(status_code=409, detail="Consultation transcript is not ready")
    if transcript.revision != req.expected_revision:
        raise HTTPException(
            status_code=409,
            detail=f"Transcript revision changed; latest revision is {transcript.revision}",
        )
    if not transcript.edited_transcript.strip():
        raise HTTPException(status_code=400, detail="Transcript must not be empty")

    transcript.submitted_at = datetime.now(timezone.utc)
    job_id = str(uuid.uuid4())
    session.status = SessionStatus.PROCESSING
    session.last_error = None
    session.processing_progress = {
        "workflow": "consultation_v1",
        "stage": "extracting",
        "job_id": job_id,
        "transcript_revision": transcript.revision,
        "error": None,
    }
    await db.commit()

    background_tasks.add_task(
        _extract_consultation_background,
        session_id=session_id,
        job_id=job_id,
        transcript_revision=transcript.revision,
        transcript=transcript.edited_transcript,
    )
    return {
        "status": "extracting",
        "session_id": session_id,
        "job_id": job_id,
        "transcript_revision": transcript.revision,
    }


@router.post("/{session_id}/review")
async def approve_consultation_sections(
    session_id: str,
    req: ConsultationReviewRequest,
    db: AsyncSession = Depends(get_db),
):
    invalid_sections = sorted(set(req.reviewed_sections) - VALID_SECTIONS)
    if invalid_sections:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown casesheet sections: {', '.join(invalid_sections)}",
        )
    session_res = await db.execute(
        select(CasesheetSession)
        .where(CasesheetSession.id == session_id)
        .with_for_update()
    )
    session = session_res.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail=f"Session {session_id} not found")
    if session.status != SessionStatus.SECTION_REVIEW:
        raise HTTPException(status_code=409, detail="Session is not ready for section review")

    draft_res = await db.execute(
        select(CasesheetDraft)
        .where(CasesheetDraft.session_id == session_id)
        .with_for_update()
    )
    draft_row = draft_res.scalar_one_or_none()
    if not draft_row:
        raise HTTPException(status_code=404, detail="Draft not found")
    current = dict(draft_row.draft or {})
    revision = _draft_revision(current)
    if revision != req.expected_draft_revision:
        raise HTTPException(
            status_code=409,
            detail=f"Draft revision changed; latest revision is {revision}",
        )
    workflow = current.get("_workflow")
    if not isinstance(workflow, dict) or workflow.get("type") != "consultation_v1":
        raise HTTPException(status_code=409, detail="Consultation extraction is not ready for review")

    required_sections = set(workflow.get("required_review_sections") or [])
    missing_reviews = sorted(required_sections - set(req.reviewed_sections))
    if missing_reviews:
        raise HTTPException(
            status_code=409,
            detail=f"Review these populated sections before approval: {', '.join(missing_reviews)}",
        )
    workflow["review_status"] = "approved"
    workflow["reviewed_sections"] = sorted(set(req.reviewed_sections))
    workflow["reviewed_revision"] = revision
    current["_workflow"] = workflow
    draft_row.draft = current
    await db.commit()
    return {
        "status": "approved",
        "session_id": session_id,
        "draft_revision": revision,
    }


@router.post("/{session_id}/process-batch-audio", status_code=202)
async def process_batch_consultation_audio(
    session_id: str,
    background_tasks: BackgroundTasks,
    batch_index: int = Form(1),
    language: Optional[str] = Form(None),
    mode: Optional[str] = Form("monologue"),
    audio: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    if batch_index not in AMBIENT_BATCH_GROUPS:
        raise HTTPException(status_code=400, detail="batch_index must be 1, 2, or 3")

    # Serialize submissions for this session.  Without a row lock two nearly
    # simultaneous taps could both start a background job and race to replace
    # the same JSON draft.
    result = await db.execute(
        select(CasesheetSession)
        .where(CasesheetSession.id == session_id)
        .with_for_update()
    )
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail=f"Session {session_id} not found")
    if session.status == SessionStatus.FINALIZED:
        raise HTTPException(status_code=409, detail="Session already finalized")
    if session.status == SessionStatus.FINALIZING:
        raise HTTPException(status_code=409, detail="Session is being finalized")

    audio_bytes = await audio.read()
    if not audio_bytes:
        raise HTTPException(status_code=400, detail="Empty audio file received")

    logger.info(
        f"Batch audio received: session={session_id} batch_index={batch_index} "
        f"size={len(audio_bytes)} bytes"
    )

    existing_prog = dict(session.processing_progress or {})
    batch_key = f"batch_{batch_index}"
    old_batch = dict(existing_prog.get(batch_key) or {})
    if old_batch.get("status") in _ACTIVE_BATCH_STATUSES:
        raise HTTPException(
            status_code=409,
            detail=f"Batch {batch_index} is already processing. Wait for job {old_batch.get('job_id', '')}.",
        )

    draft_res = await db.execute(
        select(CasesheetDraft).where(CasesheetDraft.session_id == session_id)
    )
    draft_row = draft_res.scalar_one_or_none()
    submitted_draft_revision = _draft_revision(dict(draft_row.draft or {})) if draft_row else 0
    batch_total = len(AMBIENT_BATCH_GROUPS[batch_index])
    job_id = str(uuid.uuid4())
    batch_revision = int(old_batch.get("revision") or 0) + 1
    existing_prog[f"batch_{batch_index}"] = {
        "status": "queued",
        "batch_index": batch_index,
        "job_id": job_id,
        "revision": batch_revision,
        "replace_mode": "replace",
        "submitted_draft_revision": submitted_draft_revision,
        "audio_sha256": hashlib.sha256(audio_bytes).hexdigest(),
        "mode": mode,
        "sections_done": 0,
        "total_sections": batch_total,
        "transcript_length": 0,
        "error": None,
    }
    existing_prog["status"] = "queued"
    existing_prog["batch_index"] = batch_index

    session.status = SessionStatus.PROCESSING
    session.processing_progress = existing_prog
    await db.commit()

    background_tasks.add_task(
        _process_batch_audio_background,
        session_id=session_id,
        audio_bytes=audio_bytes,
        batch_index=batch_index,
        job_id=job_id,
        batch_revision=batch_revision,
        language=language,
        mode=mode or "monologue",
    )

    return {
        "status": "processing",
        "session_id": session_id,
        "batch_index": batch_index,
        "job_id": job_id,
        "batch_revision": batch_revision,
        "replace_mode": "replace",
        "message": f"Batch {batch_index} audio received. Monologue extraction in progress.",
    }



@router.get("/{session_id}/processing-status")
async def get_processing_status(
    session_id: str,
    db: AsyncSession = Depends(get_db),
):
    session = await _get_session(db, session_id)
    progress = session.processing_progress or {
        "status": "idle",
        "sections_done": 0,
        "total_sections": 24,
        "transcript_length": 0,
        "error": None,
    }

    return {
        "session_id": session_id,
        "session_status": session.status,
        "progress": progress,
    }



@router.post("/{session_id}/sections/{section}/images", status_code=200)
@router.post("/{session_id}/sections/{section}/image", status_code=200)
async def upload_section_image(
    session_id: str,
    section: str,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    import os
    if section not in VALID_SECTIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid section '{section}'. Valid: {', '.join(sorted(VALID_SECTIONS))}"
        )

    session = await _get_session(db, session_id)
    if session.status == SessionStatus.FINALIZED:
        raise HTTPException(status_code=409, detail="Session already finalized")

    image_bytes = await file.read()
    if not image_bytes:
        raise HTTPException(status_code=400, detail="Empty image file received")

    ext = os.path.splitext(file.filename or "image.jpg")[1] or ".jpg"
    unique_filename = f"{section}_{uuid.uuid4().hex[:8]}{ext}"
    save_dir = os.path.join("uploads", "lab_reports")
    os.makedirs(save_dir, exist_ok=True)
    file_path = os.path.join(save_dir, unique_filename)

    with open(file_path, "wb") as f:
        f.write(image_bytes)

    image_url = f"/uploads/lab_reports/{unique_filename}"
    img_meta = {
        "filename": unique_filename,
        "url": image_url,
        "uploaded_at": datetime.utcnow().isoformat(),
    }

    result = await db.execute(select(CasesheetDraft).where(CasesheetDraft.session_id == session_id))
    draft_row = result.scalar_one_or_none()
    current = dict(draft_row.draft or {}) if draft_row else {}

    sec_obj = current.get(section)
    if not isinstance(sec_obj, dict):
        sec_obj = {"status": "processing", "data": {}, "images": []}
    elif "images" not in sec_obj or not isinstance(sec_obj["images"], list):
        sec_obj["images"] = []

    sec_obj["images"].append(img_meta)
    if isinstance(sec_obj.get("data"), dict):
        if "images" not in sec_obj["data"] or not isinstance(sec_obj["data"]["images"], list):
            sec_obj["data"]["images"] = []
        sec_obj["data"]["images"].append(img_meta)

    current[section] = sec_obj
    if draft_row:
        draft_row.draft = current
        await db.commit()

    logger.info(f"Image uploaded for section '{section}' in session '{session_id}': {unique_filename}")

    background_tasks.add_task(
        _process_image_background,
        session_id=session_id,
        section=section,
        image_bytes=image_bytes,
        filename=unique_filename,
    )

    return {
        "status": "success",
        "session_id": session_id,
        "section": section,
        "filename": unique_filename,
        "url": image_url,
        "images": sec_obj["images"],
        "message": "Image uploaded successfully. OCR & AI summarization running in background.",
    }


@router.delete("/{session_id}/sections/{section}/images/{filename}", status_code=200)
@router.delete("/{session_id}/sections/{section}/image/{filename}", status_code=200)
async def delete_section_image(
    session_id: str,
    section: str,
    filename: str,
    background_tasks: BackgroundTasks = BackgroundTasks(),
    db: AsyncSession = Depends(get_db),
):
    import os
    if section not in VALID_SECTIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid section '{section}'."
        )

    session = await _get_session(db, session_id)
    if session.status == SessionStatus.FINALIZED:
        raise HTTPException(status_code=409, detail="Session already finalized")

    result = await db.execute(select(CasesheetDraft).where(CasesheetDraft.session_id == session_id))
    draft_row = result.scalar_one_or_none()
    if not draft_row:
        raise HTTPException(status_code=404, detail="Draft not found")

    current = dict(draft_row.draft or {})
    sec_obj = current.get(section)
    remaining_images = []
    if isinstance(sec_obj, dict):
        raw_imgs = sec_obj.get("images") or []
        remaining_images = [
            img for img in raw_imgs
            if not (isinstance(img, dict) and img.get("filename") == filename) and img != filename
        ]
        sec_obj["images"] = remaining_images

        if isinstance(sec_obj.get("data"), dict):
            sec_data = dict(sec_obj["data"])
            if isinstance(sec_data.get("images"), list):
                sec_data["images"] = [
                    img for img in sec_data["images"]
                    if not (isinstance(img, dict) and img.get("filename") == filename) and img != filename
                ]
            if not remaining_images:
                sec_data.pop("_ocr_processed", None)
                sec_data.pop("_ocr_filename", None)
            sec_obj["data"] = sec_data

        current[section] = sec_obj
        draft_row.draft = current
        await db.commit()

        raw_transcripts = current.get("_raw_transcripts") or {}
        existing_transcript = raw_transcripts.get(section) or ""

        if remaining_images:
            last_img = remaining_images[-1]
            last_filename = last_img.get("filename") if isinstance(last_img, dict) else str(last_img)
            last_path = os.path.join("uploads", "lab_reports", last_filename)
            if os.path.exists(last_path):
                try:
                    with open(last_path, "rb") as f:
                        img_bytes = f.read()
                    background_tasks.add_task(
                        _process_image_background,
                        session_id=session_id,
                        section=section,
                        image_bytes=img_bytes,
                        filename=last_filename,
                    )
                except Exception as err:
                    logger.error(f"Failed to read remaining image for re-extraction: {err}")

    file_path = os.path.join("uploads", "lab_reports", filename)
    if os.path.exists(file_path):
        try:
            os.remove(file_path)
            logger.info(f"Deleted image file '{filename}' from disk for session '{session_id}'")
        except Exception as e:
            logger.error(f"Error deleting image file '{filename}': {e}")

    return {
        "status": "success",
        "session_id": session_id,
        "section": section,
        "deleted_filename": filename,
        "images": remaining_images,
        "message": "Image deleted successfully and section re-synced.",
    }


@router.get("/{session_id}/draft")
async def get_draft(session_id: str, db: AsyncSession = Depends(get_db)):
    session = await _get_session(db, session_id)
    result = await db.execute(select(CasesheetDraft).where(CasesheetDraft.session_id == session_id))
    draft_row = result.scalar_one_or_none()
    return {
        "session_id": session_id,
        "patient_id": session.patient_id,
        "doctor_id":  session.doctor_id,
        "status":     session.status,
        "draft":      draft_row.draft if draft_row else {},
        "updated_at": draft_row.updated_at.isoformat() if draft_row else None,
    }


@router.patch("/{session_id}/draft")
async def patch_draft(session_id: str, req: DraftPatchRequest, db: AsyncSession = Depends(get_db)):
    session_res = await db.execute(
        select(CasesheetSession)
        .where(CasesheetSession.id == session_id)
        .with_for_update()
    )
    session = session_res.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail=f"Session {session_id} not found")
    if session.status == SessionStatus.FINALIZED:
        raise HTTPException(status_code=409, detail="Cannot edit a finalized session")
    if session.status == SessionStatus.FINALIZING:
        raise HTTPException(status_code=409, detail="Cannot edit while finalization is in progress")
    progress = session.processing_progress or {}
    if (
        session.status == SessionStatus.PROCESSING
        and isinstance(progress, dict)
        and progress.get("workflow") == "consultation_v1"
    ):
        raise HTTPException(status_code=409, detail="Cannot edit the draft while extraction is in progress")
    result = await db.execute(
        select(CasesheetDraft)
        .where(CasesheetDraft.session_id == session_id)
        .with_for_update()
    )
    draft_row = result.scalar_one_or_none()
    if not draft_row:
        raise HTTPException(status_code=404, detail="Draft not found")
    current = dict(draft_row.draft or {})
    from app.casesheet.protocols import enrich_section_data
    touched_sections = set()
    correction_records = []
    for k, v in req.updates.items():
        if evaluation_capture.enabled:
            previous_present, previous_value = _draft_value_at_path(current, k)
            correction_records.append({
                "kind": "draft_field_edit",
                "source": "draft_patch_api",
                "field_path": k,
                "previous_present": previous_present,
                "previous_value": deepcopy(previous_value),
                "requested_value": deepcopy(v),
            })
        if "." in k:
            parts = k.split(".")
            target = current
            for p in parts[:-1]:
                if isinstance(target, dict):
                    if p not in target or not isinstance(target.get(p), (dict, list)):
                        target[p] = {}
                    target = target[p]
                elif isinstance(target, list) and p.isdigit():
                    idx = int(p)
                    while len(target) <= idx:
                        target.append({})
                    target = target[idx]
                else:
                    break
            last_part = parts[-1]
            if isinstance(target, dict):
                target[last_part] = v
            elif isinstance(target, list) and last_part.isdigit():
                idx = int(last_part)
                while len(target) <= idx:
                    target.append(None)
                target[idx] = v
            top_sec = parts[0]
            touched_sections.add(top_sec)
            if top_sec in current and isinstance(current[top_sec], dict):
                current[top_sec] = enrich_section_data(top_sec, current[top_sec])
                if top_sec == "pulse_diagnosis":
                    # A doctor review is an explicit correction, so normalize
                    # its vocabulary without overwriting it from an older STT
                    # segment. Raw transcript precedence applies only to AI
                    # batch extraction.
                    current[top_sec] = normalize_pulse_diagnosis(current[top_sec])
        else:
            touched_sections.add(k)
            current[k] = enrich_section_data(k, v) if isinstance(v, dict) else v
            if k == "pulse_diagnosis" and isinstance(current[k], dict):
                current[k] = normalize_pulse_diagnosis(current[k])

    next_revision = _draft_revision(current) + 1
    current["_draft_revision"] = next_revision
    section_meta = current.setdefault("_section_meta", {})
    if isinstance(section_meta, dict):
        for section in touched_sections:
            if section in VALID_SECTIONS:
                section_meta[section] = {
                    "source": "manual",
                    "status": "manual_reviewed",
                    "draft_revision": next_revision,
                    "updated_at": datetime.utcnow().isoformat(),
                }
    apply_protocol_boundaries(current)
    workflow = current.get("_workflow")
    if isinstance(workflow, dict) and workflow.get("type") == "consultation_v1":
        workflow["review_status"] = "pending"
        workflow["reviewed_sections"] = []
        workflow.pop("reviewed_revision", None)
        current["_workflow"] = workflow
    draft_row.draft = current
    if isinstance(workflow, dict) and workflow.get("type") == "consultation_v1":
        session.status = SessionStatus.SECTION_REVIEW
    await db.commit()
    for record in correction_records:
        resulting_present, resulting_value = _draft_value_at_path(current, record["field_path"])
        await evaluation_capture.append_correction(
            session_id,
            {
                **record,
                "resulting_present": resulting_present,
                "resulting_value": deepcopy(resulting_value),
                "draft_revision": next_revision,
                "touched_sections": sorted(touched_sections),
            },
        )
    await evaluation_capture.write_revision_snapshot(session_id, next_revision, current)
    logger.info(f"Draft updated: session={session_id} sections={list(req.updates.keys())}")
    return {"status": "updated", "session_id": session_id, "sections_updated": list(req.updates.keys())}


@router.post("/{session_id}/retranscribe/{section}", status_code=202)
async def retranscribe_section(
    session_id: str,
    section: str,
    req: RetranscribeRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    if section not in VALID_SECTIONS:
        raise HTTPException(status_code=400, detail=f"Invalid section '{section}'.")
    session = await _get_session(db, session_id)
    if session.status == SessionStatus.FINALIZED:
        raise HTTPException(status_code=409, detail="Session already finalized")
    transcript = req.transcript.strip()
    if not transcript:
        raise HTTPException(status_code=400, detail="transcript must not be empty")
    result = await db.execute(select(CasesheetDraft).where(CasesheetDraft.session_id == session_id))
    draft_row = result.scalar_one_or_none()
    previous_transcript = None
    draft_revision = 0
    if draft_row:
        current = dict(draft_row.draft or {})
        if evaluation_capture.enabled:
            draft_revision = _draft_revision(current)
            existing_transcripts = current.get("_raw_transcripts") or {}
            if isinstance(existing_transcripts, dict):
                previous_transcript = existing_transcripts.get(section)
        current[section] = {"status": "processing"}
        if "_raw_transcripts" not in current:
            current["_raw_transcripts"] = {}
        current["_raw_transcripts"][section] = transcript
        draft_row.draft = current
        await db.commit()
        await evaluation_capture.append_correction(
            session_id,
            {
                "kind": "section_transcript_correction",
                "source": "retranscribe_api",
                "section": section,
                "previous_transcript": previous_transcript,
                "corrected_transcript": transcript,
                "draft_revision": draft_revision,
            },
        )
    background_tasks.add_task(_reprocess_transcript_background, session_id=session_id, section=section, transcript=transcript)
    return {"status": "processing", "session_id": session_id, "section": section, "message": "Re-extraction running."}


@router.post("/{session_id}/finalize", response_model=FinalizeResponse)
async def finalize_session(session_id: str, db: AsyncSession = Depends(get_db)):
    session_res = await db.execute(
        select(CasesheetSession)
        .where(CasesheetSession.id == session_id)
        .with_for_update()
    )
    session = session_res.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail=f"Session {session_id} not found")

    if session.status == SessionStatus.FINALIZED:
        return FinalizeResponse(
            session_id=session_id,
            erp_encounter_id=session.erp_encounter_id,
            appointment_closed=False,
            payment_linked=False,
            status="already_finalized",
            message="This session was already submitted to ERPNext.",
        )
    if session.status == SessionStatus.FINALIZING:
        raise HTTPException(status_code=409, detail="Finalization is already in progress")
    if session.status == SessionStatus.PROCESSING:
        raise HTTPException(status_code=409, detail="Cannot finalize while a batch is processing")

    result = await db.execute(
        select(CasesheetDraft)
        .where(CasesheetDraft.session_id == session_id)
        .with_for_update()
    )
    draft_row = result.scalar_one_or_none()
    draft_data = deepcopy(draft_row.draft) if draft_row else {}

    if not draft_data:
        raise HTTPException(status_code=400, detail="Draft is empty. Record at least one section before finalizing.")

    blockers = _batch_finalize_blockers(session.processing_progress, draft_data)
    if blockers:
        raise HTTPException(
            status_code=409,
            detail="Cannot finalize until batch processing/review is resolved: " + "; ".join(blockers),
        )
    workflow = draft_data.get("_workflow")
    if isinstance(workflow, dict) and workflow.get("type") == "consultation_v1":
        required_sections = set(workflow.get("required_review_sections") or [])

        draft_revision = _draft_revision(draft_data)
        workflow["review_status"] = "approved"
        workflow["reviewed_sections"] = sorted(required_sections)
        workflow["reviewed_revision"] = draft_revision
        draft_data["_workflow"] = workflow
        if draft_row:
            draft_row.draft = draft_data

    # The mapper performs deterministic enrichment on its input. Preserve the
    # exact doctor-reviewed revision before that projection mutates the copy.
    reviewed_draft_snapshot = deepcopy(draft_data)
    try:
        encounter_payload = _map_draft_to_encounter(
            patient_id=session.patient_id,
            doctor_id=session.doctor_id,
            appointment_id=session.appointment_id,
            draft=draft_data,
            lead_id=session.lead_id,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=_finalize_error_detail(str(exc), draft_data),
        ) from exc
    finalization_attempt_id = str(uuid.uuid4())
    reviewed_revision = _draft_revision(reviewed_draft_snapshot)

    # Commit a durable finalizing state before the outbound ERP call.  A
    # second request will now see FINALIZING rather than creating a duplicate
    # encounter from the same draft.
    session.status = SessionStatus.FINALIZING
    progress = dict(session.processing_progress or {})
    progress["status"] = "finalizing"
    session.processing_progress = progress
    await db.commit()

    await evaluation_capture.write_finalization_artifact(
        session_id,
        finalization_attempt_id,
        "reviewed_draft.json",
        {
            "draft_revision": reviewed_revision,
            "captured_at": datetime.utcnow().isoformat(),
            "draft": reviewed_draft_snapshot,
        },
    )
    await evaluation_capture.write_finalization_artifact(
        session_id,
        finalization_attempt_id,
        "erp_request_payload.json",
        encounter_payload,
    )
    await evaluation_capture.append_event(
        session_id,
        "finalization_started",
        {
            "attempt_id": finalization_attempt_id,
            "draft_revision": reviewed_revision,
        },
    )

    try:
        encounter = await erp_bridge_service.create_encounter(encounter_payload)
    except Exception as exc:
        await evaluation_capture.write_finalization_artifact(
            session_id,
            finalization_attempt_id,
            "erp_error.json",
            {"error_type": type(exc).__name__, "error": str(exc)},
        )
        error_msg = f"ERPNext encounter creation error: {exc}"
        logger.error(f"Session {session_id}: {error_msg}")
        session.status     = SessionStatus.FAILED
        session.last_error = error_msg[:2000]
        await db.commit()
        raise HTTPException(status_code=502, detail=error_msg)

    await evaluation_capture.write_finalization_artifact(
        session_id,
        finalization_attempt_id,
        "erp_response.json",
        encounter,
    )

    if not encounter:
        error_msg = "Failed to create encounter in ERPNext — empty response received."
        session.status     = SessionStatus.FAILED
        session.last_error = error_msg
        await db.commit()
        raise HTTPException(status_code=502, detail=f"{error_msg} Draft preserved — retry /finalize.")

    encounter_id = encounter.get("name")
    if encounter.get("_placeholder") or not encounter_id or encounter_id == "PLACEHOLDER":
        error_msg = "ERPNext is not configured. The draft was not submitted."
        session.status = SessionStatus.FAILED
        session.last_error = error_msg
        await db.commit()
        raise HTTPException(status_code=503, detail=f"{error_msg} Draft preserved — retry /finalize.")

    session.status = SessionStatus.FINALIZED
    session.erp_encounter_id = encounter_id
    session.last_error = None
    progress = dict(session.processing_progress or {})
    progress["status"] = "finalized"
    progress["stage"] = "finalized"
    progress["erp_encounter_id"] = encounter_id
    session.processing_progress = progress
    await db.commit()
    await evaluation_capture.append_event(
        session_id,
        "finalization_completed",
        {
            "attempt_id": finalization_attempt_id,
            "draft_revision": reviewed_revision,
            "encounter_id": encounter_id,
        },
    )

    try:
        await _attach_draft_images_to_encounter(encounter_id, draft_data)
    except Exception as e:
        logger.error(f"Error attaching images to encounter '{encounter_id}': {e}")

    appointment_closed = False
    payment_linked     = False

    await event_logger.log(
        entity_type="casesheet",
        entity_id=session.id,
        event_type=EventType.ENCOUNTER_CREATED,
        payload={"encounter_id": encounter_id, "patient_id": session.patient_id, "doctor_id": session.doctor_id},
        triggered_by="api",
    )
    logger.info(f"Session {session_id} finalized → encounter {encounter_id}")

    return FinalizeResponse(
        session_id=session_id,
        erp_encounter_id=encounter_id,
        appointment_closed=appointment_closed,
        payment_linked=payment_linked,
        status="finalized",
        message=f"Casesheet submitted. Encounter ID: {encounter_id}",
    )



async def _attach_draft_images_to_encounter(encounter_id: str, draft: dict):
    if not encounter_id or encounter_id == "PLACEHOLDER":
        return
    import os
    image_names = set()
    for sec_key, sec_val in draft.items():
        if not isinstance(sec_val, dict):
            continue
        raw_imgs = sec_val.get("images") or []
        if not raw_imgs and isinstance(sec_val.get("data"), dict):
            raw_imgs = sec_val["data"].get("images") or []
        if isinstance(raw_imgs, list):
            for img in raw_imgs:
                if isinstance(img, dict) and img.get("filename"):
                    image_names.add(img["filename"])

    for filename in image_names:
        file_path = os.path.join("uploads", "lab_reports", filename)
        if os.path.exists(file_path):
            try:
                with open(file_path, "rb") as f:
                    file_bytes = f.read()
                await erp_bridge_service.upload_file_to_encounter(
                    encounter_id=encounter_id,
                    filename=filename,
                    file_bytes=file_bytes,
                )
                logger.info(f"Attached image '{filename}' to SGP Encounter '{encounter_id}'")
            except Exception as e:
                logger.error(f"Failed to attach image '{filename}' to encounter '{encounter_id}': {e}")


async def _process_image_background(
    session_id: str,
    section: str,
    image_bytes: bytes,
    filename: str,
):
    from app.config.database import AsyncSessionLocal
    async with AsyncSessionLocal() as db:
        try:
            result = await db.execute(select(CasesheetDraft).where(CasesheetDraft.session_id == session_id))
            draft_row = result.scalar_one_or_none()
            if not draft_row:
                return

            current = dict(draft_row.draft or {})
            raw_transcripts = current.get("_raw_transcripts") or {}
            existing_transcript = raw_transcripts.get(section) or ""

            extracted = await llm_service.extract_section_with_image(
                section=section,
                transcript=existing_transcript,
                image_bytes=image_bytes,
                filename=filename,
            )

            sec_images = (current.get(section) or {}).get("images") or []
            if isinstance(extracted, dict):
                extracted["images"] = sec_images
                extracted["_ocr_processed"] = True
                extracted["_ocr_filename"] = filename

            current[section] = {
                "status": "completed",
                "data": extracted,
                "images": sec_images,
                "updated_at": datetime.utcnow().isoformat(),
            }

            draft_row.draft = current
            await db.commit()
            logger.info(
                f"📸 [OCR AI COMPLETED] Section '{section}' image '{filename}' for session '{session_id}'. "
                f"Extracted clinical data: {extracted}"
            )
            logger.info(f"Image background OCR/AI processing completed for section '{section}' in session '{session_id}'")
        except Exception as e:
            logger.error(f"Image background processing failed for section '{section}' in session '{session_id}': {e}")


def _merge_section_into_draft(current: dict, key: str, new_data: Any) -> None:
    """
    CEI: intelligently merge a freshly extracted section into the draft
    instead of overwriting it, so previously dictated facts are never lost
    (guarded by settings.CASE_SANITIZE; disabled = legacy overwrite).
    A final nomenclature pass guarantees the clinic's current terminology in
    every stored section (keys stay intact; only display text is renamed).
    """
    if settings.CASE_SANITIZE:
        current[key] = merge_section_data(current.get(key), new_data)
    else:
        current[key] = new_data
    if settings.CASE_APPLY_NOMENCLATURE:
        current[key] = apply_nomenclature_to_section(current[key])
    # Deterministic boundary enforcement: home-detox items never sit in
    # panchakarma (and vice versa); yoga/breathing items land in exercises.
    if settings.CASE_SANITIZE:
        from app.casesheet.clinical_intelligence import apply_protocol_boundaries
        apply_protocol_boundaries(current)


# Batch-only job state is persisted in ``processing_progress`` until the
# database receives a dedicated durable queue.  The job id/revision still lets
# us reject duplicate uploads and, crucially, discard stale background writes.
_ACTIVE_BATCH_STATUSES = frozenset({"queued", "transcribing", "extracting"})
# Review states block finalization unless the doctor explicitly corrects the
# affected section. "previous_preserved" means a failed retry retained old data.
_REVIEW_SECTION_STATUSES = frozenset({
    "needs_review", "failed", "mapped_needs_review", "previous_preserved",
})


def _batch_info(session: CasesheetSession, batch_key: str) -> Dict[str, Any]:
    progress = session.processing_progress or {}
    value = progress.get(batch_key) if isinstance(progress, dict) else {}
    return dict(value) if isinstance(value, dict) else {}


def _is_current_batch_job(session: Optional[CasesheetSession], batch_key: str, job_id: str) -> bool:
    return bool(session and _batch_info(session, batch_key).get("job_id") == job_id)


def _refresh_session_processing_state(session: CasesheetSession) -> None:
    """Keep session status correct when different batches finish out of order."""
    progress = dict(session.processing_progress or {})
    active = [
        value for key, value in progress.items()
        if key.startswith("batch_") and isinstance(value, dict)
        and value.get("status") in _ACTIVE_BATCH_STATUSES
    ]
    if active:
        session.status = SessionStatus.PROCESSING
        newest = active[-1]
        progress["status"] = newest.get("status", "processing")
        progress["batch_index"] = newest.get("batch_index")
    elif session.status not in (SessionStatus.FINALIZING, SessionStatus.FINALIZED):
        session.status = SessionStatus.ACTIVE
        progress["status"] = "completed"
    session.processing_progress = progress


def _section_is_manually_newer(meta: Any, submitted_revision: int) -> bool:
    if not isinstance(meta, dict) or meta.get("source") != "manual":
        return False
    try:
        return int(meta.get("draft_revision") or 0) > submitted_revision
    except (TypeError, ValueError):
        return False


def _draft_revision(draft: Dict[str, Any]) -> int:
    try:
        return int(draft.get("_draft_revision") or 0)
    except (TypeError, ValueError):
        return 0


def _apply_batch_result_to_draft(
    current: Dict[str, Any],
    *,
    batch_sections: List[str],
    batch_results: Dict[str, Any],
    batch_index: int,
    job_id: str,
    submitted_revision: int,
    transcript: str,
) -> tuple[Dict[str, Dict[str, Any]], int, str]:
    """Atomically apply only usable candidates; never erase good prior data."""
    raw_transcripts = current.setdefault("_raw_transcripts", {})
    section_meta = current.setdefault("_section_meta", {})
    if not isinstance(raw_transcripts, dict) or not isinstance(section_meta, dict):
        raise RuntimeError("draft metadata has an invalid shape")

    raw_segments = batch_results.get("_raw_section_transcripts") or {}
    incoming_statuses = batch_results.get("_section_statuses") or {}
    statuses: Dict[str, Dict[str, Any]] = {}
    next_revision = _draft_revision(current) + 1
    updated_at = datetime.now(timezone.utc).isoformat()

    for section in batch_sections:
        status_info = dict(incoming_statuses.get(section) or {"status": "not_dictated"})
        segment = str(raw_segments.get(section) or "")
        if _section_is_manually_newer(section_meta.get(section), submitted_revision):
            status_info = {"status": "manual_preserved"}
        elif (
            status_info.get("status") in ("mapped", "mapped_needs_review")
            and section in batch_results
        ):
            current[section] = batch_results[section]
            raw_transcripts[section] = segment
            section_meta[section] = {
                "source": "batch",
                "batch_index": batch_index,
                "job_id": job_id,
                "status": status_info.get("status"),
                "error": status_info.get("error"),
                "draft_revision": next_revision,
                "updated_at": updated_at,
            }
        elif section in current:
            # A failed/empty re-record is a candidate attempt, not a delete
            # command. Keep the previous clinical value and canonical source,
            # while making the unresolved attempt visible and blocking export.
            candidate_status = str(status_info.get("status") or "failed")
            status_info = {
                "status": "previous_preserved",
                "candidate_status": candidate_status,
                "error": status_info.get("error")
                or f"new attempt was {candidate_status}; previous value retained",
            }
            raw_transcripts[f"_candidate_{job_id}_{section}"] = segment
        else:
            # No prior value exists. Store the evidence/status so the UI and
            # audit artifacts explain why the section is empty.
            raw_transcripts[section] = segment
            section_meta[section] = {
                "source": "batch",
                "batch_index": batch_index,
                "job_id": job_id,
                "status": status_info.get("status"),
                "error": status_info.get("error"),
                "draft_revision": next_revision,
                "updated_at": updated_at,
            }
        statuses[section] = status_info

    raw_key = f"_batch_{batch_index}_{job_id}_full"
    raw_transcripts[raw_key] = transcript
    raw_transcripts[f"_batch_{batch_index}_full"] = transcript
    current["_draft_revision"] = next_revision
    return statuses, next_revision, raw_key


def _draft_value_at_path(draft: Dict[str, Any], path: str) -> tuple[bool, Any]:
    """Read a PATCH-style dotted path without mutating the draft."""
    current: Any = draft
    for part in path.split("."):
        if isinstance(current, dict):
            if part not in current:
                return False, None
            current = current[part]
        elif isinstance(current, list) and part.isdigit():
            index = int(part)
            if index >= len(current):
                return False, None
            current = current[index]
        else:
            return False, None
    return True, current


def _batch_finalize_blockers(progress: Any, draft: Dict[str, Any]) -> List[str]:
    """Return unsafe batch states that must be resolved before ERP export."""
    if not isinstance(progress, dict):
        return []
    section_meta = draft.get("_section_meta") if isinstance(draft, dict) else {}
    section_meta = section_meta if isinstance(section_meta, dict) else {}
    blockers: List[str] = []
    for key, info in progress.items():
        if not key.startswith("batch_") or not isinstance(info, dict):
            continue
        status = info.get("status")
        if status in _ACTIVE_BATCH_STATUSES:
            blockers.append(f"{key} is still {status}")
            continue
        if status == "failed":
            blockers.append(f"{key} failed: {info.get('error') or 'unknown error'}")
            continue
        for section, section_status in (info.get("section_statuses") or {}).items():
            state = section_status.get("status") if isinstance(section_status, dict) else None
            if state not in _REVIEW_SECTION_STATUSES:
                continue
            meta = section_meta.get(section)
            if (
                isinstance(meta, dict)
                and meta.get("source") == "manual"
                and state != "previous_preserved"
            ):
                continue
            blockers.append(f"{section} requires review ({state})")
    return blockers


async def _touch_transcription_progress(
    session_id: str, job_id: str, done: int, total: int
) -> None:
    """Record per-part progress; also keeps the stale-job sweep from
    abandoning a long multi-part transcription that is still advancing."""
    from app.config.database import AsyncSessionLocal

    try:
        async with AsyncSessionLocal() as db:
            res = await db.execute(
                select(CasesheetSession).where(CasesheetSession.id == session_id)
            )
            session = res.scalar_one_or_none()
            if not session:
                return
            progress = dict(session.processing_progress or {})
            if progress.get("job_id") != job_id:
                return
            progress["segments_done"] = done
            progress["segment_count"] = total
            session.processing_progress = progress
            await db.commit()
    except Exception:
        logger.warning("Could not record transcription progress", exc_info=True)


async def _transcribe_consultation_background(
    session_id: str,
    job_id: str,
    audio_parts: List[bytes],
    segment_metadata: List[dict],
    language: Optional[str],
    append: bool = False,
) -> None:
    from app.config.database import AsyncSessionLocal

    try:
        transcribed_segments = []
        total_parts = len(audio_parts)
        for index, audio_bytes in enumerate(audio_parts):
            # A pause or section switch can leave a segment with only silence;
            # that must not fail the whole consultation.  A real decoding
            # error still does, and names the segment.
            try:
                text, low_confidence = await transcribe_audio_detailed(
                    audio_bytes,
                    language=language,
                    initial_prompt=WHISPER_AMBIENT_PROMPT,
                    allow_empty=True,
                )
            except Exception as exc:
                raise RuntimeError(
                    f"Recording part {index + 1} of {total_parts} could not be "
                    f"transcribed: {exc}"
                ) from exc
            transcribed_segments.append({
                "segment_index": index,
                "text": text,
                "pause_before": index > 0,
                "low_confidence": low_confidence,
                **segment_metadata[index],
            })
            await _touch_transcription_progress(
                session_id, job_id, done=index + 1, total=total_parts
            )

        def _segment_block(segment: dict) -> str:
            marker = segment.get("section")
            if marker:
                label = str(marker).replace("_", " ").title()
                return f"[Section: {label}]\n{segment['text']}"
            return segment["text"]

        transcript_text = "\n\n[Pause]\n\n".join(
            _segment_block(segment) for segment in transcribed_segments if segment["text"]
        ).strip()
        if not transcript_text:
            raise RuntimeError(
                "No speech was detected in the recording. Check the microphone "
                "and record again."
            )

        # Keep the raw ASR text as `original_transcript`; the lexicon-corrected
        # text becomes the editable transcript, with every change audited.
        corrected_text = transcript_text
        lexicon_corrections: list = []
        lexicon_suggestions: list = []
        if settings.CASE_LEXICON_CORRECTION:
            try:
                lexicon_result = correct_transcript(transcript_text)
                corrected_text = lexicon_result.text
                lexicon_corrections = lexicon_result.corrections[:200]
                lexicon_suggestions = lexicon_result.suggestions[:100]
            except Exception:
                logger.exception("Lexicon correction failed; using raw transcript")

        async with AsyncSessionLocal() as db:
            session_res = await db.execute(
                select(CasesheetSession).where(CasesheetSession.id == session_id)
            )
            session = session_res.scalar_one_or_none()
            if not session:
                logger.warning("Consultation transcription session disappeared: %s", session_id)
                return
            progress = dict(session.processing_progress or {})
            if progress.get("job_id") != job_id:
                logger.info("Discarding stale consultation transcription job %s", job_id)
                return

            latest_res = await db.execute(
                select(CasesheetTranscriptRevision)
                .where(CasesheetTranscriptRevision.session_id == session_id)
                .order_by(desc(CasesheetTranscriptRevision.revision))
                .limit(1)
            )
            latest = latest_res.scalar_one_or_none()
            revision_number = latest.revision + 1 if latest else 1
            stored_segments = transcribed_segments
            stored_original = transcript_text
            stored_edited = corrected_text
            auto_corrections = lexicon_corrections
            suggestions = lexicon_suggestions
            if append:
                if latest is None:
                    raise RuntimeError("There is no transcript to add this audio to")
                # New audio goes after everything already in the transcript,
                # including the doctor's own edits.
                join = "\n\n[Pause]\n\n"
                offset = len(latest.segments or [])
                stored_segments = list(latest.segments or []) + [
                    {**seg, "segment_index": seg["segment_index"] + offset, "pause_before": True}
                    for seg in transcribed_segments
                ]
                stored_original = latest.original_transcript.rstrip() + join + transcript_text
                stored_edited = latest.edited_transcript.rstrip() + join + corrected_text
                auto_corrections = (list(progress.get("auto_corrections") or []) + lexicon_corrections)[:200]
                # Suggestions are derived from the text, so recompute them on
                # the full transcript (already-accepted ones disappear).
                suggestions = lexicon_suggestions
                if settings.CASE_LEXICON_CORRECTION:
                    try:
                        suggestions = correct_transcript(stored_edited).suggestions[:100]
                    except Exception:
                        logger.exception("Suggestion refresh failed")
            db.add(CasesheetTranscriptRevision(
                session_id=session_id,
                revision=revision_number,
                original_transcript=stored_original,
                edited_transcript=stored_edited,
                segments=stored_segments,
            ))
            session.status = SessionStatus.TRANSCRIPT_REVIEW
            session.last_error = None
            session.processing_progress = {
                **progress,
                "stage": "transcript_review",
                "append": False,
                "transcript_revision": revision_number,
                "transcript_length": len(stored_edited),
                "auto_corrections": auto_corrections,
                "correction_suggestions": suggestions,
                "error": None,
            }
            await db.commit()
    except Exception as exc:
        logger.exception(
            "Consultation transcription failed: session=%s job=%s",
            session_id,
            job_id,
        )
        async with AsyncSessionLocal() as db:
            session_res = await db.execute(
                select(CasesheetSession).where(CasesheetSession.id == session_id)
            )
            session = session_res.scalar_one_or_none()
            if session:
                progress = dict(session.processing_progress or {})
                if progress.get("job_id") == job_id:
                    if append:
                        # The existing transcript is intact: stay in review so
                        # nothing the doctor already has is lost.
                        session.status = SessionStatus.TRANSCRIPT_REVIEW
                        stage = "append_failed"
                    else:
                        session.status = SessionStatus.FAILED
                        stage = "transcription_failed"
                    session.last_error = str(exc)[:2000]
                    session.processing_progress = {
                        **progress,
                        "stage": stage,
                        "append": False,
                        "error": str(exc)[:2000],
                    }
                    await db.commit()


def _finalize_section_output(section: str, section_data: Any, transcript: str) -> Any:
    """Post-process one Claude-extracted section exactly as the full extraction does.

    Shared by the full-consultation mapping and per-section voice dictation so
    both produce identically cleaned data.
    """
    from app.casesheet.clinical_intelligence import (
        normalize_pulse_diagnosis,
        postprocess_section,
    )
    from app.casesheet.protocols import continue_last_week_dose, enrich_section_data

    if settings.CASE_SANITIZE:
        section_data = postprocess_section(section, section_data)
    if section == "ayurvedic_supplements" and isinstance(section_data, dict):
        section_data = section_data.get("ayurvedic_supplements", section_data)
        if not isinstance(section_data, dict):
            section_data = {"list": section_data}
    if section == "ayurvedic_supplements" and isinstance(section_data, dict):
        for list_key in ("list", "supplements", "medicines", "ayurvedic_supplements"):
            if isinstance(section_data.get(list_key), list):
                continue_last_week_dose(section_data[list_key])
    if isinstance(section_data, dict):
        section_data = enrich_section_data(section, section_data)
        if section == "pulse_diagnosis":
            section_data = normalize_pulse_diagnosis(section_data, transcript)
        if settings.CASE_APPLY_NOMENCLATURE:
            section_data = apply_nomenclature_to_section(section_data)
    return section_data


async def _extract_consultation_background(
    session_id: str,
    job_id: str,
    transcript_revision: int,
    transcript: str,
) -> None:
    from app.config.database import AsyncSessionLocal
    from app.casesheet.clinical_intelligence import (
        apply_protocol_boundaries,
        normalize_pulse_diagnosis,
        postprocess_section,
        salvage_cross_section_fields,
    )
    from app.casesheet.protocols import continue_last_week_dose, enrich_section_data

    try:
        result = await claude_casesheet_service.extract_sections(transcript)
        sections = result["sections"]

        async with AsyncSessionLocal() as db:
            session_res = await db.execute(
                select(CasesheetSession)
                .where(CasesheetSession.id == session_id)
                .with_for_update()
            )
            session = session_res.scalar_one_or_none()
            if not session:
                logger.warning("Consultation extraction session disappeared: %s", session_id)
                return
            progress = dict(session.processing_progress or {})
            if progress.get("job_id") != job_id:
                logger.info("Discarding stale consultation extraction job %s", job_id)
                return
            usage = result.get("usage")
            if isinstance(usage, dict) and usage:
                progress["claude_usage"] = usage
            else:
                logger.warning(
                    "Claude response omitted token usage metrics: session=%s job=%s",
                    session_id,
                    job_id,
                )

            draft_res = await db.execute(
                select(CasesheetDraft)
                .where(CasesheetDraft.session_id == session_id)
                .with_for_update()
            )
            draft_row = draft_res.scalar_one_or_none()
            if not draft_row:
                raise RuntimeError("Casesheet draft is missing")

            current = dict(draft_row.draft or {})
            next_revision = _draft_revision(current) + 1
            section_meta = dict(current.get("_section_meta") or {})
            populated_sections = set()
            for section in CONSULTATION_SECTIONS:
                section_data = _finalize_section_output(section, sections[section], transcript)
                current[section] = section_data
                if _has_clinical_content(section_data):
                    populated_sections.add(section)
                section_meta[section] = {
                    "source": "claude",
                    "status": "mapped",
                    "transcript_revision": transcript_revision,
                    "draft_revision": next_revision,
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                }

            if not populated_sections:
                raise RuntimeError("Claude did not map any clinical facts from the transcript")

            raw_transcripts = dict(current.get("_raw_transcripts") or {})
            raw_transcripts["consultation"] = transcript
            current["_raw_transcripts"] = raw_transcripts
            current["_section_meta"] = section_meta
            current["_draft_revision"] = next_revision
            current["_clarifications"] = _build_clarifications(
                result.get("clarifications"), sections, next_revision
            )
            current["_workflow"] = {
                "type": "consultation_v1",
                "provider": "claude",
                "transcript_revision": transcript_revision,
                "draft_revision": next_revision,
                "review_status": "pending",
                "required_review_sections": sorted(populated_sections),
                "reviewed_sections": [],
            }
            current["prescription_sheet"] = _synthesize_prescription_sheet(current)
            apply_protocol_boundaries(current)
            salvage_cross_section_fields(current)
            draft_row.draft = current
            session.status = SessionStatus.SECTION_REVIEW
            session.last_error = None
            session.processing_progress = {
                **progress,
                "stage": "section_review",
                "draft_revision": next_revision,
                "sections_done": len(populated_sections),
                "total_sections": len(CONSULTATION_SECTIONS),
                "error": None,
            }
            await db.commit()
    except Exception as exc:
        logger.exception(
            "Consultation extraction failed: session=%s job=%s",
            session_id,
            job_id,
        )
        async with AsyncSessionLocal() as db:
            session_res = await db.execute(
                select(CasesheetSession)
                .where(CasesheetSession.id == session_id)
                .with_for_update()
            )
            session = session_res.scalar_one_or_none()
            if session:
                progress = dict(session.processing_progress or {})
                if progress.get("job_id") == job_id:
                    session.status = SessionStatus.TRANSCRIPT_REVIEW
                    session.last_error = str(exc)[:2000]
                    session.processing_progress = {
                        **progress,
                        "stage": "extraction_failed",
                        "error": str(exc)[:2000],
                    }
                    await db.commit()


def _has_clinical_content(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, (list, tuple)):
        return any(_has_clinical_content(item) for item in value)
    if isinstance(value, dict):
        return any(
            _has_clinical_content(item)
            for key, item in value.items()
            if not str(key).startswith("_")
        )
    return True


async def _process_audio_background(session_id: str, section: str, audio_bytes: bytes, language: Optional[str]) -> None:
    from app.config.database import AsyncSessionLocal
    async with AsyncSessionLocal() as db:
        try:
            whisper_prompt = WHISPER_INITIAL_PROMPTS.get(section)
            transcript = await transcribe_audio(audio_bytes, language=language, initial_prompt=whisper_prompt)
            logger.info(f"Background: transcript len={len(transcript)} section={section}")
            section_data = await llm_service.extract_section(section, transcript)
            result = await db.execute(select(CasesheetDraft).where(CasesheetDraft.session_id == session_id))
            draft_row = result.scalar_one_or_none()
            if draft_row:
                current = dict(draft_row.draft or {})
                _merge_section_into_draft(current, section, section_data)
                if "_raw_transcripts" not in current:
                    current["_raw_transcripts"] = {}
                current["_raw_transcripts"][section] = transcript
                draft_row.draft = current
                await db.commit()
        except Exception as e:
            logger.error(f"Background failed: session={session_id} section={section} error={e}")
            try:
                result = await db.execute(select(CasesheetDraft).where(CasesheetDraft.session_id == session_id))
                draft_row = result.scalar_one_or_none()
                if draft_row:
                    current = dict(draft_row.draft or {})
                    current[section] = {"_error": str(e), "_raw": ""}
                    draft_row.draft = current
                    await db.commit()
            except Exception:
                pass


async def _reprocess_transcript_background(session_id: str, section: str, transcript: str) -> None:
    from app.config.database import AsyncSessionLocal
    async with AsyncSessionLocal() as db:
        try:
            section_data = await llm_service.extract_section(section, transcript)
            result = await db.execute(select(CasesheetDraft).where(CasesheetDraft.session_id == session_id))
            draft_row = result.scalar_one_or_none()
            if draft_row:
                current = dict(draft_row.draft or {})
                _merge_section_into_draft(current, section, section_data)
                if "_raw_transcripts" not in current:
                    current["_raw_transcripts"] = {}
                current["_raw_transcripts"][section] = transcript
                draft_row.draft = current
                await db.commit()
        except Exception as e:
            logger.error(f"Retranscribe failed: session={session_id} section={section} error={e}")


async def _process_full_audio_background(
    session_id: str,
    audio_bytes: bytes,
    language: Optional[str] = None,
    mode: str = "ambient",
) -> None:
    from app.config.database import AsyncSessionLocal
    async with AsyncSessionLocal() as db:
        try:
            sess_res = await db.execute(select(CasesheetSession).where(CasesheetSession.id == session_id))
            session = sess_res.scalar_one_or_none()
            if session:
                session.status = SessionStatus.PROCESSING
                session.processing_progress = {
                    "status": "transcribing",
                    "mode": mode,
                    "sections_done": 0,
                    "total_sections": 24,
                    "transcript_length": 0,
                    "error": None,
                }
                await db.commit()

            logger.info(
                f"Ambient background: starting STT for session={session_id} "
                f"audio_size={len(audio_bytes)} mode={mode}"
            )
            transcript = await transcribe_audio(
                audio_bytes,
                language=language,
                initial_prompt=WHISPER_AMBIENT_PROMPT,
            )
            logger.info(f"Ambient STT complete for session={session_id}: transcript len={len(transcript)}")

            sess_res = await db.execute(select(CasesheetSession).where(CasesheetSession.id == session_id))
            session = sess_res.scalar_one_or_none()
            if session:
                session.processing_progress = {
                    "status": "extracting",
                    "mode": mode,
                    "sections_done": 0,
                    "total_sections": 24,
                    "transcript_length": len(transcript),
                    "raw_transcript": transcript,
                    "error": None,
                }
                await db.commit()

            sections_completed = 0
            async def on_section_done(section_key: str, section_data: Optional[dict]):
                nonlocal sections_completed
                sections_completed += 1
                try:
                    async with AsyncSessionLocal() as inner_db:
                        d_res = await inner_db.execute(select(CasesheetDraft).where(CasesheetDraft.session_id == session_id))
                        draft_row = d_res.scalar_one_or_none()
                        if draft_row and section_data:
                            current = dict(draft_row.draft or {})
                            current[section_key] = section_data
                            if "_raw_transcripts" not in current:
                                current["_raw_transcripts"] = {}
                            current["_raw_transcripts"][section_key] = transcript
                            draft_row.draft = current

                        s_res = await inner_db.execute(select(CasesheetSession).where(CasesheetSession.id == session_id))
                        sess_row = s_res.scalar_one_or_none()
                        if sess_row and sess_row.processing_progress:
                            prog = dict(sess_row.processing_progress)
                            prog["sections_done"] = sections_completed
                            sess_row.processing_progress = prog

                        await inner_db.commit()
                except Exception as inner_err:
                    logger.warning(f"Error in on_section_done callback for {section_key}: {inner_err}")

            extracted = await llm_service.extract_sections_from_full_transcript(
                transcript=transcript,
                on_section_done=on_section_done,
            )

            d_res = await db.execute(select(CasesheetDraft).where(CasesheetDraft.session_id == session_id))
            draft_row = d_res.scalar_one_or_none()
            if draft_row:
                current = dict(draft_row.draft or {})
                for k, v in extracted.items():
                    if v:
                        _merge_section_into_draft(current, k, v)
                if "_raw_transcripts" not in current:
                    current["_raw_transcripts"] = {}
                for k in extracted.keys():
                    current["_raw_transcripts"][k] = transcript

                current["prescription_sheet"] = _synthesize_prescription_sheet(current)
                draft_row.draft = current

            sess_res = await db.execute(select(CasesheetSession).where(CasesheetSession.id == session_id))
            session = sess_res.scalar_one_or_none()
            if session:
                session.status = SessionStatus.ACTIVE
                session.processing_progress = {
                    "status": "completed",
                    "mode": mode,
                    "sections_done": len(extracted),
                    "total_sections": 24,
                    "transcript_length": len(transcript),
                    "raw_transcript": transcript,
                    "error": None,
                }
            await db.commit()
            logger.info(
                f"Ambient processing finished successfully for session={session_id}, "
                f"extracted {len(extracted)} sections"
            )

        except Exception as e:
            logger.error(f"Ambient background processing failed for session={session_id}: {e}")
            try:
                sess_res = await db.execute(select(CasesheetSession).where(CasesheetSession.id == session_id))
                session = sess_res.scalar_one_or_none()
                if session:
                    session.status = SessionStatus.ACTIVE
                    session.processing_progress = {
                        "status": "failed",
                        "mode": mode,
                        "sections_done": 0,
                        "total_sections": 24,
                        "transcript_length": 0,
                        "error": str(e),
                    }
                    await db.commit()
            except Exception:
                pass


async def _process_batch_audio_background(
    session_id: str,
    audio_bytes: bytes,
    batch_index: int,
    job_id: str,
    batch_revision: int,
    language: Optional[str] = None,
    mode: str = "monologue",
) -> None:
    from app.config.database import AsyncSessionLocal

    batch_key = f"batch_{batch_index}"
    batch_sections = list(AMBIENT_BATCH_GROUPS.get(batch_index, []))
    batch_total = len(batch_sections)
    batch_started = time.perf_counter()

    await evaluation_capture.capture_batch_audio(
        session_id=session_id,
        batch_index=batch_index,
        job_id=job_id,
        audio_bytes=audio_bytes,
        metadata={
            "batch_revision": batch_revision,
            "language_requested": language,
            "mode": mode,
        },
    )

    async def _update_progress(status: str, **updates: Any) -> bool:
        """Update only the current attempt; stale jobs become harmless."""
        async with AsyncSessionLocal() as update_db:
            result = await update_db.execute(
                select(CasesheetSession)
                .where(CasesheetSession.id == session_id)
                .with_for_update()
            )
            session = result.scalar_one_or_none()
            if not _is_current_batch_job(session, batch_key, job_id):
                logger.info("Discarding stale Batch %s job %s progress update", batch_index, job_id)
                return False
            progress = dict(session.processing_progress or {})
            info = dict(progress.get(batch_key) or {})
            info.update(updates)
            info.update({
                "status": status,
                "batch_index": batch_index,
                "job_id": job_id,
                "revision": batch_revision,
                "mode": mode,
                "total_sections": batch_total,
            })
            progress[batch_key] = info
            progress["sections_done"] = info.get("sections_done", 0)
            progress["current_section"] = info.get("current_section")
            session.processing_progress = progress
            _refresh_session_processing_state(session)
            await update_db.commit()
            return True

    try:
        if not await _update_progress("transcribing", sections_done=0, transcript_length=0, error=None):
            await evaluation_capture.append_event(
                session_id,
                "batch_job_stale_before_transcription",
                {"batch_index": batch_index, "job_id": job_id},
            )
            return

        asr_started = time.perf_counter()
        transcript = await transcribe_audio(
            audio_bytes,
            language=language,
            initial_prompt=WHISPER_BATCH_PROMPTS.get(batch_index, WHISPER_AMBIENT_PROMPT),
        )
        asr_seconds = time.perf_counter() - asr_started
        if not transcript or not transcript.strip():
            raise RuntimeError("speech-to-text returned an empty transcript")
        await evaluation_capture.write_job_artifact(
            session_id,
            batch_index,
            job_id,
            "asr_transcript.json",
            {
                "transcript": transcript,
                "language_requested": language,
                "duration_seconds": round(asr_seconds, 6),
                "completed_at": datetime.utcnow().isoformat(),
            },
        )
        logger.info("Batch %s STT complete for session=%s: len=%s", batch_index, session_id, len(transcript))

        if not await _update_progress(
            "extracting",
            sections_done=0,
            transcript_length=len(transcript),
            error=None,
        ):
            return

        sections_done_counter = 0

        async def _on_sec_done(sec_key: str, _sec_data: Any) -> None:
            nonlocal sections_done_counter
            sections_done_counter += 1
            try:
                await _update_progress(
                    "extracting",
                    sections_done=sections_done_counter,
                    current_section=sec_key,
                )
            except Exception as poll_err:
                logger.debug("Progress update callback error: %s", poll_err)

        extraction_started = time.perf_counter()
        trace_token = begin_llm_trace(session_id, batch_index, job_id)
        extraction_error: Optional[Exception] = None
        try:
            batch_results = await llm_service.extract_batch_transcript(
                batch_index,
                transcript,
                on_section_done=_on_sec_done,
            )
        except Exception as exc:
            extraction_error = exc
            batch_results = {}
        finally:
            llm_trace = end_llm_trace(trace_token)
        extraction_seconds = time.perf_counter() - extraction_started

        await evaluation_capture.write_job_artifact(
            session_id,
            batch_index,
            job_id,
            "llm_trace.json",
            {"entries": llm_trace},
        )
        await evaluation_capture.write_job_artifact(
            session_id,
            batch_index,
            job_id,
            "segmented_transcripts.json",
            batch_results.get("_raw_section_transcripts") or {},
        )
        await evaluation_capture.write_job_artifact(
            session_id,
            batch_index,
            job_id,
            "extracted_sections.json",
            {
                "sections": {
                    section: batch_results[section]
                    for section in batch_sections
                    if section in batch_results
                },
                "section_statuses": batch_results.get("_section_statuses") or {},
                "batch_error": batch_results.get("_batch_error"),
            },
        )
        await evaluation_capture.write_job_artifact(
            session_id,
            batch_index,
            job_id,
            "timings.json",
            {
                "asr_seconds": round(asr_seconds, 6),
                "extraction_seconds": round(extraction_seconds, 6),
                "elapsed_seconds_at_extraction_end": round(time.perf_counter() - batch_started, 6),
            },
        )
        if extraction_error is not None:
            raise extraction_error
        if batch_results.get("_batch_error"):
            raise RuntimeError(str(batch_results["_batch_error"]))

        # Commit the complete batch result atomically.  A re-record replaces
        # the prior AI result for *this batch's* sections; it cannot leave old
        # pulse/procedure rows mixed with the corrected recording.
        async with AsyncSessionLocal() as write_db:
            session_res = await write_db.execute(
                select(CasesheetSession)
                .where(CasesheetSession.id == session_id)
                .with_for_update()
            )
            session = session_res.scalar_one_or_none()
            if not _is_current_batch_job(session, batch_key, job_id):
                logger.info("Discarding stale Batch %s job %s result", batch_index, job_id)
                return

            draft_res = await write_db.execute(
                select(CasesheetDraft)
                .where(CasesheetDraft.session_id == session_id)
                .with_for_update()
            )
            draft_row = draft_res.scalar_one_or_none()
            if not draft_row:
                raise RuntimeError("casesheet draft is missing")

            current = dict(draft_row.draft or {})
            batch_runs = current.setdefault("_batch_runs", {})

            progress = dict(session.processing_progress or {})
            job_info = dict(progress.get(batch_key) or {})
            submitted_revision = int(job_info.get("submitted_draft_revision") or 0)
            statuses, next_revision, raw_key = _apply_batch_result_to_draft(
                current,
                batch_sections=batch_sections,
                batch_results=batch_results,
                batch_index=batch_index,
                job_id=job_id,
                submitted_revision=submitted_revision,
                transcript=transcript,
            )
            apply_protocol_boundaries(current)
            salvage_cross_section_fields(current)
            draft_row.draft = current

            requires_review = any(
                isinstance(value, dict) and value.get("status") in _REVIEW_SECTION_STATUSES
                for value in statuses.values()
            )
            run_record = {
                "job_id": job_id,
                "revision": batch_revision,
                "status": "completed",
                "requires_review": requires_review,
                "transcript_key": raw_key,
                "transcript_length": len(transcript),
                "section_statuses": statuses,
                "completed_at": datetime.utcnow().isoformat(),
                "pipeline": "batch_section_evidence_v2",
            }
            history = batch_runs.setdefault(batch_key, [])
            if not isinstance(history, list):
                history = []
                batch_runs[batch_key] = history
            history.append(run_record)

            job_info.update({
                "status": "completed",
                "sections_done": batch_total,
                "transcript_length": len(transcript),
                "section_statuses": statuses,
                "requires_review": requires_review,
                "error": None,
                "completed_at": datetime.utcnow().isoformat(),
            })
            progress[batch_key] = job_info
            session.processing_progress = progress
            _refresh_session_processing_state(session)
            await write_db.commit()

        await evaluation_capture.write_job_artifact(
            session_id,
            batch_index,
            job_id,
            "committed_draft.json",
            {
                "draft_revision": next_revision,
                "draft": current,
                "committed_at": datetime.utcnow().isoformat(),
            },
        )
        await evaluation_capture.append_event(
            session_id,
            "batch_job_completed",
            {
                "batch_index": batch_index,
                "job_id": job_id,
                "batch_revision": batch_revision,
                "draft_revision": next_revision,
                "total_seconds": round(time.perf_counter() - batch_started, 6),
                "requires_review": requires_review,
            },
        )

        logger.info(
            "Batch %s job %s completed for session=%s: %s mapped sections",
            batch_index,
            job_id,
            session_id,
            sum(1 for value in statuses.values() if value.get("status") == "mapped"),
        )

    except Exception as exc:
        logger.error(
            "Batch %s job %s failed for session=%s: %s",
            batch_index,
            job_id,
            session_id,
            exc,
            exc_info=True,
        )
        try:
            await _update_progress("failed", error=str(exc), failed_at=datetime.utcnow().isoformat())
        except Exception:
            logger.exception("Unable to persist Batch %s failure state", batch_index)
        await evaluation_capture.write_job_artifact(
            session_id,
            batch_index,
            job_id,
            "failure.json",
            {
                "error_type": type(exc).__name__,
                "error": str(exc),
                "failed_at": datetime.utcnow().isoformat(),
                "total_seconds": round(time.perf_counter() - batch_started, 6),
            },
        )




async def _get_session(db: AsyncSession, session_id: str) -> CasesheetSession:
    result = await db.execute(select(CasesheetSession).where(CasesheetSession.id == session_id))
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail=f"Session {session_id} not found")
    return session


def _today() -> str:
    return date.today().isoformat()



def _today() -> str:
    return date.today().isoformat()


def _as_list(value: Any) -> list:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    if isinstance(value, tuple):
        return list(value)
    if isinstance(value, str):
        return [value] if value.strip() else []
    return [value]


def _clean(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, dict):
        parts = []
        for key, val in value.items():
            if val in (None, "", [], {}):
                continue
            parts.append(f"{key}: {_clean(val)}")
        return "; ".join(parts)
    if isinstance(value, list):
        return ", ".join(_clean(item) for item in value if _clean(item))
    return str(value)


def _join(value: Any, sep: str = ", ") -> str:
    return sep.join(_clean(item) for item in _as_list(value) if _clean(item))


def _join_lines(value: Any) -> str:
    return _join(value, sep="\n")


def _num_or_none(value: Any):
    if value in (None, ""):
        return None
    if isinstance(value, (int, float)):
        return value
    try:
        return float(str(value).replace(",", "").strip())
    except Exception:
        return None


def _parse_measurement_to_cm(val: Any, raw_text: str = "", field_name: str = "") -> Optional[float]:
    if val not in (None, ""):
        if isinstance(val, (int, float)):
            num = float(val)
            if field_name in ["wrist", "waist", "fore_arm", "hip"] and num < 50:
                return round(num * 2.54, 1)
            return round(num, 1)
        val_str = str(val).lower().strip()
        match = re.search(r"([\d.]+)\s*(in|inch|inches|cm)?", val_str)
        if match:
            num = float(match.group(1))
            unit = match.group(2) or ""
            if unit in ["in", "inch", "inches"] or (num < 50 and "cm" not in val_str and field_name in ["wrist", "waist", "fore_arm", "hip"]):
                return round(num * 2.54, 1)
            return round(num, 1)

    if raw_text and field_name:
        aliases = {
            "wrist": [r"wrist"],
            "waist": [r"waist"],
            "fore_arm": [r"forearm", r"fore arm"],
            "hip": [r"hip", r"hips"]
        }
        for alias in aliases.get(field_name, [field_name]):
            pattern = rf"\b{alias}\b\s*[:\-=]?\s*([\d.]+)\s*(in|inch|inches|cm)?"
            match = re.search(pattern, raw_text, re.IGNORECASE)
            if match:
                num = float(match.group(1))
                unit = (match.group(2) or "").lower()
                if unit in ["in", "inch", "inches"] or (num < 50 and "cm" not in unit):
                    return round(num * 2.54, 1)
                return round(num, 1)

    return None


def _extract_blood_group(val: Any, raw_text: str = "") -> Optional[str]:
    if val not in (None, "", "null"):
        v_str = str(val).strip()
        match = re.search(r"^(AB|A|B|O)\s*(\+|\-|\bpositive|\bnegative|\bplus|\bminus)", v_str, re.IGNORECASE)
        if match:
            bg = match.group(1).upper()
            rh_raw = match.group(2).lower()
            rh = "+" if ("pos" in rh_raw or "+" in rh_raw or "plus" in rh_raw) else "-"
            return f"{bg}{rh}"
        if v_str.upper() in ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"]:
            return v_str.upper()

    if raw_text:
        match = re.search(r"\bblood\s*group\s*(is|:|=)?\s*(AB|A|B|O)\s*(\+|\-|\bpositive|\bnegative|\bplus|\bminus)?", raw_text, re.IGNORECASE)
        if match:
            rh_raw = (match.group(3) or "").lower()
            if not rh_raw:
                return None
            bg = match.group(2).upper()
            rh = "+" if ("pos" in rh_raw or "+" in rh_raw or "plus" in rh_raw) else "-"
            return f"{bg}{rh}"

    return None


def _normalize_erp_case_type(value: Any) -> str:
    case_type = _clean(value)
    if not case_type:
        return "Integrated"

    canonical_values = {option.casefold(): option for option in ERP_CASE_TYPE_OPTIONS}
    normalized = canonical_values.get(case_type.casefold())
    if normalized is None:
        allowed = ", ".join(ERP_CASE_TYPE_OPTIONS)
        raise ValueError(
            f"Unsupported ERPNext case_type '{case_type}'. Allowed values: {allowed}."
        )
    return normalized


def _normalize_erp_diet_type(value: Any) -> Optional[SGPDietType]:
    diet_type = _clean(value)
    if not diet_type:
        return None
    return ERP_DIET_TYPE_ALIASES.get(diet_type.casefold())


def _map_erp_diet_weeks(items: Any) -> List[SGPEncounterDietWeek]:
    mapped_rows: List[SGPEncounterDietWeek] = []
    for index, item in enumerate(_as_list(items), start=1):
        if not isinstance(item, dict):
            raise ValueError(f"ERPNext diet week {index} must be an object.")

        week_range = _clean(item.get("week_range"))
        if not week_range and item.get("no_of_weeks"):
            week_range = f"Week {_clean(item.get('no_of_weeks'))}"
        diet_type = _normalize_erp_diet_type(
            item.get("diet_type") or item.get("diet_item")
        )
        if not week_range or diet_type is None:
            allowed = ", ".join(ERP_DIET_TYPE_OPTIONS)
            raise ValueError(
                f"ERPNext diet week {index} requires a week range and a valid "
                f"diet type ({allowed})."
            )

        mapped_rows.append({
            "week_range": week_range,
            "diet_type": diet_type,
            "diet_items": _clean(item.get("diet_items") or item.get("instructions")),
            "notes": _clean(item.get("notes")),
        })
    return mapped_rows


def _clean_pulse_severity(val: Any) -> Optional[str]:
    if not val:
        return None
    s = str(val).lower().strip()
    if s in ["none", "null", "-", "nil"]:
        return None
    if "very mild" in s or "very_mild" in s or "low" in s or "mild to very mild" in s:
        return "very_mild"
    if "mild moderate" in s or "mild-moderate" in s or "mild to moderate" in s:
        return "mild_moderate"
    if "moderate severe" in s or "moderate-severe" in s or "moderate to severe" in s:
        return "moderate_severe"
    if "mild" in s or "mile" in s:
        return "mild"
    if "moderate" in s or "mod" in s:
        return "moderate"
    if "severe" in s or "sev" in s:
        return "severe"
    return s


def _parse_and_repair_pulse_systems(pulse_raw: Any, raw_transcript: str = "") -> list:
    # Extraction, draft review and ERP export must use the same parser.  The
    # former legacy repair path collapsed LI/SI into LISI and could therefore
    # change a correct review screen into a wrong ERP payload at finalization.
    source = pulse_raw if isinstance(pulse_raw, dict) else {"systems": pulse_raw or []}
    return normalize_pulse_diagnosis(source, raw_transcript).get("systems", [])


def _format_pulse(pulse: Any) -> str:
    if isinstance(pulse, dict):
        overall = pulse.get("overall_vpk") or {}
        systems = pulse.get("systems") or []
        parts = []
        if isinstance(overall, dict) and overall.get("dominance"):
            parts.append(f"Overall VPK Dominance: {_clean(overall.get('dominance'))}")
        sys_parts = []
        for p in _as_list(systems):
            if not isinstance(p, dict):
                continue
            sys_info = []
            if p.get("system"):
                sys_info.append(_clean(p.get("system")))
            if p.get("vata"):
                sys_info.append(f"V={p.get('vata')}")
            if p.get("pitta"):
                sys_info.append(f"P={p.get('pitta')}")
            if p.get("kapha"):
                sys_info.append(f"K={p.get('kapha')}")
            if sys_info:
                sys_parts.append(" ".join(sys_info))
        if sys_parts:
            parts.append("Systems: " + " | ".join(sys_parts))
        return " • ".join(parts)

    lines = []
    for p in _as_list(pulse):
        if not isinstance(p, dict):
            continue
        parts = []
        if p.get("system"):
            parts.append(_clean(p.get("system")))
        if p.get("vata"):
            parts.append(f"V={p.get('vata')}")
        if p.get("pitta"):
            parts.append(f"P={p.get('pitta')}")
        if p.get("kapha"):
            parts.append(f"K={p.get('kapha')}")
        if parts:
            lines.append(" ".join(parts))
    return " | ".join(lines)


def _format_medicines_from_current(items: Any, system_filter: Optional[str] = None) -> str:
    lines = []
    for m in _as_list(items):
        if not isinstance(m, dict):
            if m and not system_filter:
                lines.append(_clean(m))
            continue
        if system_filter:
            system = _clean(m.get("system")).lower()
            if system_filter.lower() not in system:
                continue
        name = _clean(m.get("name"))
        if not name:
            continue
        parts = [name]
        dose = _clean(m.get("dose") or m.get("dosage"))
        if dose:
            parts.append(dose)
        for key in [
            "frequency",
            "route",
            "duration",
            "timing",
            "indication",
            "adherence",
            "remarks",
        ]:
            value = _clean(m.get(key))
            if value:
                parts.append(value)
        lines.append(" ".join(parts))
    return "\n".join(lines)


def _format_medication_history(medication_history: Any) -> str:
    if not isinstance(medication_history, dict):
        return _clean(medication_history)

    groups = (
        (
            "Current medicines",
            medication_history.get("current_medicines")
            or medication_history.get("medicines"),
        ),
        ("Past medicines", medication_history.get("past_medicines")),
        ("Stopped medicines", medication_history.get("stopped_medicines")),
        (
            "Recommended but not started",
            medication_history.get("recommended_medicines")
            or medication_history.get("not_started_medicines"),
        ),
        (
            "OTC or self-medication",
            medication_history.get("otc_or_self_medication"),
        ),
    )
    sections = []
    for label, items in groups:
        formatted = _format_medicines_from_current(items)
        if formatted:
            sections.append(f"{label}:\n{formatted}")

    summary = _clean(
        medication_history.get("medication_summary")
        or medication_history.get("summary")
    )
    if summary:
        sections.append(f"Summary:\n{summary}")
    return "\n\n".join(sections)


def _format_text_items(items: Any) -> str:
    lines = []
    item_fields = (
        "name",
        "item",
        "medicine",
        "details",
        "frequency",
        "duration",
        "quantity",
        "timing",
        "instructions",
        "remarks",
    )
    for item in _as_list(items):
        if isinstance(item, dict):
            parts = [_clean(item.get(key)) for key in item_fields]
            text = " — ".join(dict.fromkeys(part for part in parts if part))
        else:
            text = _clean(item)
        if text:
            lines.append(text)
    return "\n".join(lines)


def _format_sgp_rx(items: Any) -> str:
    lines = []
    for m in _as_list(items):
        if not isinstance(m, dict):
            if m:
                lines.append(_clean(m))
            continue
        name = _clean(m.get("name"))
        if not name:
            continue
        doses = []
        if m.get("dose_morning"):
            doses.append(f"M:{m.get('dose_morning')}")
        if m.get("dose_afternoon"):
            doses.append(f"A:{m.get('dose_afternoon')}")
        if m.get("dose_evening"):
            doses.append(f"E:{m.get('dose_evening')}")
        if m.get("dose_night"):
            doses.append(f"N:{m.get('dose_night')}")
        dose = _clean(m.get("dose") or m.get("dosage"))
        if dose:
            doses.append(dose)
        if m.get("frequency"):
            doses.append(_clean(m.get("frequency")))
        if m.get("quantity_mg"):
            doses.append(_clean(m.get("quantity_mg")))
        if m.get("start_week"):
            doses.append(f"Start week: {_clean(m.get('start_week'))}")
        weeks = _as_list(m.get("weeks"))
        week_schedule = [
            f"W{index}: {_clean(value)}"
            for index, value in enumerate(weeks, start=1)
            if _clean(value)
        ]
        if week_schedule:
            doses.append("Schedule: " + ", ".join(week_schedule))
        if m.get("remarks"):
            doses.append(_clean(m.get("remarks")))
        lines.append(" ".join([name] + doses))
    return "\n".join(lines)


def _norm_key(text: Any) -> str:
    """Spelling-tolerant key (Vasti/Vasthi, Virechana/Virechanam) for dedupe."""
    return re.sub(r"[^a-z]", "", _clean(text).casefold().replace("th", "t").replace("h", ""))


_PROTOCOL_NAME_KEYS = ("item_name", "name", "procedure", "item", "medicine")
_PROTOCOL_DETAIL_KEYS = (
    "category_label", "details", "volume_or_quantity", "quantity",
    "frequency_and_schedule", "frequency", "duration", "timing",
    "preparation_instructions", "instructions", "remarks",
)


def _format_protocol_items(items: Any, summary: Any = None) -> str:
    """One line per dictated item: name — quantity — schedule — instructions.

    Reads both the current detox schema (`item_name`, `volume_or_quantity`,
    `frequency_and_schedule`, `preparation_instructions`) and the older keys,
    keeps items that carry only a name, and never repeats a value.
    """
    lines: List[str] = []
    names: List[str] = []
    for item in _as_list(items):
        if isinstance(item, dict):
            name = next((_clean(item.get(k)) for k in _PROTOCOL_NAME_KEYS if _clean(item.get(k))), "")
            parts: List[str] = [name] if name else []
            seen = {_norm_key(name)} if name else set()
            for key in _PROTOCOL_DETAIL_KEYS:
                value = _clean(item.get(key))
                if value and _norm_key(value) not in seen:
                    seen.add(_norm_key(value))
                    parts.append(value)
            if parts:
                lines.append(" — ".join(parts))
                if name:
                    names.append(name)
        elif item:
            text = _clean(item)
            lines.append(text)
            names.append(text)
    summary_text = _clean(summary)
    if summary_text:
        if _norm_key(summary_text) not in _norm_key("\n".join(lines)):
            lines.append(summary_text)
    return "\n".join(lines)


def _protocol_canon(text: Any) -> str:
    from app.casesheet.clinical_intelligence import classify_protocol_item

    raw = _clean(text)
    if not raw:
        return ""
    _cat, canon = classify_protocol_item(raw)
    return _norm_key(canon) if canon else ""


def _without_listed_protocols(items: Any, *sections: Any) -> List[Any]:
    """Drop home-remedy entries that are already listed as a detox or
    panchakarma item, so one dictated therapy is not printed twice."""
    listed = set()
    listed_names = set()
    for sec in sections:
        if not isinstance(sec, dict):
            continue
        for key in ("detox_items", "procedures", "sessions", "exercises"):
            for it in _as_list(sec.get(key)):
                names = (
                    [_clean(it.get(nk)) for nk in _PROTOCOL_NAME_KEYS]
                    if isinstance(it, dict)
                    else [_clean(it)]
                )
                for nm in names:
                    if nm:
                        c = _protocol_canon(nm)
                        if c:
                            listed.add(c)
                        if len(_norm_key(nm)) >= 5:
                            listed_names.add(_norm_key(nm))
    kept = []
    for it in _as_list(items):
        text = it if isinstance(it, str) else " ".join(_clean(v) for v in it.values()) if isinstance(it, dict) else _clean(it)
        c = _protocol_canon(text)
        if c and c in listed:
            continue
        nk = _norm_key(text)
        if nk and any(n in nk for n in listed_names):
            continue
        kept.append(it)
    return kept


def _format_panchakarma(panca: Any) -> str:
    if not isinstance(panca, dict):
        return _clean(panca)
    lines = []
    for s in _as_list(panca.get("sessions") or panca.get("procedures")):
        if not isinstance(s, dict):
            if s:
                lines.append(_clean(s))
            continue
        parts = []
        seen_keys: set = set()
        for key in [
            "procedure", "name", "details", "companion_procedure",
            "body_site", "laterality",
        ]:
            if s.get(key):
                value = _clean(s.get(key))
                nk = _norm_key(value)
                if nk and nk not in seen_keys:
                    seen_keys.add(nk)
                    parts.append(value)
        if s.get("session_count"):
            parts.append(f"x{s.get('session_count')}")
        if s.get("quantity"):
            parts.append(_clean(s.get("quantity")))
        if s.get("status"):
            parts.append(_clean(s.get("status")))
        if s.get("frequency"):
            parts.append(_clean(s.get("frequency")))
        if s.get("duration"):
            parts.append(_clean(s.get("duration")))
        if s.get("oils_or_ingredients"):
            parts.append("with " + _join(s.get("oils_or_ingredients")))
        if s.get("instructions"):
            parts.append(_clean(s.get("instructions")))
        if s.get("temperature_celsius"):
            parts.append(f"{s.get('temperature_celsius')} deg C")
        if s.get("remarks"):
            parts.append(_clean(s.get("remarks")))
        if parts:
            lines.append(" ".join(parts))
    summary = _clean(panca.get("summary") or panca.get("overall_remarks"))
    if summary and _norm_key(summary) not in _norm_key("\n".join(lines)):
        # A summary already contained in the listed sessions is dropped.
        lines.append(summary)
    return "\n".join(lines)


def _format_allergy_list(items: Any) -> list:
    results = []
    for item in _as_list(items):
        if not isinstance(item, dict):
            val = _clean(item)
            if val and val.lower() not in [r.lower() for r in results]:
                results.append(val)
            continue
        substance = _clean(item.get("substance") or item.get("allergen") or item.get("name"))
        if not substance:
            continue
        severity = _clean(item.get("severity"))
        status = _clean(item.get("status"))
        details = [x for x in [severity, status] if x and x.lower() != "unknown"]
        formatted = f"{substance} ({', '.join(details)})" if details else substance
        if not any(substance.lower() in ex.lower() for ex in results):
            results.append(formatted)
    return results


def _format_family_history(items: Any) -> str:
    lines = []
    for item in _as_list(items):
        if isinstance(item, dict):
            relation = _clean(item.get("relation"))
            condition = _clean(item.get("condition"))
            status = _clean(item.get("status"))
            notes = _clean(item.get("notes") or item.get("note"))
            ayurvedic_name = _clean(item.get("ayurvedic_name"))
            duration = _clean(item.get("duration"))
            detail = ", ".join(
                value
                for value in (condition, ayurvedic_name, duration, status, notes)
                if value
            )
            if relation and detail:
                lines.append(f"{relation}: {detail}")
            elif detail:
                lines.append(detail)
            elif relation:
                lines.append(relation)
        else:
            value = _clean(item)
            if value:
                lines.append(value)
    return "\n".join(lines)


def _text_key(text: Any) -> str:
    return re.sub(r"[^a-z0-9]", "", _clean(text).casefold())


def _is_repeat(candidate: str, seen: list[str]) -> bool:
    """True when `candidate` only restates text that is already there."""
    key = _text_key(candidate)
    if not key:
        return True
    for prior in seen:
        if key in prior:
            return True
        if len(key) >= 80 and len(prior) >= 80:
            # Near-identical long passages (the model re-wording its own summary).
            if difflib.SequenceMatcher(None, key, prior, autojunk=False).ratio() >= 0.8:
                return True
    return False


def _unwrap_summary(value: Any) -> Any:
    """{"summary": "..."} -> "..."; a model sometimes nests a scalar field."""
    if isinstance(value, dict) and set(value) == {"summary"}:
        return value["summary"]
    return value


def _format_structured_text(
    data: Any,
    excluded_keys: Optional[set[str]] = None,
    already_said: str = "",
) -> str:
    """Key: value lines.  With `already_said`, a value that only repeats it (or an
    earlier line) is left out, so the same dictation is never printed twice."""
    if not isinstance(data, dict):
        return _clean(data)
    excluded = excluded_keys or set()
    seen = [_text_key(already_said)] if already_said else []
    lines = []
    for key, value in data.items():
        if key in excluded or value in (None, "", [], {}):
            continue
        text = _clean(_unwrap_summary(value))
        if text.lower().startswith("summary: "):
            text = text[len("summary: "):].strip()
        if not text:
            continue
        if seen and _is_repeat(text, seen):
            continue
        seen.append(_text_key(text))
        lines.append(f"{key.replace('_', ' ').title()}: {text}")
    return "\n".join(lines)


def _format_summary_with_details(data: Any) -> str:
    if not isinstance(data, dict):
        return _clean(data)
    summary = _clean(data.get("summary"))
    details = _format_structured_text(
        data, excluded_keys={"summary"}, already_said=summary
    )
    return "\n".join(part for part in (summary, details) if part)


def _dedupe_texts(items: Any) -> list[str]:
    """Drop repeats, and entries that are only part of a longer entry."""
    texts = [t for t in (_clean(i) for i in _as_list(items)) if t]
    kept: list[str] = []
    for text in sorted(texts, key=len, reverse=True):
        if not _is_repeat(text, [_text_key(k) for k in kept]):
            kept.append(text)
    order = {t: i for i, t in enumerate(texts)}
    return sorted(kept, key=lambda t: order.get(t, 0))


def _format_exam_dict(exam: Any, prefix: str = "") -> str:
    if not isinstance(exam, dict):
        val = _clean(exam)
        return f"{prefix}: {val}" if val and prefix else val
    parts = []
    for key, val in exam.items():
        if key == "needs_doctor_confirmation" or val in (None, "", [], {}, "unknown", "absent"):
            continue
        clean_key = key.replace("_", " ").capitalize()
        clean_val = _clean(val)
        if clean_val:
            parts.append(f"{clean_key}: {clean_val}")
    res = "; ".join(parts)
    return f"{prefix}: {res}" if res and prefix else res

def _synthesize_prescription_sheet(draft: Dict[str, Any]) -> Dict[str, Any]:
    existing_rx = draft.get("prescription_sheet") if isinstance(draft.get("prescription_sheet"), dict) else {}
    existing_qs = existing_rx.get("quick_summary") if isinstance(existing_rx.get("quick_summary"), dict) else {}
    existing_dreg = existing_rx.get("daily_regimen") if isinstance(existing_rx.get("daily_regimen"), dict) else {}

    raw_dietwk = existing_rx.get("diet_plan_weeks") if isinstance(existing_rx.get("diet_plan_weeks"), list) else []

    def _normalize_diet_week(dw: Any) -> dict:
        if not isinstance(dw, dict):
            return {}
        return {
            "week_range": _clean(dw.get("week_range") or dw.get("no_of_weeks") or ""),
            "diet_type": _clean(dw.get("diet_type") or dw.get("diet_item") or ""),
            "diet_items": _clean(dw.get("diet_items") or dw.get("instructions") or ""),
            "start_week": _clean(dw.get("start_week") or ""),
        }

    existing_dietwk = [_normalize_diet_week(dw) for dw in raw_dietwk if isinstance(dw, dict) and (dw.get("diet_type") or dw.get("diet_item"))]

    treat = draft.get("treatment_and_background") or {}
    medhist = draft.get("medication_history") or {}
    panca = draft.get("panchakarma") or {}
    inv = draft.get("investigation_reports") or {}
    ap = draft.get("assessment_and_plan") or {}
    plan = ap.get("plan") if isinstance(ap, dict) else {}
    plan = plan or {}
    detox = draft.get("detox_procedures") or {}
    ex = draft.get("exercises_yoga") or {}
    fup = draft.get("followup_details") or {}
    plan_fup = plan.get("follow_up") if isinstance(plan, dict) else {}
    plan_fup = plan_fup or {}
    dictated_dietwk = plan.get("diet_plan_weeks") if isinstance(plan, dict) else []
    if not existing_dietwk and isinstance(dictated_dietwk, list):
        existing_dietwk = [
            _normalize_diet_week(dw)
            for dw in dictated_dietwk
            if isinstance(dw, dict) and (dw.get("diet_type") or dw.get("diet_item"))
        ]

    allopathic_meds = existing_qs.get("allopathy_medicines")
    if not allopathic_meds:
        allopathic_from_treat = _format_medicines_from_current(treat.get("current_medications") if isinstance(treat, dict) else [])
        allopathic_from_medhist = _format_medicines_from_current(medhist.get("current_medicines") if isinstance(medhist, dict) else [], system_filter="allopathic")
        allopathic_meds = "\n".join(x for x in [allopathic_from_treat, allopathic_from_medhist] if x) or None

    pk_summary = existing_qs.get("panchakarma")
    if not pk_summary and isinstance(panca, dict):
        sessions = panca.get("sessions") or []
        if sessions:
            pk_summary = "\n".join([
                f"• {s.get('procedure') or s.get('name') or s.get('details') or ''}"
                + (f" ({s.get('session_count')} sessions)" if s.get("session_count") is not None else "")
                for s in sessions
                if isinstance(s, dict) and (s.get("procedure") or s.get("name") or s.get("details"))
            ])
        else:
            pk_summary = _clean(panca.get("summary") or panca.get("overall_remarks")) or None

    tests_summary = existing_qs.get("tests_to_be_done")
    if not tests_summary:
        inv_list = list(plan.get("investigations") or [])
        if isinstance(inv, dict) and inv.get("investigations_advised"):
            inv_list.extend(_as_list(inv.get("investigations_advised")))
        tests_summary = ", ".join([_clean(x) for x in inv_list if _clean(x)]) or None

    others_summary = existing_qs.get("others")
    if not others_summary and isinstance(fup, dict):
        others_summary = _clean(
            fup.get("followup_notes")
            or fup.get("advised_after")
            or fup.get("followup_instructions")
        ) or None

    oils_list = []
    detox_list = []
    # Canonical oil names from the protocol registry (these are ingredients, never
    # standalone procedures). Category-first: when a structured item already carries
    # a canonical `category` from enrich_protocol_item, we trust it instead of
    # re-deriving the bucket from substring matches (which misroutes Gandusham,
    # Anutailam, and any future CAT_DETOX item whose name/display mentions "oil").
    _CANONICAL_OIL_NAMES = frozenset({
        "neelibhringadi", "nutex oil", "chandanadi thailam", "pinda tailam",
        "murivenna", "erand tailam",
    })
    def _is_schema_placeholder(val: str) -> bool:
        if not val:
            return False
        v = val.strip()
        return (
            v.lower() in ("string", "null", "string | null", "number | null")
            or ("string" in v.lower() and "|" in v)
            or ("null" in v.lower() and "|" in v and len(v) < 60)
        )
    def _looks_like_oil(name: str) -> bool:
        low = name.lower()
        # Name-only fallback: strict allowlist of canonical oil names, NOT blanket
        # substring matches on words like "oil" / "anutail" / "keera" that also
        # appear on detox items such as Gandusham (Oil Pulling) and Anutailam
        # (CAT_DETOX). For structured dicts, the category-first decision is made
        # in the caller block right below this helper (item_cat check).
        return low in _CANONICAL_OIL_NAMES

    if isinstance(detox, dict):
        raw_items = detox.get("detox_items") or detox.get("procedures") or detox.get("items") or []
        if isinstance(raw_items, str):
            raw_items = [raw_items]
        for d in _as_list(raw_items):
            if isinstance(d, dict):
                name = _clean(d.get("name") or d.get("details"))
                if not name or _is_schema_placeholder(name):
                    continue
                q = _clean(d.get("quantity")) or ""
                f = _clean(d.get("frequency")) or ""
                q_f_parts = []
                for w in (f"{q} {f}").split():
                    if not q_f_parts or w.lower() != q_f_parts[-1].lower():
                        q_f_parts.append(w)
                q_f_str = " ".join(q_f_parts).strip()
                instr = _clean(d.get("instructions") or d.get("remarks") or d.get("duration")) or ""

                header = f"• {name} ({q_f_str})" if q_f_str and q_f_str != "()" else f"• {name}"
                # Category-first: a canonical category on the item beats any
                # name substring guess. Detox-category items stay in detox_list
                # even when their name contains "oil"/"anutail"/"keera".
                item_cat = str(d.get("category") or "").strip().lower()
                if item_cat == "oil applications" or _looks_like_oil(name):
                    oils_list.append(f"{header}: {instr}" if instr else (f"{header}: As prescribed" if "anutail" not in name.lower() else header))
                else:
                    detox_list.append(f"{header}: {instr}" if instr else header)
            elif isinstance(d, str) and d.strip():
                item_str = d.strip()
                header = f"• {item_str}"
                # Bare string fallback: strict canonical-oil allowlist only.
                if _looks_like_oil(item_str):
                    oils_list.append(header)
                else:
                    detox_list.append(header)
    elif isinstance(detox, list):
        for d in detox:
            if isinstance(d, str) and d.strip():
                header = f"• {d.strip()}"
                if _looks_like_oil(d.strip()):
                    oils_list.append(header)
                else:
                    detox_list.append(header)

    oil_app = existing_dreg.get("oil_applications") or ("\n".join(oils_list) if oils_list else None)
    detox_proc = existing_dreg.get("detox_procedures") or ("\n".join(detox_list) if detox_list else None)

    home_rem = existing_dreg.get("home_remedies")
    if not home_rem:
        hr_list = plan.get("home_remedies") or []
        if hr_list:
            home_rem = "\n".join([f"• {_clean(h)}" for h in _as_list(hr_list) if _clean(h)]) or None

    breathing_ex = existing_dreg.get("breathing_exercises")
    if not breathing_ex and isinstance(ex, dict):
        raw_ex = ex.get("exercises") or []
        if isinstance(raw_ex, str):
            raw_ex = [raw_ex]
        b_list = []
        for e in _as_list(raw_ex):
            if isinstance(e, dict) and (e.get("category") == "breathing" or any(k in (_clean(e.get("name")) or "").lower() for k in ["pranayama", "breathing", "anulom", "kapalabhati", "nostril"])):
                b_list.append(f"• {e.get('name')}: {e.get('frequency') or ''} {e.get('duration_minutes') or ''} mins")
            elif isinstance(e, str) and any(k in e.lower() for k in ["pranayama", "breathing", "anulom", "kapalabhati", "nostril"]):
                b_list.append(f"• {e.strip()}")
        if b_list:
            breathing_ex = "\n".join(b_list)

    review_after = existing_rx.get("review_after")
    if not review_after:
        if isinstance(fup, dict):
            review_after = _clean(
                fup.get("next_visit")
                or fup.get("next_visit_duration")
                or fup.get("next_visit_date")
            )
        if not review_after and isinstance(plan_fup, dict):
            review_after = _clean(plan_fup.get("next_visit"))
        if not review_after and isinstance(ap, dict):
            # `review_after` is a short ERPNext Data field (140 chars max).
            # Only a short dictated phrase ("after 2 months") belongs there; a
            # full follow-up paragraph stays in the `follow_up` text field.
            candidate = _clean(ap.get("follow_up"))
            if candidate and len(candidate) <= 60 and "\n" not in candidate:
                review_after = candidate

    return {
        "quick_summary": {
            "allopathy_medicines": allopathic_meds,
            "panchakarma": pk_summary,
            "tests_to_be_done": tests_summary,
            "others": others_summary,
        },
        "daily_regimen": {
            "oil_applications": oil_app,
            "detox_procedures": detox_proc,
            "home_remedies": home_rem,
            "breathing_exercises": breathing_ex,
        },
        "diet_plan_weeks": existing_dietwk,
        "review_after": review_after,
        "needs_doctor_confirmation": existing_rx.get("needs_doctor_confirmation", []),
    }


def _normalize_supplements_weeks(supplements: Any) -> list:
    if not isinstance(supplements, list):
        supplement_list = None
        if isinstance(supplements, dict):
            for key in ("list", "supplements", "medicines", "ayurvedic_supplements"):
                if isinstance(supplements.get(key), list):
                    supplement_list = supplements[key]
                    break
        if supplement_list is None:
            return []
        supplements = supplement_list
    norm = []
    for item in supplements:
        if isinstance(item, str) and item.strip():
            # A bare named supplement is still useful, but the doctor did not
            # dictate a strength, dose, schedule or frequency.  Never invent
            # those values merely to fill the ERP child-table columns.
            norm.append({"name": item.strip(), "weeks": [""] * 8})
            continue
        if not isinstance(item, dict):
            continue
        new_item = dict(item)
        if not new_item.get("quantity_mg"):
            new_item["quantity_mg"] = str(new_item.get("quantity") or new_item.get("strength") or "").strip()
        weeks = new_item.get("weeks")
        provided_weeks = weeks if isinstance(weeks, list) else []
        new_item["weeks"] = provided_weeks[:8] + [""] * max(0, 8 - len(provided_weeks))
        norm.append(new_item)
    return norm


def _finalize_error_detail(message: str, draft: Dict[str, Any]) -> str:
    """Make a mapping failure actionable for the doctor.

    A diet week without a full diet name cannot be saved to ERPNext (its
    diet type is a required Select).  Point the doctor at the open question
    instead of showing only the technical validation text.
    """
    if "diet week" not in message.lower():
        return message
    open_diet = [
        _clean(i.get("question"))
        for i in draft.get("_clarifications") or []
        if isinstance(i, dict)
        and i.get("status") == "open"
        and "diet" in (_clean(i.get("field_path")) + " " + _clean(i.get("section"))).lower()
        and _clean(i.get("question"))
    ]
    hint = (
        "Say or type the full diet name (for example 'Pitta Pacifying Diet') for each "
        "diet week in the Diet Plan section, then finalize again."
    )
    if open_diet:
        hint += " Open question(s): " + " | ".join(open_diet)
    return f"{message} {hint}"


_NOTES_EXCLUDED_KEYS = frozenset({
    "_raw_transcripts",
    "_dictation_log",
    "_clarifications",
    "_workflow",
    "_section_meta",
})


def _pending_confirmation_text(draft: Dict[str, Any]) -> str:
    """Unresolved doctor questions, so ERPNext users can see what was unclear."""
    lines = []
    for item in draft.get("_clarifications") or []:
        if not isinstance(item, dict) or item.get("status") not in (None, "open", "pending"):
            continue
        question = _clean(item.get("question"))
        if not question:
            continue
        phrase = _clean(item.get("spoken_phrase"))
        section = _clean(item.get("section")).replace("_", " ")
        lines.append(f"[{section}] {question}" + (f' (heard: "{phrase}")' if phrase else ""))
    return "\n".join(lines)


def _supplement_dose_text(item: Dict[str, Any]) -> str:
    """Dose exactly as dictated (e.g. "1 morning, 1/2 night"); never invented."""
    parts = []
    for key, label in (
        ("dose_morning", "morning"),
        ("dose_afternoon", "afternoon"),
        ("dose_evening", "evening"),
        ("dose_night", "night"),
    ):
        val = _clean(item.get(key))
        if val and val != "--":
            parts.append(f"{val} {label}")
    if parts:
        return ", ".join(parts)
    return _clean(item.get("dose") or item.get("dosage"))


def _map_draft_to_encounter(
    patient_id: str,
    doctor_id: str,
    appointment_id: Optional[str],
    draft: Dict[str, Any],
    lead_id: Optional[str] = None,
) -> CasesheetEncounterPayload:
    import json as _json
    from app.casesheet.protocols import enrich_section_data

    for sec_key in ["detox_procedures", "panchakarma", "exercises_yoga", "assessment_and_plan"]:
        if isinstance(draft.get(sec_key), dict):
            draft[sec_key] = enrich_section_data(sec_key, draft[sec_key])

    final = draft.get("_final_case_sheet") or draft.get("final_case_sheet") or {}
    erp = final.get("erp_field_summaries") if isinstance(final, dict) else {}
    erp = erp or {}

    pat_identity = draft.get("patient_identity") or {}
    pat_name = _clean(erp.get("patient_name")) or ( _clean(pat_identity.get("patient_name")) if isinstance(pat_identity, dict) else None )
    pat_gender = _clean(erp.get("gender")) or ( _clean(pat_identity.get("gender")) if isinstance(pat_identity, dict) else None )
    pat_mobile = _clean(erp.get("mobile")) or (
        _clean(pat_identity.get("mobile") or pat_identity.get("phone"))
        if isinstance(pat_identity, dict)
        else None
    )
    pat_age = _clean(erp.get("age"))
    if not pat_age and isinstance(pat_identity, dict) and pat_identity.get("age"):
        raw_age = str(pat_identity.get("age")).strip()
        unit = str(pat_identity.get("age_unit") or "").strip()
        if unit and unit.lower() not in raw_age.lower():
            pat_age = f"{raw_age} {unit}"
        else:
            pat_age = raw_age

    chief = draft.get("chief_complaint") or {}
    anamn = draft.get("anamnesis") or {}
    symptoms = draft.get("symptom_analysis") or {}
    vitals = draft.get("vitals_anthropometry") or {}
    raw_vitals_text = (draft.get("_raw_transcripts") or {}).get("vitals_anthropometry") or (draft.get("_raw_transcripts") or {}).get("general_examination") or (draft.get("_raw_transcripts") or {}).get("_batch_2_full") or ""
    pat_blood_group_code = (
        _extract_blood_group(erp.get("blood_group"))
        or _extract_blood_group(
            pat_identity.get("blood_group")
            if isinstance(pat_identity, dict)
            else None
        )
        or _extract_blood_group(
            vitals.get("blood_group") if isinstance(vitals, dict) else None,
            raw_vitals_text,
        )
    )
    pat_blood_group = ERP_BLOOD_GROUP_LABELS.get(pat_blood_group_code or "")
    pulse_section = draft.get("pulse_diagnosis") or {}
    vpk = pulse_section.get("overall_vpk") if isinstance(pulse_section, dict) else draft.get("overall_vpk")
    vpk = vpk or {}
    ayu_ext = draft.get("ayurvedic_assessment_extended") or {}
    pulse = pulse_section.get("systems") if isinstance(pulse_section, dict) else pulse_section
    pulse = pulse or []
    pulse_meta = (draft.get("_section_meta") or {}).get("pulse_diagnosis") or {}
    # The final ERP payload must retain a doctor-reviewed correction. For AI
    # generated Pulse data, use the raw Batch-2 source once more as a final
    # deterministic guard against stale or hallucinated rows.
    raw_pulse_text = "" if pulse_meta.get("source") == "manual" else (
        (draft.get("_raw_transcripts") or {}).get("pulse_diagnosis") or ""
    )
    repaired_pulse = _parse_and_repair_pulse_systems(pulse, raw_pulse_text)
    ayur = draft.get("ayurvedic_supplements") or []
    panca = draft.get("panchakarma") or {}
    treat = draft.get("treatment_and_background") or {}
    medhist = draft.get("medication_history") or {}
    disease = draft.get("disease_history") or {}
    pers = draft.get("personal_history") or {}
    pmh = draft.get("past_medical_history") or {}
    surg = draft.get("surgical_history") or {}
    obgyn = draft.get("menstrual_obstetric_history") or {}
    allergy = draft.get("allergy_history") or {}
    family = draft.get("family_history_detailed") or {}
    genex = draft.get("general_examination") or {}
    local = draft.get("local_examination") or {}
    inv = draft.get("investigation_reports") or {}
    ap = draft.get("assessment_and_plan") or {}
    ros = draft.get("review_of_systems") or {}
    sysex = draft.get("systemic_examination") or {}
    encounter_ctx = draft.get("encounter_context") or {}
    detox = draft.get("detox_procedures") or {}
    ex_yoga = draft.get("exercises_yoga") or {}
    fup_details = draft.get("followup_details") or {}

    plan = ap.get("plan") if isinstance(ap, dict) else {}
    plan = plan or {}
    diet = plan.get("diet_advice") if isinstance(plan, dict) else {}
    diet = diet or {}
    fup = plan.get("follow_up") if isinstance(plan, dict) else {}
    fup = fup or {}

    chief_fallback = _format_summary_with_details(chief)
    anamn_fallback = _format_summary_with_details(anamn)
    if isinstance(symptoms, dict) and symptoms.get("overall_symptom_summary"):
        anamn_fallback = (anamn_fallback + "\n" if anamn_fallback else "") + _clean(symptoms.get("overall_symptom_summary"))

    known_conditions = []
    for item in _as_list(disease.get("known_conditions") if isinstance(disease, dict) else []):
        if isinstance(item, dict):
            condition = _clean(item.get("condition"))
            duration = _clean(item.get("duration"))
            status = _clean(item.get("status"))
            known_conditions.append(" ".join(x for x in [condition, duration, status] if x))
        else:
            known_conditions.append(_clean(item))
    pmh_entries = known_conditions.copy()
    if isinstance(pmh, dict):
        pmh_entries.extend(
            _format_family_history(pmh.get("conditions") or pmh.get("medical")).splitlines()
        )
        pmh_summary = _clean(pmh.get("summary"))
        if pmh_summary:
            pmh_entries.append(pmh_summary)
    pmh_text = "\n".join(dict.fromkeys(item for item in pmh_entries if _clean(item)))

    surg_text = _clean(erp.get("surgical_history"))
    if not surg_text and isinstance(surg, dict):
        surg_items = []
        for s in _as_list(surg.get("surgeries") or []):
            if isinstance(s, dict):
                parts = [
                    p for p in [
                        _clean(s.get("surgery") or s.get("procedure")),
                        _clean(s.get("year") or s.get("year_or_date")),
                        _clean(s.get("duration")),
                        _clean(s.get("hospital")),
                        _clean(s.get("complications")),
                        _clean(s.get("indication")),
                    ] if p
                ]
                surg_items.append(" — ".join(parts))
            elif s:
                surg_items.append(_clean(s))
        surg_items.extend([_clean(h) for h in _as_list(surg.get("hospitalizations") or []) if _clean(h)])
        surg_summary = _clean(surg.get("summary"))
        if surg_summary:
            surg_items.append(surg_summary)
        if isinstance(pmh, dict):
            for key in ("surgical", "surgeries", "hospitalizations", "trauma_history"):
                surg_items.extend(
                    _clean(history)
                    for history in _as_list(pmh.get(key))
                    if _clean(history)
                )
        surg_text = "\n".join(surg_items)
    elif not surg_text and isinstance(surg, str) and len(surg.strip()) < 200:
        surg_text = _clean(surg)

    medhist_text = _clean(erp.get("medication_history"))
    if not medhist_text and isinstance(medhist, dict):
        medhist_text = _format_medication_history(medhist)
    elif not medhist_text and isinstance(medhist, str) and len(medhist.strip()) < 200:
        medhist_text = _clean(medhist)

    obgyn_text = _clean(erp.get("menstrual_obstetric_history"))
    if not obgyn_text and isinstance(obgyn, dict):
        obgyn_text = _format_structured_text(
            obgyn,
            excluded_keys={
                "not_applicable_or_not_mentioned",
                "needs_doctor_confirmation",
            },
        )
    elif not obgyn_text and isinstance(obgyn, str) and len(obgyn.strip()) < 200:
        obgyn_text = _clean(obgyn)

    allopathic_from_treat = _format_medicines_from_current(treat.get("current_medications") if isinstance(treat, dict) else [])
    allopathic_from_medhist = _format_medicines_from_current(
        medhist.get("current_medicines") if isinstance(medhist, dict) else [],
        system_filter="allopathic",
    )
    allopathic_from_plan = _join(plan.get("medications") if isinstance(plan, dict) else [], sep="\n")
    allopathic_lines = []
    seen_allopathic = set()
    for source in (
        allopathic_from_treat,
        allopathic_from_medhist,
        allopathic_from_plan,
    ):
        for line in source.splitlines():
            fingerprint = line.casefold().strip()
            if fingerprint and fingerprint not in seen_allopathic:
                seen_allopathic.add(fingerprint)
                allopathic_lines.append(line)
    allopathic_medicines = "\n".join(allopathic_lines)

    sgp_rx = _format_sgp_rx(_normalize_supplements_weeks(ayur))
    case_type = _normalize_erp_case_type(
        erp.get("case_type")
        or (
            encounter_ctx.get("case_type")
            if isinstance(encounter_ctx, dict)
            else None
        )
    )
    personal_diet_text = _clean(erp.get("personal_history_diet"))
    if not personal_diet_text and isinstance(pers, dict):
        personal_diet_text = _join(
            [pers.get("diet"), pers.get("diet_details")],
            sep="\n",
        )
    personal_sleep_text = _clean(erp.get("personal_history_sleep"))
    if not personal_sleep_text and isinstance(pers, dict):
        personal_sleep_text = _join(
            [pers.get("sleep_hours"), pers.get("sleep_quality")],
            sep="; ",
        )
    personal_details_text = _format_structured_text(
        pers if isinstance(pers, dict) else {},
        excluded_keys={"diet", "diet_details", "sleep_hours", "sleep_quality"},
    )

    allergies = []
    if isinstance(allergy, dict):
        allergies.extend(_format_allergy_list(allergy.get("allergies")))
        if allergy.get("no_known_allergies") is True and not allergies:
            allergies.append("No known allergies")
        allergy_summary = _clean(allergy.get("summary"))
        if allergy_summary and not any(
            allergy_summary.casefold() == item.casefold() for item in allergies
        ):
            allergies.append(allergy_summary)
    if isinstance(treat, dict):
        for a in _format_allergy_list(treat.get("allergies")):
            if not any(a.lower() in ex.lower() or ex.lower() in a.lower() for ex in allergies):
                allergies.append(a)
    if isinstance(pmh, dict):
        for a in _format_allergy_list(pmh.get("allergies")):
            if not any(a.lower() in ex.lower() or ex.lower() in a.lower() for ex in allergies):
                allergies.append(a)

    family_text = ""
    if isinstance(family, dict) and (family.get("conditions") or family.get("family_conditions") or family.get("summary")):
        family_text = _format_family_history(
            family.get("conditions") or family.get("family_conditions")
        )
        family_summary = _clean(family.get("summary"))
        if family_summary:
            family_text = "\n".join(part for part in (family_text, family_summary) if part)
    elif isinstance(pmh, dict):
        family_text = _format_family_history(pmh.get("family_history"))

    ros_text = _clean(ros.get("summary")) if isinstance(ros, dict) else ""

    gen_text = _clean(erp.get("general_examination"))
    if not gen_text and isinstance(genex, dict) and _clean(genex):
        gen_text = _format_exam_dict(genex)

    sysex_text = _clean(sysex.get("summary")) if isinstance(sysex, dict) else ""
    if not sysex_text and isinstance(sysex, dict):
        sysex_text = _format_exam_dict(sysex)
    if isinstance(local, dict) and _clean(local):
        loc_str = _format_exam_dict(local, "Local Exam")
        if loc_str:
            sysex_text = (sysex_text + "\n\n" if sysex_text else "") + loc_str

    inv_reports_text = _clean(erp.get("investigation_reports"))
    if not inv_reports_text and isinstance(inv, dict):
        inv_items = []
        summary = _clean(inv.get("summary"))
        if summary:
            inv_items.append(summary)
        for lab in _as_list(inv.get("lab_results") or []):
            if isinstance(lab, dict):
                val_str = f"{lab.get('value') or ''} {lab.get('unit') or ''}".strip()
                date_str = f" ({lab.get('date')})" if lab.get('date') else ""
                inv_items.append(f"• Lab - {lab.get('test_name')}: {val_str}{date_str}".strip())
        for img in _as_list(inv.get("imaging_reports") or []):
            if isinstance(img, dict):
                imp = img.get('impression') or _join(img.get('findings'))
                inv_items.append(f"• Imaging - {img.get('modality') or 'Report'} ({img.get('body_region') or ''}): {imp}".strip())
        for r in _as_list(inv.get("reports_reviewed") or []):
            if _clean(r) and not any(r.lower() in it.lower() for it in inv_items):
                inv_items.append(f"• {_clean(r)}")
        for f in _as_list(inv.get("key_findings") or []):
            if _clean(f) and not any(f.lower() in it.lower() for it in inv_items):
                inv_items.append(f"• {_clean(f)}")
        for o in _as_list(inv.get("other_reports") or []):
            if _clean(o) and not any(o.lower() in it.lower() for it in inv_items):
                inv_items.append(f"• {_clean(o)}")
        for a in _as_list(inv.get("abnormal_findings_mentioned") or []):
            if _clean(a) and not any(a.lower() in it.lower() for it in inv_items):
                inv_items.append(f"• {_clean(a)}")
        inv_reports_text = "\n".join(inv_items)

    detox_text = _clean(erp.get("detox_procedures"))
    if not detox_text and isinstance(detox, dict):
        detox_text = _format_protocol_items(
            detox.get("detox_items") or detox.get("procedures") or [],
            summary=detox.get("summary"),
        )

    exercises_text = _clean(erp.get("exercises_yoga"))
    if not exercises_text and isinstance(ex_yoga, dict):
        e_items = []
        for e in _as_list(ex_yoga.get("exercises") or []):
            if isinstance(e, dict):
                duration = _clean(e.get("duration") or e.get("duration_minutes"))
                if duration and duration.replace(".", "", 1).isdigit() and e.get("duration_minutes"):
                    duration = f"{duration} mins"
                parts = [
                    _clean(e.get("name")),
                    _clean(e.get("details")),
                    _clean(e.get("frequency")),
                    duration,
                    _clean(e.get("repetitions")),
                    _clean(e.get("instructions")),
                    _clean(e.get("remarks")),
                ]
                parts = [part for part in parts if part]
                e_items.append(" — ".join(parts))
            else:
                item_text = _clean(e)
                if item_text:
                    e_items.append(item_text)
        exercise_summary = _clean(ex_yoga.get("summary"))
        if exercise_summary:
            e_items.append(exercise_summary)
        exercises_text = "\n".join(e_items)

    fup_text = (
        _join(
            [
                v
                for v in [
                    fup.get("daily"),
                    fup.get("weekly"),
                    fup.get("monthly"),
                    fup.get("next_visit"),
                ]
                if v
            ],
            sep=" | ",
        )
        if isinstance(fup, dict)
        else _clean(fup)
    )
    if isinstance(fup_details, dict):
        fup_parts = [
            f"Next Visit: {_clean(fup_details.get('next_visit') or fup_details.get('next_visit_duration') or fup_details.get('next_visit_date'))}"
            if (fup_details.get("next_visit") or fup_details.get("next_visit_duration") or fup_details.get("next_visit_date"))
            else "",
            _clean(fup_details.get("followup_notes") or fup_details.get("followup_instructions")),
            _clean(fup_details.get("advised_after")),
        ]
        for part in (part for part in fup_parts if part):
            if part.lower() not in fup_text.lower():
                fup_text = f"{fup_text} | {part}" if fup_text else part
    if isinstance(ap, dict) and ap.get("follow_up"):
        ap_follow_up = _clean(ap.get("follow_up"))
        if ap_follow_up and ap_follow_up.casefold() not in fup_text.casefold():
            fup_text = f"{fup_text} | {ap_follow_up}" if fup_text else ap_follow_up

    fup_doc_text = _clean(erp.get("followup_doc"))
    if not fup_doc_text and isinstance(fup_details, dict):
        doc_name = _clean(fup_details.get("followup_doc_name") or fup_details.get("assigned_doc"))
        doc_contact = _clean(fup_details.get("followup_doc_contact"))
        fup_doc_text = f"{doc_name} ({doc_contact})" if (doc_name and doc_contact) else (doc_name or doc_contact)

    investigations_items = list(_as_list(plan.get("investigations") if isinstance(plan, dict) else []))
    if isinstance(inv, dict):
        investigations_items.extend(_as_list(inv.get("investigations_advised")))
    investigations_text = ", ".join(_dedupe_texts(investigations_items))

    synth_rx = _synthesize_prescription_sheet(draft)
    norm_supp = _normalize_supplements_weeks(draft.get("ayurvedic_supplements"))
    diet_plan_weeks = synth_rx.get("diet_plan_weeks") or (diet.get("plan_weeks") if isinstance(diet, dict) else []) or (draft.get("diet_and_lifestyle", {}).get("plan_weeks") if isinstance(draft.get("diet_and_lifestyle"), dict) else [])
    mapped_diet_weeks = _map_erp_diet_weeks(diet_plan_weeks)
    daily_regimen = synth_rx.get("daily_regimen") if isinstance(synth_rx, dict) else {}
    daily_regimen = daily_regimen or {}
    panchakarma_text = _format_panchakarma(panca)
    panchakarma_summary = _join(plan.get("panchakarma_summary"), sep="\n") if isinstance(plan, dict) else ""
    if panchakarma_summary and _norm_key(panchakarma_summary) not in _norm_key(panchakarma_text):
        panchakarma_text = "\n".join(part for part in (panchakarma_text, panchakarma_summary) if part)
    home_remedies_text = _clean(erp.get("home_remedies"))
    if not home_remedies_text:
        home_remedies_text = (
            _format_text_items(
                _without_listed_protocols(plan.get("home_remedies"), detox, panca)
            )
            if isinstance(plan, dict)
            else ""
        )
    if not home_remedies_text:
        home_remedies_text = _format_text_items(
            daily_regimen.get("home_remedies")
        )

    rx_quick_str = _clean(erp.get("rx_quick_summary"))
    if not rx_quick_str and isinstance(synth_rx.get("quick_summary"), dict):
        qs_parts = []
        for k, label in [("tests_to_be_done", "Tests Advised"), ("others", "Other Instructions")]:
            val = _clean(synth_rx["quick_summary"].get(k))
            if val:
                qs_parts.append(f"[{label}]\n{val}")
        rx_quick_str = "\n\n".join(qs_parts)

    rx_regimen_str = _clean(erp.get("rx_daily_regimen"))

    identity_visit_type = (
        pat_identity.get("visit_type") if isinstance(pat_identity, dict) else None
    )
    context_visit_type = (
        encounter_ctx.get("visit_type") if isinstance(encounter_ctx, dict) else None
    )
    visit_type = _clean(
        erp.get("visit_type") or identity_visit_type or context_visit_type
    )
    encounter_context_data = {
        key: value
        for key, value in (encounter_ctx.items() if isinstance(encounter_ctx, dict) else [])
        if key not in {"case_type", "consent_verified", "visit_type"}
    }
    if isinstance(pat_identity, dict):
        if pat_identity.get("language_detected"):
            encounter_context_data["language_detected"] = pat_identity["language_detected"]
        if pat_identity.get("appointment_id"):
            encounter_context_data["reported_appointment_id"] = pat_identity["appointment_id"]
    encounter_context_notes = _clean(
        erp.get("encounter_context_notes")
    ) or _format_structured_text(encounter_context_data)
    ayurvedic_assessment = _clean(erp.get("ayurvedic_assessment")) or _format_structured_text(
        ayu_ext if isinstance(ayu_ext, dict) else {}
    )
    treatment_background_data = dict(treat) if isinstance(treat, dict) else {}
    if "goals" not in treatment_background_data and treatment_background_data.get("therapeutic_goals"):
        treatment_background_data["goals"] = treatment_background_data["therapeutic_goals"]
    if "education" not in treatment_background_data and treatment_background_data.get("patient_education"):
        treatment_background_data["education"] = treatment_background_data["patient_education"]
    if isinstance(plan, dict):
        for key in ("medications_summary", "therapies_summary"):
            if plan.get(key) and key not in treatment_background_data:
                treatment_background_data[key] = plan[key]
    treatment_background = _clean(erp.get("treatment_background")) or _format_structured_text(
        treatment_background_data
    )
    assessment_summary_data = {
        key: ap.get(key)
        for key in (
            "diagnosis",
            "integrated_clinical_impression",
            "summary",
            "advice",
        )
    } if isinstance(ap, dict) else {}
    if isinstance(diet, dict) and diet.get("general"):
        assessment_summary_data["diet_general_advice"] = diet["general"]
    assessment_summary = _clean(erp.get("assessment_summary")) or _format_structured_text(
        assessment_summary_data
    )
    pulse_diagnosis_text = _clean(erp.get("pulse_diagnosis")) or "\n".join(
        part
        for part in (
            _format_pulse(repaired_pulse),
            _clean(pulse_section.get("summary") if isinstance(pulse_section, dict) else None),
        )
        if part
    )

    # `notes` is the audit/fallback copy read by the print format.  Internal
    # workflow keys and the raw dictation transcripts stay in the casesheet
    # database; they are not patient-record content and must not be duplicated
    # into ERPNext (the draft was previously embedded twice).
    notes_draft = {k: v for k, v in draft.items() if k not in _NOTES_EXCLUDED_KEYS}
    full_notes_payload = {
        **notes_draft,
        "ayurvedic_supplements": norm_supp,
        "prescription_sheet": synth_rx,
        "case_sheet_markdown": final.get("case_sheet_markdown") if isinstance(final, dict) else None,
        "case_sheet_summary": final.get("case_sheet_summary") if isinstance(final, dict) else None,
        "doctor_review_summary": draft.get("_doctor_review_summary"),
        "quality": draft.get("_quality"),
    }

    return {
        "patient": patient_id,
        "patient_name": pat_name,
        "age": pat_age,
        "gender": pat_gender,
        "mobile": pat_mobile,
        "blood_group": pat_blood_group,
        "patient_op_number": _clean(
            erp.get("patient_op_number")
            or (pat_identity.get("op_number") if isinstance(pat_identity, dict) else None)
        ),
        "visit_type": visit_type,
        "encounter_context_notes": encounter_context_notes,
        "doctor": doctor_id,
        "appointment": appointment_id,
        "lead": lead_id,
        "naming_series": ERP_ENCOUNTER_NAMING_SERIES,
        "encounter_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "status": "Draft",
        "case_type": case_type,
        "consent_verified": 1 if (isinstance(encounter_ctx, dict) and encounter_ctx.get("consent_verified")) else 0,

        "chief_complaint": _clean(erp.get("chief_complaint")) or chief_fallback,
        "anamnesis": _clean(erp.get("anamnesis")) or anamn_fallback,

        "height_cm": _num_or_none(erp.get("height_cm")) or _parse_measurement_to_cm(vitals.get("height_cm") if isinstance(vitals, dict) else None, raw_vitals_text, "height"),
        "weight_kg": _num_or_none(erp.get("weight_kg")) or _parse_measurement_to_cm(vitals.get("weight_kg") if isinstance(vitals, dict) else None, raw_vitals_text, "weight"),
        "bmi": _num_or_none(erp.get("bmi")) or _num_or_none(vitals.get("bmi") if isinstance(vitals, dict) else None),
        "wrist_cm": _num_or_none(erp.get("wrist_cm")) or _parse_measurement_to_cm(vitals.get("wrist_cm") if isinstance(vitals, dict) else (vitals.get("wrist") if isinstance(vitals, dict) else None), raw_vitals_text, "wrist"),
        "waist_cm": _num_or_none(erp.get("waist_cm")) or _parse_measurement_to_cm(vitals.get("waist_cm") if isinstance(vitals, dict) else (vitals.get("waist") if isinstance(vitals, dict) else None), raw_vitals_text, "waist"),
        "fore_arm_cm": _num_or_none(erp.get("fore_arm_cm")) or _parse_measurement_to_cm(vitals.get("fore_arm_cm") if isinstance(vitals, dict) else (vitals.get("forearm") if isinstance(vitals, dict) else (vitals.get("fore_arm") if isinstance(vitals, dict) else None)), raw_vitals_text, "fore_arm"),
        "hip_cm": _num_or_none(erp.get("hip_cm")) or _parse_measurement_to_cm(vitals.get("hip_cm") if isinstance(vitals, dict) else (vitals.get("hip") if isinstance(vitals, dict) else None), raw_vitals_text, "hip"),
        "temp": _clean(erp.get("temp")) or _clean(vitals.get("temperature") if isinstance(vitals, dict) else None),
        "bp": _clean(erp.get("bp")) or _clean(vitals.get("bp") if isinstance(vitals, dict) else None),
        "pr": _clean(erp.get("pr")) or _clean(vitals.get("pulse_rate") if isinstance(vitals, dict) else None),
        "rr": _clean(erp.get("rr")) or _clean(vitals.get("respiratory_rate") if isinstance(vitals, dict) else None),
        "spo2": _clean(erp.get("spo2")) or _clean(vitals.get("spo2") if isinstance(vitals, dict) else None),
        "blood_sugar": _clean(erp.get("blood_sugar")) or _clean(vitals.get("blood_sugar") if isinstance(vitals, dict) else None),
        "pain_score": _clean(erp.get("pain_score")) or _clean(vitals.get("pain_score") if isinstance(vitals, dict) else None),

        "vpk_dominance": _clean(erp.get("vpk_dominance")) or _clean(vpk.get("dominance") if isinstance(vpk, dict) else None) or _clean(ayu_ext.get("dominance") or ayu_ext.get("vpk_dominance") if isinstance(ayu_ext, dict) else None),
        "pulse_diagnosis": pulse_diagnosis_text,
        "ayurvedic_diagnosis": _clean(erp.get("ayurvedic_diagnosis")) or _clean(ap.get("ayurvedic_diagnosis") if isinstance(ap, dict) else None) or _clean(ayu_ext.get("ayurvedic_diagnosis") if isinstance(ayu_ext, dict) else None),
        "ayurvedic_assessment": ayurvedic_assessment,
        "assessment_summary": assessment_summary,
        "treatment_background": treatment_background,
        "allopathic_diagnosis": _clean(erp.get("allopathic_diagnosis")) or _join(ap.get("allopathic_diagnosis") if isinstance(ap, dict) else []),
        "review_of_systems": _clean(erp.get("review_of_systems")) or ros_text,
        "general_examination": _clean(erp.get("general_examination")) or gen_text,
        "systemic_examination": _clean(erp.get("systemic_examination")) or sysex_text,

        "sgp_pulse_table": [
            {
                "system": _clean(p.get("system")),
                "vata": _clean(p.get("vata")),
                "pitta": _clean(p.get("pitta")),
                "kapha": _clean(p.get("kapha")),
            }
            for p in (repaired_pulse if isinstance(repaired_pulse, list) else [])
            if isinstance(p, dict) and p.get("system")
        ],
        "sgp_diet_weeks": mapped_diet_weeks,
        "sgp_supplements_table": [
            {
                "supplement_name": _clean(s.get("name") or "") or "Unknown",
                "quantity_mg": _clean(s.get("quantity_mg")),
                "start_week": str(s.get("start_week") or ""),
                "w1": str((_as_list(s.get("weeks")) + [""] * 8)[0] or ""),
                "w2": str((_as_list(s.get("weeks")) + [""] * 8)[1] or ""),
                "w3": str((_as_list(s.get("weeks")) + [""] * 8)[2] or ""),
                "w4": str((_as_list(s.get("weeks")) + [""] * 8)[3] or ""),
                "w5": str((_as_list(s.get("weeks")) + [""] * 8)[4] or ""),
                "w6": str((_as_list(s.get("weeks")) + [""] * 8)[5] or ""),
                "w7": str((_as_list(s.get("weeks")) + [""] * 8)[6] or ""),
                "w8": str((_as_list(s.get("weeks")) + [""] * 8)[7] or ""),
                "frequency": _clean(s.get("frequency")),
                "dose": _supplement_dose_text(s),
                "timing": _clean(s.get("timing")),
                "duration": _clean(s.get("duration")),
                "department": _clean(s.get("department")),
                "indication": _clean(s.get("indication")),
                "instructions": _clean(s.get("instructions")),
                "remarks_instructions": _clean(s.get("remarks")),
            }
            for s in (norm_supp if isinstance(norm_supp, list) else [])
            if isinstance(s, dict) and s.get("name")
        ],
        "sgp_rx": _clean(erp.get("sgp_rx")) or sgp_rx,
        "allopathic_medicines": _clean(erp.get("allopathic_medicines")) or allopathic_medicines,
        "home_remedies": home_remedies_text or None,

        "diet_include": _clean(erp.get("diet_include")) or _join(
            _without_listed_protocols(diet.get("include") if isinstance(diet, dict) else [], detox, panca)
        ),
        "diet_exclude": _clean(erp.get("diet_exclude")) or _join(diet.get("exclude") if isinstance(diet, dict) else []),
        "lifestyle_advice": _clean(erp.get("lifestyle_advice")) or _join(
            _without_listed_protocols(plan.get("lifestyle_advice") if isinstance(plan, dict) else [], detox, panca, ex_yoga)
        ),
        "investigations_advised": _clean(erp.get("investigations_advised")) or investigations_text,

        "vitals_notes": _clean(erp.get("vitals_notes")) or _clean(vitals.get("notes") if isinstance(vitals, dict) else ""),
        "department": _clean(erp.get("department")) or _clean(encounter_ctx.get("department") if isinstance(encounter_ctx, dict) else ""),
        "specialty": _clean(erp.get("specialty")) or _clean(encounter_ctx.get("specialty") if isinstance(encounter_ctx, dict) else ""),
        "payment_context": _clean(erp.get("payment_context")) or _clean(encounter_ctx.get("payment_context") if isinstance(encounter_ctx, dict) else ""),
        "appointment_context": _clean(erp.get("appointment_context")) or _clean(encounter_ctx.get("appointment_context") if isinstance(encounter_ctx, dict) else ""),
        "doctor_confirmation_pending": _pending_confirmation_text(draft),
        "personal_history_diet": personal_diet_text,
        "personal_history_sleep": personal_sleep_text,
        "personal_history_details": _clean(erp.get("personal_history_details")) or personal_details_text,
        "past_medical_history": _clean(erp.get("past_medical_history")) or pmh_text,
        "family_history": _clean(erp.get("family_history")) or family_text,
        "allergies": _clean(erp.get("allergies")) or _join(allergies),

        "follow_up": _clean(erp.get("follow_up")) or fup_text or _clean(synth_rx.get("review_after")),
        "review_after": _clean(erp.get("review_after")) or _clean(synth_rx.get("review_after")),
        "prognosis": _clean(erp.get("prognosis")) or _clean(ap.get("prognosis") if isinstance(ap, dict) else None),
        "notes": _clean(erp.get("notes")) or _json.dumps(full_notes_payload, ensure_ascii=False, indent=2, default=str),

        "medication_history": _clean(erp.get("medication_history")) or medhist_text,
        "surgical_history": _clean(erp.get("surgical_history")) or surg_text,
        "menstrual_obstetric_history": _clean(erp.get("menstrual_obstetric_history")) or obgyn_text,
        "investigation_reports": _clean(erp.get("investigation_reports")) or inv_reports_text,
        "panchakarma": _clean(erp.get("panchakarma")) or panchakarma_text or None,
        "detox_procedures": _clean(erp.get("detox_procedures")) or detox_text or _clean(daily_regimen.get("detox_procedures")) or None,
        "oil_applications": _clean(erp.get("oil_applications")) or _clean(daily_regimen.get("oil_applications")) or None,
        "breathing_exercises": _clean(erp.get("breathing_exercises")) or _clean(daily_regimen.get("breathing_exercises")) or None,
        "exercises_yoga": _clean(erp.get("exercises_yoga")) or exercises_text,
        "rx_quick_summary": rx_quick_str,
        "rx_daily_regimen": rx_regimen_str,
        "followup_doc": _clean(erp.get("followup_doc")) or fup_doc_text,
    }
