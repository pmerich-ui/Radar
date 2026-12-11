"""Read-only Awin transaction reporting; never publish private transaction data."""
import json
import os
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from collections import defaultdict
from urllib.parse import urlencode
from urllib.request import Request, build_opener
from .awin_promotions import NoRedirect

def fetch(publisher, token, start, end):
    if not publisher.isdigit() or not token:
        raise ValueError("AWIN_CONFIGURATION_MISSING")
    query = urlencode({"startDate": start.strftime("%Y-%m-%dT%H:%M:%S"),
                       "endDate": end.strftime("%Y-%m-%dT%H:%M:%S"),
                       "timezone": "UTC", "dateType": "transaction"})
    req = Request(f"https://api.awin.com/publishers/{publisher}/transactions/?{query}",
                  headers={"Authorization": "Bearer " + token, "Accept": "application/json"})
    with build_opener(NoRedirect()).open(req, timeout=30) as response:
        raw = response.read(10000001)
    if len(raw) > 10000000:
        raise ValueError("RESPONSE_TOO_LARGE")
    return json.loads(raw)

def summarize(rows):
    if not isinstance(rows, list):
        raise ValueError("UNEXPECTED_RESPONSE")
    seen = set()
    totals = defaultdict(lambda: {"transactions": 0, "commission": Decimal(0)})
    for row in rows:
        key = str(row["id"])
        if key in seen:
            raise ValueError("DUPLICATE_TRANSACTION")
        seen.add(key)
        status = str(row["commissionStatus"]).lower()
        amount = row["commissionAmount"]
        currency = amount["currency"]
        value = Decimal(str(amount["amount"]))
        if not value.is_finite() or not isinstance(currency, str) or len(currency) != 3:
            raise ValueError("INVALID_COMMISSION")
        bucket = totals[(status, currency)]
        bucket["transactions"] += 1
        bucket["commission"] += value
    return [{"status": s, "currency": c, "transactions": v["transactions"],
             "commission": str(v["commission"])} for (s,c),v in sorted(totals.items())]

def main():
    end = datetime.now(timezone.utc)
    start = end - timedelta(days=7)
    try:
        rows = fetch(os.getenv("AWIN_PUBLISHER_ID", "3142204"), os.getenv("AWIN_API_TOKEN", ""), start, end)
        summary = summarize(rows)
        # No monetary amounts or private records in public CI logs.
        print(json.dumps({"status":"AWIN_TRANSACTION_READ_VERIFIED", "buckets":len(summary)}))
    except Exception as exc:
        print(json.dumps({"status":"AWIN_TRANSACTION_READ_FAILED", "error_type":type(exc).__name__}))
        return 2
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
