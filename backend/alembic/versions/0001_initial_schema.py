"""Initial schema for psychotherapy clinic app.

Revision ID: 0001_initial_schema
Revises: None
Create Date: 2026-02-26
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Enums
    user_role = sa.Enum("patient", "receptionist", "doctor", "admin", name="userrole")
    user_status = sa.Enum("active", "inactive", name="userstatus")
    appointment_status = sa.Enum(
        "scheduled",
        "checked_in",
        "completed",
        "cancelled",
        "no_show",
        name="appointmentstatus",
    )
    risk_level = sa.Enum("low", "medium", "high", name="risklevel")
    payment_method = sa.Enum("cash", "upi", "card", "bank_transfer", name="paymentmethod")
    payment_status = sa.Enum("paid", "partial", "pending", name="paymentstatus")

    user_role.create(op.get_bind(), checkfirst=True)
    user_status.create(op.get_bind(), checkfirst=True)
    appointment_status.create(op.get_bind(), checkfirst=True)
    risk_level.create(op.get_bind(), checkfirst=True)
    payment_method.create(op.get_bind(), checkfirst=True)
    payment_status.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "user",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=True, unique=True),
        sa.Column("phone", sa.String(length=32), nullable=True, unique=True),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role", user_role, nullable=False, index=True),
        sa.Column("status", user_status, nullable=False, server_default="active"),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime, nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime, nullable=False, server_default=sa.func.now()),
    )

    op.create_table(
        "patient",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("patient_code", sa.String(length=32), nullable=False, unique=True),
        sa.Column("full_name", sa.String(length=255), nullable=False),
        sa.Column("dob", sa.Date, nullable=True),
        sa.Column("gender", sa.String(length=32), nullable=True),
        sa.Column("phone", sa.String(length=32), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=True),
        sa.Column("address", sa.String(length=512), nullable=True),
        sa.Column("emergency_contact", sa.String(length=255), nullable=True),
        sa.Column("first_visit_date", sa.Date, nullable=False, server_default=sa.func.current_date()),
        sa.Column("referred_by", sa.String(length=255), nullable=True),
        sa.Column("created_by", sa.Integer, sa.ForeignKey("user.id"), nullable=True),
        sa.Column("is_deleted", sa.Boolean, nullable=False, server_default=sa.text("false")),
        sa.Column("deleted_at", sa.DateTime, nullable=True),
        sa.Column("created_at", sa.DateTime, nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime, nullable=False, server_default=sa.func.now()),
    )

    op.create_table(
        "appointment",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("patient_id", sa.Integer, sa.ForeignKey("patient.id"), nullable=False),
        sa.Column("doctor_id", sa.Integer, sa.ForeignKey("user.id"), nullable=False),
        sa.Column("appointment_date", sa.Date, nullable=False),
        sa.Column("start_time", sa.Time, nullable=False),
        sa.Column("end_time", sa.Time, nullable=False),
        sa.Column("status", appointment_status, nullable=False, server_default="scheduled"),
        sa.Column("booked_by", sa.Integer, sa.ForeignKey("user.id"), nullable=True),
        sa.Column("checkin_time", sa.DateTime, nullable=True),
        sa.Column("notes", sa.String(length=1024), nullable=True),
        sa.Column("is_deleted", sa.Boolean, nullable=False, server_default=sa.text("false")),
        sa.Column("deleted_at", sa.DateTime, nullable=True),
        sa.Column("created_at", sa.DateTime, nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime, nullable=False, server_default=sa.func.now()),
    )

    op.create_table(
        "sessionnote",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("appointment_id", sa.Integer, sa.ForeignKey("appointment.id"), nullable=False),
        sa.Column("patient_id", sa.Integer, sa.ForeignKey("patient.id"), nullable=False),
        sa.Column("doctor_id", sa.Integer, sa.ForeignKey("user.id"), nullable=False),
        sa.Column("presenting_issues", sa.Text, nullable=True),
        sa.Column("session_notes", sa.Text, nullable=True),
        sa.Column("diagnosis", sa.Text, nullable=True),
        sa.Column("treatment_plan", sa.Text, nullable=True),
        sa.Column("risk_level", risk_level, nullable=False, server_default="low"),
        sa.Column("followup_required", sa.Boolean, nullable=False, server_default=sa.text("false")),
        sa.Column("next_review_date", sa.Date, nullable=True),
        sa.Column("private_notes", sa.Text, nullable=True),
        sa.Column("is_deleted", sa.Boolean, nullable=False, server_default=sa.text("false")),
        sa.Column("deleted_at", sa.DateTime, nullable=True),
        sa.Column("created_at", sa.DateTime, nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime, nullable=False, server_default=sa.func.now()),
    )

    op.create_table(
        "payment",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("appointment_id", sa.Integer, sa.ForeignKey("appointment.id"), nullable=False),
        sa.Column("patient_id", sa.Integer, sa.ForeignKey("patient.id"), nullable=False),
        sa.Column("amount", sa.Numeric(10, 2), nullable=False),
        sa.Column("payment_method", payment_method, nullable=False),
        sa.Column("payment_status", payment_status, nullable=False, server_default="paid"),
        sa.Column("receipt_number", sa.String(length=64), nullable=True, unique=True),
        sa.Column("collected_by", sa.Integer, sa.ForeignKey("user.id"), nullable=True),
        sa.Column("notes", sa.String(length=512), nullable=True),
        sa.Column("is_deleted", sa.Boolean, nullable=False, server_default=sa.text("false")),
        sa.Column("deleted_at", sa.DateTime, nullable=True),
        sa.Column("created_at", sa.DateTime, nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime, nullable=False, server_default=sa.func.now()),
    )

    op.create_table(
        "auditlog",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("user.id"), nullable=True),
        sa.Column("entity_type", sa.String(length=64), nullable=False),
        sa.Column("entity_id", sa.Integer, nullable=False),
        sa.Column("action", sa.String(length=32), nullable=False),
        sa.Column("changed_data", sa.JSON, nullable=True),
        sa.Column("ip_address", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime, nullable=False, server_default=sa.func.now()),
    )

    # Indexes
    op.create_index("ix_user_email", "user", ["email"])
    op.create_index("ix_user_phone", "user", ["phone"])
    op.create_index("ix_patient_phone", "patient", ["phone"])
    op.create_index("ix_patient_full_name", "patient", ["full_name"])
    op.create_index("ix_appointment_date", "appointment", ["appointment_date"])
    op.create_index("ix_appointment_doctor", "appointment", ["doctor_id"])
    op.create_index("ix_payment_created_at", "payment", ["created_at"])

    # Prevent double booking: one active appointment per doctor at given date+start_time
    op.create_index(
        "uq_appointment_doctor_start_active",
        "appointment",
        ["doctor_id", "appointment_date", "start_time"],
        unique=True,
        postgresql_where=sa.text(
            "is_deleted = false AND status IN ('scheduled','checked_in')"
        ),
    )


def downgrade() -> None:
    op.drop_index("uq_appointment_doctor_start_active", table_name="appointment")
    op.drop_index("ix_payment_created_at", table_name="payment")
    op.drop_index("ix_appointment_doctor", table_name="appointment")
    op.drop_index("ix_appointment_date", table_name="appointment")
    op.drop_index("ix_patient_full_name", table_name="patient")
    op.drop_index("ix_patient_phone", table_name="patient")
    op.drop_index("ix_user_phone", table_name="user")
    op.drop_index("ix_user_email", table_name="user")

    op.drop_table("auditlog")
    op.drop_table("payment")
    op.drop_table("sessionnote")
    op.drop_table("appointment")
    op.drop_table("patient")
    op.drop_table("user")

    payment_status = sa.Enum(name="paymentstatus")
    payment_method = sa.Enum(name="paymentmethod")
    risk_level = sa.Enum(name="risklevel")
    appointment_status = sa.Enum(name="appointmentstatus")
    user_status = sa.Enum(name="userstatus")
    user_role = sa.Enum(name="userrole")

    payment_status.drop(op.get_bind(), checkfirst=True)
    payment_method.drop(op.get_bind(), checkfirst=True)
    risk_level.drop(op.get_bind(), checkfirst=True)
    appointment_status.drop(op.get_bind(), checkfirst=True)
    user_status.drop(op.get_bind(), checkfirst=True)
    user_role.drop(op.get_bind(), checkfirst=True)

