"""Shared fixtures for the AI unit suite.

Every document, scheme, clause and identifier used here is synthetic. Nothing in
this suite represents a real government scheme, guideline or approval.
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from ai.config import AIConfig
from ai.ingestion.chunking import GuidelineMetadata

SYNTHETIC_GUIDELINE_ID = "aaaaaaaa-aaaa-aaaa-aaaa-000000000001"
SYNTHETIC_SCHEME_ID = "88888888-8888-8888-8888-000000000001"
SYNTHETIC_SCHEME_VERSION_ID = "99999999-9999-9999-9999-000000000001"


@pytest.fixture()
def ai_config() -> AIConfig:
    return AIConfig(
        embedding_backend="hash",
        allow_hash_embeddings=True,
        vector_store_backend="memory",
        embedding_dimension=64,
        chunk_chars=400,
        chunk_overlap_chars=50,
        retrieval_top_k=3,
        ocr_enabled=False,
    )


@pytest.fixture()
def guideline_metadata() -> GuidelineMetadata:
    return GuidelineMetadata(
        guideline_document_id=SYNTHETIC_GUIDELINE_ID,
        document_title="[SYNTHETIC] Test Guideline",
        scheme_id=SYNTHETIC_SCHEME_ID,
        scheme_code="SYN-TEST-01",
        scheme_name="[SYNTHETIC] Test Scheme",
        scheme_version_id=SYNTHETIC_SCHEME_VERSION_ID,
        guideline_version="v1",
        department="Synthetic Department",
        source_url="https://example.invalid/synthetic-guideline.pdf",
        publication_date="2026-04-01",
        effective_from="2026-04-01",
        effective_to=None,
        retrieval_date="2026-04-02",
        verification_status="verified",
        is_synthetic=True,
    )


@pytest.fixture()
def metadata_factory(guideline_metadata: GuidelineMetadata):
    def build(**overrides: object) -> GuidelineMetadata:
        return replace(guideline_metadata, **overrides)

    return build
