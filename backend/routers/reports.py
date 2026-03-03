from datetime import date
from typing import Annotated, List

from fastapi import APIRouter, Depends
from sqlalchemy import and_
from sqlalchemy.orm import Session

from db.session import get_db
from models import Appointment, AppointmentStatus
from models.user import User, UserRole
from schemas.appointment import AppointmentRead
from security.auth import get_current_user, require_role

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("/no-shows", response_model=List[AppointmentRead], dependencies=[Depends(require_role(UserRole.ADMIN, UserRole.DOCTOR))])
def no_show_report(
    start_date: date,
    end_date: date,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    query = (
        db.query(Appointment)
        .filter(
            Appointment.status == AppointmentStatus.NO_SHOW,
            Appointment.is_deleted.is_(False),
            and_(Appointment.appointment_date >= start_date, Appointment.appointment_date <= end_date),
        )
        .order_by(Appointment.appointment_date.desc(), Appointment.start_time.desc())
    )
    if current_user.role == UserRole.DOCTOR:
        query = query.filter(Appointment.doctor_id == current_user.id)

    appointments = query.all()
    return [AppointmentRead.model_validate(a) for a in appointments]


@router.get("/revenue-summary")
def revenue_summary(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    # This endpoint can later be extended with richer aggregation;
    # for now, it is a simple placeholder summarizing totals via existing payment endpoints.
    if current_user.role not in {UserRole.ADMIN, UserRole.DOCTOR}:
        from fastapi import HTTPException, status

        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")

    return {"message": "Use /payments/reports/daily and /payments/reports/monthly for detailed revenue data."}

