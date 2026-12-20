"""Validate archived evidence without a wallet, SDK or network."""
import hashlib
import json
from pathlib import Path
from test_quorum import load, NS

root=Path(__file__).parent
log=json.loads((root/"studio.json").read_text())
assert hashlib.sha256((root/"QuorumPrice.py").read_bytes()).hexdigest()==log["sha256"]
samples=json.loads((root/"samples.json").read_text())
rows=log["transactions"]
assert len(rows)==4 and rows[0]["method"]=="deploy"
assert len({row["hash"] for row in rows})==4
for row in rows:
    assert (row["state"],row["outcome"],row["execution"])==("finalized","accepted","FINISHED_WITH_RETURN")
for row,sample in zip(rows[1:],samples,strict=True):
    assert row["method"]=="record"
    c,env=load("QuorumPrice",lambda url:NS(status=200,body=sample["responses"][url].encode()))
    env["gl"].message.sender_address=row["sender"]
    report=c.record(*row["args"])
    assert report==row["report"] and row["matches"] and report["key"]==row["key"]
    assert report["verdict"]=="FULL" and len(report["used"])==3
    print(report["hour"],report["closes_cents"],report["btc_usd_cents"])
