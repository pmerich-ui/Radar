"""Awin's read-only Offers API fallback (joined advertisers, active Swiss offers).

Only aggregate statistics may leave a public GitHub runner. Offers can be saved
to a private local review directory on an authorized host, never published here.
"""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, HTTPSHandler, HTTPRedirectHandler


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def read_page(publisher_id, token, page):
    if not str(publisher_id).isdigit() or not 1 <= page <= 5:
        raise ValueError("INVALID_REQUEST")
    body = {"filters": {"membership": "joined", "regionCodes": ["CH"], "status": "active", "type": "all"},
            "pagination": {"page": page, "pageSize": 100}}
    req = Request(f"https://api.awin.com/publisher/{publisher_id}/promotions",
                  data=json.dumps(body).encode(), method="POST",
                  headers={"Authorization": "Bearer " + token, "Content-Type": "application/json", "Accept": "application/json"})
    with build_opener(HTTPSHandler(), NoRedirect()).open(req, timeout=25) as response:
        raw = response.read(5 * 1024 * 1024 + 1)
    if len(raw) > 5 * 1024 * 1024:
        raise ValueError("RESPONSE_TOO_LARGE")
    return json.loads(raw)


def rows(response):
    if isinstance(response, list):
        result = response
    elif isinstance(response, dict):
        result = next((response[k] for k in ("promotions", "offers", "data", "results") if isinstance(response.get(k), list)), None)
    else:
        result = None
    if not isinstance(result, list) or len(result) > 100 or not all(isinstance(x, dict) for x in result):
        raise ValueError("UNEXPECTED_RESPONSE")
    return result


def valid_url(value, affiliate=False):
    try:
        p = urlsplit(value or "")
        return p.scheme == "https" and bool(p.hostname) and not p.username and not p.password and (
            not affiliate or p.hostname in {"awin1.com", "www.awin1.com"})
    except (ValueError, TypeError):
        return False


def collect(publisher_id, token, reader=read_page):
    if not token or not str(publisher_id).isdigit():
        return {"status":"BLOCKED", "reason":"AWIN_API_CONFIGURATION_MISSING", "publishable":False}, []
    candidates = {}
    fetched = 0
    try:
        for page in range(1, 3):
            batch = rows(reader(publisher_id, token, page))
            fetched += len(batch)
            for offer in batch:
                advertiser = offer.get("advertiser") or {}
                regions = offer.get("regions") or {}
                swiss = regions.get("all") is True or any(isinstance(x, dict) and x.get("countryCode") == "CH" for x in regions.get("list", []))
                if advertiser.get("joined") is not True or not swiss or not offer.get("promotionId"):
                    continue
                if not valid_url(offer.get("url")) or not valid_url(offer.get("urlTracking"), affiliate=True):
                    continue
                candidates[str(offer["promotionId"])] = offer
            if len(batch) < 100:
                break
    except Exception as exc:
        return {"status":"BLOCKED", "reason":"AWIN_OFFERS_READ_FAILED", "error_type":type(exc).__name__, "publishable":False}, []
    return {"status":"CANDIDATES_FOUND" if candidates else "NO_CANDIDATES", "offers_scanned":fetched,
            "candidate_count":len(candidates), "publishable":False, "checked_at":datetime.now(timezone.utc).isoformat(),
            "requires":["current_product_price", "delivery", "rights", "affiliate_attribution", "creative_review"]}, list(candidates.values())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="reports/awin_promotions_summary.json")
    parser.add_argument("--private-candidates")
    args = parser.parse_args()
    token = os.getenv("AWIN_API_TOKEN", "").strip()
    publisher = os.getenv("AWIN_PUBLISHER_ID", "").strip()
    if token and not publisher:
        try:
            from .awin_api_fallback import _read_json
            response = _read_json("/accounts?type=publisher")
            accounts = response.get("accounts", []) if isinstance(response, dict) else response
            ids = [str(a.get("accountId")) for a in accounts if isinstance(a, dict) and a.get("accountType") == "publisher" and str(a.get("accountId", "")).isdigit()]
            if len(ids) == 1:
                publisher = ids[0]
        except Exception:
            pass  # report missing configuration without leaking response/account data
    result, candidates = collect(publisher, token)
    summary = Path(args.out)
    summary.parent.mkdir(parents=True, exist_ok=True)
    summary.write_text(json.dumps(result, indent=2), encoding="utf-8")
    if args.private_candidates:
        if os.getenv("GITHUB_ACTIONS") == "true":
            raise ValueError("PRIVATE_CANDIDATE_EXPORT_PROHIBITED_ON_GITHUB_RUNNER")
        path = Path(args.private_candidates)
        with path.open("x", encoding="utf-8") as file:
            json.dump(candidates, file, ensure_ascii=False)
    print(json.dumps(result))
    return 0 if result["status"] == "CANDIDATES_FOUND" else 2


if __name__ == "__main__":
    raise SystemExit(main())
