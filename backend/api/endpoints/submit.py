import vt
from fastapi import APIRouter, HTTPException, status

from backend import dependencies, schemas
from backend.schemas.eml import Attachment
from backend.utils import attachment_to_file

router = APIRouter()

# vt.APIError carries VirusTotal's error code, not the HTTP status.
# Map the ones worth surfacing to the client; anything else is a 502.
# https://docs.virustotal.com/reference/errors
VT_ERROR_STATUS_CODES: dict[str, int] = {
    "QuotaExceededError": status.HTTP_429_TOO_MANY_REQUESTS,
    "TooManyRequestsError": status.HTTP_429_TOO_MANY_REQUESTS,
    "BadRequestError": status.HTTP_400_BAD_REQUEST,
    "InvalidArgumentError": status.HTTP_400_BAD_REQUEST,
    "TransientError": status.HTTP_503_SERVICE_UNAVAILABLE,
    "DeadlineExceededError": status.HTTP_504_GATEWAY_TIMEOUT,
}


@router.post(
    "/virustotal",
    response_description="Return a submission result",
    summary="Submit an attachment to VirusTotal",
    description="Submit an attachment to VirusTotal",
    status_code=200,
)
async def submit_to_virustotal(
    attachment: Attachment, *, optional_vt: dependencies.OptionalVirusTotal
) -> schemas.SubmissionResult:
    if optional_vt is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You don't have the VirusTotal API key",
        )

    try:
        await optional_vt.scan_file_async(attachment_to_file(attachment))
        sha256 = attachment.hash.sha256
        return schemas.SubmissionResult(
            reference_url=f"https://www.virustotal.com/gui/file/{sha256}/detection"
        )
    except vt.APIError as e:
        raise HTTPException(
            status_code=VT_ERROR_STATUS_CODES.get(e.code, status.HTTP_502_BAD_GATEWAY),
            detail=f"Something went wrong with VirusTotal submission: {e.code}: {e.message}",
        ) from e
