# Security

DeskPanel runs commands on your computer when you press a key, so the design is conservative:

- The phone sends only a shortcut **id**. Commands are defined on the computer and run without a shell (Windows uses `ShellExecute` directly, never `cmd.exe`).
- Protected dashboard pages and API routes need the secret key in the address (random; stored with owner-only permissions on macOS/Linux and in your user profile on Windows; rotate with `--new-key`). Wrong keys are throttled. Public static assets, `/sw.js`, and `/favicon.ico` do not contain or expose the key.
- The editor and settings API answer only to requests from this computer with a localhost Host header.
- Without TLS, the server binds to loopback only. Non-loopback access requires `--tls-cert` and `--tls-key`; use a certificate trusted by the phone, with subject alternative names covering the LAN address and hostnames you use. Never bypass certificate warnings or forward the port to the internet.
- The key is included in HTTPS URLs. Treat phone addresses as credentials; do not share them or paste them into untrusted services.
- Settings are validated (no `javascript:`/`file:` URLs, no options injected into commands).

## Reporting a vulnerability

Please report suspected vulnerabilities privately through [GitHub Security Advisories](https://github.com/aashishlodhi/deskpanel/security/advisories/new). Do not include exploit details, private-network addresses, keys or other sensitive information in a public issue.

Include the affected DeskPanel version, operating system, impact, and concise reproduction details. The maintainers will acknowledge and assess reports as promptly as possible; please allow time for investigation and a coordinated fix before public disclosure.

The project is at version 1.0.0. Until a security-support policy is announced, use the latest release and review the changelog for fixes.
