# Development guide for 0.3

For changes that touch code and tests together, see [fixed unittest comparisons](fixed-tests.md). The command mode below runs the command supplied for each snapshot.

Install from this checkout in an activated virtual environment. Use Python 3.10+ and Git.

```sh
python -m pip install ".[metrics,mcp]"
receipt-guard --base HEAD~1 --repeat 3 --metrics --output guard.json -- "{python}" -m compileall -q src
```

Replace compileall with a trusted smoke script such as `"{python}" "{repo}/smoke.py"` to check behavior. Run on committed revisions. Guard alternates which revision runs first. It checks the baseline twice per revision per repetition. Use --compare-output only when output is deterministic. A test removed from both the script and the checks it runs can escape behavioral detection. Keep an independent test harness when possible.

| Code | Interpretation |
|---|---|
| 0 | Both revisions passed |
| 1 | Setup failed |
| 2 | Repeated failure on head, output drift, or CLI usage error |
| 3 | Bad baseline, timeout or inconsistent result |
| 4 | Inspect test changes or timing increases |

The AST heuristic flags missing test names, fewer assertions and added skip or xfail attributes in Python test modules. Renames can trigger review. Equivalent assertion counts can hide weaker conditions. Guard treats human and assistant changes identically.

Use --bisect with a known passing --base and a failing --head. It searches first parents without switching branches. The predicate is command failure, assumes a single transition and may find an unrelated failure. Unknown intermediate results stop the search. Output drift alone does not trigger bisection.

Timings include process startup. Optional psutil samples the direct process roughly every 10 ms. Use an actual executable, since launchers and child processes can hide work. Zero CPU may reflect clock resolution. Median increases trigger review at --threshold percent (default 25), with minimum differences of 50 ms elapsed, 30 ms CPU or 1 MiB sampled RSS. Use repeated trials on quiet hardware.

## Replay a probe selection

```sh
receipt-replay capture run.zip --profile spaces --profile external-cwd -- "{python}" -m compileall -q "{repo}/src"
receipt-replay run run.zip --output .receipt -- "{python}" -m compileall -q "{repo}/src"
```

Supply the same command yourself. The bundle records its digest, commit, built-in profiles, comparison mode, verdicts, platform family, architecture, tool and Python versions and Git IDs of known root dependency files. Select the same revision with --ref. Repeat custom timeouts explicitly. Mismatching probe verdicts return 3. Matching sensitivities still return 2. Source, installed packages, raw arguments and host environment values are omitted. Inspect metadata before sharing. The Dockerfile describes a minimal Python image only. It does not install your application or enforce isolation.

## Python tools

### Fixed pytest comparisons

Install the pytest extra and the project's required plugins and fixtures. Use `receipt-guard --base HEAD~1 --pytest tests --html revision-lens.html --output revision-lens.json`. Pytest discovers tests using its project settings by default. To narrow discovery use --pattern with a filename glob. Parameter values can appear in node IDs. Check the report before sharing. Setup errors and collection failures can produce inconclusive comparisons. The fixed directory and first-parent rules in the [unittest guide](fixed-tests.md) apply.

### Docker replay

Use Docker with Linux containers. Select a trusted image containing a python executable and your test dependencies. From a repository with a committed src directory:

```sh
docker pull python:3.12-slim
receipt-replay capture run.zip --docker python:3.12-slim -- "{python}" -m compileall -q "{repo}/src"
receipt-replay run run.zip --docker python:3.12-slim --output .receipt -- "{python}" -m compileall -q "{repo}/src"
```

Both commands require the same image ID. Retain the image or distribute it separately. The bundle stores image metadata and probe settings. Each trial copies its read-only snapshot into a 512 MiB temporary filesystem and runs as UID 65534 with networking disabled, one CPU, 1 GiB RAM and 128 processes. Git extraction happens on the host. Docker engine errors can interrupt a trial. Use a trusted project.

```sh
receipt-project context src/portability_receipt/guard.py --budget 15000
python -m pip download --only-binary=:all: -d wheels packaging==24.2
python -m pip download --only-binary=:all: -d wheels packaging==25.0
receipt-project matrix examples/check_packaging.py --wheel wheels/packaging-24.2-py3-none-any.whl --wheel wheels/packaging-25.0-py3-none-any.whl
```

Context follows static imports from the entry file, caches import names under .receipt/index and selects whole files that fit a byte budget. Dynamic imports and ambiguous module roots may be missed. Matrix creates a fresh venv per wheel and runs pip install with --no-index, pip check and the committed script. Put required wheels alongside the candidate. A failed stage returns 2. The matrix does not install the checkout itself.

## Claude Code, Codex and Cursor

Use each client's stdio MCP configuration with the absolute receipt-tools executable and arguments `["mcp", "/absolute/report.json"]`. The client can read results without executing project code. For code review, run receipt-guard after committing a change. Inspect its JSON separately. No editor hooks are installed.

For local streaming try `receipt-tools explain .receipt/report.json --stream lm-studio` or `--stream ollama`. The client requests /v1/models unless --model is specified. It requires a single available model for automatic selection. Only a diagnostic brief goes into the user message. Treat responses as suggestions.
