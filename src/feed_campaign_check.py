import csv, json, os
from collections import Counter
from pathlib import Path
from .awin_promotions import valid_url

def main():
    path=Path(os.environ["RUNNER_TEMP"])/"awin-products.csv"
    counts=Counter()
    if not path.is_file():
        print("FEED_CAMPAIGN_CHECK_NO_FEED")
        return
    with path.open(encoding="utf-8-sig",newline="") as stream:
        for row in csv.DictReader(stream):
            if row.get("currency")!="CHF": continue
            counts["products"]+=1
            if row.get("in_stock","").lower() not in ("1","true","yes"):
                counts["stock_unconfirmed"]+=1
                continue
            counts["in_stock"]+=1
            if not valid_url(row.get("aw_deep_link"),affiliate=True) or not valid_url(row.get("merchant_deep_link")):
                counts["link_invalid"]+=1
                continue
            counts["product_link_present"]+=1
            if not valid_url(row.get("merchant_image_url")):
                counts["image_missing"]+=1
                continue
            counts["image_url_present"]+=1
            counts["requires_external_evidence"]+=1
    print("FEED_CAMPAIGN_CHECK="+json.dumps(dict(counts,publishable=0)))
if __name__=="__main__": main()
