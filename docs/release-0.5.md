# Portability Receipt 0.5.0

## Compare projects that generate a version module

Use `--build-version-file src/humanize/_version.py` with a fixed pytest or unittest suite. The guard creates a separate local clone for each distinct commit, checks out that commit and runs pip wheel. Only the requested new Python file is copied into fresh test snapshots. Repeated trials reuse it. JSON reports record the path and SHA-256 per commit.

Use this only for trusted code, including intermediate revisions during bisect. Build hooks run with your account permissions and can access the network. The temporary clone is not a sandbox. Install pip and the project's build requirements in the runner environment first. Pip runs without an index, dependency installation or build isolation. The build must leave the file in an existing source directory outside the suite. Tracked files cannot be replaced. The size limit is 1 MiB. Build errors stop the command with exit 1.

## Diagnose incomplete comparisons

Pytest reports can identify missing generated modules and configuration errors. See [the reproduction commands and saved reports](../benchmarks/diagnostics/README.md) for Humanize and Blinker. The original twelve-project benchmark remains available with its original outcomes.
