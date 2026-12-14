"""Python mirrors of the PostgreSQL enum domains in migration 0001/0008."""

from __future__ import annotations

from enum import StrEnum

from sqlalchemy import Enum as SAEnum


class VerificationStatus(StrEnum):
    DRAFT = "draft"
    PENDING_VERIFICATION = "pending_verification"
    VERIFIED = "verified"
    SUPERSEDED = "superseded"
    REJECTED = "rejected"


class GovtLevel(StrEnum):
    CENTRAL = "central"
    STATE = "state"
    DISTRICT = "district"
    BLOCK = "block"
    PANCHAYAT = "panchayat"


class SchemeLevel(StrEnum):
    CENTRAL = "central"
    STATE = "state"
    DISTRICT_FUND = "district_fund"
    SPECIAL_PURPOSE_FUND = "special_purpose_fund"


class RoleCode(StrEnum):
    ADMIN = "admin"
    DISTRICT_OFFICER = "district_officer"
    BLOCK_OFFICER = "block_officer"
    PANCHAYAT_OFFICER = "panchayat_officer"
    AUDITOR = "auditor"


class ScopeType(StrEnum):
    GLOBAL = "global"
    DISTRICT = "district"
    BLOCK = "block"
    PANCHAYAT = "panchayat"


class ProjectStatus(StrEnum):
    DRAFT = "draft"
    PLANNING = "planning"
    COMPLIANCE_REVIEW = "compliance_review"
    ROADMAP_READY = "roadmap_ready"
    ARCHIVED = "archived"


class RuleCategory(StrEnum):
    ELIGIBILITY = "eligibility"
    FINANCIAL = "financial"
    ACTIVITY_PERMITTED = "activity_permitted"
    ACTIVITY_PROHIBITED = "activity_prohibited"
    DOCUMENTATION = "documentation"
    APPROVAL = "approval"
    TIMELINE = "timeline"
    BENEFICIARY = "beneficiary"


class CheckStatus(StrEnum):
    PASS = "PASS"
    FAIL = "FAIL"
    PENDING = "PENDING"


class RunStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    NEEDS_REVIEW = "needs_review"


class EvidenceSufficiency(StrEnum):
    SUFFICIENT = "sufficient"
    PARTIAL = "partial"
    INSUFFICIENT = "insufficient"


class UploadStatus(StrEnum):
    UPLOADED = "uploaded"
    VALIDATING = "validating"
    EXTRACTING = "extracting"
    EXTRACTED = "extracted"
    FAILED = "failed"
    QUARANTINED = "quarantined"


class ExtractionMethod(StrEnum):
    TEXT_LAYER = "text_layer"
    OCR = "ocr"


class FactStatus(StrEnum):
    EXTRACTED = "extracted"
    CONFIRMED = "confirmed"
    CORRECTED = "corrected"
    REJECTED = "rejected"


class ConvergenceOutcome(StrEnum):
    PERMITTED = "permitted"
    RESTRICTED = "restricted"
    PROHIBITED = "prohibited"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"


class MissingItemType(StrEnum):
    DOCUMENT = "document"
    APPROVAL = "approval"
    FINANCIAL = "financial"
    EVIDENCE = "evidence"
    DATA = "data"


class ProcessingJobType(StrEnum):
    DOCUMENT_EXTRACTION = "document_extraction"
    OCR = "ocr"
    EMBEDDING_INDEX = "embedding_index"
    PLANNING = "planning"
    COMPLIANCE = "compliance"
    REPORT_GENERATION = "report_generation"


class ProcessingJobStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"


def db_enum(enum_cls: type[StrEnum], name: str) -> SAEnum:
    """Map a StrEnum to an existing PostgreSQL enum without creating it."""

    return SAEnum(
        enum_cls,
        name=name,
        native_enum=True,
        create_type=False,
        values_callable=lambda members: [member.value for member in members],
        validate_strings=True,
    )
