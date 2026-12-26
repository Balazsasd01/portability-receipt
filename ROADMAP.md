# Roadmap

The [0.3 development guide](docs/0.3/guide.md) lists commands available today. These are open tasks.

1. Guard and debugging. Extend [fixed unittest comparisons](docs/0.3/fixed-tests.md) to pytest, distinguish separate assertions within a test, sample child processes and test editor hooks.
2. Replay and isolation. Restore locked dependencies, test container builds with network disabled and resource limits, and scan exports for secrets.
3. Dependencies. Add advisory and update checks, then JavaScript and TypeScript, Java, Rust and Go adapters.
4. Context. Measure tokenizer-specific costs and expose the graph through MCP.
5. Dashboard. Add a project selector, accessible graph navigation and a local live log view with redaction.
6. AI. Verify streaming on live models, validate structured output and add explicit opt-in cloud providers.
7. Distribution. Test a VS Code extension, design the plugin SDK, and gate patch PRs and PyPI publishing on maintainer review.

## Good first issues

- Add a fixture for an async pytest function marked xfail and check that Guard flags the change.
- Show a clear message when the entry module exceeds the context budget. Include a CLI test.
- Add a keyboard test for closing the command palette with Escape and restoring focus.
