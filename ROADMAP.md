# Roadmap

The [0.3 development guide](docs/0.3/guide.md) lists commands available today. These are open tasks.

1. Guard and debugging. Distinguish separate assertions within a test and sample child processes.
2. Replay and isolation. Restore locked dependencies, test container builds with network disabled and resource limits, and scan exports for secrets.
3. Dependencies. Add advisory and update checks, then JavaScript and TypeScript, Java, Rust and Go adapters.
4. Context. Measure tokenizer-specific costs and expose the graph through MCP.
5. Dashboard. Add a project selector, accessible graph navigation and a local live log view with redaction.
6. AI. Verify streaming on live models, validate structured output and add explicit opt-in cloud providers.
7. Distribution. Design the plugin SDK and gate patch PRs on maintainer review.

## Good first issues

- Add a fixture for an async pytest function marked xfail and check that Guard flags the change.
- Show a clear message when the entry module exceeds the context budget. Include a CLI test.
- Add a keyboard test for closing the command palette with Escape and restoring focus.
