# Security Policy

## Supported Versions

Only the latest release gets security fixes. The app offers updates on its own; you can also
download the newest version from the [releases page](https://github.com/rajinikanthvadla-ai/orphanaut/releases/latest).

| Version | Supported          |
| ------- | ------------------ |
| 2.3.x   | :white_check_mark: |
| < 2.3   | :x:                |

## Reporting a Vulnerability

Please **do not** open a public issue. Use GitHub's
[private vulnerability reporting](https://github.com/rajinikanthvadla-ai/orphanaut/security/advisories/new)
for this repository.

## Credential Handling

- Credentials you type into the app are kept **only in memory** for the session and are never
  written to disk by Orphanaut.
- Sign-in through the browser or an existing CLI login uses the standard SDK token caches
  (`~/.aws`, Azure CLI, gcloud), the same as those tools.
- Never commit cloud credentials or paste keys in issues or pull requests.

## Deletes

- Every delete attempt is appended to `~/Orphanaut/audit.log` (one JSON object per line). It
  contains resource identifiers and outcomes, never credentials.
- Resources tagged `orphanaut:keep` or `DoNotDelete` are never deleted.

## Updates and Release Integrity

- The in-app updater only downloads from this repository's GitHub Releases and refuses any file
  whose SHA-256 doesn't match the release's `SHA256SUMS.txt`.
- Every release asset has a build provenance attestation. Verify a download with
  `gh attestation verify <file> -R rajinikanthvadla-ai/orphanaut`.
- The checksum file is published with the release, so it protects against corrupted or swapped
  downloads, not against someone who controls the GitHub account. The installers are not yet
  code signed.

## Permissions

Scanning needs read access (AWS ReadOnlyAccess, Azure Reader, GCP Viewer). Deleting needs write
access. Use a dedicated sandbox account or a role scoped to the resources you clean up.
