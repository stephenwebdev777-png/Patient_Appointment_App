from datetime import datetime

from pydantic import BaseModel

from models.payment import PaymentMethod, PaymentStatus


class PaymentBase(BaseModel):
    appointment_id: int
    patient_id: int
    amount: float
    payment_method: PaymentMethod
    payment_status: PaymentStatus = PaymentStatus.PAID
    receipt_number: str | None = None
    notes: str | None = None


class PaymentCreate(PaymentBase):
    pass


class PaymentRead(PaymentBase):
    id: int
    created_at: datetime

    class Config:
        from_attributes = True

