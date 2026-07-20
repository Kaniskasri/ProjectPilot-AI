# Deploying ProjectPilot AI to AWS (Lambda + EventBridge Scheduler)

Everything here targets account `308224458043`, region `us-east-1` (matching
the credentials already verified working for Bedrock/SES in this project).
Run these with an **admin** AWS CLI profile/session, not the scoped-down
`projectpilot-ai` app user -- that user intentionally can't create IAM roles,
Lambda functions, or schedules for itself.

Fill in `GITHUB_TOKEN`, `SES_SENDER_EMAIL`, `SES_RECIPIENT_EMAIL` yourself
wherever you see `<...>` below -- don't paste real values into a shared
terminal/chat; type them directly into your own terminal.

## 1. Build the deployment package

```powershell
.\infrastructure\build_lambda_package.ps1
```

Produces `dist\projectpilot-ai-lambda.zip`. Cross-compiles for Lambda's Linux
runtime even when run on Windows (downloads manylinux wheels for
`pydantic-core`), so no Docker required. Re-run this any time `backend/` or
`lambda/` changes.

## 2. Create the Lambda execution role

```bash
aws iam create-role \
  --role-name projectpilot-ai-lambda-role \
  --assume-role-policy-document file://infrastructure/iam/lambda-trust-policy.json

aws iam put-role-policy \
  --role-name projectpilot-ai-lambda-role \
  --policy-name projectpilot-ai-execution-policy \
  --policy-document file://infrastructure/iam/lambda-execution-policy.json
```

`lambda-execution-policy.json` grants exactly what the app uses today:
Bedrock invoke, SES send, CloudWatch Logs. If you later flip
`USE_DYNAMODB=true` or `USE_S3_ARCHIVE=true`, add matching
`dynamodb:PutItem`/`Scan` or `s3:PutObject` statements scoped to that
table/bucket ARN.

IAM roles take a few seconds to propagate -- if the next step 403s, wait 10s
and retry.

## 3. Create the Lambda function

```bash
aws lambda create-function \
  --function-name projectpilot-ai \
  --runtime python3.11 \
  --role arn:aws:iam::308224458043:role/projectpilot-ai-lambda-role \
  --handler lambda.lambda_handler.handler \
  --zip-file fileb://dist/projectpilot-ai-lambda.zip \
  --timeout 60 \
  --memory-size 256 \
  --environment "Variables={ENVIRONMENT=production,AWS_REGION=us-east-1,USE_SECRETS_MANAGER=false,USE_DYNAMODB=false,USE_S3_ARCHIVE=false,GITHUB_TOKEN=<your-github-token>,GITHUB_REPOSITORY=<owner/repo>,GITHUB_BRANCH=main,BEDROCK_MODEL_ID=amazon.nova-lite-v1:0,SES_SENDER_EMAIL=<your-verified-sender>,SES_RECIPIENT_EMAIL=<your-verified-recipient>}"
```

To update code after a rebuild, don't recreate the function -- push the new
zip:

```bash
aws lambda update-function-code \
  --function-name projectpilot-ai \
  --zip-file fileb://dist/projectpilot-ai-lambda.zip
```

### Test it manually before scheduling

```bash
aws lambda invoke --function-name projectpilot-ai --log-type Tail out.json
cat out.json
```

This sends a real report email, same as the local tests earlier in this
project's setup -- expect one real email per invocation.

**Report-history caveat:** with `USE_DYNAMODB=false` (the default, matching
local dev), `HistoryService` writes to a local JSON file. Inside Lambda that
path is on a **read-only filesystem** outside `/tmp`, so the write silently
fails (caught and logged, doesn't crash the run) -- the daily report email
still sends fine, but your dashboard's report history/trend chart won't grow
from scheduled runs. To fix that, create a DynamoDB table
(`ProjectPilotReportHistory`, partition key `report_id` string) and set
`USE_DYNAMODB=true` plus add a `dynamodb:PutItem`/`Scan` statement to the
Lambda's execution policy.

## 4. Create the EventBridge Scheduler role

A separate role from the Lambda's own execution role -- this one lets
EventBridge Scheduler invoke the function on your behalf.

```bash
aws iam create-role \
  --role-name projectpilot-ai-scheduler-role \
  --assume-role-policy-document file://infrastructure/eventbridge/scheduler-trust-policy.json

aws iam put-role-policy \
  --role-name projectpilot-ai-scheduler-role \
  --policy-name projectpilot-ai-scheduler-invoke-policy \
  --policy-document file://infrastructure/eventbridge/scheduler-invoke-policy.json
```

## 5. Create the daily schedule

```bash
aws scheduler create-schedule \
  --cli-input-json file://infrastructure/eventbridge/schedule.json
```

Runs daily at `06:00 UTC` (`cron(0 6 * * ? *)` in `schedule.json`) -- edit
that expression/timezone if you want a different local time. The schedule's
`Input` is `{}`, so the Lambda falls back to its own `GITHUB_REPOSITORY` /
`GITHUB_BRANCH` / `SES_RECIPIENT_EMAIL` environment variables set in step 3.

## 6. Confirm it's live

```bash
aws scheduler get-schedule --name projectpilot-ai-daily-trigger
```

`State: ENABLED` means it's live -- ProjectPilot AI will now run
automatically once a day without anyone triggering it.

## Tearing it down

```bash
aws scheduler delete-schedule --name projectpilot-ai-daily-trigger
aws lambda delete-function --function-name projectpilot-ai
aws iam delete-role-policy --role-name projectpilot-ai-lambda-role --policy-name projectpilot-ai-execution-policy
aws iam delete-role --role-name projectpilot-ai-lambda-role
aws iam delete-role-policy --role-name projectpilot-ai-scheduler-role --policy-name projectpilot-ai-scheduler-invoke-policy
aws iam delete-role --role-name projectpilot-ai-scheduler-role
```
