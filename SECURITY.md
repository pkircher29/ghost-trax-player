# Security Policy

## Local-First Architecture

GhostTrax Player is a local-only desktop application with zero telemetry, zero cloud accounts, and zero remote license checks:

- The embedded HTTP server binds strictly to `127.0.0.1` (loopback only).
- State-changing endpoints (`POST` / `DELETE`) validate the HTTP `Origin` header to block cross-site requests from external browser tabs.
- Track streaming endpoints never accept arbitrary filesystem paths—only indexed database IDs or session-scoped ephemeral tokens opened directly by the user.

## Reporting a Vulnerability

If you discover a security issue (for example, path traversal, zip-slip extraction, or cross-origin bypass), please report it privately via GitHub Security Advisories on this repository rather than opening a public issue:

1. Go to the **Security** tab of `pkircher29/ghost-trax-player`.
2. Click **Report a vulnerability**.
3. Include reproduction steps and the version/commit tested.

We will acknowledge reports promptly and coordinate a fix before public disclosure.
