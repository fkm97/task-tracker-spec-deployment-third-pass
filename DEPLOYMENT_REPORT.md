# Task Tracker Deployment Report

Specification: `DEPLOYMENT_SPEC.md` (on `main`). All results below were observed on the workshop
machine on 2026-12-18. Nothing was deployed to AWS.

**Verification disclosure:** the same agent performed the implementation (Phase 4) and the
clean-checkout verification (Phase 5). The verification used a fresh clone and the README
instructions, but it is not an independent agent review.

## 1. Workshop objective and scope

A reproducible local deployment of the existing Task Tracker application (React, single Python
Lambda handler, PostgreSQL), with essential quality fixes, automated backend regression tests and
offline AWS deployment preparation, using minimal code changes.

Out of scope: live AWS deployment, authentication redesign, network architecture changes,
containerization, CI/CD, new features, unrelated refactoring.

## 2. Commit references

| Item | Reference |
|------|-----------|
| Upstream source | becloudready/workshops `e0a1e4c5edbe30828ae5305aade1f02860fdb56a`, `01-task-tracker` |
| Baseline (`main`) | `b3de2e1fd9b4895d90231bb15865017e29bf8c87`, tree hash identical to upstream (`2dfdb8a`) |
| Specification (`main`) | `a775c7469f67237f7a425f2a9bbe57383af2fc6a` |
| Implementation (`feature/local-deployment`) | `710fe842f3df4a3dd477409161794d94a8a63f5c` |

## 3. Prescribed design patterns

| ID | Decision | Evidence |
|----|----------|----------|
| D-1 | Functional components and existing hooks | No component file changed; `App.jsx` diff only wraps two existing functions in `try/catch`. |
| D-2 | State centralized in `App.jsx` | `setTasks` and `setError` remain the only state updates; no new state or store. |
| D-3 | API calls only in `api.js` | `fetch` appears only in `api.js`, behind one `request` helper. |
| D-4 | Single Lambda handler | Routing, SQL and validation exist only in `backend/lambda_function.py`. |
| D-5 | Minimal standard-library adapter | `backend/local_server.py` (57 lines, `http.server`) builds the v2 event and calls `lambda_handler`; no routing, SQL or validation. |
| D-6 | PostgreSQL and parameterized SQL | No SQL statement changed; all values are bound parameters. |
| D-7 | Environment variables | `PG_*` read from the environment; the adapter exits naming a missing variable. |
| D-8 | `unittest` only | Tests import only `unittest`, `unittest.mock` and the standard library. |
| D-9 | Terraform architecture preserved | `terraform/main.tf` diff is one comment line. |

## 4. Implementation summary

| File | Requirements | Change |
|------|--------------|--------|
| `backend/lambda_function.py` | QR-1, QR-2, QR-3, SR-B2, SR-B3 | Connection closed in `finally`; validation of body, `title`, `description`, `priority`, `status`; generic 500 message. |
| `backend/local_server.py` (new) | DR-1, DR-2, SR-B6 | Adapter on `127.0.0.1:8000`. |
| `backend/tests/test_lambda_function.py` (new) | TR-1, TR-2, FR-1 to FR-4, FR-6, SR-B1 | 22 tests with a mocked connection. |
| `backend/tests/test_local_server.py` (new) | TR-3 | 6 adapter translation tests. |
| `frontend/src/api.js` | QR-4 | Rejects on non-2xx with the server's message. |
| `frontend/src/App.jsx` | QR-5 | Status change and delete update state only on success and set the error alert. |
| `deploy.sh` | DR-5 | Zips from inside the build directory; removes the old zip first. |
| `README.md` | DR-3, DR-7 | Local deployment section; corrected Lambda environment variable statement. |
| `build-lambda-pkg.py`, `terraform/main.tf` | DR-7 | Stale `build.py` name corrected in comments only. |
| `backend/requirements.txt` | Compatibility fix | `scramp<1.5` (section 8). |

Verification-only requirements with no code change: FR-5, DR-4, DR-6, TR-4, TR-5, SR-A1 to SR-A5,
SR-B1, SR-B4, SR-B5.

## 5. Acceptance criteria

| ID | Result | Evidence |
|----|--------|----------|
| AC-1 | PASS | API: create 201, list 200, partial updates 200, delete 200, repeat delete 404. Browser: create, move, delete. The task was still returned after the backend was stopped and restarted. |
| AC-2 | PASS | README steps alone brought up database, backend and frontend from a fresh clone (Python 3.12.16, PostgreSQL 14). |
| AC-3 | PASS | 0 open application connections in `pg_stat_activity` after the API and browser runs; unit tests assert `close()` on success, 4xx and exception. |
| AC-4 | PASS | 9 invalid inputs each returned 400 with a specific message. With PostgreSQL stopped, GET and POST returned 500 `{"error": "Internal server error"}`. |
| AC-5 | PASS | With the backend stopped, move, delete and create each showed an error alert and the board did not change; after restart, create and delete worked and a reload matched the server. Two unresolved frontend issues are listed in section 9. |
| AC-6 | PASS | Both paths produce a zip with `lambda_function.py` and `pg8000/` at the root; the handler imports from the extracted `deploy.sh` zip. Only the packaging lines of `deploy.sh` were run. |
| AC-7 | PASS | `terraform init -backend=false`, `fmt -check` and `validate` pass with no AWS credentials. No plan or apply. |
| AC-8 | PASS | 28 of 28 `unittest` tests pass with no database; `npm run build` succeeds. |
| AC-9 | PASS | No credentials in the tree or history; listeners on `127.0.0.1` only; dependency review in section 7. |
| AC-10 | PARTIALLY VERIFIED | Git operations verified from the remote. Repository-only access (SR-A1) and absence of AWS access (SR-A2) cannot be proven from available evidence (section 7). |

## 6. Automated testing and clean-checkout verification

| Check | Result |
|-------|--------|
| `python3 -m unittest discover -s backend/tests` | 28 tests, OK, no database or network |
| Fresh clone at `710fe84` | Clean working tree before setup; no tracked file changed during verification |
| API sequence against the local stack | 18 requests, all returned the expected status |
| Persistence | Data returned after backend restart and after PostgreSQL restart |
| Browser (manual) | Create, move, delete; failure of each while the backend was stopped; recovery after restart |
| `npm run build` | Succeeds (Vite 6.4.3, 919 modules) |
| Lambda zip, `build-lambda-pkg.py` | Correct root layout, bundles scramp 1.4.18 |
| Lambda zip, `deploy.sh` packaging lines | Correct root layout, no absolute paths, handler imports |
| Terraform | `fmt -check` and `validate` pass; run in a scratch copy because `init` adds platform hashes to the lockfile |

There are no automated frontend tests; frontend behaviour was checked manually in the browser.

## 7. Security assessment

### Agent security

| Requirement | Result |
|-------------|--------|
| SR-A5 approved Git operations | Verified: remote has only `main` and `feature/local-deployment`, commits match instructions, no merge. |
| SR-A3 no secrets in files | Verified by scanning the tree and full history; the local database password was generated in the shell and never written to a file. |
| SR-A4 no external publication | Verified by the listener check. |
| No infrastructure changes | Verified: no Terraform resource change; no plan or apply. |
| SR-A1 only the authorized repository accessed | Not independently verifiable; rests on the session record. |
| SR-A2 no AWS account access | Not fully verifiable. Supporting evidence: no `~/.aws` directory and no `AWS_*` variables. The AWS CLI binary is present on the machine. |

### Application security

| Requirement | Result |
|-------------|--------|
| SR-B1 parameterized SQL | All values are bound parameters; `UPDATE` column names come from a fixed allow-list. |
| SR-B2 input validation | Runs before any SQL; an injection-style value returned 400. |
| SR-B3 sanitized errors | 500 body is a fixed message; details go to the server log only. |
| SR-B4 no hardcoded credentials | None found; no `.env`, tfvars, state or zip tracked. |
| SR-B6 loopback listeners | Ports 5432, 5173 and 8000 listen on `127.0.0.1` only. |

### Dependency security

Tools: `pip-audit` and `npm audit`. No upgrade or audit fix was run; all advisories remain outstanding.

| Package | Severity | Type | Exposure | Workshop relevance | Minimum remediation |
|---------|----------|------|----------|--------------------|---------------------|
| `pg8000` 1.31.2 | No label; CVE-2025-61385, CVSS 4.0 vector with high impact | Direct | Runtime, bundled in the Lambda zip | Not reachable: the flaw is in `pg8000.native.literal`, which the code never calls | 1.31.5 (compatibility with `scramp<1.5` untested) |
| `vite` 6.4.3 | Critical (6 advisories, including dev-server remote code execution when network-exposed) | Direct | Development only | Low: dev server bound to loopback | 6.4.6 or later |
| `postcss` 8.5.16 | High | Transitive | Development only | None | Lockfile refresh |
| `nanoid` 3.3.15 | High | Transitive | Development only | None | Lockfile refresh |
| `browserslist` 4.28.5 | High | Transitive | Development only | None | Lockfile refresh |
| `source-map-js` 1.2.1 | High | Transitive | Development only | None | Lockfile refresh |
| `semver` 6.3.1 | Moderate | Transitive | Development only | None | Lockfile refresh |
| `baseline-browser-mapping` 2.10.42 | Moderate | Transitive | Development only | None | Lockfile refresh |

`npm audit --omit=dev` reports 0 vulnerabilities.

## 8. Approved deviations

| Deviation | Justification |
|-----------|---------------|
| `scramp<1.5` added to `backend/requirements.txt` | `pg8000==1.31.2` declares `scramp>=1.4.5` with no upper bound. scramp 1.5.0 removed `make_channel_binding`, which pg8000 calls on connect, so every request returned 500. With the constraint, scramp 1.4.18 installs and connections work. |
| Three lines added to the README project tree | Keeps the tree accurate for the new files. |
| `terraform/.terraform.lock.hcl` left as upstream | `terraform init` adds platform hashes; that change was not committed. |

## 9. Outstanding limitations and deferred improvements

Unresolved frontend issues (baseline behaviour, not fixed):
- The error alert stays visible after a later successful action until the page is reloaded.
- After a failed create, the dialog stays open with the typed input cleared and the error behind it.

Other limitations:
- All dependency advisories in section 7 are unresolved.
- `__pycache__/` is not in `.gitignore`; running the backend or tests leaves untracked folders.
- No automated frontend tests.
- `deploy.sh` was not executed end to end, and no Terraform plan or apply was run. AWS deployment is not verified.
- Potential issues from the baseline analysis remain unconfirmed: trailing slash in the API URL, missing `source_code_hash`, unpinned Terraform version.

Deferred production concerns (recorded in the specification, not addressed):
- No API authentication; CORS open to any origin.
- Database password in Lambda environment variables and Terraform state.
- Lambda outside a VPC reaching PostgreSQL over a public IP; no TLS enforced to the database.
- No connection pooling.

## 10. Readiness assessment

**Local workshop deployment: ready.** AC-1 to AC-9 pass and AC-10 is partially verified, with the
limitations in section 9.

**Production: not ready and not assessed.** No AWS deployment was performed or verified, the
deferred security concerns and dependency advisories are unresolved, and this report does not
claim that all security risks have been addressed.
