from datetime import date, time, datetime

from pydantic import BaseModel

from models.appointment import AppointmentStatus


class AppointmentBase(BaseModel):
    patient_id: int
    doctor_id: int
    appointment_date: date
    start_time: time
    end_time: time
    notes: str | None = None


class AppointmentCreate(AppointmentBase):
    pass


class AppointmentUpdate(BaseModel):
    appointment_date: date | None = None
    start_time: time | None = None
    end_time: time | None = None
    status: AppointmentStatus | None = None
    notes: str | None = None


class AppointmentRead(AppointmentBase):
    id: int
    status: AppointmentStatus

    class Config:
        from_attributes = True


class AppointmentScheduleItem(BaseModel):
    id: int
    patient_name: str
    start_time: time
    end_time: time
    status: AppointmentStatus
    risk_level: str | None = None

