from typing import Annotated, List

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from audit.logger import log_audit_event
from db.session import get_db
from models import Patient
from models import Appointment, Payment, SessionNote
from models.user import User, UserRole
from schemas.patient import PatientCreate, PatientRead, PatientUpdate
from security.auth import get_current_user, require_role

router = APIRouter(prefix="/patients", tags=["patients"])


@router.post("/", response_model=PatientRead, status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_role(UserRole.RECEPTIONIST, UserRole.ADMIN))])
def create_patient(
    payload: PatientCreate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    patient_code = _generate_patient_code(db)
    patient = Patient(
        patient_code=patient_code,
        full_name=payload.full_name,
        dob=payload.dob,
        gender=payload.gender,
        phone=payload.phone,
        email=payload.email,
        address=payload.address,
        emergency_contact=payload.emergency_contact,
        first_visit_date=payload.first_visit_date or None,
        referred_by=payload.referred_by,
        created_by=current_user.id,
    )
    db.add(patient)
    db.flush()
    db.commit()

    log_audit_event(db, user=current_user, entity_type="patient", entity_id=patient.id, action="create")

    return PatientRead.model_validate(patient)


@router.get("/search", response_model=List[PatientRead])
def search_patients(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    q: str = Query(..., description="Search by name or phone"),
):
    if current_user.role not in {UserRole.RECEPTIONIST, UserRole.DOCTOR, UserRole.ADMIN}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")

    query = (
        db.query(Patient)
        .filter(
            Patient.is_deleted.is_(False),
            (Patient.full_name.ilike(f"%{q}%")) | (Patient.phone.ilike(f"%{q}%")),
        )
        .order_by(Patient.full_name)
        .limit(50)
    )
    results = query.all()
    return [PatientRead.model_validate(p) for p in results]


@router.get("/{patient_id}", response_model=PatientRead)
def get_patient(
    patient_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    patient = db.query(Patient).filter(Patient.id == patient_id, Patient.is_deleted.is_(False)).first()
    if not patient:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found")

    # Patients can only see themselves; others are role-restricted
    if current_user.role == UserRole.PATIENT:
        # For simplicity, we don't link directly here; in a full impl we'd link user->patient
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Patients cannot view arbitrary profiles")

    return PatientRead.model_validate(patient)


@router.put("/{patient_id}", response_model=PatientRead, dependencies=[Depends(require_role(UserRole.RECEPTIONIST, UserRole.ADMIN))])
def update_patient(
    patient_id: int,
    payload: PatientUpdate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    patient = db.query(Patient).filter(Patient.id == patient_id, Patient.is_deleted.is_(False)).first()
    if not patient:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found")

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(patient, field, value)

    log_audit_event(db, user=current_user, entity_type="patient", entity_id=patient.id, action="update")
    db.commit()

    return PatientRead.model_validate(patient)


def _generate_patient_code(db: Session) -> str:
    # Simple sequential code; can be replaced with more sophisticated logic
    last = db.query(Patient).order_by(Patient.id.desc()).first()
    next_id = (last.id + 1) if last else 1
    return f"P{next_id:05d}"


@router.get("/{patient_id}/timeline")
def patient_timeline(
    patient_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    if current_user.role == UserRole.PATIENT and patient_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Patients can only see their own history")

    # Doctors can only see timeline for patients they are assigned to via appointments
    if current_user.role == UserRole.DOCTOR:
        has_appointments = (
            db.query(Appointment)
            .filter(Appointment.patient_id == patient_id, Appointment.doctor_id == current_user.id, Appointment.is_deleted.is_(False))
            .limit(1)
            .first()
        )
        if not has_appointments:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="No access to this patient's timeline")

    appointments = (
        db.query(Appointment)
        .filter(Appointment.patient_id == patient_id, Appointment.is_deleted.is_(False))
        .all()
    )
    notes = (
        db.query(SessionNote)
        .filter(SessionNote.patient_id == patient_id, SessionNote.is_deleted.is_(False))
        .all()
    )
    payments = (
        db.query(Payment)
        .filter(Payment.patient_id == patient_id, Payment.is_deleted.is_(False))
        .all()
    )

    items: list[dict] = []
    for a in appointments:
        items.append(
            {
                "type": "appointment",
                "id": a.id,
                "date": a.appointment_date.isoformat(),
                "start_time": a.start_time.isoformat(),
                "end_time": a.end_time.isoformat(),
                "status": a.status,
                "created_at": a.created_at.isoformat() if a.created_at else None,
            }
        )
    for n in notes:
        items.append(
            {
                "type": "session_note",
                "id": n.id,
                "appointment_id": n.appointment_id,
                "doctor_id": n.doctor_id,
                "risk_level": n.risk_level,
                "created_at": n.created_at.isoformat() if n.created_at else None,
            }
        )
    for p in payments:
        items.append(
            {
                "type": "payment",
                "id": p.id,
                "amount": float(p.amount),
                "payment_status": p.payment_status,
                "receipt_number": p.receipt_number,
                "created_at": p.created_at.isoformat() if p.created_at else None,
            }
        )

    items.sort(key=lambda x: (x.get("created_at") or ""), reverse=False)
    return {"patient_id": patient_id, "timeline": items}

