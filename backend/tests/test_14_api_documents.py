"""Private document upload, content validation, access and deletion."""

from __future__ import annotations

import hashlib
import uuid

import pytest
from conftest import (
    BLOCK_KK1,
    DISTRICT_KK,
    PANCHAYAT_KK1,
    PROJECT_DOC,
    USER_ADMIN,
    USER_AUDITOR,
    USER_BLOCK_TVL,
    USER_DISTRICT,
)

PDF_BYTES = (
    b"%PDF-1.4\n"
    b"1 0 obj\n<< /Type /Catalog >>\nendobj\n"
    b"trailer\n<< /Root 1 0 R >>\n%%EOF\n"
)
PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


@pytest.fixture()
def draft_project(api_client, auth_headers, delete_api_projects):
    code = f"SW/DOC/{uuid.uuid4().hex[:8].upper()}"
    response = api_client.post(
        "/api/v1/projects",
        headers=auth_headers(USER_DISTRICT),
        json={
            "code": code,
            "title": "Synthetic document storage project",
            "district_id": DISTRICT_KK,
            "block_id": BLOCK_KK1,
            "panchayat_id": PANCHAYAT_KK1,
            "estimated_cost": "100000.00",
        },
    )
    assert response.status_code == 201, response.text
    delete_api_projects(code)
    return response.json()


def _upload(
    api_client,
    headers,
    project_id,
    *,
    filename: str = "dpr.pdf",
    content: bytes = PDF_BYTES,
    content_type: str = "application/pdf",
    document_type: str = "dpr",
):
    return api_client.post(
        f"/api/v1/projects/{project_id}/documents",
        headers=headers,
        data={"document_type": document_type},
        files={"file": (filename, content, content_type)},
    )


def test_upload_and_download_a_private_pdf(api_client, auth_headers, draft_project) -> None:
    response = _upload(api_client, auth_headers(USER_DISTRICT), draft_project["id"])
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["project_id"] == draft_project["id"]
    assert body["original_filename"] == "dpr.pdf"
    assert body["mime_type"] == "application/pdf"
    assert body["size_bytes"] == len(PDF_BYTES)
    assert body["checksum_sha256"] == hashlib.sha256(PDF_BYTES).hexdigest()
    assert body["upload_status"] == "uploaded"
    assert body["download_url"] == f"/api/v1/documents/{body['id']}/content"
    assert "storage_path" not in body

    metadata = api_client.get(
        f"/api/v1/documents/{body['id']}", headers=auth_headers(USER_DISTRICT)
    )
    assert metadata.status_code == 200
    assert metadata.json()["id"] == body["id"]

    downloaded = api_client.get(
        f"/api/v1/documents/{body['id']}/content", headers=auth_headers(USER_DISTRICT)
    )
    assert downloaded.status_code == 200
    assert downloaded.content == PDF_BYTES
    assert downloaded.headers["content-type"] == "application/pdf"
    assert downloaded.headers["x-content-type-options"] == "nosniff"
    assert "attachment" in downloaded.headers["content-disposition"]


def test_duplicate_content_in_the_same_project_is_rejected(
    api_client, auth_headers, draft_project
) -> None:
    headers = auth_headers(USER_DISTRICT)
    first = _upload(api_client, headers, draft_project["id"])
    assert first.status_code == 201
    second = _upload(
        api_client,
        headers,
        draft_project["id"],
        filename="estimate.pdf",
        document_type="estimate",
    )
    assert second.status_code == 409
    assert "already been uploaded" in second.json()["error"]["message"]


def test_dpr_must_be_a_pdf(api_client, auth_headers, draft_project) -> None:
    response = _upload(
        api_client,
        auth_headers(USER_DISTRICT),
        draft_project["id"],
        filename="dpr.png",
        content=PNG_BYTES,
        content_type="image/png",
    )
    assert response.status_code == 415
    assert "DPR must be a PDF" in response.json()["error"]["message"]


def test_png_is_accepted_for_a_non_dpr_document(api_client, auth_headers, draft_project) -> None:
    response = _upload(
        api_client,
        auth_headers(USER_DISTRICT),
        draft_project["id"],
        filename="estimate.png",
        content=PNG_BYTES,
        content_type="image/png",
        document_type="estimate",
    )
    assert response.status_code == 201, response.text
    assert response.json()["mime_type"] == "image/png"


@pytest.mark.parametrize(
    ("filename", "content", "content_type", "document_type", "message"),
    [
        ("dpr.txt", PDF_BYTES, "application/pdf", "dpr", "extension"),
        ("dpr.pdf", PDF_BYTES, "image/png", "dpr", "does not match"),
        ("dpr.pdf", b"", "application/pdf", "dpr", "empty"),
        ("dpr.pdf", PDF_BYTES, "application/pdf", "not-a-type", "Unknown document type"),
    ],
)
def test_invalid_uploads_are_rejected(
    api_client,
    auth_headers,
    draft_project,
    filename,
    content,
    content_type,
    document_type,
    message,
) -> None:
    response = _upload(
        api_client,
        auth_headers(USER_DISTRICT),
        draft_project["id"],
        filename=filename,
        content=content,
        content_type=content_type,
        document_type=document_type,
    )
    assert response.status_code in {415, 422}, response.text
    assert message.lower() in response.json()["error"]["message"].lower()


def test_upload_above_the_configured_limit_is_rejected(
    api_client, auth_headers, draft_project
) -> None:
    oversized = b"%PDF-1.4\n" + b"x" * 4096
    response = _upload(
        api_client,
        auth_headers(USER_DISTRICT),
        draft_project["id"],
        content=oversized,
    )
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "payload_too_large"


def test_filename_is_reduced_to_a_safe_basename(
    api_client, auth_headers, draft_project
) -> None:
    response = _upload(
        api_client,
        auth_headers(USER_DISTRICT),
        draft_project["id"],
        filename="..\\..\\evil.pdf",
    )
    assert response.status_code == 201, response.text
    assert response.json()["original_filename"] == "evil.pdf"


def test_upload_outside_the_callers_scope_is_not_found(
    api_client, auth_headers, draft_project
) -> None:
    response = _upload(api_client, auth_headers(USER_BLOCK_TVL), draft_project["id"])
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_auditor_cannot_upload_but_can_read_document_metadata(
    api_client, auth_headers, draft_project
) -> None:
    district_headers = auth_headers(USER_DISTRICT)
    uploaded = _upload(api_client, district_headers, draft_project["id"])
    assert uploaded.status_code == 201
    document_id = uploaded.json()["id"]

    denied = _upload(api_client, auth_headers(USER_AUDITOR), draft_project["id"])
    assert denied.status_code == 403
    assert denied.json()["error"]["code"] == "permission_denied"

    readable = api_client.get(
        f"/api/v1/documents/{document_id}", headers=auth_headers(USER_AUDITOR)
    )
    assert readable.status_code == 200

    out_of_scope = api_client.get(
        f"/api/v1/documents/{document_id}", headers=auth_headers(USER_BLOCK_TVL)
    )
    assert out_of_scope.status_code == 404


def test_delete_removes_the_row_and_the_stored_object(
    api_client, auth_headers, api_stack, admin, draft_project
) -> None:
    uploaded = _upload(api_client, auth_headers(USER_DISTRICT), draft_project["id"])
    assert uploaded.status_code == 201
    document_id = uploaded.json()["id"]

    key = admin.execute(
        "select storage_path from project_documents where id = %s", (uuid.UUID(document_id),)
    ).fetchone()[0]
    stored = api_stack.app.state.storage.root / key
    assert stored.exists()

    deleted = api_client.delete(
        f"/api/v1/documents/{document_id}", headers=auth_headers(USER_DISTRICT)
    )
    assert deleted.status_code == 204
    assert not stored.exists()
    assert (
        api_client.get(
            f"/api/v1/documents/{document_id}", headers=auth_headers(USER_DISTRICT)
        ).status_code
        == 404
    )


def test_documents_of_a_non_draft_project_cannot_be_deleted(
    api_client, auth_headers
) -> None:
    response = api_client.delete(
        f"/api/v1/documents/{PROJECT_DOC}", headers=auth_headers(USER_DISTRICT)
    )
    assert response.status_code == 422
    assert "draft" in response.json()["error"]["message"]


def test_archived_projects_reject_uploads(
    api_client, auth_headers, draft_project
) -> None:
    headers = auth_headers(USER_DISTRICT)
    archived = api_client.patch(
        f"/api/v1/projects/{draft_project['id']}", headers=headers, json={"status": "archived"}
    )
    assert archived.status_code == 200, archived.text

    response = _upload(api_client, headers, draft_project["id"])
    assert response.status_code == 422
    assert "archived" in response.json()["error"]["message"]


def test_upload_requires_a_file_and_a_known_document_type(
    api_client, auth_headers, draft_project
) -> None:
    headers = auth_headers(USER_DISTRICT)
    missing_file = api_client.post(
        f"/api/v1/projects/{draft_project['id']}/documents",
        headers=headers,
        data={"document_type": "dpr"},
    )
    assert missing_file.status_code == 422

    missing_type = api_client.post(
        f"/api/v1/projects/{draft_project['id']}/documents",
        headers=headers,
        files={"file": ("dpr.pdf", PDF_BYTES, "application/pdf")},
    )
    assert missing_type.status_code == 422


def test_document_endpoints_require_authentication(api_client, draft_project) -> None:
    response = api_client.get(f"/api/v1/documents/{uuid.uuid4()}")
    assert response.status_code == 401


def test_admin_can_read_a_document_from_any_scope(
    api_client, auth_headers, draft_project
) -> None:
    uploaded = _upload(api_client, auth_headers(USER_DISTRICT), draft_project["id"])
    assert uploaded.status_code == 201
    response = api_client.get(
        f"/api/v1/documents/{uploaded.json()['id']}", headers=auth_headers(USER_ADMIN)
    )
    assert response.status_code == 200
