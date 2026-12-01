from sqlalchemy.orm import Session

from app.db.base import AuditLog


def record_audit_event(
    db: Session,
    *,
    actor: str,
    action: str,
    resource_type: str,
    resource_id: str,
    status: str = "success",
    detail: str = "",
    ip_address: str | None = None,
) -> AuditLog:
    """Persist a security/operational audit log entry."""
    entry = AuditLog(
        actor=actor,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        status=status,
        detail=detail[:1000],
        ip_address=ip_address,
    )
    db.add(entry)
    db.flush()
    return entry
