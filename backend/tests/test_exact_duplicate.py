import sys, os
sys.path.append(os.path.dirname(os.path.dirname(__file__)))
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from datetime import date, time

from main import app
from db.base import Base
from db.session import get_db
from models import User, UserRole, Patient
from security.auth import get_current_user


def setup_sqlite():
    engine = create_engine("sqlite:///:memory:", future=True, connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    return TestingSessionLocal()


def override_get_db(db):
    def _get_db():
        try:
            yield db
        finally:
            pass
    return _get_db


def test_exact_duplicate_slot_is_blocked():
    db = setup_sqlite()
    app.dependency_overrides[get_db] = override_get_db(db)
    rec = User(name="Rec", email="r@example.com", phone="r", password_hash="x", role=UserRole.RECEPTIONIST, is_active=True)
    doc = User(name="Doc", email="d@example.com", phone="d", password_hash="x", role=UserRole.DOCTOR, is_active=True)
    pat = Patient(patient_code="P00001", full_name="John", phone="1")
    db.add_all([rec, doc, pat])
    db.flush()
    app.dependency_overrides[get_current_user] = lambda: rec
    client = TestClient(app)

    payload = {
        "patient_id": pat.id,
        "doctor_id": doc.id,
        "appointment_date": "2030-02-28",
        "start_time": "14:30:00",
        "end_time": "15:00:00",
    }
    r1 = client.post("/appointments/", json=payload)
    assert r1.status_code == 201
    r2 = client.post("/appointments/", json=payload)
    assert r2.status_code in (400, 409)
