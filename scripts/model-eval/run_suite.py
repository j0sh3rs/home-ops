#!/usr/bin/env python3
"""Tool-call correctness runner for home-ops model evaluation.

POSTs each scenario to an OpenAI-compatible chat endpoint with the shared
tool set and grades the returned tool calls against expected values.

Usage:
  python3 run_suite.py --endpoint http://127.0.0.1:8080 --model coder-large \
      --label gpt-oss-20b-q4-llamacpp [--limit N]

Stdlib only. Emits results/<label>.json + results/<label>.md, exit 0.

Arg grading: exact match by default. Values starting with "~" are regex
substring matches (free-form args like message/promql).
"""
import argparse
import json
import re
import statistics
import time
import urllib.request
from pathlib import Path

SYSTEM = (
    "You are a home-ops agent for a Kubernetes home lab. You control "
    "Home Assistant (lights, switches, climate, covers, locks, media, "
    "vacuum, scripts) and the argus alert triage tools (incidents, pod "
    "logs, deployments, metrics, Discord). Call a tool only when it "
    "directly answers the request. If no tool fits, answer with plain "
    "text and no tool call."
)


def post(endpoint, payload):
    req = urllib.request.Request(
        endpoint.rstrip("/") + "/v1/chat/completions",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=180) as r:
        return json.load(r)


def arg_check(value, got):
    if got is None:
        return False
    if isinstance(value, str) and value.startswith("~"):
        return isinstance(got, str) and re.search(value[1:], got) is not None
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return value == got or str(value) == str(got)
    return value == got


def grade(expected, calls):
    """Return (full_match, name_match) booleans for one scenario."""
    if not expected:
        return (not calls), False
    if not calls:
        return False, False
    exp = expected[0]
    call = calls[0]
    name_ok = call.get("name") == exp["tool"]
    args = call.get("args") or {}
    exp_args = exp.get("args") or {}
    full = name_ok
    if name_ok:
        for key, want in exp_args.items():
            if key == "data":
                got_data = args.get("data") or {}
                for dk, dv in want.items():
                    if not arg_check(dv, got_data.get(dk)):
                        full = False
            else:
                if not arg_check(want, args.get(key)):
                    full = False
    return full, name_ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--endpoint", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--label", required=True)
    ap.add_argument("--suite-dir", default=str(Path(__file__).parent / "suite"))
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--presence-penalty", type=float, default=None,
                    help="override the server's default presence penalty per request")
    ap.add_argument("--only-cat", default="",
                    help="comma-separated category prefixes, e.g. argus or "
                         "argus_args,ha_simple (applied before --limit)")
    args = ap.parse_args()

    tools = json.loads((Path(args.suite_dir) / "tools.json").read_text())
    scenarios = [json.loads(l) for l in (Path(args.suite_dir) / "scenarios.jsonl").open()
                 if l.strip()]
    if args.only_cat:
        prefixes = tuple(p.strip() for p in args.only_cat.split(",") if p.strip())
        scenarios = [s for s in scenarios if s["cat"].startswith(prefixes)]
    if args.limit:
        scenarios = scenarios[: args.limit]

    results = []
    for sc in scenarios:
        payload = {
            "model": args.model,
            "temperature": 0,
            "max_tokens": 1024,
            "tools": tools,
            "messages": [{"role": "system", "content": SYSTEM},
                         {"role": "user", "content": sc["user"]}],
        }
        if args.presence_penalty is not None:
            payload["presence_penalty"] = args.presence_penalty
        t0 = time.time()
        try:
            resp = post(args.endpoint, payload)
            elapsed = time.time() - t0
            msg = resp["choices"][0]["message"]
            calls = []
            for tc in msg.get("tool_calls") or []:
                fn = tc.get("function", {})
                try:
                    a = json.loads(fn.get("arguments") or "{}")
                except json.JSONDecodeError:
                    a = {"__unparseable__": fn.get("arguments")}
                calls.append({"name": fn.get("name"), "args": a})
            full, name = grade(sc["expected"], calls)
            usage = resp.get("usage") or {}
            results.append({
                "id": sc["id"], "cat": sc["cat"], "user": sc["user"],
                "expected": sc["expected"], "calls": calls,
                "full": full, "name": name, "ms": round(elapsed * 1000),
                "out_tokens": usage.get("completion_tokens", 0),
                "status": "ok",
            })
            print(f"{sc['id']:>3} {'PASS' if full else ('name' if name else 'FAIL')}  "
                  f"{elapsed:6.2f}s  {sc['cat']:<12} {sc['user'][:60]}", flush=True)
        except Exception as e:
            results.append({"id": sc["id"], "cat": sc["cat"], "user": sc["user"],
                            "status": "error", "error": str(e)})
            print(f"{sc['id']:>3} ERROR {e}", flush=True)

    ok = [r for r in results if r["status"] == "ok"]
    full = sum(1 for r in ok if r["full"])
    name = sum(1 for r in ok if r["name"])
    ms = sorted(r["ms"] for r in ok)
    by_cat = {}
    for r in ok:
        c = by_cat.setdefault(r["cat"], [0, 0])
        c[0] += 1
        c[1] += 1 if r["full"] else 0

    out = {
        "label": args.label,
        "model": args.model,
        "endpoint": args.endpoint,
        "n": len(ok),
        "full_pass": full,
        "full_rate": round(full / len(ok), 4) if ok else 0,
        "name_match": name,
        "name_rate": round(name / len(ok), 4) if ok else 0,
        "latency_ms": {
            "p50": statistics.median(ms) if ms else 0,
            "p95": ms[int(len(ms) * 0.95)] if ms else 0,
            "mean": round(statistics.mean(ms)) if ms else 0,
        },
        "by_category": {k: {"n": v[0], "full": v[1]} for k, v in sorted(by_cat.items())},
        "results": results,
    }
    outdir = Path(__file__).parent / "results"
    outdir.mkdir(exist_ok=True)
    (outdir / f"{args.label}.json").write_text(json.dumps(out, indent=2))

    md = [f"# Tool-call suite: {args.label}",
          "",
          f"- model: `{args.model}`, endpoint `{args.endpoint}`, n={out['n']}",
          f"- **full pass: {out['full_pass']}/{out['n']} ({out['full_rate']:.0%})** — "
          f"name match: {out['name_match']}/{out['n']} ({out['name_rate']:.0%})",
          f"- latency ms: p50 {out['latency_ms']['p50']:.0f} / "
          f"p95 {out['latency_ms']['p95']:.0f} / mean {out['latency_ms']['mean']}",
          "",
          "| category | full/n |",
          "| --- | --- |"]
    for k, v in out["by_category"].items():
        md.append(f"| {k} | {v['full']}/{v['n']} |")
    fails = [r for r in ok if not r["full"]]
    if fails:
        md += ["", "## Failures", ""]
        for r in fails:
            md.append(f"- #{r['id']} [{r['cat']}] {r['user']}")
            md.append(f"  - expected: {json.dumps(r['expected'])}")
            md.append(f"  - got: {json.dumps(r['calls'])}")
    (outdir / f"{args.label}.md").write_text("\n".join(md) + "\n")
    print(f"\nSUMMARY {args.label}: full {full}/{len(ok)} "
          f"({(full/len(ok))*100 if ok else 0:.1f}%), name {name}/{len(ok)}")


if __name__ == "__main__":
    main()
