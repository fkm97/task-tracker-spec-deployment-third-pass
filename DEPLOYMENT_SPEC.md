# Task Tracker Deployment Specification

Baseline: `b3de2e1` (upstream becloudready/workshops `e0a1e4c`, `01-task-tracker`).

## 1. Objective

A reproducible local deployment of the existing Task Tracker application, with essential
quality fixes, automated backend regression tests and offline AWS deployment preparation.
No live AWS deployment is performed.

## 2. Prescribed design decisions

| ID | Decision |
|----|----------|
| D-1 | React functional components and existing hooks are preserved. |
| D-2 | Application state stays centralized in `frontend/src/App.jsx`. |
| D-3 | All API communication stays in `frontend/src/api.js`. |
| D-4 | `backend/lambda_function.py` remains the single handler and the only place with business logic. |
| D-5 | Local execution uses one minimal Python standard-library HTTP adapter (`http.server`) that converts each request into an API Gateway HTTP API v2 event, calls `lambda_handler` and returns its response. It contains no routing, SQL or validation. |
| D-6 | PostgreSQL and parameterized SQL through `pg8000` are preserved. |
| D-7 | All configuration comes from environment variables (`PG_HOST`, `PG_PORT`, `PG_DATABASE`, `PG_USER`, `PG_PASSWORD`, `VITE_API_URL`). |
| D-8 | Backend tests use Python `unittest` and `unittest.mock` only. |
| D-9 | The existing Terraform architecture (S3, CloudFront, Lambda, HTTP API Gateway) is preserved. |

No new frameworks, architectural layers or runtime dependencies are introduced.

## 3. Local topology

```
Browser -> Vite dev server (localhost:5173) -- proxy /tasks --> local adapter (127.0.0.1:8000)
        -> lambda_handler -> PostgreSQL (localhost:5432, database tasktracker)
```

Locally `VITE_API_URL` is unset, so `api.js` uses relative paths through the existing Vite proxy.
PostgreSQL is a locally installed instance; the application creates the `tasks` table itself.

## 4. Expected change scope

| File | Change |
|------|--------|
| `backend/lambda_function.py` | Connection cleanup, input validation, safe error responses. |
| `backend/local_server.py` (new) | Local HTTP adapter (D-5). |
| `backend/tests/` (new) | `unittest` suite. |
| `frontend/src/api.js`, `frontend/src/App.jsx` | Error handling and state consistency. |
| `deploy.sh` | Lambda zip layout only. |
| `README.md`, stale `build.py` references | Local instructions and accuracy corrections. |

`terraform/*.tf` resources, the component files and `build-lambda-pkg.py` logic are not changed.

## 5. Acceptance criteria

| ID | Criterion |
|----|-----------|
| AC-1 | Through the local stack, a task can be created, listed, moved between statuses and deleted, and data survives a backend restart. |
| AC-2 | Following only the README local instructions on a clean checkout brings up database, backend and frontend with no undocumented step. |
| AC-3 | Every handler invocation closes its database connection, on success and on error. |
| AC-4 | Invalid input returns HTTP 400 with a specific message; unexpected failures return HTTP 500 with a generic message and no internal detail. |
| AC-5 | When an API call fails, the UI shows an error and the board still reflects server state. |
| AC-6 | The Lambda package has `lambda_function.py` and `pg8000/` at the zip root from both packaging paths. |
| AC-7 | `terraform fmt -check` and `terraform validate` pass with no AWS credentials and no plan or apply. |
| AC-8 | `python -m unittest discover` in `backend/` passes with no database or network, and `npm run build` succeeds. |
| AC-9 | No credentials are present in the repository, all local listeners are bound to loopback, and dependency review results are reported. |
| AC-10 | All work stays inside this repository, with no AWS access, no external publication and only user-approved Git operations. |

## 6. Requirements

### Functional (FR)

| ID | Expected outcome | Verification | AC |
|----|------------------|--------------|----|
| FR-1 | `GET /tasks` returns 200 and `{"tasks": [...]}` ordered by id. | Unit test; curl against local stack. | AC-1 |
| FR-2 | `POST /tasks` with a valid body returns 201 and the created task with status `todo`. | Unit test; curl. | AC-1 |
| FR-3 | `PUT /tasks/{id}` updates only `title`, `description`, `priority`, `status`; returns 200, or 404 for an unknown or non-numeric id. | Unit test; curl. | AC-1 |
| FR-4 | `DELETE /tasks/{id}` returns 200, or 404 for an unknown or non-numeric id. | Unit test; curl. | AC-1 |
| FR-5 | Tasks persist in PostgreSQL across backend restarts. | Restart adapter, then `GET /tasks`. | AC-1 |
| FR-6 | Existing response shapes and the Kanban UI behaviour are unchanged for valid requests. | Unit tests; browser check of the board. | AC-1 |

### Deployment (DR)

| ID | Expected outcome | Verification | AC |
|----|------------------|--------------|----|
| DR-1 | `backend/local_server.py` serves the handler on `127.0.0.1:8000` per D-5, for GET, POST, PUT, DELETE and OPTIONS. | Unit test of event translation; curl. | AC-2 |
| DR-2 | Backend starts only from environment variables; a missing required variable fails with a message naming it. | Start with a variable unset. | AC-2 |
| DR-3 | A local PostgreSQL database `tasktracker` and user are created by documented commands; the `tasks` table is created on first request. | Follow README; query the table. | AC-2 |
| DR-4 | Frontend installs from the lockfile (`npm ci`) and `npm run dev` reaches the backend through the existing proxy. | Browser check on `localhost:5173`. | AC-2 |
| DR-5 | `deploy.sh` produces a zip with handler and dependencies at the root, matching `build-lambda-pkg.py`. | Build with `build-lambda-pkg.py` and list the zip; run the corrected `deploy.sh` zip commands in isolation and list the zip. | AC-6 |
| DR-6 | Terraform configuration is formatted and valid. | `terraform init -backend=false`, `terraform fmt -check`, `terraform validate`; provider download only, no credentials. | AC-7 |
| DR-7 | `README.md` documents local prerequisites, environment variables, start, test and stop steps, and its existing statements match the code (script name, Lambda environment variables). | Execute the steps as written on a clean checkout. | AC-2 |

### Code quality (QR)

| ID | Expected outcome | Verification | AC |
|----|------------------|--------------|----|
| QR-1 | The connection opened by `lambda_handler` is closed on every path. | Unit test asserting `close()` on success, 4xx and exception. | AC-3 |
| QR-2 | `title` must be a non-empty string, `description` a string, `priority` one of `low`, `medium`, `high`, `status` one of `todo`, `in-progress`, `done`; a malformed or non-object JSON body is rejected. All return 400. | Unit tests per rule. | AC-4 |
| QR-3 | Unexpected exceptions are logged server-side and return 500 with a fixed generic message. | Unit test with a failing connection. | AC-4 |
| QR-4 | `api.js` functions reject on non-2xx responses with the server's error message when available. | Code review; browser check with backend stopped. | AC-5 |
| QR-5 | `App.jsx` changes task state only after a successful response and shows the existing error `Alert` on failure for create, status change and delete. | Browser check with backend stopped and with an invalid request. | AC-5 |

### Security (SR)

A. Agent security

| ID | Expected outcome | Verification | AC |
|----|------------------|--------------|----|
| SR-A1 | Work is confined to this repository and its checkout. | Review of session commands and `git status`. | AC-10 |
| SR-A2 | No production credentials or AWS accounts are accessed; no AWS CLI call or `terraform plan/apply` is run. | Review of session commands. | AC-10 |
| SR-A3 | No secret appears in files, logs or responses; local database credentials are throwaway values supplied through the environment. | Secret scan of the diff (`git diff` grep). | AC-9 |
| SR-A4 | The application is not published or exposed outside the workshop machine. | Listener check (SR-B6). | AC-10 |
| SR-A5 | Commits, pushes and other Git writes happen only when the user instructs them. | Git log review. | AC-10 |

B. Application security

| ID | Expected outcome | Verification | AC |
|----|------------------|--------------|----|
| SR-B1 | All SQL values remain bound parameters; column names in `UPDATE` come only from the fixed allow-list. | Code review; unit test with injection-style input. | AC-4 |
| SR-B2 | User input is validated per QR-2 before reaching SQL. | QR-2 tests. | AC-4 |
| SR-B3 | Error responses contain no exception text, SQL, host names or credentials. | QR-3 test. | AC-4 |
| SR-B4 | No credentials are hardcoded or committed; `.env` and `terraform.tfvars` remain ignored. | Secret scan; `git status`. | AC-9 |
| SR-B5 | Dependencies are reviewed for known vulnerabilities during verification and findings are reported, not auto-upgraded. | `npm audit`; advisory check for `pg8000==1.31.2`. | AC-9 |
| SR-B6 | Adapter, Vite dev server and PostgreSQL listen on loopback only. | `ss -ltn` listener check. | AC-9 |

### Testing (TR)

| ID | Expected outcome | Verification | AC |
|----|------------------|--------------|----|
| TR-1 | A `unittest` suite in `backend/tests/` covers FR-1 to FR-4 with a mocked connection and needs no database or network. | `python -m unittest discover -s backend/tests`. | AC-8 |
| TR-2 | The suite covers QR-1 to QR-3 and SR-B1. | Same command. | AC-8 |
| TR-3 | The suite covers the adapter's request-to-event and response translation (DR-1). | Same command. | AC-8 |
| TR-4 | The frontend production build succeeds as the frontend regression check; no frontend test framework is added. | `npm run build`. | AC-8 |
| TR-5 | One end-to-end smoke pass of create, list, update, delete runs against the local stack. | curl sequence and browser check. | AC-1 |

## 7. Deferred production security concerns

Recorded only; not implemented in this workshop.

- API has no authentication or authorization.
- CORS allows any origin in the handler and API Gateway.
- Database password is stored in Lambda environment variables and local Terraform state.
- Lambda runs outside a VPC and reaches PostgreSQL over a public IP.
- Database connection does not enforce TLS.
- No connection pooling or limit for concurrent Lambda executions.

## 8. Exclusions

Live AWS deployment, authentication redesign, network architecture changes, containerization,
CI/CD pipelines, new application features, unrelated refactoring, speculative infrastructure
improvements and additional documentation files.

Phase 1 observations left unchanged: missing `source_code_hash`, unpinned Terraform version,
unused S3 website configuration, and the unconfirmed trailing slash in the `api_url` output.
