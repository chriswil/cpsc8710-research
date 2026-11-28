# Judge every (function, docstring) pair in tasks.py with DocPrism.

import argparse
import json
import sys
import time
from pathlib import Path

from evalplus.data import get_human_eval_plus

from generate import build_source
from tasks import TASKS

DOCPRISM_SRC = Path(__file__).resolve().parent / "third_party" / "DocPrism" / "src"
sys.path.insert(0, str(DOCPRISM_SRC))
from single_entry_detector import (
    DEFAULT_API_URL,
    DEFAULT_MODEL,
    classify,
    load_system_prompt,
    make_consistency_check_request,
    parse_llm_response,
)

PROJECT = "HumanEval"
CONDITIONS = ["accurate", "stale", "misleading"]


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--output", required=True)
    parser.add_argument("--tasks", nargs="*", default=list(TASKS))
    args = parser.parse_args()

    human_eval = get_human_eval_plus()
    system_prompt = load_system_prompt("prompt_DocPrism.txt", PROJECT)
    total = len(args.tasks) * len(CONDITIONS)
    done = 0
    with open(args.output, "x") as out:
        for task_id in args.tasks:
            # Same source the refactoring model sees, with the docstring taken
            # out and passed separately, as in DocPrism's datasets.
            code = build_source(human_eval[task_id], "")
            for condition in CONDITIONS:
                doc = f'"""{TASKS[task_id]["docstrings"][condition]}"""'
                start = time.time()
                response = make_consistency_check_request(
                    doc, code, system_prompt, args.model, DEFAULT_API_URL)
                parsed = parse_llm_response(response) if response else None
                if response is None:
                    status = "no_response"
                elif parsed is None:
                    status = "unparseable"
                else:
                    status = "ok"
                # DocPrism treats a missing or unparseable answer as consistent.
                verdict = classify(parsed) if parsed else "consistent"
                out.write(json.dumps({
                    "task_id": task_id,
                    "condition": condition,
                    "model": args.model,
                    "doc": doc,
                    "code": code,
                    "status": status,
                    "verdict": verdict,
                    "seconds": round(time.time() - start, 1),
                    "parsed": parsed,
                    "response": response,
                }) + "\n")
                out.flush()
                done += 1
                print(f"[{done}/{total}] {args.model} | {task_id} | {condition} | "
                      f"{verdict} ({status})", flush=True)


if __name__ == "__main__":
    main()
