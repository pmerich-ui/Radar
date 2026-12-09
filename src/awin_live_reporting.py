"""Private Awin reporting. Never log tokens or raw transaction data."""
import os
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
        ("payments","/public/v1"+base+"/payments",{"limit":100,"offset":0},os.getenv("AWIN_PAT") or token)]:
        try:
            data=read(path,credential,params)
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
                report[name]={"first_page":data,"complete_history":False}
            print("AWIN_"+name.upper()+"_READ_OK")
        except Exception as exc:
            report[name]={"status":"UNVERIFIED","error_type":type(exc).__name__}
            print("AWIN_"+name.upper()+"_READ_FAILED",type(exc).__name__,getattr(exc,"code",""))
            failed=True
    path=os.environ["AWIN_REPORT_PATH"]
    with open(path,"w",encoding="utf-8") as f:
        json.dump(report,f,default=str)
    return int(failed)

if __name__=="__main__":
    raise SystemExit(main())
