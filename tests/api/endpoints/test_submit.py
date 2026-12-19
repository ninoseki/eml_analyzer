import pytest
import vt
from fastapi import status
from fastapi.testclient import TestClient

from backend import schemas
from backend.dependencies import get_optional_vt
from backend.main import create_app


def test_submit_to_virustotal_without_api_key(
    client: TestClient, docx_attachment: schemas.Attachment
):
    response = client.post("/api/submit/virustotal", json=docx_attachment.model_dump())
    assert response.status_code == status.HTTP_403_FORBIDDEN


class FakeVirusTotal:
    def __init__(self, error: vt.APIError | None = None):
        self.error = error

    async def scan_file_async(self, *args, **kwargs):
        if self.error is not None:
            raise self.error


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (vt.APIError("QuotaExceededError", "quota"), status.HTTP_429_TOO_MANY_REQUESTS),
        (vt.APIError("WrongCredentialsError", "bad key"), status.HTTP_502_BAD_GATEWAY),
    ],
)
def test_submit_to_virustotal_with_api_error(
    docx_attachment: schemas.Attachment, error: vt.APIError, expected: int
):
    app = create_app()
    app.dependency_overrides[get_optional_vt] = lambda: FakeVirusTotal(error)
    response = TestClient(app).post(
        "/api/submit/virustotal", json=docx_attachment.model_dump()
    )
    assert response.status_code == expected
    assert error.code in response.json()["detail"]


def test_submit_to_virustotal(docx_attachment: schemas.Attachment):
    app = create_app()
    app.dependency_overrides[get_optional_vt] = lambda: FakeVirusTotal()
    response = TestClient(app).post(
        "/api/submit/virustotal", json=docx_attachment.model_dump()
    )
    assert response.status_code == status.HTTP_200_OK
    assert docx_attachment.hash.sha256 in response.json()["referenceUrl"]
