from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from models import AuditLog
from models.user import User


def log_audit_event(
    db: Session,
    *,
    user: Optional[User],
    entity_type: str,
    entity_id: int,
    action: str,
    changed_data: Optional[Dict[str, Any]] = None,
    ip_address: Optional[str] = None,
) -> None:
    entry = AuditLog(
        user_id=user.id if user else None,
        entity_type=entity_type,
        entity_id=entity_id,
        action=action,
        changed_data=changed_data or {},
        ip_address=ip_address,
    )
    db.add(entry)

