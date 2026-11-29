# Security Scan Findings (Trivy)

The CI pipeline scans both Docker images with Trivy on every push:

- **Gate:** the pipeline fails if an image has a CRITICAL vulnerability that has a fix.
- **Report:** lists all HIGH and CRITICAL findings, including unfixed ones, for visibility only.

This page records what the scans found and what was done about it.

## Frontend image: 5 CRITICAL found and fixed

**Found in the first CI run (commit `40070a2`):** the gate failed on 5 CRITICAL
vulnerabilities in the Nginx base image (`nginxinc/nginx-unprivileged:stable-alpine`,
Alpine 3.24.2):

| Package | CVE | Installed | Fixed in |
|---|---|---|---|
| brotli-libs | CVE-2026-111497 | 1.2.0-r1 | 1.2.1-r0 |
| nginx | CVE-2026-113425, CVE-2026-121810, CVE-2026-123007, CVE-2026-123633 | 1.30.6-r1 | 1.30.7-r0 |

**Cause:** the official nginx-unprivileged project moved from `nginxinc/` to `nginx/` on
Docker Hub at version 1.30.6, so the old image name stopped receiving updates.

**Fix:** the frontend now uses the official `nginx/nginx-unprivileged:1.30.8-alpine`, pinned
to the exact tested digest. This release contains nginx 1.30.8 (nginx.org lists the fix in
1.30.7+) and brotli 1.2.1-r0. The build also upgrades `libxml2` to 2.13.9-r5, which clears
6 HIGH findings that the base image does not yet include. The container still runs as the
non-root user 101.

**Result (Trivy 0.70.0, same settings as CI):** 0 CRITICAL, 0 HIGH.

## Backend image: 0 CRITICAL, 59 HIGH (documented, not yet fixed)

The backend passes the gate. The report step lists 59 HIGH findings. **None are in our
application's own dependencies.** They are in the base image's operating system packages and
in pip's internal copies of libraries.

| Group | Count | Status | Examples |
|---|---|---|---|
| Debian 13.8 OS packages, no fix released yet | 46 | Waiting on Debian | util-linux (CVE-2026-76642, -78408, -78409, -78410, across 9 packages), ncurses (CVE-2025-69720, 4 packages), sqlite (3), systemd (2), acl (1) |
| Debian OS packages, fix deferred by Debian | 7 | Waiting on Debian | OpenSSL QUIC denial of service (CVE-2026-107494, -124709, 3 packages each), perl Archive-Tar (CVE-2026-9538) |
| Debian OS package with a fix | 1 | Fixable | libzstd1 1.5.7+dfsg-1 → 1.5.7+dfsg-1+deb13u1 (CVE-2026-124851) |
| pip's vendored libraries (`pip/_vendor`) | 5 | Fixable | msgpack 1.1.2 (CVE-2026-114613, GHSA-6v7p-g79w-8964), setuptools 70.3.0 (CVE-2025-47273), urllib3 2.7.0 (CVE-2026-97687, -97689) |

Counts are per package. The same CVE in several packages is counted once per package, as Trivy does.

**Planned follow-up (separate change):** rebuild the backend on a newer `python:3.14-slim`
and upgrade or remove pip in the runtime image. This would clear the 6 fixable findings.
The other 53 depend on Debian releasing fixes.

Source: the Trivy report step in GitHub Actions run #1 (`build-and-scan` job).
