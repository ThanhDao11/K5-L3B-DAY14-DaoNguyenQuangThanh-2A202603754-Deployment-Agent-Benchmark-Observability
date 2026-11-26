# Deployment Information

## Public URL

https://redis-production-3fa6b60b.up.railway.app

## Platform

Railway. The service is built from `06-lab-complete/Dockerfile`; `06-lab-complete/railway.toml` configures the Dockerfile builder and `/health` health check.

## Verified endpoint results

| Request | Result |
|---|---:|
| `GET /health` | HTTP 200 |
| `GET /ready` | HTTP 200 |
| `POST /ask` without `X-API-Key` | HTTP 401 |
| `POST /ask` with the configured API key | HTTP 200 |

The full production-readiness checker also passed 42/42 checks. It independently exercised readiness and authentication locally; its public-URL check confirmed `/health`.

## PowerShell test commands

Set the key only in the current terminal session; do not paste it into this file:

```powershell
$env:BASE_URL = 'https://redis-production-3fa6b60b.up.railway.app'
$env:AGENT_API_KEY = '<set locally; do not commit>'

Invoke-WebRequest -Uri "$env:BASE_URL/health"
Invoke-WebRequest -Uri "$env:BASE_URL/ready"

$headers = @{ 'X-API-Key' = $env:AGENT_API_KEY }
Invoke-RestMethod -Uri "$env:BASE_URL/ask" -Method Post -Headers $headers -ContentType 'application/json' -Body '{"question":"Hello"}'
```

For the unauthenticated check, send the same `POST /ask` request without the `$headers` argument; the expected result is HTTP 401.

## Environment variables

Configure these in Railway's Variables settings. Keep secret values in Railway, not in this repository:

- `PORT`
- `ENVIRONMENT`
- `AGENT_API_KEY`
- `REDIS_URL`
- `RATE_LIMIT_PER_MINUTE`
- `DAILY_BUDGET_USD`

## Screenshots

- [Running service (`/health`)](screenshots/running.png)
- [Railway dashboard](screenshots/dashboard.png)
- [Endpoint test results](screenshots/test.png)

The endpoint screenshot records `/health` 200, `/ready` 200, `/ask` without a key 401, and `/ask` with the configured key 200. A fresh read-only check confirmed `/health` and `/ready` 200 and unauthenticated `/ask` 401; the authenticated check is evidenced by the screenshot.
