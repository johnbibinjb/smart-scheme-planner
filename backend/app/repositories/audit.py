"""Append-only audit trail writes."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import bindparam, text
from sqlalchemy.dialects.postgresql import INET, JSONB
from sqlalchemy.orm import Session

_INSERT = text(
    """
    INSERT INTO audit_events
        (actor_user_id, action, entity_type, entity_id, before, after,
         request_id, ip_address, user_agent)
    VALUES
        (:actor_user_id, :action, :entity_type, :entity_id, :before, :after,
         :request_id, :ip_address, :user_agent)
    """
).bindparams(
    bindparam("before", type_=JSONB),
    bindparam("after", type_=JSONB),
    bindparam("ip_address", type_=INET),
)


class AuditRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def record(
        self,
        *,
        action: str,
        actor_user_id: uuid.UUID | None,
        entity_type: str | None = None,
        entity_id: uuid.UUID | None = None,
        before: dict[str, Any] | None = None,
        after: dict[str, Any] | None = None,
        request_id: str | None = None,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> None:
        """Append one audit event.

        The insert deliberately does not use ``RETURNING``. PostgreSQL applies
        the table's SELECT policy to rows returned by ``INSERT ... RETURNING``,
        and ordinary officers may not read the audit trail; asking for the new
        row back would make every officer action fail RLS. The generated id and
        timestamp are therefore not read after insert, which is acceptable for
        an append-only log. The statement is raw SQL because SQLAlchemy adds
        ``RETURNING`` for the identity primary key on ORM inserts.
        """

        self.session.execute(
            _INSERT,
            {
                "action": action,
                "actor_user_id": actor_user_id,
                "entity_type": entity_type,
                "entity_id": entity_id,
                "before": before,
                "after": after,
                "request_id": request_id,
                "ip_address": ip_address,
                "user_agent": user_agent,
            },
        )
