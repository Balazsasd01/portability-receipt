# Check a replay environment before running code

These examples use Portability Receipt 0.7.0. Install the CLI and the project's dependencies in the same environment. The check command reads the ZIP metadata, selected Git revision and host package metadata without running the recorded test. It does not need the original command.

## Host packages

From the repository root in an environment with pytest installed:

```sh
receipt-replay capture run.zip --profile spaces --track-package pytest -- "{python}" -m compileall -q "{repo}/src"
receipt-replay check run.zip
receipt-replay run run.zip -- "{python}" -m compileall -q "{repo}/src"
```

Check exits 0 for compatible metadata, 4 for differences and 2 for invalid input. A package that is no longer installed has a null current version. A different commit or a changed dependency manifest is reported in changes. The run command also verifies the original command digest and rejects a mismatch before launching tests. To use a historical revision supply the same --ref on capture, check and run.

Repeat --track-package for up to 24 host distributions. These names refer to the Python environment running receipt-replay. If your command starts a separate interpreter, its packages may differ. No installed-package inventory, direct URLs, environment variables or command text are copied into the receipt. Standard release numbers are stored as text. Custom versions use a digest. Selected names remain visible. Captures without tracked packages retain the original schema. Packages require schema 2 to prevent older runners silently ignoring them.

For Docker, pass the recorded image with --docker. The check compares the local image identifier and architecture, tool version and dependency inputs. Host package tracking cannot describe a Docker image.

## Rich check

On Windows with Python 3.14.6, a capture at Rich 7ef2d05 tracked Pygments 2.19.2. Checking the same commit with Pygments 2.21.1 returned 4 and the run command refused to execute. The original environment replayed the import check successfully. See [the separate test matrix](../benchmarks/dependencies/README.md) for the actual rendering difference.
