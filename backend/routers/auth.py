from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from audit.logger import log_audit_event
from db.session import get_db
from config import get_settings
from models import Patient, User, UserRole, UserStatus, DoctorProfile
from schemas.auth import LoginRequest, LoginResponse, PatientSelfRegisterRequest
from security.auth import (
    clear_session_cookie,
    create_access_token,
    get_current_user,
    get_password_hash,
    set_session_cookie,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/me", response_model=LoginResponse)
def me(current_user: Annotated[User, Depends(get_current_user)]):
    return LoginResponse(id=current_user.id, name=current_user.name, role=current_user.role)

from typing import Optional
from fastapi import Query


@router.get("/doctors")
def list_doctors(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    q: Optional[str] = Query(None, description="Search by name or email"),
):
    if current_user.role not in {UserRole.RECEPTIONIST, UserRole.ADMIN, UserRole.DOCTOR}:
        from fastapi import status as s
        raise HTTPException(status_code=s.HTTP_403_FORBIDDEN, detail="Insufficient permissions")
    try:
        query = (
            db.query(User, DoctorProfile)
            .outerjoin(DoctorProfile, DoctorProfile.user_id == User.id)
            .filter(User.role == UserRole.DOCTOR, User.is_active.is_(True))
        )
        if q:
            like = f"%{q}%"
            query = query.filter((User.name.ilike(like)) | (User.email.ilike(like)))
        rows = query.order_by(User.name).all()
    except Exception:
        # Fallback if profile table is missing / migration not applied
        rows = [(u, None) for u in db.query(User).filter(User.role == UserRole.DOCTOR, User.is_active.is_(True)).order_by(User.name).all()]
    # Adaptive mode: auto-create default doctor in single mode
    import os
    if not rows and os.getenv("CLINIC_MODE", "single") == "single":
        default = User(
            name="Clinic Doctor",
            email=None,
            phone=None,
            role=UserRole.DOCTOR,
            status=UserStatus.ACTIVE,
            is_active=True,
            password_hash=get_password_hash("Test@123"),
        )
        db.add(default)
        db.flush()
        prof = DoctorProfile(user_id=default.id, specialization="Psychotherapist", experience_years=8, is_active=True)
        db.add(prof)
        db.commit()
        rows = [(default, prof)]
    return [
        {
            "id": u.id,
            "name": u.name,
            "email": u.email,
            "specialization": (p.specialization if p else None),
            "experience_years": (p.experience_years if p else None),
            "gender": (p.gender if p else None),
            "active": (p.is_active if p else u.is_active),
        }
        for (u, p) in rows
    ]

@router.post("/doctors")
def create_doctor(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    payload: dict,
):
    if current_user.role not in {UserRole.RECEPTIONIST, UserRole.ADMIN}:
        from fastapi import status as s
        raise HTTPException(status_code=s.HTTP_403_FORBIDDEN, detail="Insufficient permissions")
    name = payload.get("name")
    email = payload.get("email")
    phone = payload.get("phone")
    is_active = bool(payload.get("is_active", True))
    if not name:
        raise HTTPException(status_code=400, detail="Name is required")
    # basic uniqueness checks
    if email:
        exists = db.query(User).filter(User.email == email).first()
        if exists:
            raise HTTPException(status_code=400, detail="Email already in use")
    if phone:
        exists = db.query(User).filter(User.phone == phone).first()
        if exists:
            raise HTTPException(status_code=400, detail="Phone already in use")
    # normalize booleans & numbers
    truthy = {"true", "1", "yes", "y", "on"}
    is_active = str(is_active).lower() in truthy
    age_val = payload.get("age")
    try:
        age_val = int(age_val) if age_val not in (None, "",) else None
    except Exception:
        age_val = None
    exp_val = payload.get("experience")
    try:
        exp_val = int(exp_val) if exp_val not in (None, "",) else None
    except Exception:
        exp_val = None

    doctor = User(
        name=name,
        email=email,
        phone=phone,
        role=UserRole.DOCTOR,
        status=UserStatus.ACTIVE,
        is_active=is_active,
        password_hash=get_password_hash(payload.get("password") or "Test@123"),
    )
    db.add(doctor)
    db.flush()
    profile = DoctorProfile(
        user_id=doctor.id,
        age=age_val,
        gender=payload.get("gender"),
        specialization=payload.get("specialization"),
        experience_years=exp_val,
        notes=payload.get("notes"),
        is_active=is_active,
    )
    db.add(profile)
    db.commit()
    return {"id": doctor.id, "name": doctor.name}


@router.post("/login", response_model=LoginResponse)
def login(data: LoginRequest, response: Response, db: Annotated[Session, Depends(get_db)]):
    user = (
        db.query(User)
        .filter(
            (User.email == data.username) | (User.phone == data.username),
        )
        .first()
    )
    if not user or not verify_password(data.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

    token = create_access_token(str(user.id))
    set_session_cookie(response, token)

    log_audit_event(db, user=user, entity_type="user", entity_id=user.id, action="login")

    return LoginResponse(id=user.id, name=user.name, role=user.role)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response, current_user: Annotated[User, Depends(get_current_user)], db: Annotated[Session, Depends(get_db)]):
    clear_session_cookie(response)
    log_audit_event(db, user=current_user, entity_type="user", entity_id=current_user.id, action="logout")


@router.post("/register/patient", response_model=LoginResponse)
def patient_self_register(data: PatientSelfRegisterRequest, response: Response, db: Annotated[Session, Depends(get_db)]):
    # Basic uniqueness checks
    existing = db.query(User).filter((User.email == data.email) | (User.phone == data.phone)).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="User with same email or phone already exists")

    user = User(
        name=data.name,
        email=data.email,
        phone=data.phone,
        role=UserRole.PATIENT,
        status=UserStatus.ACTIVE,
        is_active=True,
        password_hash=get_password_hash(data.password),
    )
    db.add(user)
    db.flush()

    # Create linked patient record with a simple code; real impl can be more sophisticated
    patient_code = f"P{user.id:05d}"
    patient = Patient(
        full_name=data.name,
        email=data.email,
        phone=data.phone,
        patient_code=patient_code,
        created_by=user.id,
    )
    db.add(patient)

    log_audit_event(db, user=user, entity_type="user", entity_id=user.id, action="create")
    log_audit_event(db, user=user, entity_type="patient", entity_id=patient.id if patient.id else 0, action="create")

    token = create_access_token(str(user.id))
    set_session_cookie(response, token)

    db.commit()

    return LoginResponse(id=user.id, name=user.name, role=user.role)


@router.post("/dev/seed", tags=["auth"])
def dev_seed(db: Annotated[Session, Depends(get_db)]):
    settings = get_settings()
    if settings.environment != "development":
        from fastapi import status as s
        raise HTTPException(status_code=s.HTTP_403_FORBIDDEN, detail="Not allowed in this environment")

    # Seed receptionist user if not present
    email = "reception@example.com"
    existing = db.query(User).filter(User.email == email).first()
    if not existing:
        receptionist = User(
            name="Reception",
            email=email,
            phone="9999999999",
            role=UserRole.RECEPTIONIST,
            status=UserStatus.ACTIVE,
            is_active=True,
            password_hash=get_password_hash("Test@123"),
        )
        db.add(receptionist)
        db.flush()
        # Optional: create a demo patient linked by contact
        patient = Patient(
            full_name="Demo Patient",
            email="demo.patient@example.com",
            phone="8888888888",
            patient_code=f"P{receptionist.id:05d}",
            created_by=receptionist.id,
        )
        db.add(patient)
        log_audit_event(db, user=receptionist, entity_type="user", entity_id=receptionist.id, action="create")
        log_audit_event(db, user=receptionist, entity_type="patient", entity_id=patient.id if patient.id else 0, action="create")
    else:
        # Upsert to ensure known credentials for testing
        existing.name = "Reception"
        existing.phone = existing.phone or "9999999999"
        existing.role = UserRole.RECEPTIONIST
        existing.status = UserStatus.ACTIVE
        existing.is_active = True
        existing.password_hash = get_password_hash("Test@123")

    # Ensure a default doctor exists in development
    d_email = "doctor@example.com"
    doctor = db.query(User).filter(User.email == d_email).first()
    if not doctor:
        doctor = User(
            name="Doctor One",
            email=d_email,
            phone="9999999001",
            role=UserRole.DOCTOR,
            status=UserStatus.ACTIVE,
            is_active=True,
            password_hash=get_password_hash("Test@123"),
        )
        db.add(doctor)
        db.flush()
        log_audit_event(db, user=doctor, entity_type="user", entity_id=doctor.id, action="create")

    db.commit()

    # Return useful ids for UI wiring
    rec_id = (existing.id if existing else receptionist.id) if (locals().get("existing") or locals().get("receptionist")) else None
    return {"status": "ok", "message": "Dev seed completed", "receptionist_id": rec_id, "doctor_id": doctor.id if doctor else None}

