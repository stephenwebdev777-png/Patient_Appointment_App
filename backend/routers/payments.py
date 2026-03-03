from datetime import date
from typing import Annotated, List

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from audit.logger import log_audit_event
from db.session import get_db
from models import Appointment, Payment
from models.payment import PaymentStatus
from models.user import User, UserRole
from schemas.payment import PaymentCreate, PaymentRead
from security.auth import get_current_user, require_role

router = APIRouter(prefix="/payments", tags=["payments"])


@router.post("/", response_model=PaymentRead, status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_role(UserRole.RECEPTIONIST, UserRole.ADMIN))])
def record_payment(
    payload: PaymentCreate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    appointment = db.query(Appointment).filter(Appointment.id == payload.appointment_id, Appointment.is_deleted.is_(False)).first()
    if not appointment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Appointment not found")

    existing = (
        db.query(Payment)
        .filter(Payment.appointment_id == payload.appointment_id, Payment.is_deleted.is_(False))
        .all()
    )
    if existing and payload.payment_status != PaymentStatus.PARTIAL:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Payment for this appointment already recorded; use partial payments for additional entries",
        )

    payment = Payment(
        appointment_id=payload.appointment_id,
        patient_id=payload.patient_id,
        amount=payload.amount,
        payment_method=payload.payment_method,
        payment_status=payload.payment_status,
        collected_by=current_user.id,
        notes=payload.notes,
    )
    db.add(payment)
    db.flush()
    if not payload.receipt_number:
        from datetime import date as _date
        payment.receipt_number = f"R{_date.today().strftime('%Y%m%d')}-{payment.id:06d}"

    log_audit_event(db, user=current_user, entity_type="payment", entity_id=payment.id, action="create")

    return PaymentRead.model_validate(payment)


@router.get("/appointment/{appointment_id}", response_model=List[PaymentRead])
def get_payments_for_appointment(
    appointment_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    payments = (
        db.query(Payment)
        .filter(Payment.appointment_id == appointment_id, Payment.is_deleted.is_(False))
        .order_by(Payment.created_at.asc())
        .all()
    )
    return [PaymentRead.model_validate(p) for p in payments]


@router.get("/reports/daily")
def daily_collection(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    date_value: date = Query(default_factory=date.today),
):
    if current_user.role not in {UserRole.RECEPTIONIST, UserRole.ADMIN, UserRole.DOCTOR}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")

    start = date_value
    end = date_value

    total = (
        db.query(func.coalesce(func.sum(Payment.amount), 0))
        .filter(
            Payment.created_at >= func.date(start),
            Payment.created_at < func.date(end) + func.cast(1, type_=func.DATE),
            Payment.payment_status != PaymentStatus.PENDING,
        )
        .scalar()
    )
    return {"date": date_value, "total_collected": float(total or 0)}

@router.get("/reports/daily/items", response_model=List[PaymentRead])
def daily_items(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    date_value: date = Query(default_factory=date.today),
):
    if current_user.role not in {UserRole.RECEPTIONIST, UserRole.ADMIN, UserRole.DOCTOR}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")
    start = date_value
    end = date_value
    items = (
        db.query(Payment)
        .filter(
            Payment.created_at >= func.date(start),
            Payment.created_at < func.date(end) + func.cast(1, type_=func.DATE),
            Payment.payment_status != PaymentStatus.PENDING,
            Payment.is_deleted.is_(False),
        )
        .order_by(Payment.created_at.asc())
        .all()
    )
    return [PaymentRead.model_validate(p) for p in items]

@router.get("/reports/monthly")
def monthly_revenue(
    year: int,
    month: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    if current_user.role not in {UserRole.ADMIN, UserRole.DOCTOR}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")

    from calendar import monthrange
    from datetime import datetime as dt

    start = dt(year, month, 1)
    last_day = monthrange(year, month)[1]
    end = dt(year, month, last_day, 23, 59, 59)

    total = (
        db.query(func.coalesce(func.sum(Payment.amount), 0))
        .filter(
            Payment.created_at >= start,
            Payment.created_at <= end,
            Payment.payment_status != PaymentStatus.PENDING,
        )
        .scalar()
    )

    pending = (
        db.query(func.coalesce(func.sum(Payment.amount), 0))
        .filter(
            Payment.created_at >= start,
            Payment.created_at <= end,
            Payment.payment_status == PaymentStatus.PENDING,
        )
        .scalar()
    )

    return {
        "year": year,
        "month": month,
        "total_collected": float(total or 0),
        "pending_amount": float(pending or 0),
    }

