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

## Re-scan after the ML platform upgrade (version 2.0)

The backend image now also contains XGBoost (`xgboost-cpu` 3.4.1), SHAP 0.54.1 and
python-multipart 0.0.34. Re-scanned with Trivy 0.70.0 (CI settings):

| Image | CRITICAL | HIGH | Change |
|---|---|---|---|
| Backend | 0 | 53 | None: the new packages added no findings |
| Frontend | 0 | 0 | None |

`pip-audit` on all requirements files: no known vulnerabilities. `npm audit`: 0 vulnerabilities.

## Backend image: 0 CRITICAL; 6 fixable HIGH fixed, 53 HIGH remain (no fix available yet)

The backend always passed the gate (0 CRITICAL). The first report listed 59 HIGH findings.
**None were in our application's own dependencies.** They were in the base image's operating
system packages and in pip's internal copies of libraries.

### Fixed: the 6 findings that had a fix

| Package | Installed | Vulnerability | Fixed in | How we fixed it |
|---|---|---|---|---|
| libzstd1 (Debian) | 1.5.7+dfsg-1 | CVE-2026-124851 | 1.5.7+dfsg-1+deb13u1 | Installed Debian's security update for this one package |
| msgpack (inside pip) | 1.1.2 | CVE-2026-114613, GHSA-6v7p-g79w-8964 | 1.2.3 / 1.2.1 | Removed pip from the final image |
| setuptools (inside pip) | 70.3.0 | CVE-2025-47273 | 78.1.1 | Removed pip from the final image |
| urllib3 (inside pip) | 2.7.0 | CVE-2026-97687, CVE-2026-97689 | 2.8.0 | Removed pip from the final image |

**Why removing pip fixed 5 findings:** pip carries its own private copies of msgpack,
setuptools and urllib3 in `pip/_vendor/`, and lists them in its SBOM file
`pip/_vendor/bom.cdx.json`, which Trivy reads. Our app never imports these copies. pip is
only needed to *install* packages while the image is built. So the Dockerfile installs our
packages, checks them with `pip check`, then uninstalls pip. Nothing else depends on pip,
and nothing in our code imports pip or setuptools.

**Result (Trivy 0.70.0, same settings as CI):** 59 → 53 HIGH, 0 CRITICAL. All 6 findings
resolved, no new findings, 0 fixable findings left. The API gave exactly the same predictions
before and after the change for the 4 test customers we checked.

### Remaining: 53 HIGH with no fix available yet

| Group | Count | Status | Examples |
|---|---|---|---|
| Debian 13.8 OS packages, no fix released yet | 46 | Waiting on Debian | util-linux (CVE-2026-76642, -78408, -78409, -78410, across 9 packages), ncurses (CVE-2025-69720, 4 packages), sqlite (3), systemd (2), acl (1) |
| Debian OS packages, fix deferred by Debian | 7 | Waiting on Debian | OpenSSL QUIC denial of service (CVE-2026-107494, -124709, 3 packages each), perl Archive-Tar (CVE-2026-9538) |

These are **not** fixed. They will be picked up automatically when Debian publishes fixes and
the image is rebuilt (CI rebuilds from a fresh `python:3.14-slim` on every push). The CI report
step lists them on every run.

Counts are per package. The same CVE in several packages is counted once per package, as Trivy does.

Sources: Trivy report step in GitHub Actions run #1 (`build-and-scan` job), and local Trivy
0.70.0 scans of the backend image before and after the fix.
