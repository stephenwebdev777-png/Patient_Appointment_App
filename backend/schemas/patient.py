from datetime import date

from pydantic import BaseModel, EmailStr


class PatientBase(BaseModel):
    full_name: str
    dob: date | None = None
    gender: str | None = None
    phone: str
    email: EmailStr | None = None
    address: str | None = None
    emergency_contact: str | None = None
    first_visit_date: date | None = None
    referred_by: str | None = None


class PatientCreate(PatientBase):
    pass


class PatientUpdate(PatientBase):
    pass


class PatientRead(PatientBase):
    id: int
    patient_code: str

    class Config:
        from_attributes = True

