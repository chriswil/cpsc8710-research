# cpsc8710-research

Experiment code for my CPSC 8710 project on code-comment inconsistency.
Local LLMs are asked to refactor HumanEval+ functions whose docstring is
missing, accurate, stale or misleading, and the result is checked against
the original function's behavior.

## Setup

Needs Python 3.12, [uv](https://docs.astral.sh/uv/) and
[Ollama](https://ollama.com) running locally with these models pulled:

    gemma4:26b-a4b-it-q8_0
    nemotron-3.5-lightning:30b-mlx
    llama3.1:70b        (only for flag.py)

## Running

    uv run --with evalplus generate.py --check
    uv run --with evalplus generate.py --output responses.jsonl
    uv run --with evalplus score.py responses.jsonl --csv results.csv

`--check` validates tasks.py without calling a model. A full run is 336
requests and takes about four hours.

Detector verdicts (DocPrism) for each function/docstring pair:

    uv run --with evalplus --with requests flag.py --model llama3.1:70b \
        --output flags/docprism_llama3.1.jsonl

Re-run the flagged pairs with the docstring removed:

    uv run rerun_flagged.py run run-20261114-2217/responses.jsonl \
        flags/docprism_*.jsonl --output rerun/responses.jsonl

## Links

- HumanEval: https://github.com/openai/human-eval
- EvalPlus (HumanEval+): https://github.com/evalplus/evalplus
- DocPrism: https://github.com/SnowPhoebe/DocPrism

