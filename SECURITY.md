# Security Policy

## Supported code

Security fixes are applied directly to the `main` branch. Please use the latest commit on `main`.

## Reporting a vulnerability or privacy issue

Please **do not** open a public issue for security vulnerabilities, leaked credentials, or accidental inclusion of personal paths/data.

Report privately through GitHub:

1. Open the repository's **Security** tab and choose **Report a vulnerability** (GitHub Security Advisories), or use <https://github.com/zhoumengyang17/video-library-skills/security/advisories/new>.
2. Include the affected skill/script, reproduction steps, impact, and any suggested fix.
3. Remove real media names, personal paths, cookies, tokens, and account identifiers from logs unless they are strictly needed to demonstrate the issue.

You can expect an acknowledgement within a few days and a status update after the report is reviewed. Please allow time for a fix before public disclosure.

## Scope and safety notes

These skills operate on local files and can invoke external tools (ffmpeg, MKVToolNix, PowerShell). Cleanup scripts are designed to preview by default, but users remain responsible for:

- keeping backups before applying destructive operations;
- reviewing generated commands and paths before execution;
- installing external tools from trusted sources;
- ensuring they have the right to process the media in their library.

Scripts must never embed credentials or require network access for core library processing. If you find a path that violates this, report it privately or open a sanitized bug report when no sensitive data is involved.
