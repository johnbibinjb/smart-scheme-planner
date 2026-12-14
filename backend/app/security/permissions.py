"""Capability matrix from docs/requirements/user-roles.md.

Roles are loaded from the database on every request; token metadata is never
used to grant a capability.
"""

from __future__ import annotations

from typing import Final

CAPABILITIES: Final[dict[str, frozenset[str]]] = {
    "admin": frozenset(
        {
            "projects:read",
            "projects:write",
            "projects:delete",
            "documents:read",
            "documents:write",
            "planning:run",
            "compliance:run",
            "reports:read",
            "reports:generate",
            "catalogue:read",
            "catalogue:write",
            "audit:read",
            "users:manage",
        }
    ),
    "district_officer": frozenset(
        {
            "projects:read",
            "projects:write",
            "documents:read",
            "documents:write",
            "planning:run",
            "compliance:run",
            "reports:read",
            "reports:generate",
            "catalogue:read",
        }
    ),
    "block_officer": frozenset(
        {
            "projects:read",
            "projects:write",
            "documents:read",
            "documents:write",
            "planning:run",
            "compliance:run",
            "reports:read",
            "reports:generate",
            "catalogue:read",
        }
    ),
    "panchayat_officer": frozenset(
        {
            "projects:read",
            "projects:write",
            "documents:read",
            "documents:write",
            "planning:run",
            "compliance:run",
            "reports:read",
            "reports:generate",
            "catalogue:read",
        }
    ),
    "auditor": frozenset(
        {
            "projects:read",
            "documents:read",
            "reports:read",
            "catalogue:read",
            "audit:read",
        }
    ),
}

WRITE_ROLES: Final[frozenset[str]] = frozenset(
    {"admin", "district_officer", "block_officer", "panchayat_officer"}
)
