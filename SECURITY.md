# Security
- Report vulnerabilities privately through GitHub Security Advisories on this repo.
- The app makes network requests only to the sites you download from and to GitHub for update checks. No telemetry.
- Downloaded updates are verified against a SHA-256 checksum before use. Bundled FFmpeg/Deno are verified at build time against the publishers' checksums.
- Cookies and tokens are never written to logs (redaction in `repositories.redact`). Filenames are sanitised against path traversal and reserved Windows names.
- Release installers are **not code-signed**.
