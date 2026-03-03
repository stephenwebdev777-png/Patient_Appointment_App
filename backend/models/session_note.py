from datetime import datetime, date
from enum import Enum

from sqlalchemy import Boolean, Column, Date, DateTime, Enum as SqlEnum, ForeignKey, Integer, String, Text

from db.base import Base


class RiskLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class SessionNote(Base):
    id = Column(Integer, primary_key=True, index=True)
    appointment_id = Column(Integer, ForeignKey("appointment.id"), nullable=False, index=True)
    patient_id = Column(Integer, ForeignKey("patient.id"), nullable=False, index=True)
    doctor_id = Column(Integer, ForeignKey("user.id"), nullable=False, index=True)

    presenting_issues = Column(Text, nullable=True)
    session_notes = Column(Text, nullable=True)
    diagnosis = Column(Text, nullable=True)
    treatment_plan = Column(Text, nullable=True)
    risk_level = Column(SqlEnum(RiskLevel), default=RiskLevel.LOW, nullable=False)
    followup_required = Column(Boolean, default=False, nullable=False)
    next_review_date = Column(Date, nullable=True)
    private_notes = Column(Text, nullable=True)

    is_deleted = Column(Boolean, default=False, nullable=False)
    deleted_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

