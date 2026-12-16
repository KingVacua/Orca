# Self-check timer, outside GitHub (optional)

The self-check workflow now heals missed schedules by itself. On a scheduled
run, `.github/self-check/heal_missed_schedules.py` lists this repository's
scheduled workflows and reads the newest completed run of each with the job's
own `GITHUB_TOKEN`. When a run is older than twice its cron period, the step
dispatches that workflow with `workflow_dispatch` and prints one plain line with
the workflow, its age and that it was dispatched.

This is the first line of defence. It needs no outside timer, no new secret and
no other repository. It never dispatches the self-check workflow it is running
in, never dispatches a workflow more than once per run, and keeps a 60-minute
cooldown in `status/heal.json` so a delayed scheduler cannot cause a storm. If
the token cannot dispatch, it prints one line and still exits 0.

The outside timer below is now optional. Use it only as a last resort when
GitHub stops sending `schedule` events to `self-check.yml` itself, because then
the self-heal has no tick to run on. P26 in `pre-push-audit` still checks every
scheduled workflow nightly and names a stale workflow with its age.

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

This repository needs **no new secret**. The self-heal uses the workflow's own
`github.token` with `actions: write` on the `check` job only. If you enable the
optional timer, keep its token in the timer service as the job's
`Authorization` header. Name it `ORCA_DISPATCH_TOKEN` there.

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
2. The job log prints a line for a stale workflow:

   ```
   heal: <workflow> is <age> minutes old; dispatched.
   ```

3. GitHub cannot report the timer's own failures. If the timer stops, dispatch
   runs stop and nothing on this side shows an error. Check the timer's history
   when a day passes with no dispatch run.
