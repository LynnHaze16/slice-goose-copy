from scripts.progress import apply, initial
import json
from pathlib import Path
s=initial()
def op(kind, **kv): return apply(s, {"op":kind, **kv})
def draft(i,facts=None): op("draft",id=str(i),facts=facts or f"fresh case {i}")
def finish(i,kind="pass"): op(kind,id=str(i),whole_draft_ok=True,hard_checks_ok=True)
def reject(fn):
 try: fn()
 except ValueError: return
 raise AssertionError("invalid state accepted")
draft(1); reject(lambda:op("pass",id="1",whole_draft_ok=True)); finish(1)
draft(2); finish(2,"revise"); op("revision-approved"); assert not s["blocks"][0]["streak"]
draft(3); finish(3); draft(4); finish(4,"skip"); assert len(s["blocks"][0]["streak"])==1
reject(lambda:draft(50,"fresh case 3!"))
draft(5); op("partial"); finish(5); assert len(s["blocks"][0]["streak"])==2
draft(6); finish(6); assert s["blocks"][0]["passed"] and s["current"]==2
assert [x["id"] for x in s["blocks"][0]["streak"]]==["3","5","6"]
op("reopen",block=1); assert not s["blocks"][0]["passed"] and s["current"]==1
fresh=initial()
for block in range(1,10):
 for j in range(3):
  case=str(block*10+j)
  apply(fresh,{"op":"draft","id":case,"facts":"facts "+case})
  apply(fresh,{"op":"pass","id":case,"whole_draft_ok":True,"hard_checks_ok":True})
assert all(b["passed"] for b in fresh["blocks"])
pack=json.loads(Path("assets/practice-cards.json").read_text())
assert len(pack)==9 and all(len(b["cases"])==4 for b in pack)
assert len({c["facts"] for b in pack for c in b["cases"]})==36
print("PASS: fail reset, revised approval excluded, skip, partial, dedupe, reopen, all 9 progressions, 36 practice cases")

assert [b["name"] for b in initial()["blocks"]][0] == "节庆活动"
assert [b["name"] for b in initial()["blocks"]][-1] == "售后保障"
from scripts.progress import reindex
swapped=initial()
swapped["blocks"][0],swapped["blocks"][2]=swapped["blocks"][2],swapped["blocks"][0]
reindex(swapped)
assert swapped["current"]==3 and swapped["blocks"][2]["name"]=="产品配置"
extra=initial()
for i in range(40):
 apply(extra,{"op":"draft","id":str(i),"facts":f"new facts {i}","event_key":f"event kind {i}"})
 apply(extra,{"op":"skip","id":str(i)})
try:
 apply(extra,{"op":"draft","id":"41","facts":"independently worded facts","event_key":"event kind 2"})
except ValueError: pass
else: raise AssertionError("same event key accepted")
assert len(extra["blocks"][0]["records"])==40
print("PASS: new block order, old progress migration, 40 cases without cap, repeat event key rejection")

reject(lambda:apply(initial(),{"op":"final-review","cases":[]}))
case_set=[{"block":i,"id":"final"+str(i),"facts":"final unique "+str(i)} for i in range(1,10)]
reject(lambda:apply(fresh,{"op":"final-review","cases":case_set[:-1]}))
reused=case_set.copy()
reused[0]={**reused[0],"facts":"facts 10!"}
reject(lambda:apply(fresh,{"op":"final-review","cases":reused}))
apply(fresh,{"op":"final-review","cases":case_set})
reject(lambda:apply(fresh,{"op":"final-accept","whole_set_ok":False}))
apply(fresh,{"op":"final-revise"})
apply(fresh,{"op":"final-review","cases":case_set})
assert len(fresh["final_review"]["cases"])==9
apply(fresh,{"op":"final-accept","whole_set_ok":True})
assert fresh["final_review"]["status"]=="accepted"
print("PASS: nine at once, new case guard, whole set approval, revision path")
