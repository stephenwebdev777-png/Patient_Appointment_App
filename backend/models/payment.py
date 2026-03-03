from datetime import datetime
from enum import Enum

from sqlalchemy import Column, DateTime, Enum as SqlEnum, ForeignKey, Integer, Numeric, String, Boolean

from db.base import Base


class PaymentMethod(str, Enum):
    CASH = "cash"
    UPI = "upi"
    CARD = "card"
    BANK_TRANSFER = "bank_transfer"


class PaymentStatus(str, Enum):
    PAID = "paid"
    PARTIAL = "partial"
    PENDING = "pending"


class Payment(Base):
    id = Column(Integer, primary_key=True, index=True)
    appointment_id = Column(Integer, ForeignKey("appointment.id"), nullable=False, index=True)
    patient_id = Column(Integer, ForeignKey("patient.id"), nullable=False, index=True)
    amount = Column(Numeric(10, 2), nullable=False)
    payment_method = Column(SqlEnum(PaymentMethod), nullable=False)
    payment_status = Column(SqlEnum(PaymentStatus), default=PaymentStatus.PAID, nullable=False)
    receipt_number = Column(String(64), unique=True, nullable=True)
    collected_by = Column(Integer, ForeignKey("user.id"), nullable=True)
    notes = Column(String(512), nullable=True)

    is_deleted = Column(Boolean, default=False, nullable=False)
    deleted_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

