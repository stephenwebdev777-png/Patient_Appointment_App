from typing import Annotated, List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from audit.logger import log_audit_event
from db.session import get_db
from models import Appointment, SessionNote
from models.user import User, UserRole
from schemas.session_note import SessionNoteCreate, SessionNoteRead, SessionNoteUpdate
from security.auth import get_current_user, require_role

router = APIRouter(prefix="/session-notes", tags=["session-notes"])


@router.post("/", response_model=SessionNoteRead, status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_role(UserRole.DOCTOR))])
def create_session_note(
    payload: SessionNoteCreate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    appointment = db.query(Appointment).filter(Appointment.id == payload.appointment_id, Appointment.is_deleted.is_(False)).first()
    if not appointment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Appointment not found")

    if appointment.doctor_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot add notes for another doctor's appointment")

    note = SessionNote(
        appointment_id=payload.appointment_id,
        patient_id=payload.patient_id,
        doctor_id=current_user.id,
        presenting_issues=payload.presenting_issues,
        session_notes=payload.session_notes,
        diagnosis=payload.diagnosis,
        treatment_plan=payload.treatment_plan,
        risk_level=payload.risk_level,
        followup_required=payload.followup_required,
        next_review_date=payload.next_review_date,
        private_notes=payload.private_notes,
    )
    db.add(note)
    db.flush()
    db.commit()

    log_audit_event(db, user=current_user, entity_type="session_note", entity_id=note.id, action="create")

    return SessionNoteRead.model_validate(note)


@router.get("/patient/{patient_id}", response_model=List[SessionNoteRead], dependencies=[Depends(require_role(UserRole.DOCTOR, UserRole.ADMIN))])
def get_patient_session_notes(
    patient_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    query = db.query(SessionNote).filter(SessionNote.patient_id == patient_id, SessionNote.is_deleted.is_(False))
    if current_user.role == UserRole.DOCTOR:
        query = query.filter(SessionNote.doctor_id == current_user.id)
    notes = query.order_by(SessionNote.created_at.desc()).all()
    return [SessionNoteRead.model_validate(n) for n in notes]


@router.get("/appointment/{appointment_id}", response_model=SessionNoteRead, dependencies=[Depends(require_role(UserRole.DOCTOR, UserRole.ADMIN))])
def get_by_appointment(
    appointment_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    note = (
        db.query(SessionNote)
        .filter(SessionNote.appointment_id == appointment_id, SessionNote.is_deleted.is_(False))
        .order_by(SessionNote.created_at.desc())
        .first()
    )
    if not note:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session note not found")
    if current_user.role == UserRole.DOCTOR and note.doctor_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot view another doctor's note")
    return SessionNoteRead.model_validate(note)


@router.put("/{note_id}", response_model=SessionNoteRead, dependencies=[Depends(require_role(UserRole.DOCTOR, UserRole.ADMIN))])
def update_session_note(
    note_id: int,
    payload: SessionNoteUpdate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    note = db.query(SessionNote).filter(SessionNote.id == note_id, SessionNote.is_deleted.is_(False)).first()
    if not note:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session note not found")

    if current_user.role == UserRole.DOCTOR and note.doctor_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot edit another doctor's note")

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(note, field, value)

    log_audit_event(db, user=current_user, entity_type="session_note", entity_id=note.id, action="update")
    db.commit()

    return SessionNoteRead.model_validate(note)


@router.delete("/{note_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(require_role(UserRole.DOCTOR, UserRole.ADMIN))])
def soft_delete_session_note(
    note_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    note = db.query(SessionNote).filter(SessionNote.id == note_id, SessionNote.is_deleted.is_(False)).first()
    if not note:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session note not found")
    if current_user.role == UserRole.DOCTOR and note.doctor_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot delete another doctor's note")
    note.is_deleted = True
    from datetime import datetime as dt
    note.deleted_at = dt.utcnow()
    log_audit_event(db, user=current_user, entity_type="session_note", entity_id=note.id, action="delete")
    db.commit()

