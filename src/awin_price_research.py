"""Validate private Awin price research. Never produces publication candidates."""
import argparse
from decimal import Decimal
import json
from pathlib import Path

DEFAULT = Path("data/awin/research/ai-eyewear-ch-prices.json")


def load_research(path=DEFAULT):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if data.get("schema_version") != 1 or data.get("status") != "research_only" or data.get("publication_allowed") is not False:
        raise ValueError("RESEARCH_NOT_PRIVATE")
    if data.get("merchant_id") != "132251" or data.get("currency") != "CHF" or data.get("source_url") != "https://ai-eyewear.ch/en/preise":
        raise ValueError("RESEARCH_PROVENANCE_INVALID")
    seen = set()
    for product in data["products"]:
        if not isinstance(product, dict) or not isinstance(product.get("id"), str) or not product["id"] or product["id"] in seen:
            raise ValueError("RESEARCH_PRODUCT_ID_INVALID")
        seen.add(product["id"])
        if not isinstance(product.get("name"), str) or not product["name"].strip():
            raise ValueError("RESEARCH_PRODUCT_NAME_INVALID")
        price = product.get("price_chf")
        if type(price) is not int or not Decimal("0.01") <= Decimal(price) <= Decimal("100000"):
            raise ValueError("RESEARCH_PRICE_INVALID")
        if any(product.get(k) is not False for k in ("stock_verified", "image_rights_verified", "swiss_delivery_verified")):
            raise ValueError("RESEARCH_VERIFICATION_OVERCLAIM")
        if product.get("product_url") is not None or product.get("affiliate_url") is not None:
            raise ValueError("RESEARCH_LINK_OVERCLAIM")
    return data


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", default=str(DEFAULT))
    args = parser.parse_args()
    data = load_research(args.manifest)
    print(json.dumps({"status": "RESEARCH_ONLY", "merchant_id": data["merchant_id"],
                      "products": len(data["products"]), "publication_allowed": False}, sort_keys=True))


if __name__ == "__main__":
    main()
