#!/usr/bin/env bash
# Runs on jesse-prod as the `deploy` user. Invoked over SSH by GitHub Actions
# after the runner has rsync'd the working tree to /srv/web/inspiration/repo/.

set -euo pipefail

REPO=/srv/web/inspiration/repo
SITE=/srv/web/inspiration/site
STATE=/srv/web/inspiration/state

cd "$REPO"

# Agent (future ticket #5) writes per-project pages and media to $STATE.
# Nothing in this repo's rsync touches that tree — it's purely server-local.
mkdir -p "$STATE/projects"

# 1. Sync public assets to the served directory. /projects/<slug>/... is served
#    from $STATE by nginx, so we exclude projects/ from $SITE entirely. The
#    agent reads projects/_template/ directly from $REPO at runtime.
rsync -a --delete \
    --exclude='.git*' \
    --exclude='/scripts' \
    --exclude='/nginx' \
    --exclude='/README.md' \
    --exclude='/agent' \
    --exclude='/systemd' \
    --exclude='/projects' \
    "$REPO"/ "$SITE"/

# 2. Sync nginx site if it changed.
if ! sudo cmp -s nginx/inspiration.jesselab.space.conf /etc/nginx/sites-available/inspiration.jesselab.space; then
    sudo cp nginx/inspiration.jesselab.space.conf /etc/nginx/sites-available/inspiration.jesselab.space
    sudo ln -sf /etc/nginx/sites-available/inspiration.jesselab.space /etc/nginx/sites-enabled/inspiration.jesselab.space
    sudo nginx -t
    sudo systemctl reload nginx
fi

echo "deploy ok"
