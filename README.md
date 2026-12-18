Task Tracker: Capstone Project
==============================

A full-stack serverless task management app built with React, Python Lambda, PostgreSQL, and deployed on AWS.

Architecture
------------

The app is split into two independent flows:


**Architecture Flow view**
```
                        ┌─────────────────────┐
                        │    User's Browser    │
                        └──────────┬──────────┘
                                   │
               ┌───────────────────┴───────────────────┐
               │ Page Load                             │ API Calls
               ▼                                       ▼
      ┌─────────────────┐                  ┌─────────────────────┐
      │   CloudFront    │                  │    API Gateway      │
      │   (CDN / HTTPS) │                  │    (HTTP API)       │
      └────────┬────────┘                  └──────────┬──────────┘
               │                                      │
               ▼                                      ▼
      ┌─────────────────┐                  ┌─────────────────────┐
      │   Amazon S3     │                  │   AWS Lambda        │
      │ (React app      │                  │   (Python handler)  │
      │  static files)  │                  └──────────┬──────────┘
      └─────────────────┘                             │
                                                      ▼
                                           ┌─────────────────────┐
                                           │  PostgreSQL on EC2  │
                                           │   (task data store) │
                                           └─────────────────────┘
```

Tech Stack
----------

| Layer | Technology |
|-------|-----------|
| Frontend | React.js + Material UI + React Responsive |
| Backend | Python (AWS Lambda) |
| Database | PostgreSQL on EC2 |
| Infrastructure | Terraform |
| Hosting | S3 + CloudFront + Lambda + API Gateway |
| Deployment | Shell Script |

Features
--------

- View all tasks in a Kanban board (Todo / In Progress / Done)
- Add a new task with title, description, and priority
- Update task status with one click
- Delete a task
- Responsive: works on mobile and desktop

Project Structure
-----------------

```
task-tracker/
├── frontend/                  ← React app
│   ├── src/
│   │   ├── App.jsx
│   │   ├── api.js
│   │   └── components/
│   │       ├── TaskBoard.jsx
│   │       ├── TaskCard.jsx
│   │       └── TaskForm.jsx
│   ├── package.json
│   └── vite.config.js
├── backend/                   ← Lambda function
│   ├── lambda_function.py
│   ├── local_server.py        ← Local HTTP adapter (local use only)
│   ├── requirements.txt
│   └── tests/                 ← unittest suite
├── terraform/                 ← AWS infrastructure
│   ├── main.tf
│   ├── variables.tf
│   └── outputs.tf
├── build-lambda-pkg.py        ← Builds backend/lambda.zip
└── deploy.sh                  ← One-command deployment
```

Local Deployment
----------------

Runs the full app on your machine with no AWS account. All services listen on localhost only.

```
Browser → Vite dev server (localhost:5173) → local_server.py (127.0.0.1:8000) → PostgreSQL (localhost:5432)
```

`backend/local_server.py` passes each request to the same `lambda_handler` that runs on AWS.

**Prerequisites:** Node.js 18+, Python 3.12+, PostgreSQL installed locally (Ubuntu/Debian: `sudo apt-get install -y postgresql`).

**1. Create the database** (run from the project root; the password is temporary and lives only in this terminal):

```bash
export PG_HOST=127.0.0.1 PG_PORT=5432 PG_DATABASE=tasktracker PG_USER=tasktracker
export PG_PASSWORD="$(openssl rand -hex 16)"
sudo -u postgres psql -v pw="$PG_PASSWORD" <<< "CREATE ROLE tasktracker LOGIN PASSWORD :'pw';"
sudo -u postgres createdb -O tasktracker tasktracker
```

**2. Start the backend** (same terminal, so the `PG_*` variables are set):

```bash
python3 -m pip install -r backend/requirements.txt
python3 backend/local_server.py
```

The `tasks` table is created on the first request. If a required variable is missing, the server exits and names it.

**3. Start the frontend** (second terminal; leave `VITE_API_URL` unset so requests use the dev proxy):

```bash
cd frontend
npm ci
npm run dev
```

Open http://localhost:5173.

**4. Run the tests** (no database needed):

```bash
python3 -m unittest discover -s backend/tests
```

**5. Stop:** press Ctrl+C in both terminals. To remove the local database:

```bash
sudo -u postgres dropdb tasktracker
sudo -u postgres dropuser tasktracker
```

**Check the AWS files without deploying** (no AWS credentials needed; `init` only downloads the providers):

```bash
python3 build-lambda-pkg.py
cd terraform
terraform init -backend=false
terraform fmt -check
terraform validate
```

Getting Started
---------------

Prerequisites
-------------

- Node.js 18+
- Python 3.12+
- Terraform installed
- AWS CLI configured (`aws configure`)
- PostgreSQL running on EC2 (from Lab: Lambda PostgreSQL EC2)

Step 1: Build the Lambda package
--------------------------------

Run once before deploying. Works on Windows, Mac, and Linux: only requires Python.

```bash
python build-lambda-pkg.py
```

This creates `backend/lambda.zip` with all dependencies bundled.

Step 2: Deploy infrastructure
-----------------------------

```bash
cd terraform
terraform init
terraform apply
```

Terraform will prompt for `student_name`, `postgres_host`, `postgres_user`, `postgres_password`, `created_date` (dd-mmm-yyyy, e.g. `12-Jul-2026`), and `lambda_role_arn`. Get `lambda_role_arn` from your instructor: it's the shared Lambda execution role for your cohort; you don't create your own IAM role. `postgres_port` (default `5432`) and `postgres_db` (default `tasktracker`) have defaults you can override if needed.

Copy the outputs: you will need them in the next steps:

```
api_url                    = "https://abc123.execute-api.us-east-1.amazonaws.com"
cloudfront_url             = "https://xyz.cloudfront.net"
s3_bucket                  = "student-john-smith-task-tracker-a1b2"
cloudfront_distribution_id = "E2TEUK2S7IPHG"
```

Step 3: Build and deploy frontend
---------------------------------

The frontend must be built with the API URL so it knows where to send requests.

**Mac / Linux:**
```bash
cd ../frontend
npm install
VITE_API_URL=<your-api_url> npm run build
aws s3 sync dist/ s3://<your-s3_bucket>/ --delete
aws cloudfront create-invalidation \
  --distribution-id <your-cloudfront_distribution_id> \
  --paths "/*"
```

**Windows (Command Prompt):**
```cmd
cd ..\frontend
npm install
set VITE_API_URL=<your-api_url>
npm run build
aws s3 sync dist/ s3://<your-s3_bucket>/ --delete
aws cloudfront create-invalidation --distribution-id <your-cloudfront_distribution_id> --paths "/*"
```

Replace all `<your-...>` values with the outputs from Step 2.

Step 4: Open the app
--------------------

1. Open the `cloudfront_url` from Terraform outputs in your browser
2. Wait ~30 seconds for the CloudFront invalidation to complete
3. Hard refresh: **Ctrl+Shift+R** (Windows) or **Cmd+Shift+R** (Mac)

You should see the Task Tracker Kanban board.

Environment Variables (Lambda)
------------------------------

Terraform sets these on the Lambda from your `postgres_*` variables. You can review them in the Lambda console under **Configuration → Environment variables**:

| Key | Value |
|-----|-------|
| `PG_HOST` | EC2 public IP |
| `PG_PORT` | `5432` |
| `PG_DATABASE` | `tasktracker` |
| `PG_USER` | PostgreSQL username |
| `PG_PASSWORD` | PostgreSQL password |

The Lambda creates the `tasks` table automatically on first invocation if it doesn't already exist.
