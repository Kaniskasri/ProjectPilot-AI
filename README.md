# ProjectPilot AI

AI-powered autonomous project manager for software developers. On a daily
schedule, it reads a GitHub repository (commits, README, file tree), sends
that context to Amazon Bedrock for reasoning, and emails a project health
report with a prioritized next task and risks -- no manual interaction
required.

See [docs/](docs/) for the full design: architecture, AWS services, API
design, database design, agent workflow, and deployment guide.

## Project structure

```
backend/     FastAPI app (routes + services + AWS integrations)
lambda/      AWS Lambda entry point for the daily scheduled run
frontend/    React + Vite dashboard
tests/       pytest suite for the backend
docs/        design documentation
reports/     local report-history fallback (used when USE_DYNAMODB=false)
```

## Prerequisites

- Python 3.10+
- Node.js 18+
- (Optional, for real AWS calls) an AWS account with Bedrock model access,
  a verified SES sender, and credentials configured via the standard AWS
  credential chain (`aws configure`, env vars, or an IAM role)

## Backend setup

```bash
python -m venv .venv
.venv/Scripts/activate        # Windows
# source .venv/bin/activate   # macOS/Linux
pip install -r backend/requirements.txt -r backend/requirements-dev.txt
```

Copy the environment template (repo root) and fill in real values as needed:

```bash
cp .env.example .env
```

With `USE_SECRETS_MANAGER=false`, `USE_DYNAMODB=false`, and
`USE_S3_ARCHIVE=false` (the defaults), the backend runs entirely locally:
secrets come from `.env`, report history is a local JSON file
(`reports/history.json`), and there's no S3 archiving. `/ai/analyze` and
`/notify/email` will still need real AWS Bedrock/SES access to do anything
beyond the built-in fallback behavior (see [docs/06_System_Design.md](docs/06_System_Design.md)
for how each service degrades gracefully without it).

Run the API:

```bash
uvicorn backend.main:app --reload --port 8000
```

Run the tests:

```bash
pytest tests/ -q
```

## Frontend setup

```bash
cd frontend
npm install
npm run dev
```

The dev server runs on `http://localhost:5173` and expects the backend at
`http://localhost:8000` (see `frontend/.env`). CORS on the backend defaults
to allow this origin (`CORS_ALLOWED_ORIGINS`).

## Running with Docker

```bash
docker compose up --build
```

Starts the backend on `:8000` and the frontend on `:5173`. Configure
`backend/.env` first -- Compose reads it via `env_file`.

## Scheduled (Lambda) execution

`lambda/lambda_handler.py` implements the full daily workflow (GitHub ->
Bedrock -> report -> history -> email) and can be invoked directly for a
manual/test run:

```bash
python -c "from lambda.lambda_handler import handler; print(handler({'repository': 'octocat/Hello-World'}))"
```

Deploying it behind AWS EventBridge Scheduler + IAM is described in
[docs/12_Deployment_Guide.md](docs/12_Deployment_Guide.md).
