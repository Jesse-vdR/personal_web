#!/usr/bin/env bash
# One-time setup on jesse-prod. Run as root (or with sudo).
#
#   sudo bash /srv/web/inspiration/repo/agent/setup.sh
#
# After this script completes, install + start the systemd timer:
#
#   sudo cp /srv/web/inspiration/repo/systemd/inspiration-agent.{service,timer} /etc/systemd/system/
#   sudo systemctl daemon-reload
#   sudo systemctl enable --now inspiration-agent.timer

set -euo pipefail

VENV=/opt/inspiration-agent/venv
REPO_AGENT=/srv/web/inspiration/repo/agent
OWNER=deploy

if [ ! -d "$VENV" ]; then
    mkdir -p /opt/inspiration-agent
    chown -R "$OWNER:$OWNER" /opt/inspiration-agent
    sudo -u "$OWNER" python3 -m venv "$VENV"
fi

sudo -u "$OWNER" "$VENV/bin/pip" install --upgrade pip
sudo -u "$OWNER" "$VENV/bin/pip" install -r "$REPO_AGENT/requirements.txt"

echo "ok — venv at $VENV"
