from datetime import date, datetime, time, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy import and_, func, text
from sqlalchemy.orm import Session

from config import get_settings
from models import Appointment, AppointmentStatus
from models.user import User, UserRole
from schemas.appointment import AppointmentCreate


ACTIVE_APPOINTMENT_STATUSES = {AppointmentStatus.SCHEDULED, AppointmentStatus.CHECKED_IN}


def _now_date_time() -> tuple[date, time]:
    settings = get_settings()
    tz_name = getattr(settings, "timezone", "UTC")
    try:
        from zoneinfo import ZoneInfo
        tz = ZoneInfo(tz_name)
        now = datetime.now(tz)
    except Exception:
        now = datetime.now(timezone.utc)
    return now.date(), now.time()


def _validate_not_past(appointment_date: date, start_time: time) -> None:
    today, current_time = _now_date_time()
    if appointment_date < today:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot book in the past")
    if appointment_date == today and start_time <= current_time:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Start time must be in the future")


def _validate_daily_limit(db: Session, doctor_id: int, appointment_date: date) -> None:
    settings = get_settings()
    daily_limit = getattr(settings, "daily_appointment_limit_per_doctor", 30)

    count = (
        db.query(func.count(Appointment.id))
        .filter(
            Appointment.doctor_id == doctor_id,
            Appointment.appointment_date == appointment_date,
            Appointment.is_deleted.is_(False),
            Appointment.status.in_(list(ACTIVE_APPOINTMENT_STATUSES)),
        )
        .scalar()
        or 0
    )

    if count >= daily_limit:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Daily appointment limit reached for this doctor",
        )

def _validate_exact_slot_unique(
    db: Session,
    *,
    doctor_id: int,
    appointment_date: date,
    start_time: time,
) -> None:
    existing = (
        db.query(Appointment)
        .filter(
            Appointment.doctor_id == doctor_id,
            Appointment.appointment_date == appointment_date,
            Appointment.start_time == start_time,
            Appointment.is_deleted.is_(False),
            Appointment.status.in_(list(ACTIVE_APPOINTMENT_STATUSES)),
        )
        .first()
    )
    if existing:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Duplicate slot for this doctor")


def _validate_no_overlap(
    db: Session,
    *,
    doctor_id: int,
    appointment_date: date,
    start_time: time,
    end_time: time,
) -> None:
    # Optional buffer time between appointments
    settings = get_settings()
    buffer_minutes = getattr(settings, "appointment_buffer_minutes", 0) or 0
    if buffer_minutes:
        start_dt = datetime.combine(appointment_date, start_time) - timedelta(minutes=buffer_minutes)
        end_dt = datetime.combine(appointment_date, end_time) + timedelta(minutes=buffer_minutes)
        start_time = start_dt.time()
        end_time = end_dt.time()

    # Overlap if existing.start < new_end AND existing.end > new_start
    conflicting = (
        db.query(Appointment)
        .filter(
            Appointment.doctor_id == doctor_id,
            Appointment.appointment_date == appointment_date,
            Appointment.is_deleted.is_(False),
            Appointment.status.in_(list(ACTIVE_APPOINTMENT_STATUSES)),
            Appointment.start_time < end_time,
            Appointment.end_time > start_time,
        )
        .first()
    )
    if conflicting:
        msg = (
            f"Slot conflict with existing appointment "
            f"(id={conflicting.id}, start={conflicting.start_time}, end={conflicting.end_time}). "
            f"Please choose a different time."
        )
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=msg)




def create_appointment(
    db: Session,
    *,
    payload: AppointmentCreate,
    current_user: User,
) -> Appointment:
    # --------------------------------------------------
    # RBAC check
    # --------------------------------------------------
    # NOTE: ideally patient_id should map to user's patient profile.
    if current_user.role == UserRole.PATIENT and payload.patient_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Patients can only book for themselves",
        )

    # --------------------------------------------------
    # Transaction hardening (Postgres only)
    # --------------------------------------------------
    try:
        if db.bind and db.bind.dialect.name != "sqlite":
            db.execute(text("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE"))
    except Exception:
        # Do not break booking if isolation change fails
        pass

    # --------------------------------------------------
    # Business validations
    # --------------------------------------------------
    _validate_not_past(payload.appointment_date, payload.start_time)

    _validate_daily_limit(
        db,
        doctor_id=payload.doctor_id,
        appointment_date=payload.appointment_date,
    )

    _validate_exact_slot_unique(
        db,
        doctor_id=payload.doctor_id,
        appointment_date=payload.appointment_date,
        start_time=payload.start_time,
    )

    _validate_no_overlap(
        db,
        doctor_id=payload.doctor_id,
        appointment_date=payload.appointment_date,
        start_time=payload.start_time,
        end_time=payload.end_time,
    )

    # --------------------------------------------------
    # Create appointment
    # --------------------------------------------------
    appointment = Appointment(
        patient_id=payload.patient_id,
        doctor_id=payload.doctor_id,
        appointment_date=payload.appointment_date,
        start_time=payload.start_time,
        end_time=payload.end_time,
        notes=payload.notes,
        booked_by=current_user.id,
    )

    # --------------------------------------------------
    # Safe insert with friendly error
    # --------------------------------------------------
    try:
        db.add(appointment)
        db.flush()
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This time slot is already booked. Please choose another slot.",
        ) from exc

    return appointment

