from datetime import date
from typing import Annotated, List

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, joinedload

from audit.logger import log_audit_event
from db.session import get_db
from models import Appointment, AppointmentStatus, Patient
from models.session_note import SessionNote
from models.user import User, UserRole
from schemas.appointment import (
    AppointmentCreate,
    AppointmentRead,
    AppointmentScheduleItem,
    AppointmentUpdate,
)
from security.auth import get_current_user, require_role
from services.appointments import create_appointment as create_appointment_service

router = APIRouter(prefix="/appointments", tags=["appointments"])

@router.get("/calendar")
def calendar_events(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    start: str,
    end: str,
):
    from datetime import datetime as dt
    try:
        start_d = dt.strptime(start, "%Y-%m-%d").date()
        end_d = dt.strptime(end, "%Y-%m-%d").date()
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid date range")
    q = (
        db.query(Appointment, Patient)
        .join(Patient, Patient.id == Appointment.patient_id)
        .filter(
            Appointment.appointment_date >= start_d,
            Appointment.appointment_date <= end_d,
            Appointment.is_deleted.is_(False),
        )
        .order_by(Appointment.appointment_date, Appointment.start_time)
        .all()
    )
    return [
        {
            "id": a.id,
            "title": f"{p.full_name} ({a.start_time.strftime('%H:%M')}-{a.end_time.strftime('%H:%M')})",
            "date": a.appointment_date.isoformat(),
            "start_time": a.start_time.isoformat(),
            "end_time": a.end_time.isoformat(),
            "patient_id": p.id,
            "doctor_id": a.doctor_id,
            "status": a.status,
        }
        for (a, p) in q
    ]

@router.post("/", response_model=AppointmentRead, status_code=status.HTTP_201_CREATED)
def create_appointment(
    payload: AppointmentCreate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    appointment = create_appointment_service(db, payload=payload, current_user=current_user)

    log_audit_event(db, user=current_user, entity_type="appointment", entity_id=appointment.id, action="create")
    db.commit()

    return AppointmentRead.model_validate(appointment)


@router.get("/schedule/today", response_model=List[AppointmentScheduleItem])
def get_today_schedule(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    today = date.today()

    query = (
        db.query(Appointment)
        .options(joinedload(Appointment.patient))
        .filter(
            Appointment.appointment_date == today,
            Appointment.is_deleted.is_(False),
        )
        .order_by(Appointment.start_time)
    )

    if current_user.role == UserRole.DOCTOR:
        query = query.filter(Appointment.doctor_id == current_user.id)

    appointments = query.all()

    # Optionally compute risk from latest session note
    results: list[AppointmentScheduleItem] = []
    for appt in appointments:
        latest_note = (
            db.query(SessionNote)
            .filter(SessionNote.appointment_id == appt.id, SessionNote.is_deleted.is_(False))
            .order_by(SessionNote.created_at.desc())
            .first()
        )
        results.append(
            AppointmentScheduleItem(
                id=appt.id,
                patient_name=appt.patient.full_name if isinstance(appt.patient, Patient) else "",
                start_time=appt.start_time,
                end_time=appt.end_time,
                status=appt.status,
                risk_level=latest_note.risk_level if latest_note else None,
            )
        )
    return results


@router.get("/patient/{patient_id}", response_model=List[AppointmentRead])
def get_patient_appointments(
    patient_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    if current_user.role == UserRole.PATIENT and patient_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Patients can only see their own appointments")

    appointments = (
        db.query(Appointment)
        .filter(Appointment.patient_id == patient_id, Appointment.is_deleted.is_(False))
        .order_by(Appointment.appointment_date.desc(), Appointment.start_time.desc())
        .all()
    )
    return [AppointmentRead.model_validate(a) for a in appointments]


@router.put("/{appointment_id}", response_model=AppointmentRead)
def update_appointment(
    appointment_id: int,
    payload: AppointmentUpdate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    appointment = db.query(Appointment).filter(Appointment.id == appointment_id, Appointment.is_deleted.is_(False)).first()
    if not appointment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Appointment not found")

    if current_user.role not in {UserRole.RECEPTIONIST, UserRole.DOCTOR, UserRole.ADMIN}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(appointment, field, value)

    log_audit_event(db, user=current_user, entity_type="appointment", entity_id=appointment.id, action="update")
    db.commit()

    return AppointmentRead.model_validate(appointment)


@router.post("/{appointment_id}/checkin", response_model=AppointmentRead, dependencies=[Depends(require_role(UserRole.RECEPTIONIST, UserRole.ADMIN))])
def checkin_appointment(
    appointment_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    from datetime import datetime as dt

    appointment = db.query(Appointment).filter(Appointment.id == appointment_id, Appointment.is_deleted.is_(False)).first()
    if not appointment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Appointment not found")

    appointment.status = AppointmentStatus.CHECKED_IN
    appointment.checkin_time = dt.utcnow()

    log_audit_event(db, user=current_user, entity_type="appointment", entity_id=appointment.id, action="checkin")
    db.commit()

    return AppointmentRead.model_validate(appointment)


@router.post("/{appointment_id}/status", response_model=AppointmentRead)
def update_status(
    appointment_id: int,
    status_value: AppointmentStatus,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    appointment = db.query(Appointment).filter(Appointment.id == appointment_id, Appointment.is_deleted.is_(False)).first()
    if not appointment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Appointment not found")

    if current_user.role not in {UserRole.RECEPTIONIST, UserRole.DOCTOR, UserRole.ADMIN}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")

    appointment.status = status_value
    log_audit_event(db, user=current_user, entity_type="appointment", entity_id=appointment.id, action="status_change")
    db.commit()

    return AppointmentRead.model_validate(appointment)

