# personal_web

Monorepo for Jesse's personal site and apps on [jesselab.space](https://jesselab.space).

This branch (`monorepo-merge`) folds the previous single-purpose repositories into one tree, keeping each project's git history. The live site still deploys from the old per-repo pipelines until this branch is reviewed and merged to `main`.

## Layout

```
.
├── index.html, app.js, style.css, profile.html, shell/
│     Apex site — https://jesselab.space
│     (kept at the repo root; this is the original personal_web tree)
├── nginx/                      nginx vhost for the apex site
├── scripts/deploy.sh           server-side publish script for the apex site
├── apps/
│   ├── training/               https://training.jesselab.space   (from training-app)
│   ├── api/                    https://api.jesselab.space       (from personal_api)
│   ├── journal/                https://journal.jesselab.space   (from journal_app)
│   └── inspiration/            https://inspiration.jesselab.space (from inspiration_app)
└── .github/workflows/          path-filtered deploy workflows (main only)
```

`apps/journal` and `apps/inspiration` are **legacy / archive candidates**. Journaling now happens in Grok Bot, and the inspiration app is a candidate to retire. They are imported with full history so nothing is lost; they can be archived (and the old public repos can be archived) after this merge is accepted. Do not treat them as active product work unless that decision is revisited.

## App → subdomain → server path

| App | Subdomain | GitHub Actions rsync destination | What the server script publishes |
| --- | --- | --- | --- |
| Apex site (repo root) | `jesselab.space` | `/srv/web/home/repo/` | `/srv/web/home/site/` |
| `apps/training` | `training.jesselab.space` | `/srv/web/training/repo/` | `/srv/web/training/site/` |
| `apps/api` | `api.jesselab.space` | `/srv/jesse-api/repo/` | systemd `jesse-api` + `jesse-agent-worker` (uvicorn on 127.0.0.1:8000) |
| `apps/journal` | `journal.jesselab.space` | `/srv/web/journal/repo/` | `/srv/web/journal/site/` |
| `apps/inspiration` | `inspiration.jesselab.space` | `/srv/web/inspiration/repo/` | `/srv/web/inspiration/site/` (project pages live in `/srv/web/inspiration/state/`) |

Server-side paths, nginx vhosts and systemd units are **unchanged** by this merge. Each workflow rsyncs only that app's folder (or, for the apex site, a staged set of site files — never the whole monorepo) into the same destination the old repo used. `deploy.sh` and the unit files inside each app still assume those paths.

## Deploy flow

- Workflows live at the repo root, one per app: `deploy-web.yml`, `deploy-training.yml`, `deploy-api.yml`, `deploy-journal.yml`, `deploy-inspiration.yml`.
- They trigger only on **push to `main`** (with a `paths:` filter for that app) or via `workflow_dispatch`.
- Every job also has `if: github.ref == 'refs/heads/main'`, so a manual dispatch from any other branch (including `monorepo-merge`) will not deploy.
- Nested `.github/workflows/` directories that arrived with the imported apps were removed from this branch so only the root workflows can run. (GitHub Actions anyway only reads workflows at the repository root.)
- A push to `main` that only changes one app deploys only that app.
- After rsync, the runner SSHes to `jesse-prod` and runs that app's `scripts/deploy.sh` (nginx reload, static publish, and for the API: venv, alembic, systemd restart, health check).

Do not merge this branch to `main` until you have reviewed it and are ready for these workflows to become the deploy path. The original repositories will keep deploying themselves until they are archived.

## Secrets to copy

All five of the old repositories use the same secret *names*:

- `SSH_HOST`
- `SSH_PRIVATE_KEY`
- `SSH_USER`

`personal_web` already has all three, so **no new secret names need to be created** on this repo. Before cutting over, confirm (in the GitHub UI, do not paste values) that those three secrets still point at the same host, user and deploy key the other repos use. If any of them differ, update the `personal_web` secrets to the values that currently work for that app.

App runtime secrets (for example `/etc/jesse/api.env` on the server: `DATABASE_URL` and similar) stay on the server and are not GitHub Actions secrets.

## Cutover notes (do this only after merging to main)

These are not done on this branch:

- Archive or make private the old public repos (`training-app`, `personal_api`, `journal_app`, `inspiration_app`) once you are happy with the merge. Optionally also make `personal_web` private, since it now contains the API.
- Disable or delete the deploy workflows on the old repos so a stray push cannot fight this repo for the same server directories.
- No nginx, systemd or `/srv/...` path changes are required if you keep rsyncing into the existing destinations. If you later switch the server to a single monorepo checkout, you would need to update:
  - `WorkingDirectory=` in `systemd/jesse-api.service` and `jesse-agent-worker.service` (today `/srv/jesse-api/repo`)
  - `WorkingDirectory=` in `systemd/inspiration-agent.service` (today `/srv/web/inspiration/repo/agent`)
  - the `REPO` / `REPO_DIR` / `APP_DIR` paths in each `scripts/deploy.sh`
  - any manual deploy helpers such as `apps/api/scripts/manual-deploy.sh`
- Unmerged feature branches still live on the original remotes and were **not** imported (this branch uses each repo's `origin/main` only). The ones that look like leftover PR branches can stay on the old remotes; `personal_api`'s `api/training-events-stage-pass-schema` may contain work that never landed on `main` and should be checked before those remotes go away.

## History

Each app was imported with `git subtree add`, so `git log -- apps/training` (and the same for `api`, `journal`, `inspiration`) shows the original commit history.
