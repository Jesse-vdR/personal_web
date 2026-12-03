> **Legacy / archive candidate.** This app was imported from `inspiration_app` so its history is not lost. It is a candidate to retire; keep the tree until the monorepo merge is accepted and the old repo is archived.
>
# inspiration_app

Per-project inspiration feed at `inspiration.jesselab.space/<slug>`. Content is sent via Telegram, routed by an agent on `jesse-prod`, and committed back to this repo as static HTML — see [Jesse-vdR/inspiration_app#1](https://github.com/Jesse-vdR/inspiration_app/issues/1) for the full epic.

V1 of this repo is the deploy skeleton + page format. The agent runner and Telegram intake land in subsequent tickets.

## Repo layout

- `index.html`, `app.js`, `style.css`, `manifest.json`, `sw.js`, `icon-*.png` — apex landing page.
- `assets/style.css` — shared CSS for project pages (apex `style.css` is separate).
- `projects/_template/index.html` — read-only seed the agent copies on first intake to a new slug. Replace `__SLUG__` with the actual slug.

The git tree intentionally contains **no** project content. Per-project pages and media are written by the agent to a server-local state tree on `jesse-prod` (`/srv/web/inspiration/state/projects/<slug>/`). That avoids a deploy roundtrip per intake and keeps photos out of git.

## URL structure

| URL | Resolved to |
|---|---|
| `/` | `/srv/web/inspiration/site/index.html` (apex landing) |
| `/assets/style.css`, `/icon-*.png`, etc. | `/srv/web/inspiration/site/...` (git-deployed) |
| `/<slug>` | `/srv/web/inspiration/state/projects/<slug>/index.html` (agent-written) |
| `/projects/<slug>/media/<file>` | `/srv/web/inspiration/state/projects/<slug>/media/<file>` |

## Project lifecycle

- **Creation:** first intake to a new slug auto-creates `state/projects/<slug>/` by copying `projects/_template/index.html` from the git tree, replacing `__SLUG__`. No manual `/newproject lamp` command — Telegram caption-prefix routing is enough.
- **Persistence:** state is on the VM disk only, not in git. Backup story is a follow-up (snapshot `state/projects/` periodically into private storage).
- **Renaming / archiving:** out of scope for V1. Manual `mv` on the VM if needed.

## Agent

`agent/runner.py` runs every 60s on `jesse-prod` (systemd timer). Each tick:

1. `GET /v1/intake/pending` against `personal_api`.
2. For each intake, copy media into `state/projects/<slug>/media/`, ask Claude (`claude-sonnet-4-6`) to integrate the new entry into `state/projects/<slug>/index.html`, write the result.
3. `POST /v1/intake/{id}/processed` to clear the queue.

Bearer auth: reuses `TELEGRAM_INTAKE_TOKEN` from `/etc/jesse/api.env`. Anthropic key: `ANTHROPIC_API_KEY` from the same file.

First-time setup (one-time, on `jesse-prod`):

```bash
sudo bash /srv/web/inspiration/repo/agent/setup.sh
sudo cp /srv/web/inspiration/repo/systemd/inspiration-agent.{service,timer} /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now inspiration-agent.timer
```

Manual drain (skip the timer): `sudo systemctl start inspiration-agent.service`. Logs: `journalctl -u inspiration-agent -f`.

## Local dev

```bash
python -m http.server 8002
# open http://localhost:8002
```

No tooling; vanilla HTML/CSS/JS.

## Deploy

`git push origin main` → GitHub Actions → SSH → `scripts/deploy.sh` on `jesse-prod`. Live at `https://inspiration.jesselab.space/`.

Layout on the box:

- `/srv/web/inspiration/repo/` — full git tree (rsync target)
- `/srv/web/inspiration/site/` — what nginx serves (only public assets)
- `nginx/inspiration.jesselab.space.conf` → `/etc/nginx/sites-available/inspiration.jesselab.space`

TLS reuses the wildcard `*.jesselab.space` certificate already on `jesse-prod`.

## GH Actions secrets

| Name | Value |
|---|---|
| `SSH_PRIVATE_KEY` | private half of the deploy key (separate from `personal_web` and `personal_api`) |
| `SSH_HOST` | `84.235.161.26` |
| `SSH_USER` | `deploy` |

## Auth

`app.js` calls `https://api.jesselab.space/v1/me` with `credentials: 'include'`. The session cookie is shared via `.jesselab.space` so signing in on apex drops a cookie this site reads. Signed-out → redirect to apex sign-in. Locally: API at `:8000`, this at `:8002`.
