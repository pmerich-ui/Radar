"""Private Awin reporting. Never log tokens or raw transaction data."""
import os
import time
import json
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from urllib.parse import urlencode
from urllib.request import Request, build_opener
from .awin_promotions import NoRedirect

def read(path, token, params):
    req = Request("https://api.awin.com"+path+"?"+urlencode(params), headers={"Authorization":"Bearer "+token,"Accept":"application/json"})
    with build_opener(NoRedirect()).open(req,timeout=40) as response:
        raw=response.read(20000001)
    if len(raw)>20000000:
        raise ValueError("RESPONSE_TOO_LARGE")
    return json.loads(raw)

def summarize_transactions(rows):
    if not isinstance(rows,list):
        raise ValueError("INVALID_TRANSACTIONS")
    seen=set()
    totals={}
    for row in rows:
        ident=row["id"]
        if ident in seen:
            raise ValueError("DUPLICATE_TRANSACTION")
        seen.add(ident)
        status=row["commissionStatus"]
        amount=row["commissionAmount"]
        currency=amount["currency"]
        value=Decimal(str(amount["amount"]))
        if not value.is_finite():
            raise ValueError("INVALID_AMOUNT")
        bucket=totals.setdefault(currency,{}).setdefault(status,{"transactions":0,"sales":0,"commission":Decimal(0)})
        bucket["transactions"]+=1
        bucket["sales"]+=int(str(row.get("type","")).lower() in ("sale","mobile sale","mobile app purchase"))
        bucket["commission"]+=value
    return totals

def all_payments(path, token, reader=read):
    if not token:
        raise ValueError("AWIN_PAT_REQUIRED")
    records={}
    offset=0
    expected=None
    while offset<=10000:
        page=reader(path,token,{"limit":100,"offset":offset})
        total=page["total"]
        rows=page["results"]
        if expected is None:
            expected=total
        if (type(total) is not int or total < 0 or total != expected
                or type(page["offset"]) is not int or page["offset"] != offset
                or not isinstance(rows, list) or len(rows) > 100
                or len(records) + len(rows) > expected):
            raise ValueError("PAYMENT_HISTORY_CHANGED")
        for row in rows:
            ident=row["paymentId"]
            if ident in records:
                raise ValueError("DUPLICATE_PAYMENT")
            records[ident]=row
        if len(records)==expected:
            totals={}
            for row in records.values():
                amount=row["amount"]
                value=Decimal(amount["amount"])
                if not value.is_finite():
                    raise ValueError("INVALID_PAYMENT")
                currency=amount["currency"]
                totals[currency]=totals.get(currency,Decimal(0))+value
            return {"count":expected,"paid_by_awin":totals,"complete_history":True}
        if not rows:
            raise ValueError("INCOMPLETE_PAYMENT_HISTORY")
        offset+=len(rows)
        time.sleep(.3)
    raise ValueError("PAYMENT_OFFSET_LIMIT")

def payment_history_status(data):
    """Only disclose a completeness marker, never amounts, currency, or payment IDs."""
    if (data.get("complete_history") is not True
            or type(data.get("count")) is not int or data["count"] < 0
            or not isinstance(data.get("paid_by_awin"), dict)):
        raise ValueError("PAYMENT_HISTORY_UNVERIFIED")
    if data["count"] == 0:
        if data["paid_by_awin"]:
            raise ValueError("INCONSISTENT_EMPTY_HISTORY")
        return "AWIN_PAYMENT_HISTORY_EMPTY_VERIFIED"
    return "AWIN_PAYMENT_HISTORY_VERIFIED_PRIVATE"

def conversion_actions(report):
    """Use actual available 7-day results, keep click and sale scopes separate.
    Diagnostics supplement (never gate) the already active ranked production.
    """
    actions = []
    perf = report.get("performance") or {}
    transactions = report.get("transactions")
    if type(perf.get("clicks")) is int and perf["clicks"] == 0:
        actions.append("PRIORITIZE_PRODUCT_FIRST_AND_CLICKABLE_PURCHASE_PATH")
    elif type(perf.get("clicks")) is int and perf["clicks"] > 0:
        actions.append("MONITOR_AWIN_CH_TRAFFIC")
    else:
        actions.append("CLICK_DATA_UNVERIFIED")
    if isinstance(transactions, dict) and "status" not in transactions:
        sales = sum(bucket["sales"] for currency in transactions.values() for bucket in currency.values())
        if sales == 0:
            actions.append("EXPLORE_NEW_AFFORDABLE_PRODUCTS_AND_HOOKS")
        else:
            actions.append("USE_APPROVED_CHF_SALES_LEDGER_RANKING")
    else:
        actions.append("TRANSACTION_DATA_UNVERIFIED")
    return actions

def main():
    token=os.environ["AWIN_API_TOKEN"]
    publisher=os.getenv("AWIN_PUBLISHER_ID") or "3142204"
    if not publisher.isdigit():
        raise ValueError("INVALID_PUBLISHER")
    end=datetime.now(timezone.utc)
    start=end-timedelta(days=6)
    base="/publishers/"+publisher
    report={"scope":"rolling seven UTC calendar dates; performance region CH; transactions all regions","start":start.date().isoformat(),"end":end.date().isoformat()}
    failed=False
    for name,path,params,credential in [
        ("performance",base+"/reports/advertiser",{"startDate":report["start"],"endDate":report["end"],"region":"CH","timezone":"UTC"},token),
        ("transactions",base+"/transactions/",{"startDate":start.strftime("%Y-%m-%dT00:00:00"),"endDate":end.strftime("%Y-%m-%dT%H:%M:%S"),"timezone":"UTC","dateType":"transaction"},token),
        ("payments","/public/v1"+base+"/payments",{"limit":100,"offset":0},os.getenv("AWIN_PAT"))]:
        try:
            data=all_payments(path,credential) if name=="payments" else read(path,credential,params)
            if name=="performance":
                rows=data if isinstance(data,list) else data.get("body")
                if not isinstance(rows,list):
                    raise ValueError("INVALID_PERFORMANCE")
                report[name]={"clicks":sum(int(r["clicks"]) for r in rows)}
            elif name=="transactions":
                report[name]=summarize_transactions(data)
            else:
                # Preserve provider payment records privately, without assuming
                # processing date equals bank settlement or mixing currencies.
                report[name]=data
                print(payment_history_status(data))
            print("AWIN_"+name.upper()+"_READ_OK")
        except Exception as exc:
            report[name]={"status":"UNVERIFIED","error_type":type(exc).__name__}
            print("AWIN_"+name.upper()+"_READ_FAILED",type(exc).__name__,getattr(exc,"code",""))
            failed=True
    report["conversion_actions"]=conversion_actions(report)
    print("AWIN_CONVERSION_ACTIONS="+",".join(report["conversion_actions"]))
    path=os.environ["AWIN_REPORT_PATH"]
    with open(path,"w",encoding="utf-8") as f:
        json.dump(report,f,default=str)
    return int(failed)

if __name__=="__main__":
    raise SystemExit(main())
