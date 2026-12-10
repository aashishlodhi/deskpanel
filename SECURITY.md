# Security

DeskPanel runs commands on your computer when you press a key, so the design is conservative:

- The phone sends only a shortcut **id**. Commands are defined on the computer and run without a shell (Windows uses `ShellExecute` directly, never `cmd.exe`).
- Every request needs the secret key in the address (random; stored with owner-only permissions on macOS/Linux and in your user profile on Windows; rotate with `--new-key`). Wrong keys are throttled.
- The editor and settings API answer only on `127.0.0.1`.
- The server speaks plain HTTP on your LAN: use trusted Wi-Fi, and never forward the port to the internet.
- Settings are validated (no `javascript:`/`file:` URLs, no options injected into commands).

## Reporting a vulnerability

Please report suspected vulnerabilities privately through [GitHub Security Advisories](https://github.com/aashishlodhi/deskpanel/security/advisories/new). Do not include exploit details, private-network addresses, keys or other sensitive information in a public issue.

Include the affected DeskPanel version, operating system, impact, and concise reproduction details. The maintainers will acknowledge and assess reports as promptly as possible; please allow time for investigation and a coordinated fix before public disclosure.

The project is at version 1.0.0. Until a security-support policy is announced, use the latest release and review the changelog for fixes.
