#!/usr/bin/env python3
"""Replay failed Hindsight retains for documents that are missing from a bank.

    scripts/hindsight-replay-missing.py BANK [--jobs 5] [--dry-run] [--retry-failed]
    scripts/hindsight-replay-missing.py --self-test

For each missing document, replays the newest "replace" write and the later
appends, one operation at a time. Never replays a replace write over a document
that already exists. Progress is saved after every step in
~/.hindsight/replay-state/<bank>.json, so re-running the same command resumes.
Reads apiUrl and apiToken from ~/.hindsight/coding-agent.json.
"""

import argparse
import json
import re
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HOME = Path.home() / ".hindsight"
STATE_DIR = HOME / "replay-state"
POLL_SECONDS = 15
# Consecutive failed documents before the run stops (model or server is down).
MAX_CONSECUTIVE_FAILURES = 5


def q(value):
    return urllib.parse.quote(value, safe="")


class Api:
    def __init__(self):
        config = json.loads((HOME / "coding-agent.json").read_text())
        self.base = config["apiUrl"].rstrip("/") + "/v1/default/banks/"
        self.headers = {"Authorization": "Bearer " + config["apiToken"], "User-Agent": "curl/8"}

    def call(self, path, method="GET"):
        """Return the JSON body, or None on 404. Retries network errors and 5xx."""
        for attempt in range(8):
            request = urllib.request.Request(
                self.base + path, method=method, headers=self.headers,
                data=b"" if method == "POST" else None,
            )
            try:
                with urllib.request.urlopen(request, timeout=120) as response:
                    return json.loads(response.read() or "{}")
            except urllib.error.HTTPError as error:
                if error.code == 404:
                    return None
                if error.code < 500 or attempt == 7:
                    raise
            except (urllib.error.URLError, TimeoutError, ConnectionError):
                if attempt == 7:
                    raise
            time.sleep(min(2**attempt, 60))

    def pages(self, path, key="items"):
        offset, joiner = 0, "&" if "?" in path else "?"
        while True:
            body = self.call(f"{path}{joiner}limit=100&offset={offset}")
            if body is None:
                raise RuntimeError(f"not found: {path}")
            rows = body.get(key, [])
            yield from rows
            offset += len(rows)
            if not rows or offset >= body.get("total", 0):
                return


def plan_steps(writes):
    """writes: (created_at, operation_id, mode) for one document.

    Returns the operation ids to replay: the newest replace and everything after
    it, or every append when there is no replace.
    """
    writes = sorted(writes)
    start = max((i for i, w in enumerate(writes) if w[2] != "append"), default=0)
    return [w[1] for w in writes[start:]]


def self_test():
    assert plan_steps([("3", "c", "append"), ("1", "a", "replace"), ("2", "b", "replace")]) == ["b", "c"]
    assert plan_steps([("2", "b", "append"), ("1", "a", "append")]) == ["a", "b"]
    assert plan_steps([("1", "a", "replace")]) == ["a"]
    print("self-test ok")


class Replay:
    def __init__(self, api, bank):
        self.api = api
        self.bank = q(bank)
        self.path = STATE_DIR / f"{q(bank)}.json"
        self.lock = threading.Lock()
        self.stop = threading.Event()
        self.failures_in_a_row = 0
        self.state = json.loads(self.path.read_text()) if self.path.exists() else {}

    def save(self):
        with self.lock:
            STATE_DIR.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.state, indent=1))
            tmp.replace(self.path)

    def document(self, doc_id):
        return self.api.call(f"{self.bank}/documents/{q(doc_id)}")

    def operation(self, op_id, payload=False):
        return self.api.call(f"{self.bank}/operations/{op_id}" + ("?include_payload=true" if payload else ""))

    def contents(self, op_id):
        return (self.operation(op_id, payload=True).get("task_payload") or {}).get("contents", [])

    def discover(self):
        """Add missing documents that have failed retains to the saved plan."""
        existing = {d["id"] for d in self.api.pages(f"{self.bank}/documents")}
        failed = [o for o in self.api.pages(f"{self.bank}/operations?status=failed", "operations")
                  if o["task_type"] == "retain"]
        print(f"reading {len(failed)} failed retain payloads", flush=True)
        writes = {}
        with ThreadPoolExecutor(8) as pool:
            for op, contents in zip(failed, pool.map(lambda o: self.contents(o["id"]), failed)):
                for item in contents:
                    doc_id = item.get("document_id") or op.get("document_id")
                    if doc_id and doc_id not in existing and doc_id not in self.state:
                        writes.setdefault(doc_id, []).append(
                            (op["created_at"], op["id"], item.get("update_mode") or "replace"))
        for doc_id, rows in writes.items():
            self.state[doc_id] = {"steps": plan_steps(rows), "next": 0, "result": None}
        self.save()

    def unsafe(self, doc_id, first_step, contents):
        """Why replaying this operation would damage an existing document, or None."""
        for item in contents:
            other = item.get("document_id") or doc_id
            append = (item.get("update_mode") or "replace") == "append"
            # Our own later appends go onto the document this run just rebuilt.
            if append and other == doc_id and not first_step:
                continue
            if self.document(other) is not None:
                return f"{other} already exists"
        return None

    def replay(self, doc_id):
        """Return the document's final result string."""
        entry = self.state[doc_id]
        while entry["next"] < len(entry["steps"]):
            if self.stop.is_set():
                return None
            op_id = entry["steps"][entry["next"]]
            status = self.operation(op_id).get("status")
            if status == "failed":
                reason = self.unsafe(doc_id, entry["next"] == 0, self.contents(op_id))
                if reason:
                    return f"skipped: {reason}"
                self.api.call(f"{self.bank}/operations/{op_id}/retry", method="POST")
                status = "pending"
            while status in ("pending", "processing"):
                if self.stop.wait(POLL_SECONDS):
                    return None
                status = self.operation(op_id).get("status")
            if status != "completed":
                return f"failed: operation {op_id} is {status}"
            entry["next"] += 1
            self.save()
        return self.verify(doc_id, entry)

    def verify(self, doc_id, entry):
        doc = self.document(doc_id)
        if doc is None:
            return "failed: completed but document is absent"
        # Compare without whitespace and escapes; memory defense may redact text.
        squash = lambda text: re.sub(r'[\\\s"]+', "", text or "")
        stored = squash(doc.get("original_text"))
        gaps = sum(
            squash(item["content"]) not in stored
            for op_id in entry["steps"]
            for item in self.contents(op_id)
            if item.get("document_id") == doc_id
        )
        return f"check: {gaps} write(s) differ from stored text" if gaps else "ok"

    def work(self, doc_id):
        started = time.time()
        try:
            result = self.replay(doc_id)
        except Exception as error:  # one bad document must not end the run
            result = f"failed: {type(error).__name__}: {error}"
        if result is None:
            return
        self.state[doc_id]["result"] = result
        self.save()
        with self.lock:
            self.failures_in_a_row = self.failures_in_a_row + 1 if result.startswith("failed") else 0
            if self.failures_in_a_row >= MAX_CONSECUTIVE_FAILURES:
                self.stop.set()
            done = sum(1 for e in self.state.values() if e["result"])
            print(f"{time.strftime('%F %T')} [{done}/{len(self.state)}] {(time.time() - started) / 60:.1f}m "
                  f"{doc_id[:60]}: {result}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("bank", nargs="?")
    parser.add_argument("--jobs", type=int, default=5)
    parser.add_argument("--dry-run", action="store_true", help="plan only; replay nothing")
    parser.add_argument("--retry-failed", action="store_true")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        return self_test()
    if not args.bank:
        parser.error("BANK is required, for example coding-agent::bollard")

    run = Replay(Api(), args.bank)
    run.discover()
    if args.retry_failed:
        for entry in run.state.values():
            if (entry["result"] or "").startswith("failed"):
                entry["result"] = None
    todo = sorted((d for d, e in run.state.items() if not e["result"]),
                  key=lambda d: len(run.state[d]["steps"]))
    steps = sum(len(run.state[d]["steps"]) - run.state[d]["next"] for d in todo)
    print(f"{args.bank}: {len(todo)} documents, {steps} operations to replay; state {run.path}", flush=True)
    if args.dry_run:
        return
    with ThreadPoolExecutor(args.jobs) as pool:
        list(pool.map(run.work, todo))
    results = [e["result"] or "not run" for e in run.state.values()]
    summary = {kind: sum(r.startswith(kind) for r in results) for kind in ("ok", "check", "skipped", "failed", "not run")}
    print(f"finished{' (stopped on repeated failures)' if run.stop.is_set() else ''}: {summary}", flush=True)
    sys.exit(1 if summary["failed"] or summary["not run"] else 0)


if __name__ == "__main__":
    main()
