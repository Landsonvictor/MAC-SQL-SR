"""Offline scoring for the controlled Gemini or mock ledger."""
from collections import Counter
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import sys

p, ledger, output=map(Path,sys.argv[1:])
def read(f):return json.loads(f.read_text(encoding="utf-8-sig"))
def sha(f):return sha256(f.read_bytes()).hexdigest()
def need(ok,message):
    if not ok:raise ValueError(message)

mp=p/"inputs/manifest.json"
m=read(mp)
seal=read(ledger/"seal.json")
need(seal["bindings"]["manifest_sha256"]==sha(mp),"Input binding mismatch")
need(set(seal["files"])=={f.relative_to(ledger).as_posix() for f in ledger.rglob("*") if f.is_file() and f!=ledger/"seal.json"},
     "Ledger file set mismatch")
for f,digest in seal["files"].items():
    full=ledger/f
    need(ledger.resolve() in full.resolve().parents and sha(full)==digest,"Ledger digest mismatch")
paths=[p/"inputs/cases.json",p/"inputs/fixture.sqlite",p/"coord/reference.json"]
need([sha(f) for f in paths]==[m[k] for k in ("cases_sha256","fixture_sha256","reference_sha256")],"Scoring input drift")
cases,db,reference=read(paths[0]),paths[1],read(paths[2])
c={x["id"]:x for x in cases}
labels={x["id"]:x for x in reference}
target={x["group"]:c[x["id"]]["sql"] for x in reference if x["expected_state"]=="matched"}
rows=read(ledger/"inventory.json")["items"]
need(len(rows)==len(c)==len(labels)==16 and set(c)==set(labels)=={x["case_id"] for x in rows} and len(target)==8,
     "Cohort mismatch")
result={a:Counter() for a in ("generic","selective")}
cost={a:Counter() for a in result}
with closing(sqlite3.connect(db.resolve().as_uri()+"?mode=ro&immutable=1",uri=True)) as conn:
    conn.execute("PRAGMA query_only=ON")
    conn.set_authorizer(lambda k,*_:sqlite3.SQLITE_OK if k in
                        {sqlite3.SQLITE_READ,sqlite3.SQLITE_SELECT,sqlite3.SQLITE_FUNCTION} else sqlite3.SQLITE_DENY)
    for row in rows:
        case=labels[row["case_id"]]
        fault=case["expected_state"]=="conflict"
        expected=set(conn.execute(target[case["group"]]).fetchall())
        for a in result:
            arm=row.get("arms",{}).get(a)
            if arm is None:
                result[a]["interrupted_unresolved"]+=1
                continue
            ok=set(conn.execute(arm["sql_final"]).fetchall())==expected
            result[a][arm["status"]]+=1
            if fault:
                result[a]["faults_recovered" if ok else "faults_not_recovered"]+=1
            else:
                result[a]["controls_preserved" if ok else "control_regressions"]+=1
            if arm["budget"]["unknown_usage"]:
                result[a]["usage_unknown_items"]+=1
            if arm["reason"]:
                result[a]["reason_"+arm["reason"]]+=1
            cost[a].update(arm["budget"]["used"])
r={"mode":seal["bindings"]["mode"],"cases":len(rows),"faults":8,"controls":8,
   "metrics":{a:dict(v) for a,v in result.items()},"logical_resources":{a:dict(v) for a,v in cost.items()},
   "source_seal_sha256":sha(ledger/"seal.json")}
with output.open("x",encoding="utf8") as f:json.dump(r,f,indent=2)
print(json.dumps(r))
