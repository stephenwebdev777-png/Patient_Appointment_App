from datetime import date, datetime

from sqlalchemy import Column, Date, DateTime, ForeignKey, Integer, String, Boolean
from sqlalchemy.orm import relationship

from db.base import Base


class Patient(Base):
    id = Column(Integer, primary_key=True, index=True)
    patient_code = Column(String(32), unique=True, index=True, nullable=False)
    full_name = Column(String(255), nullable=False, index=True)
    dob = Column(Date, nullable=True)
    gender = Column(String(32), nullable=True)
    phone = Column(String(32), index=True, nullable=False)
    email = Column(String(255), nullable=True)
    address = Column(String(512), nullable=True)
    emergency_contact = Column(String(255), nullable=True)
    first_visit_date = Column(Date, default=date.today, nullable=False)
    referred_by = Column(String(255), nullable=True)
    created_by = Column(Integer, ForeignKey("user.id"), nullable=True)

    is_deleted = Column(Boolean, default=False, nullable=False)
    deleted_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    appointments = relationship("Appointment", back_populates="patient")
