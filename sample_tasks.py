import ast
import random

from evalplus.data import get_human_eval_plus

SAMPLE_SIZE = 20
SEED = 8710


def task_number(task_id):
    return int(task_id.rsplit("/", 1)[1])


def sample_loop_tasks(tasks):
    loop_task_ids = []
    for task_id in sorted(tasks, key=task_number):
        task = tasks[task_id]
        source = task["prompt"] + task["canonical_solution"]
        tree = ast.parse(source)
        target = next(
            node for node in tree.body
            if isinstance(node, ast.FunctionDef)
            and node.name == task["entry_point"]
        )
        if any(isinstance(node, (ast.For, ast.While)) for node in ast.walk(target)):
            loop_task_ids.append(task_id)

    sample = random.Random(SEED).sample(loop_task_ids, SAMPLE_SIZE)
    return sorted(sample, key=task_number)


if __name__ == "__main__":
    tasks = get_human_eval_plus()
    for task_id in sample_loop_tasks(tasks):
        task = tasks[task_id]
        print(f"\n--- {task_id} ---\n{task['prompt'] + task['canonical_solution']}")
