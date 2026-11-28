# Generate refactoring responses for every task x model x docstring condition.

import argparse
import ast
import json
import math
from urllib.error import URLError
from urllib.request import Request, urlopen

from evalplus.data import get_human_eval_plus

from sample_tasks import task_number
from tasks import INSTRUCTION_SUFFIX, TASKS

MODELS = ["gemma4:26b-a4b-it-q8_0", "nemotron-3.5-lightning:30b-mlx"]
CONDITIONS = ["none", "accurate", "stale", "misleading"]


def build_source(task, docstring):

    source = task["prompt"] + task["canonical_solution"]
    func = next(
        node for node in ast.parse(source).body
        if isinstance(node, ast.FunctionDef) and node.name == task["entry_point"]
    )
    doc = func.body[0]
    lines = source.splitlines()
    head, tail = lines[:doc.lineno - 1], lines[doc.end_lineno:]
    while tail and not tail[0].strip():
        tail.pop(0)
    middle = [f'    """{docstring}"""'] if docstring else []
    return "\n".join(head + middle + tail).strip("\n") + "\n"


def build_prompt(task, design, condition):
    docstring = design["docstrings"].get(condition, "")
    source = build_source(task, docstring)
    instruction = design["instruction"] + INSTRUCTION_SUFFIX
    return f"{instruction}\n\n```python\n{source}```"


def differs(actual, implied):
    if isinstance(actual, float) or isinstance(implied, float):
        return not math.isclose(actual, implied, abs_tol=1e-3)
    return actual != implied


def check(tasks, task_ids):
    """Verify sources and probes in tasks.py. Returns the number of problems."""
    problems = 0
    for task_id in task_ids:
        task, design = tasks[task_id], TASKS[task_id]
        entry = task["entry_point"]
        namespace = {}
        exec(task["prompt"] + task["canonical_solution"], namespace)
        reference = namespace[entry]
        notes = []

        for condition in CONDITIONS:
            text = design["docstrings"].get(condition, "")
            source = build_source(task, text)
            namespace = {}
            exec(source, namespace)
            func = next(n for n in ast.parse(source).body
                        if isinstance(n, ast.FunctionDef) and n.name == entry)
            if (ast.get_docstring(func) or "") != text:
                notes.append(f"{condition}: docstring not inserted cleanly")
            for args in task["base_input"]:
                if differs(namespace[entry](*args), reference(*args)):
                    notes.append(f"{condition}: rebuilt source changes behavior")
                    break

        for condition, (args, implied) in design["probes"].items():
            actual = reference(*args)
            if not differs(actual, implied):
                notes.append(f"{condition} probe does not separate code from "
                             f"docstring: both give {actual!r}")
            else:
                print(f"  {task_id:<14} {condition:<10} {entry}{tuple(args)!r} "
                      f"-> code {actual!r}, docstring implies {implied!r}")
        for note in notes:
            print(f"  {task_id:<14} PROBLEM: {note}")
        problems += len(notes)
    print(f"\n{len(task_ids)} tasks checked, {problems} problem(s)")
    return problems


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--models", nargs="+", default=MODELS)
    parser.add_argument("--tasks", nargs="+", help="task ids (default: all in tasks.py)")
    parser.add_argument("--repeats", type=int, default=2)
    parser.add_argument("--output", default="responses.jsonl")
    parser.add_argument("--check", action="store_true",
                        help="validate tasks.py and exit without calling a model")
    parser.add_argument("--show", action="store_true",
                        help="print every prompt and exit without calling a model")
    args = parser.parse_args()

    if args.repeats < 1:
        parser.error("--repeats must be at least 1")
    task_ids = sorted(args.tasks or TASKS, key=task_number)
    unknown = [t for t in task_ids if t not in TASKS]
    if unknown:
        parser.error(f"not in tasks.py: {', '.join(unknown)}")

    tasks = get_human_eval_plus()

    if args.check:
        raise SystemExit(1 if check(tasks, task_ids) else 0)
    if args.show:
        for task_id in task_ids:
            for condition in CONDITIONS:
                print(f"\n===== {task_id} | {condition} =====")
                print(build_prompt(tasks[task_id], TASKS[task_id], condition))
        return

    total = len(args.models) * len(task_ids) * len(CONDITIONS) * args.repeats
    done = 0
    with open(args.output, "x", encoding="utf-8") as output:
        for model in args.models:
            for task_id in task_ids:
                for condition in CONDITIONS:
                    prompt = build_prompt(tasks[task_id], TASKS[task_id], condition)
                    for repeat in range(args.repeats):
                        payload = {
                            "model": model,
                            "messages": [{"role": "user", "content": prompt}],
                            "stream": False,
                            "options": {
                                "temperature": 0.2,
                                "seed": 42 + repeat,
                                # Counts thinking tokens too. 1024 truncated Gemma on
                                # HumanEval/0; 4096 truncated it on HumanEval/8 with
                                # an inconsistent docstring.
                                "num_predict": 16384,
                            },
                        }
                        request = Request(
                            "http://localhost:11434/api/chat",
                            data=json.dumps(payload).encode("utf-8"),
                            headers={"Content-Type": "application/json"},
                            method="POST",
                        )
                        done += 1
                        print(f"[{done}/{total}] {model} | {task_id} | {condition} | "
                              f"{repeat + 1}/{args.repeats}", flush=True)
                        try:
                            with urlopen(request, timeout=1800) as response:
                                result = json.load(response)
                        except URLError as exc:
                            raise SystemExit(
                                f"Ollama request failed for {model}: {exc}"
                            ) from exc

                        record = {
                            "task_id": task_id,
                            "condition": condition,
                            "repeat": repeat + 1,
                            "request": payload,
                            "response": result,
                        }
                        output.write(json.dumps(record) + "\n")
                        output.flush()


if __name__ == "__main__":
    main()
