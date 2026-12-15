# Self-check timer, outside GitHub

GitHub stopped sending this repository's `schedule` events on 2026-12-14, so
`self-check.yml` heals on a push to `main` and on a dispatch from an outside
timer. This page is the timer's settings sheet.

## The request the timer sends

```
POST https://api.github.com/repos/KingVacua/Orca/actions/workflows/self-check.yml/dispatches
Authorization: Bearer <token>
Accept: application/vnd.github+json
X-GitHub-Api-Version: 2022-11-28
Content-Type: application/json

{"ref":"main"}
```

The right answer is `204 No Content`. Any other answer is a failure.

## Settings

| Item | Value |
|---|---|
| Service | cron-job.org, free plan |
| URL | the URL above |
| Method | `POST` |
| Schedule | every 15 minutes, at `:04`, `:19`, `:34`, `:49` UTC |
| Body | `{"ref":"main"}` as raw JSON |
| Header 1 | `Authorization: Bearer <token>` |
| Header 2 | `Accept: application/vnd.github+json` |
| Header 3 | `X-GitHub-Api-Version: 2022-11-28` |
| Timeout | 30 seconds |
| Treat 204 as success | yes |

The minutes `:04`, `:19`, `:34`, `:49` keep the timer off the minutes used by the
`self-check.yml` cron entries (`:09`, `:24`, `:39`, `:54`).

## The token

This repository needs **no new secret**. The token stays in the timer service as
the job's `Authorization` header. Name it `ORCA_DISPATCH_TOKEN` there.

Make a **fine-grained personal access token** on the `KingVacua` account:

- Repository access: only `KingVacua/Orca`.
- Permission: `Actions` set to **Read and write**. Nothing else is needed.
- Expiry: 90 days, with the renewal date in a calendar.
- Never commit the token. Never put it in a workflow file or a log line.

The workflow itself uses the repository's own `github.token`, so the timer's
token never reaches a runner.

## Check that it works

1. `GET /repos/KingVacua/Orca/actions/workflows/self-check.yml/runs` shows a run
   with `event: workflow_dispatch` within 15 minutes of the first tick.
2. The job log prints:

   ```
   ## Self-check KingVacua/Orca
   - Scheduled workflows: 3
   - Failed: N, late: N, heals this run: N
   ```

3. GitHub cannot report the timer's own failures. If the timer stops, dispatch
   runs stop with no error on this side, so check the timer's run history when a
   quiet day shows no hun. The log line stays flat for a day = the timer is down.
