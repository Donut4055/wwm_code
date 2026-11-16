import json
import urllib.request
import urllib.error
from typing import Dict, Any, List, Optional

PRIMARY_API_URL = "https://codes-backend-prod.wwmcodes.workers.dev/v1/codes"
FALLBACK_API_URL = "https://codes-backend.wwmcodes.workers.dev/v1/codes"
API_URL = PRIMARY_API_URL


def fetch_codes(timeout: int = 10) -> Dict[str, Any]:
    urls_to_try = [PRIMARY_API_URL, FALLBACK_API_URL]
    last_error = ""

    for target_url in urls_to_try:
        req = urllib.request.Request(
            target_url,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Accept": "application/json"
            }
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                return {
                    "success": True,
                    "updatedAt": data.get("updatedAt", ""),
                    "active": data.get("active", []),
                    "expired": data.get("expired", []),
                    "error": None,
                    "source": target_url
                }
        except urllib.error.URLError as e:
            last_error = f"Lỗi kết nối mạng ({target_url}): {e.reason}"
        except Exception as e:
            last_error = f"Lỗi không xác định ({target_url}): {str(e)}"

    return {
        "success": False,
        "updatedAt": "",
        "active": [],
        "expired": [],
        "error": last_error,
        "source": None
    }
