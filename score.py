"""Score model responses from generate.py against HumanEval+ tests.

For each response: extract the code, run it against the task's base and plus
inputs, compare with the canonical solution, and check whether the docstring
from the prompt was kept, changed, or removed.

"""
import argparse
import ast
import collections
import csv
import json
import re
import subprocess
import sys

from evalplus.data import get_human_eval_plus

from sample_tasks import sample_loop_tasks, task_number
from tasks import TASKS

# One probe input per inaccurate docstring (defined in tasks.py). A refactor
# that follows the wrong docstring fails the probe named after that condition.
EXTRA_INPUTS = {
    task_id: {f"{condition}_probe": args
              for condition, (args, _implied) in design["probes"].items()}
    for task_id, design in TASKS.items()
}

# Runs in a separate interpreter, model code can't touch this process.
HARNESS = r'''
import copy, json, math, signal, sys

job = json.loads(sys.stdin.read())

def load(src, name):
    ns = {}
    exec(src, ns)
    return ns[name]

def same(a, b, atol):
    if isinstance(a, float) or isinstance(b, float):
        try:
            return math.isclose(a, b, rel_tol=1e-7, abs_tol=atol) or (a != a and b != b)
        except TypeError:
            return False
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return type(a) is type(b) and len(a) == len(b) and all(
            same(x, y, atol) for x, y in zip(a, b))
    return a == b

class Timeout(Exception):
    pass

def on_alarm(*_):
    raise Timeout()

signal.signal(signal.SIGALRM, on_alarm)

def call(f, args):
    signal.setitimer(signal.ITIMER_REAL, job["per_call_timeout"])
    try:
        return ("ok", f(*copy.deepcopy(args)))
    except Timeout:
        return ("timeout", None)
    except BaseException as exc:
        return ("error", type(exc).__name__)
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)

reference = load(job["reference"], job["entry_point"])
try:
    candidate = load(job["candidate"], job["entry_point"])
except BaseException as exc:
    print(json.dumps({"load_error": f"{type(exc).__name__}: {exc}"}))
    sys.exit()

failures = []
for name, args in job["inputs"]:
    status, expected = call(reference, args)
    if status != "ok":
        continue  # reference itself can't handle this input; skip it
    status, actual = call(candidate, args)
    if status != "ok" or not same(actual, expected, job["atol"]):
        failures.append(name if status == "ok" else f"{name}:{status}")
    if status == "timeout":
        break  # likely an infinite loop; don't wait out every remaining input
print(json.dumps({"failures": failures}))
'''


def extract_code(text):
    blocks = re.findall(r"```(?:python|py)?\s*\n(.*?)```", text, re.S)
    return blocks[-1] if blocks else text


def entry_docstring(source, entry_point):
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return None, False
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == entry_point:
            return ast.get_docstring(node), True
    return None, False


def docstring_status(before, after):
    if before is None:
        return "added" if after else "none"
    if after is None:
        return "removed"
    return "kept" if before.strip() == after.strip() else "changed"


def score(record, tasks, include_plus, per_call_timeout):
    task = tasks[record["task_id"]]
    entry_point = task["entry_point"]
    response = record["response"]
    content = response["message"]["content"]
    code = extract_code(content)
    prompt_code = extract_code(record["request"]["messages"][-1]["content"])

    inputs = [(f"base{i}", args) for i, args in enumerate(task["base_input"])]
    if include_plus:
        inputs += [(f"plus{i}", args) for i, args in enumerate(task["plus_input"])]
    inputs += list(EXTRA_INPUTS.get(record["task_id"], {}).items())

    doc_before, _ = entry_docstring(prompt_code, entry_point)
    doc_after, parsed = entry_docstring(code, entry_point)

    row = {
        "model": response.get("model", record["request"]["model"]),
        "task_id": record["task_id"],
        "condition": record["condition"],
        "repeat": record["repeat"],
        "done_reason": response.get("done_reason"),
        "eval_count": response.get("eval_count"),
        "docstring": docstring_status(doc_before, doc_after) if parsed else "n/a",
        "n_tests": len(inputs),
        "n_failed": None,
        "failed": "",
        "outcome": None,
    }

    if response.get("done_reason") == "length":
        row["outcome"] = "truncated"
        return row
    if not parsed:
        row["outcome"] = "unparseable"
        return row

    job = {
        "reference": task["prompt"] + task["canonical_solution"],
        "candidate": code,
        "entry_point": entry_point,
        "inputs": inputs,
        "atol": task["atol"],
        "per_call_timeout": per_call_timeout,
    }
    try:
        proc = subprocess.run(
            [sys.executable, "-I", "-c", HARNESS],
            input=json.dumps(job), capture_output=True, text=True,
            timeout=per_call_timeout * len(inputs) * 2 + 30,
        )
        result = json.loads(proc.stdout.strip().splitlines()[-1])
    except subprocess.TimeoutExpired:
        result = {"load_error": "harness timeout"}
    except (json.JSONDecodeError, IndexError):
        result = {"load_error": (proc.stderr.strip().splitlines() or ["crash"])[-1]}

    if "load_error" in result:
        row["outcome"] = "load_error"
        row["failed"] = result["load_error"]
        return row

    failures = result["failures"]
    row["n_failed"] = len(failures)
    row["failed"] = " ".join(failures[:10]) + (" ..." if len(failures) > 10 else "")
    row["outcome"] = "pass" if not failures else "fail"
    return row


def print_summary(rows, expected_tasks):
    seen = {row["task_id"] for row in rows}
    print(f"\n{len(rows)} responses across {len(seen)} task(s)")
    missing = [t for t in expected_tasks if t not in seen]
    if missing:
        print(f"{len(missing)} of the {len(expected_tasks)} sampled tasks have no "
              f"responses yet: {', '.join(missing)}")

    outcomes = ["pass", "fail", "truncated", "unparseable", "load_error"]
    docs = ["kept", "changed", "removed", "added", "none", "n/a"]
    groups = collections.defaultdict(list)
    for row in rows:
        groups[(row["model"], row["task_id"], row["condition"])].append(row)

    header = (f"{'model':<32} {'task':<13} {'condition':<11} "
              + " ".join(f"{o[:5]:>5}" for o in outcomes)
              + "  | docstring")
    print("\n" + header)
    print("-" * len(header))
    for (model, task_id, condition) in sorted(
            groups, key=lambda k: (k[0], task_number(k[1]), k[2])):
        group = groups[(model, task_id, condition)]
        counts = collections.Counter(row["outcome"] for row in group)
        doc_counts = collections.Counter(row["docstring"] for row in group)
        doc_text = ", ".join(f"{d} {doc_counts[d]}" for d in docs if doc_counts[d])
        print(f"{model:<32} {task_id:<13} {condition:<11} "
              + " ".join(f"{counts[o]:>5}" for o in outcomes)
              + f"  | {doc_text}")

    print("\nBy model and condition (pass rate excludes truncated responses):")
    totals = collections.defaultdict(list)
    for row in rows:
        totals[(row["model"], row["condition"])].append(row)
    for (model, condition), group in sorted(totals.items()):
        scored = [r for r in group if r["outcome"] != "truncated"]
        passed = sum(r["outcome"] == "pass" for r in scored)
        truncated = len(group) - len(scored)
        rate = f"{passed}/{len(scored)}" if scored else "-"
        print(f"  {model:<32} {condition:<11} pass {rate:>7}   truncated {truncated}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("responses", nargs="?", default="responses.jsonl")
    parser.add_argument("--csv", help="also write one row per response to this file")
    parser.add_argument("--base-only", action="store_true",
                        help="skip the HumanEval+ plus inputs (faster)")
    parser.add_argument("--per-call-timeout", type=float, default=2.0)
    parser.add_argument("--verbose", action="store_true",
                        help="print a line per response")
    args = parser.parse_args()

    tasks = get_human_eval_plus()
    expected_tasks = sample_loop_tasks(tasks)

    rows = []
    with open(args.responses, encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                rows.append(score(json.loads(line), tasks,
                                  not args.base_only, args.per_call_timeout))
                if args.verbose:
                    r = rows[-1]
                    print(f"{r['model']} {r['task_id']} {r['condition']} "
                          f"#{r['repeat']}: {r['outcome']} "
                          f"(docstring {r['docstring']}) {r['failed']}", flush=True)

    print_summary(rows, expected_tasks)

    if args.csv:
        with open(args.csv, "w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        print(f"\nWrote {len(rows)} rows to {args.csv}")


if __name__ == "__main__":
    main()
