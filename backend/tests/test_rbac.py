from fastapi.testclient import TestClient
import sys, os
sys.path.append(os.path.dirname(os.path.dirname(__file__)))
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from main import app
from db.base import Base
from models import User, UserRole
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


def test_patient_cannot_create_patient():
    db = setup_sqlite()
    app.dependency_overrides[get_db] = override_get_db(db)
    patient_user = User(name="Patient", email="p@example.com", phone="p", password_hash="x", role=UserRole.PATIENT, is_active=True)
    db.add(patient_user)
    db.flush()
    app.dependency_overrides[get_current_user] = lambda: patient_user
    client = TestClient(app)
    payload = {"full_name": "Alice", "phone": "999"}
    resp = client.post("/patients/", json=payload)
    assert resp.status_code == 403


def test_receptionist_can_create_patient():
    db = setup_sqlite()
    app.dependency_overrides[get_db] = override_get_db(db)
    rec_user = User(name="Rec", email="r@example.com", phone="r", password_hash="x", role=UserRole.RECEPTIONIST, is_active=True)
    db.add(rec_user)
    db.flush()
    app.dependency_overrides[get_current_user] = lambda: rec_user
    client = TestClient(app)
    payload = {"full_name": "Bob", "phone": "123"}
    resp = client.post("/patients/", json=payload)
    assert resp.status_code == 201, resp.text
