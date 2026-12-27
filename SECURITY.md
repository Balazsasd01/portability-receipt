# Security

This project executes a user-supplied command with the current user's permissions.
It is intentionally not an isolation boundary. Do not run untrusted code or
unreviewed pull requests on hosts with sensitive files or credentials.

The JSON receipt omits raw output and environment values but may include
predictable hashes and execution metadata. Review it before publishing.

Report security issues privately to the maintainer. Keep exploit details and sensitive reports out of public issues.

Guard and bisect run the selected command on historical revisions, including intermediate commits. Review that history first. Replay bundles omit literal commands but include a guessable command digest. Never pass secrets. Do not mount credentials or a Docker socket into test workers.

The wheel matrix uses the host environment and executes installed packages with your permissions. Use trusted wheels and an isolated worker. Local model output may contain misleading instructions. The client never applies model output. A loopback model server can itself forward data elsewhere.

Use a dedicated, trusted output directory. The tool replaces its named artifacts.
The repair option embeds a source diff in the report, history and offline dashboard.
Treat names, hashes, diagnostics and generated patches as private. Review all changes.
Snapshots reject symlinks by default. For fixed suites only, `--copy-file-links` can materialize relative links to regular files in the same archive. The extractor reads the target from Git and never creates a link. Copies count toward the size limit. Link chains, directory links, absolute and escaping paths are rejected. Submodule contents are not fetched. Tests still execute arbitrary code with your account permissions.

The runner limits archive
size after Git writes it. Process output can consume disk. Timeouts cannot reliably
terminate detached children or Windows descendants. It does not isolate networking.

Replay records host package names and versions only when explicitly selected with `--track-package`. Internal package names can identify a private project. Local version identifiers are hashed, and predictable hashes are guessable. Inspect the receipt before sharing. A compatible preflight checks selected metadata only. It does not authenticate a ZIP, guarantee identical behavior or authorize executing a command.
