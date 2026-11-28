"""Re-run the flagged requests with the docstring removed.

For each (task, docstring) pair that any flag file says is inconsistent, it
takes the none-condition request from the original run (same model, task and
repeat) and sends it again with a different seed.

If run gets interrupted, run the same command again. It skips whatever is
already in the output file.
"""
import argparse
import collections
import csv
import json
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen

OLLAMA_URL = "http://localhost:11434/api/chat"
CONDITIONS = ["accurate", "stale", "misleading"]

# original run used seeds 42 and 43, so these can't collide with it or each other
SEED_OFFSET = {"accurate": 1000, "stale": 2000, "misleading": 3000}


def task_number(task_id):
    return int(task_id.rsplit("/", 1)[1])


def read_jsonl(path):
    with open(path, encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def load_flags(paths):
    """flagger name -> set of (task_id, condition) it called inconsistent"""
    flags = {}
    for path in paths:
        flags[Path(path).stem] = {
            (record["task_id"], record["condition"])
            for record in read_jsonl(path)
            if record["verdict"] == "inconsistent"
        }
    return flags


def record_key(record):
    return (record["request"]["model"], record["task_id"],
            record["condition"], record["repeat"])


def plan(original, flags, tasks=None, models=None):
    """One request for each original response to a flagged pair."""
    none_requests = {
        (r["request"]["model"], r["task_id"], r["repeat"]): r["request"]
        for r in original if r["condition"] == "none"
    }
    flagged_by = collections.defaultdict(list)
    for name, pairs in flags.items():
        for pair in pairs:
            flagged_by[pair].append(name)

    jobs = []
    for record in original:
        pair = (record["task_id"], record["condition"])
        model = record["request"]["model"]
        if pair not in flagged_by:
            continue
        if tasks and record["task_id"] not in tasks:
            continue
        if models and model not in models:
            continue
        base = none_requests[(model, record["task_id"], record["repeat"])]
        request = json.loads(json.dumps(base))  # deep copy
        request["options"]["seed"] += SEED_OFFSET[record["condition"]]
        jobs.append({
            "task_id": record["task_id"],
            "condition": record["condition"],
            "repeat": record["repeat"],
            "removed": True,
            "flagged_by": sorted(flagged_by[pair]),
            "request": request,
        })
    return jobs


def run(args):
    original = read_jsonl(args.original)
    flags = load_flags(args.flags)
    jobs = plan(original, flags, args.tasks, args.models)

    for name, pairs in flags.items():
        counts = collections.Counter(condition for _task, condition in pairs)
        print(f"{name}: {len(pairs)} pairs flagged ("
              + ", ".join(f"{counts[c]} {c}" for c in CONDITIONS) + ")")
    pairs = {(job["task_id"], job["condition"]) for job in jobs}
    print(f"{len(pairs)} distinct flagged pairs -> {len(jobs)} requests")

    output = Path(args.output)
    done = {record_key(r) for r in read_jsonl(output)} if output.exists() else set()
    todo = [job for job in jobs if record_key(job) not in done]
    if done:
        print(f"{len(jobs) - len(todo)} already in {output}; {len(todo)} to send")
    if args.dry_run:
        for job in todo:
            print(f"  {job['request']['model']} | {job['task_id']} | "
                  f"{job['condition']} | {job['repeat']} | "
                  f"seed {job['request']['options']['seed']} | "
                  f"{', '.join(job['flagged_by'])}")
        return

    output.parent.mkdir(parents=True, exist_ok=True)
    with open(output, "a", encoding="utf-8") as handle:
        for number, job in enumerate(todo, 1):
            model = job["request"]["model"]
            print(f"[{number}/{len(todo)}] {model} | {job['task_id']} | "
                  f"{job['condition']} | {job['repeat']}", flush=True)
            request = Request(
                OLLAMA_URL,
                data=json.dumps(job["request"]).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            try:
                with urlopen(request, timeout=1800) as response:
                    job["response"] = json.load(response)
            except (URLError, TimeoutError) as exc:
                raise SystemExit(
                    f"Ollama request failed for {model}: {exc}\n"
                    f"Run the same command again to continue."
                ) from exc
            handle.write(json.dumps(job) + "\n")
            handle.flush()


def read_outcomes(path):
    """(model, task_id, condition, repeat) -> outcome, read from a score.py csv"""
    with open(path, newline="", encoding="utf-8") as handle:
        return {
            (row["model"], row["task_id"], row["condition"], int(row["repeat"])):
                row["outcome"]
            for row in csv.DictReader(handle)
        }


def report(args):
    original = read_outcomes(args.original)
    rerun = read_outcomes(args.rerun)
    flags = {"no removal": set(), **load_flags(args.flags)}
    keys = [key for key in original if key[2] in CONDITIONS]
    per_condition = sum(key[2] == "stale" for key in keys)

    print(f"Passes out of {per_condition} per condition. 'simulated' substitutes "
          f"the none-condition response;\n're-run' uses the new responses in "
          f"{args.rerun}.\n")
    header = (f"{'flagger':<34} {'method':<10} "
              + " ".join(f"{c:>10}" for c in CONDITIONS) + f" {'stale+misl':>11}")
    print(header)
    print("-" * len(header))

    missing = set()
    not_passed = {}
    for name, pairs in flags.items():
        for method in ["simulated", "re-run"]:
            if not pairs and method == "re-run":
                continue
            passes = collections.Counter()
            complete = True
            for key in keys:
                model, task_id, condition, repeat = key
                if (task_id, condition) not in pairs:
                    outcome = original[key]
                elif method == "simulated":
                    outcome = original[(model, task_id, "none", repeat)]
                elif key in rerun:
                    outcome = rerun[key]
                    if outcome != "pass":
                        not_passed[key] = outcome
                else:
                    missing.add(key)
                    complete = False
                    continue
                passes[condition] += outcome == "pass"
            label = "-" if not pairs else method
            total = passes["stale"] + passes["misleading"]
            print(f"{name:<34} {label:<10} "
                  + " ".join(f"{passes[c]:>10}" for c in CONDITIONS)
                  + f" {total:>11}" + ("" if complete else "  (incomplete)"))

    if missing:
        print(f"\n{len(missing)} flagged response(s) have no re-run yet; rows "
              f"marked (incomplete) leave them out.")
    print(f"\nRe-run responses that did not pass: {len(not_passed)} of {len(rerun)}")
    for key in sorted(not_passed, key=lambda k: (k[0], task_number(k[1]), k[2], k[3])):
        model, task_id, condition, repeat = key
        print(f"  {model} | {task_id} | {condition} | {repeat}: {not_passed[key]}")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)

    run_parser = commands.add_parser("run", help="send the re-run requests")
    run_parser.add_argument("original", help="responses.jsonl from generate.py")
    run_parser.add_argument("flags", nargs="+", help="flag files from flag.py")
    run_parser.add_argument("--output", required=True)
    run_parser.add_argument("--tasks", nargs="+", help="only these task ids")
    run_parser.add_argument("--models", nargs="+", help="only these models")
    run_parser.add_argument("--dry-run", action="store_true",
                            help="list the requests without calling a model")
    run_parser.set_defaults(func=run)

    report_parser = commands.add_parser(
        "report", help="compare simulated and re-run pass counts")
    report_parser.add_argument("original", help="results.csv of the original run")
    report_parser.add_argument("rerun", help="results.csv of the re-run")
    report_parser.add_argument("flags", nargs="+", help="flag files from flag.py")
    report_parser.set_defaults(func=report)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
