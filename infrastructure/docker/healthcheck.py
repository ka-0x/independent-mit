"""Container health check for the production backend.

Sends the first allowed host and the proxy HTTPS header so the health endpoint
behaves exactly as it does through nginx and Caddy (SSL redirect and host check).
Exits 0 only on HTTP 200.
"""
import os
import sys
import urllib.request

host = os.environ.get("DJANGO_ALLOWED_HOSTS", "").split(",")[0].strip()
if not host:
    print("DJANGO_ALLOWED_HOSTS is empty")
    sys.exit(1)

request = urllib.request.Request(
    "http://127.0.0.1:8001/api/health/",
    headers={"Host": host, "X-Forwarded-Proto": "https"},
)
try:
    with urllib.request.urlopen(request, timeout=3) as response:
        if response.status != 200:
            print(f"unexpected status {response.status}")
            sys.exit(1)
except Exception as exc:  # noqa: BLE001
    print(f"health check failed: {exc}")
    sys.exit(1)
