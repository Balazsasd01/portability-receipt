# Security

This project executes a user-supplied command with the current user's permissions.
It is intentionally not an isolation boundary. Do not run untrusted code or
unreviewed pull requests on hosts with sensitive files or credentials.

The JSON receipt omits raw output and environment values but may include
predictable hashes and execution metadata. Review it before publishing.

Until a public repository and security contact exist, report security issues to the maintainer privately.

Use a dedicated, trusted output directory. The tool replaces its named artifacts.
The repair option embeds a source diff in the report, history and offline dashboard.
Treat names, hashes, diagnostics and generated patches as private. Review all changes.
The runner does not support symlinks, submodules or special files. It limits archive
size after Git writes it. Process output can consume disk. Timeouts cannot reliably
terminate detached children or Windows descendants. It does not isolate networking.
