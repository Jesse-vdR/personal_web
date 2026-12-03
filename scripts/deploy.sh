#!/usr/bin/env bash
# Runs on jesse-prod as the `deploy` user. Invoked over SSH by GitHub Actions
# after the runner has rsync'd the apex site files to /srv/web/home/repo/.
#
# The monorepo workflow stages only site files (not apps/). If this directory
# ever looks like the monorepo root, refuse to publish so we cannot dump
# apps/ into the public webroot.

set -euo pipefail

REPO=/srv/web/home/repo
SITE=/srv/web/home/site

cd "$REPO"

if [ -d "$REPO/apps" ]; then
    echo "refusing to publish: $REPO contains apps/ (looks like the monorepo root was rsynced). Aborting so the webroot is not overwritten with the whole tree." >&2
    exit 1
fi

# 1. Sync public assets to the served directory. Anything not listed here
#    (README, scripts, nginx, .git*) stays out of the webroot.
rsync -a --delete \
    --exclude='.git*' \
    --exclude='/scripts' \
    --exclude='/nginx' \
    --exclude='/README.md' \
    "$REPO"/ "$SITE"/

# 2. Sync nginx site if it changed.
if ! sudo cmp -s nginx/jesselab.space.conf /etc/nginx/sites-available/jesselab.space; then
    sudo cp nginx/jesselab.space.conf /etc/nginx/sites-available/jesselab.space
    sudo ln -sf /etc/nginx/sites-available/jesselab.space /etc/nginx/sites-enabled/jesselab.space
    sudo nginx -t
    sudo systemctl reload nginx
fi

echo "deploy ok"
