"""Configure CORS on the GurukulAI object-storage bucket (RustFS).

The browser (Vite dev server on :5173) fetches presigned upload/download URLs
directly from RustFS on :9000. Without a bucket CORS configuration the
preflight OPTIONS request gets no Access-Control-Allow-Origin header and the
browser blocks the request.

Bucket-level CORS takes precedence over the server-wide
RUSTFS_CORS_ALLOWED_ORIGINS env var and is persisted in bucket metadata, so
this only needs to run once per bucket (safe to re-run).

Usage: uv run python scripts/set_bucket_cors.py
"""

import json
import sys

from app.core.config import get_settings
from app.db.s3 import get_s3_client

# Origins that talk to S3 directly from a browser.
ALLOWED_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:4173",  # vite preview
]


def main() -> int:
    settings = get_settings()
    bucket = settings.s3_bucket_name
    client = get_s3_client()

    cors_configuration = {
        "CORSRules": [
            {
                "ID": "gurukulai-web",
                "AllowedOrigins": ALLOWED_ORIGINS,
                # Presigned PUTs sign "content-type;host", so the browser sends
                # a Content-Type header on the actual request -> must be allowed.
                "AllowedMethods": ["GET", "PUT", "HEAD"],
                "AllowedHeaders": ["*"],
                "ExposeHeaders": ["ETag", "x-amz-request-id"],
                "MaxAgeSeconds": 3600,
            }
        ]
    }

    client.put_bucket_cors(Bucket=bucket, CORSConfiguration=cors_configuration)

    result = client.get_bucket_cors(Bucket=bucket)
    print(f"CORS rules on bucket '{bucket}':")
    print(json.dumps(result.get("CORSRules", []), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
