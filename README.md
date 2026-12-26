# Portability Receipt

Run the same command under small environment changes, inspect a failing Python frame, then test a proposed fix in a disposable copy. The original checkout stays untouched by the harness. Python 3.10+ and Git are required. The core runner has no third-party runtime dependencies.

## Publication status

Source release v0.2.0 is being prepared for upload. This repository currently contains introductory documentation only.

## Features

- Environment sensitivity probes for working directories, paths, home directories, time zones and Python settings.
- Evidence-based diagnostics and verification of candidate Python path repairs.
- Local HTML reports and optional MCP and Ollama integrations.

Run only trusted projects: disposable copies are not security sandboxes.
