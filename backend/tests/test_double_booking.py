import pytest
import sys, os
sys.path.append(os.path.dirname(os.path.dirname(__file__)))
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from main import app
from db.base import Base
from models import AppointmentStatus, Patient, User, UserRole
from db.session import get_db
from security.auth import get_current_user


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


def override_get_current_user(user):
    def _get_current_user():
        return user
    return _get_current_user


@pytest.fixture
def client():
    db = setup_sqlite()
    app.dependency_overrides[get_db] = override_get_db(db)
    # Seed users and patient
    doctor = User(name="Dr. Test", email="doc@example.com", phone="111", password_hash="x", role=UserRole.DOCTOR, is_active=True)
    patient = Patient(patient_code="P00001", full_name="John Doe", phone="222")
    db.add_all([doctor, patient])
    db.flush()
    app.dependency_overrides[get_current_user] = override_get_current_user(doctor)
    yield TestClient(app)


def test_double_booking_prevention(client):
    payload = {
        "patient_id": 1,
        "doctor_id": 1,
        "appointment_date": "2030-01-01",
        "start_time": "10:00:00",
        "end_time": "11:00:00",
        "notes": "Test",
    }
    r1 = client.post("/appointments/", json=payload)
    assert r1.status_code == 201, r1.text
    # Overlapping slot
    payload2 = {
        "patient_id": 1,
        "doctor_id": 1,
        "appointment_date": "2030-01-01",
        "start_time": "10:30:00",
        "end_time": "11:30:00",
    }
    r2 = client.post("/appointments/", json=payload2)
    assert r2.status_code in (400, 409), r2.text
