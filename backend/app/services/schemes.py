"""Scheme catalogue service: verified, effective versions only."""

from __future__ import annotations

import uuid
from datetime import date

from sqlalchemy.orm import Session

from app.core.errors import NotFound, PermissionDenied
from app.models.catalogue import SchemeVersion
from app.repositories.schemes import SchemeRepository
from app.schemas.common import Page
from app.schemas.schemes import (
    AuthorityResponse,
    CategoryResponse,
    CriterionResponse,
    FundingConditionResponse,
    GuidelineDocumentResponse,
    PermittedActivityResponse,
    RequiredDocumentResponse,
    RestrictionResponse,
    SchemeDetail,
    SchemeListItem,
    SourceSummary,
    TimelineStageResponse,
    VersionSummary,
)
from app.security.principal import Principal


class SchemeService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.repository = SchemeRepository(session)

    def list(
        self,
        principal: Principal,
        *,
        page: int,
        page_size: int,
        search: str | None,
        level: str | None,
        category: str | None,
        theme: str | None,
        department_id: uuid.UUID | None,
        effective_on: date | None,
    ) -> Page[SchemeListItem]:
        if not principal.has_capability("catalogue:read"):
            raise PermissionDenied("Your role cannot view the scheme catalogue")
        rows, total = self.repository.list_current(
            on_date=effective_on or date.today(),
            page=page,
            page_size=page_size,
            search=search,
            level=level,
            category=category,
            theme=theme,
            department_id=department_id,
        )
        items = [self._summary(row) for row in rows]
        return Page(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            pages=(total + page_size - 1) // page_size if total else 0,
        )

    def get(
        self, principal: Principal, scheme_id: uuid.UUID, *, effective_on: date | None = None
    ) -> SchemeDetail:
        if not principal.has_capability("catalogue:read"):
            raise PermissionDenied("Your role cannot view the scheme catalogue")
        version = self.repository.get_current(scheme_id, on_date=effective_on or date.today())
        if version is None:
            raise NotFound("No verified, effective version of this scheme is available")
        return self._detail(version)

    def categories(self, principal: Principal) -> list[CategoryResponse]:
        if not principal.has_capability("catalogue:read"):
            raise PermissionDenied("Your role cannot view the scheme catalogue")
        return [
            CategoryResponse.model_validate(category)
            for category in self.repository.list_categories()
        ]

    @staticmethod
    def _source(version: SchemeVersion) -> SourceSummary | None:
        source = version.source_record
        if source is None:
            return None
        return SourceSummary(
            id=source.id,
            title=source.title,
            publisher=source.publisher,
            source_type=source.source_type,
            official_reference_no=source.official_reference_no,
            url=source.url,
            retrieved_at=source.retrieved_at,
            checksum_sha256=source.checksum_sha256,
            is_synthetic=source.is_synthetic,
        )

    def _summary(self, version: SchemeVersion) -> SchemeListItem:
        scheme = version.scheme
        categories = [
            CategoryResponse.model_validate(link.category)
            for link in sorted(
                scheme.category_links, key=lambda link: link.category.name if link.category else ""
            )
            if link.category is not None
        ]
        return SchemeListItem(
            id=scheme.id,
            code=scheme.code,
            name=scheme.name,
            scheme_level=scheme.scheme_level,
            theme=scheme.theme,
            is_active=scheme.is_active,
            version=VersionSummary(
                id=version.id,
                version_no=version.version_no,
                effective_from=version.effective_from,
                effective_to=version.effective_to,
                verification_status=version.verification_status,
                is_synthetic=version.is_synthetic,
                source=self._source(version),
            ),
            categories=categories,
        )

    def _detail(self, version: SchemeVersion) -> SchemeDetail:
        summary = self._summary(version)
        scheme = version.scheme
        authorities = [
            AuthorityResponse(
                id=link.authority.id,
                code=link.authority.code,
                name=link.authority.name,
                govt_level=(
                    link.authority.govt_level.value
                    if hasattr(link.authority.govt_level, "value")
                    else str(link.authority.govt_level)
                ),
                authority_role=link.authority_role,
            )
            for link in version.authority_links
            if link.authority is not None
        ]
        return SchemeDetail(
            **summary.model_dump(),
            sponsoring_department_id=scheme.sponsoring_department_id,
            guideline_documents=[
                GuidelineDocumentResponse(
                    id=document.id,
                    title=document.title,
                    doc_type=document.doc_type,
                    version_label=document.version_label,
                    effective_from=document.effective_from,
                    effective_to=document.effective_to,
                    verification_status=document.verification_status,
                    language=document.language,
                    page_count=document.page_count,
                    source_record_id=document.source_record_id,
                )
                for document in version.guideline_documents
            ],
            eligibility_criteria=[
                CriterionResponse(
                    id=criterion.id,
                    criterion_code=criterion.criterion_code,
                    title=criterion.title,
                    description=criterion.description,
                    applies_to=criterion.applies_to,
                    is_mandatory=criterion.is_mandatory,
                    rule_id=criterion.rule_id,
                    clause_id=criterion.clause_id,
                )
                for criterion in version.eligibility_criteria
            ],
            permitted_activities=[
                PermittedActivityResponse(
                    id=activity.id,
                    activity_code=activity.activity_code,
                    description=activity.description,
                    max_funding_share_pct=activity.max_funding_share_pct,
                    clause_id=activity.clause_id,
                )
                for activity in version.permitted_activities
            ],
            restrictions=[
                RestrictionResponse(
                    id=restriction.id,
                    restriction_code=restriction.restriction_code,
                    description=restriction.description,
                    severity=restriction.severity,
                    clause_id=restriction.clause_id,
                )
                for restriction in version.restrictions
            ],
            funding_conditions=[
                FundingConditionResponse(
                    id=funding.id,
                    component=funding.component,
                    funding_pattern=funding.funding_pattern,
                    central_share_pct=funding.central_share_pct,
                    state_share_pct=funding.state_share_pct,
                    beneficiary_share_pct=funding.beneficiary_share_pct,
                    max_amount=funding.max_amount,
                    unit_basis=funding.unit_basis,
                    clause_id=funding.clause_id,
                )
                for funding in version.funding_conditions
            ],
            required_documents=[
                RequiredDocumentResponse(
                    id=document.id,
                    document_code=document.document_code,
                    name=document.name,
                    accepted_formats=list(document.accepted_formats),
                    is_mandatory=document.is_mandatory,
                    stage=document.stage,
                    clause_id=document.clause_id,
                )
                for document in version.required_documents
            ],
            authorities=authorities,
            timeline_stages=[
                TimelineStageResponse(
                    id=stage.id,
                    stage=stage.stage,
                    sequence=stage.sequence,
                    title=stage.title,
                    typical_days=stage.typical_days,
                    authority=(
                        AuthorityResponse(
                            id=stage.authority.id,
                            code=stage.authority.code,
                            name=stage.authority.name,
                            govt_level=(
                                stage.authority.govt_level.value
                                if hasattr(stage.authority.govt_level, "value")
                                else str(stage.authority.govt_level)
                            ),
                            authority_role="",
                        )
                        if stage.authority
                        else None
                    ),
                    clause_id=stage.clause_id,
                )
                for stage in version.timeline_stages
            ],
        )
