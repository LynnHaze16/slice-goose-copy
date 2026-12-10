import argparse
import hashlib
import json
import re
from pathlib import Path

BLOCKS = ('节庆活动', '新品上市', '产品配置', '用车场景', '政策通知', '客户品鉴／试驾', '赛事获奖', '促销优惠', '售后保障')

def initial():
    return {"schema": 1, "current": 1, "blocks": [
        {"name": name, "streak": [], "records": [], "passed": False}
        for name in BLOCKS], "active": None}

def reindex(s):
    old_names = [x["name"] for x in s["blocks"]]
    if old_names != list(BLOCKS):
        if len(old_names) != len(BLOCKS) or set(old_names) != set(BLOCKS):
            raise ValueError("旧进度板块无法识别，保留原文件")
        current_name = old_names[s["current"] - 1]
        s["blocks"] = [s["blocks"][old_names.index(name)] for name in BLOCKS]
        s["current"] = BLOCKS.index(current_name) + 1
    return s

def apply(s, event):
    reindex(s)
    op = event["op"]
    if op == "final-review":
        if s["active"] or not all(b["passed"] for b in s["blocks"]):
            raise ValueError("所有板块通过后才可终审")
        if (s.get("final_review") or {}).get("status") in ("pending", "accepted"):
            raise ValueError("已有终审待评或已通过")
        cases = event["cases"]
        if len(cases) != len(BLOCKS) or [c["block"] for c in cases] != list(range(1, len(BLOCKS)+1)):
            raise ValueError("终审须按顺序一次提交每类一条")
        seen_ids = {row["id"] for b in s["blocks"] for row in b["records"]}
        seen_facts = {row["fingerprint"] for b in s["blocks"] for row in b["records"]}
        ready = []
        for c in cases:
            norm = re.sub(r"[\W_]+", "", c["facts"].casefold())
            sig = hashlib.sha256(norm.encode()).hexdigest()
            if not norm or not c["id"] or c["id"] in seen_ids or sig in seen_facts:
                raise ValueError("终审须用九个未用案例")
            seen_ids.add(c["id"])
            seen_facts.add(sig)
            ready.append({"block":c["block"], "id":c["id"], "fingerprint":sig})
        s["final_review"] = {"status":"pending","cases":ready}
        return s
    if op in ("final-accept", "final-revise"):
        if (s.get("final_review") or {}).get("status") != "pending":
            raise ValueError("没有待评的九类终审")
        if op == "final-accept":
            if event.get("whole_set_ok") is not True:
                raise ValueError("须获整组明确确认")
            s["final_review"]["status"] = "accepted"
        else:
            s["final_review"]["status"] = "needs-revision"
        return s
    if op in ("switch", "reopen"):
        i = event["block"]
        if type(i) is not int or not 1 <= i <= len(BLOCKS):
            raise ValueError("板块必须是 1–9")
        if s["active"]:
            raise ValueError("先处理当前未评稿；可跳过")
        s["current"] = i
        if op == "reopen":
            b = s["blocks"][i - 1]
            b["streak"] = []
            b["passed"] = False
            if s.get("final_review"):
                s["final_review"]["status"] = "needs-revision"
        return s
    b = s["blocks"][s["current"] - 1]
    if op == "draft":
        if s["active"] or b["passed"]:
            raise ValueError("当前有未评稿，或板块已通过")
        # Use the normalized case facts, not the generated copy or an arbitrary ID.
        facts, ident = event["facts"], event["id"]
        norm = re.sub(r"[\W_]+", "", facts.casefold())
        if not norm or not isinstance(ident, str) or not ident.strip():
            raise ValueError("需要事实和编号")
        fingerprint = hashlib.sha256(norm.encode()).hexdigest()
        event_key = re.sub(r"[\W_]+", "", event.get("event_key", "").casefold())
        if any(ident == x["id"] or fingerprint == x["fingerprint"]
               or (event_key and event_key == x.get("event_key")) for x in b["records"]):
            raise ValueError("不是新事实题")
        s["active"] = {"id": ident, "fingerprint": fingerprint,
                       "kind": "practice" if event.get("practice", True) else "real", "event_key": event_key}
        return s
    if op in ("discussion", "partial", "revision-approved"):
        return s
    if op not in ("pass", "revise", "hard-fail", "skip") or not s["active"]:
        raise ValueError("没有可评首稿或操作无效")
    if event.get("id") != s["active"]["id"]:
        raise ValueError("点评编号必须匹配当前首稿")
    if op == "pass" and (event.get("whole_draft_ok") is not True or event.get("hard_checks_ok") is not True):
        raise ValueError("整条明确通过且无硬伤才可计分")
    row = {**s["active"], "result": op}
    b["records"].append(row)
    s["active"] = None
    if op in ("revise", "hard-fail"):
        b["streak"] = []
    elif op == "pass":
        b["streak"].append(row)
        if len(b["streak"]) == 3:
            b["passed"] = True
            for i in list(range(s["current"] + 1, 10)) + list(range(1, s["current"])):
                if not s["blocks"][i - 1]["passed"]:
                    s["current"] = i
                    break
    return s

def main():
    parser = argparse.ArgumentParser(description="切片文案教练进度")
    parser.add_argument("state", type=Path)
    parser.add_argument("event", nargs="?", help="JSON；不传只读状态")
    args = parser.parse_args()
    state = json.loads(args.state.read_text(encoding="utf-8")) if args.state.exists() else initial()
    reindex(state)
    if args.event:
        try:
            apply(state, json.loads(args.event))
        except (ValueError, KeyError, TypeError) as exc:
            parser.error(str(exc))
        temp = args.state.with_name(args.state.name + ".tmp")
        temp.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        temp.replace(args.state)
    print(json.dumps({"current":state["current"], "passed":sum(x["passed"] for x in state["blocks"]),
                      "streak":len(state["blocks"][state["current"] - 1]["streak"]),
                      "active":state["active"], "blocks":state["blocks"], "final_review":state.get("final_review")}, ensure_ascii=False))

if __name__ == "__main__":
    main()
