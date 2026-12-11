"""Fail-closed, evidence-based DealRadar acceptance states.

Distinguishes an independently proven live affiliate distribution from a
registered Awin sale. Buffer delivery alone never proves TikTok publication,
and a reported historical Awin transaction never establishes ad attribution.
"""
from datetime import datetime, timezone
import json
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
import re

CHANNELS = {"dy3ko4nveu0o", "erco227"}
POST = re.compile(r"[A-Za-z0-9_-]{1,96}")


def assess(release, catalog, awin, *, now=None):
    now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    output = {"status": "PRODUCTION_NOT_YET_VERIFIED",
              "affiliate_distribution_verified": False,
              "current_offer_verified": False,
              "awin_sales_observed": False,
              "awin_approved_chf_commissions_observed": False,
              "campaign_sale_attribution_verified": False,
              "channel_link_sale_attribution_verified": False,
              "channel_link_approved_commission_verified": False}
    if not isinstance(release, dict) or release.get("version") != 1:
        return output
    if not isinstance(catalog, list) or not isinstance(awin, dict):
        return output
    product_id = release.get("offer_id")
    matching = [item for item in catalog if isinstance(item, dict)
                and item.get("id") == product_id and item.get("currency") == "CHF"
                and item.get("available") is True]
    if len(matching) != 1:
        return output
    try:
        offer = matching[0]
        expiry = datetime.fromisoformat(offer["expires_at"].replace("Z", "+00:00"))
        verified = datetime.fromisoformat(offer["checked_at"].replace("Z", "+00:00"))
        if (expiry.tzinfo is None or verified.tzinfo is None
                or not verified <= now or not verified < expiry):
            return output
        offer_current = now < expiry
        if float(offer["price"]) <= 0:
            return output
        link = urlsplit(offer["affiliate_url"])
        query = parse_qs(link.query)
        if (link.scheme != "https" or link.hostname not in {"www.awin1.com", "awin1.com"}
                or link.username or link.password or link.port not in (None, 443)
                or query.get("awinmid") != ["132251"]
                or query.get("awinaffid") != ["3142204"]
                or query.get("ued") != ["https://ai-eyewear.ch/even-g2-kaufen/"]):
            return output
        posts = release["posts"]
        if not isinstance(posts, list) or len(posts) != 2:
            return output
        handles = set()
        for p in posts:
            if not isinstance(p, dict):
                return output
            handle, url = p.get("channel"), p.get("public_url")
            if (handle not in CHANNELS or handle in handles
                    or not isinstance(url, str)
                    or not POST.fullmatch(str(p.get("buffer_post_id", "")))):
                return output
            parts = urlsplit(url)
            if (parts.scheme != "https" or parts.hostname not in {"www.tiktok.com", "tiktok.com"}
                    or parts.username or parts.password or parts.query
                    or not re.fullmatch(r"/@" + handle + r"/video/\d{12,24}", parts.path)):
                return output
            # Explicit independent positive live verification, not Buffer alone.
            if p.get("verification_source") != "firecrawl_live_page_http200_handle_title":
                return output
            handles.add(handle)
        if handles != CHANNELS:
            return output
        output["affiliate_distribution_verified"] = True
        output["current_offer_verified"] = offer_current
        output["status"] = ("AFFILIATE_DISTRIBUTION_VERIFIED_SALES_PENDING" if offer_current
                            else "AFFILIATE_DISTRIBUTION_VERIFIED_OFFER_RECHECK_REQUIRED")
        # A missing or failed read must not be mistaken for observed zero sales.
        if awin.get("status") != "AWIN_LEDGER_ENCRYPTED_SAVED":
            if offer_current:
                output["status"] = "AFFILIATE_DISTRIBUTION_VERIFIED_SALES_UNVERIFIED"
            return output
        seen = awin.get("transactions_observed_180d")
        approved = awin.get("approved_chf_transactions")
        if (not isinstance(seen, int) or isinstance(seen, bool) or seen < 0
                or not isinstance(approved, int) or isinstance(approved, bool) or approved < 0):
            if offer_current:
                output["status"] = "AFFILIATE_DISTRIBUTION_VERIFIED_SALES_UNVERIFIED"
            return output
        output["awin_sales_observed"] = seen > 0
        output["awin_approved_chf_commissions_observed"] = approved > 0
        attributed = awin.get("attributed_chf_transactions", 0)
        attributed_approved = awin.get("attributed_approved_chf_transactions", 0)
        by_offer = awin.get("offer_attributed_chf_transactions", {})
        approved_by_offer = awin.get("offer_attributed_approved_chf_transactions", {})
        offer_seen = by_offer.get(product_id, 0) if isinstance(by_offer, dict) else None
        offer_approved = approved_by_offer.get(product_id, 0) if isinstance(approved_by_offer, dict) else None
        if (type(attributed) is int and type(attributed_approved) is int
                and type(offer_seen) is int and type(offer_approved) is int
                and 0 <= offer_approved <= offer_seen <= attributed <= seen
                and offer_approved <= attributed_approved <= approved):
            output["channel_link_sale_attribution_verified"] = offer_seen > 0
            output["channel_link_approved_commission_verified"] = offer_approved > 0
        if approved:
            # Awing clickRef proves an attributed landing-link transaction,
            # not which exact individual TikTok video caused it.
            output["status"] = ("AWIN_APPROVED_CHF_CHANNEL_LINK_ATTRIBUTED_POST_UNPROVEN"
                                if output["channel_link_approved_commission_verified"]
                                else "AWIN_APPROVED_CHF_COMMISSIONS_ATTRIBUTION_UNPROVEN")
        elif seen:
            output["status"] = "AWIN_TRANSACTIONS_RECORDED_APPROVAL_PENDING"
        return output
    except (KeyError, ValueError, TypeError, OverflowError):
        return output


def main():
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--release", required=True)
    p.add_argument("--catalog", required=True)
    p.add_argument("--awin-summary", required=True)
    p.add_argument("--output", required=True)
    args = p.parse_args()
    try:
        release = json.loads(Path(args.release).read_text(encoding="utf-8"))
        catalog = json.loads(Path(args.catalog).read_text(encoding="utf-8"))
        awin = json.loads(Path(args.awin_summary).read_text(encoding="utf-8"))
        result = assess(release, catalog, awin)
        target = Path(args.output)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(result, sort_keys=True, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(result, sort_keys=True))
    except Exception as exc:
        print(json.dumps({"status": "ACCEPTANCE_REPORT_FAILED", "error_type": type(exc).__name__}))
        raise SystemExit(2)


if __name__ == "__main__":
    main()
