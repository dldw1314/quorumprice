from pathlib import Path
import json, hashlib, sys
from genlayer_py import create_client, create_account
from genlayer_py.chains import studionet

src=Path("QuorumPrice.py").read_bytes()
file=Path("studio.json")
account=create_account()
c=create_client(chain=studionet,account=account)
digest=hashlib.sha256(src).hexdigest()
log=json.loads(file.read_text()) if file.exists() else dict(sha256=digest,transactions=[])
assert log["sha256"]==digest

def save():
    file.write_text(json.dumps(log,indent=2))

def finish(row):
    r=c.wait_for_transaction_receipt(row["hash"],wait_until="finalized",interval=4000,retries=100)
    row.update(state=r["lifecycle"]["state"],outcome=r["lifecycle"]["outcome"],execution=r["txExecutionResultName"])
    if row["method"]=="deploy" and row["execution"]=="FINISHED_WITH_RETURN":
        log["address"]=r["data"]["contract_address"]
    save()
    print(row["state"],row["outcome"],row["execution"],log.get("address"))
    if (row["state"],row["outcome"],row["execution"])!=("finalized","accepted","FINISHED_WITH_RETURN"):
        raise RuntimeError("Inspect receipt before proceeding")

def send(args):
    est=c.estimate_transaction_fees()
    fees={k:est[k] for k in ("distribution","feeValue","messageAllocations") if k in est}
    row=dict(method="record" if args else "deploy",args=args,sender=account.address)
    if args:
        row["key"]=account.address.lower()+"-"+args[1]
        h=c.write_contract(address=log["address"],function_name="record",args=args,fees=fees)
    else:
        h=c.deploy_contract(code=src,args=[],fees=fees)
    row["hash"]=h
    log["transactions"].append(row)
    save()
    print(row["method"],h)
    finish(row)
    return row

def check(row):
    data=c.read_contract(address=log["address"],function_name="get_report",args=[row["key"]])
    expected=next(x["local_report"] for x in json.loads(Path("samples.json").read_text()) if x["local_report"]["hour"]==row["args"][0])
    assert data and data["key"]==row["key"]
    row["report"]=data
    row["matches"]=data==dict(expected,key=row["key"])
    save()
    print(data["hour"],data["closes_cents"],data["verdict"],row["matches"])

if __name__=="__main__":
    if sys.argv[1]=="audit":
        for row in log["transactions"]:
            finish(row)
            if row["args"]: check(row)
    elif sys.argv[1]=="run":
        for row in log["transactions"]:
            if row.get("execution")!="FINISHED_WITH_RETURN": finish(row)
            if row["args"]: check(row)
        c.fund_account(account.address,10**18)
        if not log["transactions"]: send([])
        for hour in ["1704067200","1735689600","1767225600"]:
            if not any(row["args"] and row["args"][0]==hour for row in log["transactions"]):
                check(send([hour,"h"+hour]))
