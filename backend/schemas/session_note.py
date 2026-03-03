from datetime import date, datetime

from pydantic import BaseModel

from models.session_note import RiskLevel


class SessionNoteBase(BaseModel):
    appointment_id: int
    patient_id: int
    doctor_id: int
    presenting_issues: str | None = None
    session_notes: str | None = None
    diagnosis: str | None = None
    treatment_plan: str | None = None
    risk_level: RiskLevel = RiskLevel.LOW
    followup_required: bool = False
    next_review_date: date | None = None
    private_notes: str | None = None


class SessionNoteCreate(SessionNoteBase):
    pass


class SessionNoteUpdate(BaseModel):
    presenting_issues: str | None = None
    session_notes: str | None = None
    diagnosis: str | None = None
    treatment_plan: str | None = None
    risk_level: RiskLevel | None = None
    followup_required: bool | None = None
    next_review_date: date | None = None
    private_notes: str | None = None


class SessionNoteRead(SessionNoteBase):
    id: int
    created_at: datetime

    class Config:
        from_attributes = True

