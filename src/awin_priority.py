"""Private, verified Awin merchant ranking for the existing campaign worker."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from .awin_sales_ledger import connect, encryption_key, merchant_priority


def rank_offers(offers, progress, priority_path):
    """Maintain existing progress rotation within each proven sales tier."""
    scores = {}
    try:
        if priority_path.is_file():
            data = json.loads(priority_path.read_text(encoding="utf-8"))
            if not isinstance(data, list) or len(data) > 5000:
                raise ValueError("INVALID_PRIORITY_FILE")
            for row in data:
                if not isinstance(row, dict):
                    raise ValueError("INVALID_PRIORITY_FILE")
                merchant = str(row.get("advertiser_id", ""))
                count = row.get("approved_sales")
                if not merchant.isdigit() or type(count) is not int or count < 0 or count > 10000000:
                    raise ValueError("INVALID_PRIORITY_FILE")
                scores[merchant] = count
    except (OSError, ValueError, TypeError):
        scores = {}

    def score(offer):
        advertiser = offer.get("advertiser") or {}
        merchant = str(advertiser.get("id") or advertiser.get("advertiserId") or "")
        import hashlib
        attempted = progress.get(hashlib.sha256(offer.get("url", "").encode()).hexdigest(), 0)
        return (-scores.get(merchant, 0), attempted)

    return sorted(offers, key=score)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--state", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    state = Path(args.state)
    if not state.is_file():
        print("AWIN_PRIORITY_NO_LEDGER")
        return 0
    try:
        key = encryption_key(os.getenv("AWIN_LEDGER_KEY") or os.getenv("AWIN_API_TOKEN", ""))
        db = connect(state.read_bytes(), key)
        try:
            priorities = merchant_priority(db)
        finally:
            db.close()
        output = Path(args.out)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(priorities), encoding="utf-8")
        os.chmod(output, 0o600)
        print("AWIN_PRIORITY_LOADED=" + str(len(priorities)))
        return 0
    except Exception as exc:
        print("AWIN_PRIORITY_UNAVAILABLE=" + type(exc).__name__)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
