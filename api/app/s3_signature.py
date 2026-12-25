"""Signs requests to storage that speaks Amazon's S3 language, such as R2.

This is "Signature Version 4" for plain addresses without a query:
https://docs.aws.amazon.com/AmazonS3/latest/API/sig-v4-header-based-auth.html
"""

import hashlib
import hmac
from datetime import UTC, datetime
from urllib.parse import urlsplit


def sign(
    method: str,
    url: str,
    content: bytes,
    key_id: str,
    secret_key: str,
    *,
    region: str = "auto",
    now: datetime | None = None,
) -> dict[str, str]:
    """Return the headers that prove who sends this request."""
    moment = f"{now or datetime.now(UTC):%Y%m%dT%H%M%SZ}"
    day = moment[:8]
    address = urlsplit(url)
    headers = {
        "host": address.netloc,
        "x-amz-content-sha256": hashlib.sha256(content).hexdigest(),
        "x-amz-date": moment,
    }
    names = ";".join(headers)
    request = "\n".join(
        [
            method,
            address.path,
            "",
            *(f"{name}:{value}" for name, value in headers.items()),
            "",
            names,
            headers["x-amz-content-sha256"],
        ]
    )
    scope = f"{day}/{region}/s3/aws4_request"
    to_sign = "\n".join(
        [
            "AWS4-HMAC-SHA256",
            moment,
            scope,
            hashlib.sha256(request.encode()).hexdigest(),
        ]
    )
    key = f"AWS4{secret_key}".encode()
    for part in scope.split("/"):
        key = hmac.digest(key, part.encode(), "sha256")
    signature = hmac.digest(key, to_sign.encode(), "sha256").hex()
    return headers | {
        "authorization": (
            f"AWS4-HMAC-SHA256 Credential={key_id}/{scope}, "
            f"SignedHeaders={names}, Signature={signature}"
        )
    }
