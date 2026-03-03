from fastapi.testclient import TestClient
import sys, os
sys.path.append(os.path.dirname(os.path.dirname(__file__)))
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from main import app
from db.base import Base
from models import Appointment, Patient, SessionNote, User, UserRole
from db.session import get_db
from security.auth import get_current_user
from datetime import date, time


def setup_sqlite():
    engine = create_engine("sqlite:///:memory:", future=True, connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    db = TestingSessionLocal()
    return db


def override_get_db(db):
    def _get_db():
        try:
            yield db
        finally:
            pass
    return _get_db


def test_doctor_cannot_view_others_patient_notes():
    db = setup_sqlite()
    app.dependency_overrides[get_db] = override_get_db(db)
    d1 = User(name="D1", email="d1@example.com", phone="1", password_hash="x", role=UserRole.DOCTOR, is_active=True)
    d2 = User(name="D2", email="d2@example.com", phone="2", password_hash="x", role=UserRole.DOCTOR, is_active=True)
    p = Patient(patient_code="P00001", full_name="John Doe", phone="222")
    db.add_all([d1, d2, p])
    db.flush()
    a = Appointment(patient_id=p.id, doctor_id=d1.id, appointment_date=date(2030, 1, 1), start_time=time(10, 0, 0), end_time=time(11, 0, 0))
    db.add(a)
    db.flush()
    note = SessionNote(appointment_id=a.id, patient_id=p.id, doctor_id=d1.id, session_notes="Private")
    db.add(note)
    db.flush()

    app.dependency_overrides[get_current_user] = lambda: d2
    client = TestClient(app)
    # Doctor 2 tries to fetch patient notes
    resp = client.get(f"/session-notes/patient/{p.id}")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 0

    # Doctor 2 tries to fetch by appointment id
    resp2 = client.get(f"/session-notes/appointment/{a.id}")
    assert resp2.status_code == 403
