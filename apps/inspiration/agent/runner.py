"""Inspiration agent: drains pending intakes from personal_api and writes
per-project HTML to /srv/web/inspiration/state/projects/<slug>/.

Invoked by inspiration-agent.timer every 60s. Single-pass: fetch queue,
process each intake, exit. Failures per-intake are logged and the intake
is marked processed with a failure_reason so it doesn't loop forever.
"""

from __future__ import annotations

import base64
import logging
import os
import shutil
import sys
from pathlib import Path

import anthropic
import httpx

API_BASE = os.environ.get("INSPIRATION_API_BASE", "https://api.jesselab.space")
INTAKE_TOKEN = os.environ["TELEGRAM_INTAKE_TOKEN"]
ANTHROPIC_KEY = os.environ["ANTHROPIC_API_KEY"]
MODEL = os.environ.get("INSPIRATION_AGENT_MODEL", "claude-sonnet-4-6")
MAX_TOKENS = int(os.environ.get("INSPIRATION_AGENT_MAX_TOKENS", "16384"))

REPO_ROOT = Path(os.environ.get("INSPIRATION_REPO_ROOT", "/srv/web/inspiration/repo"))
STATE_ROOT = Path(os.environ.get("INSPIRATION_STATE_ROOT", "/srv/web/inspiration/state"))
TEMPLATE_PATH = REPO_ROOT / "projects" / "_template" / "index.html"
PROMPT_PATH = REPO_ROOT / "agent" / "prompt.md"

log = logging.getLogger("inspiration-agent")


def fetch_pending() -> list[dict]:
    r = httpx.get(
        f"{API_BASE}/v1/intake/pending",
        headers={"Authorization": f"Bearer {INTAKE_TOKEN}"},
        timeout=30.0,
    )
    r.raise_for_status()
    return r.json()


def mark_processed(intake_id: int, failure_reason: str | None = None) -> None:
    body = {"failure_reason": failure_reason} if failure_reason else None
    r = httpx.post(
        f"{API_BASE}/v1/intake/{intake_id}/processed",
        headers={"Authorization": f"Bearer {INTAKE_TOKEN}"},
        json=body,
        timeout=30.0,
    )
    r.raise_for_status()


def project_dir(slug: str) -> Path:
    return STATE_ROOT / "projects" / slug


def load_or_create_page(slug: str) -> str:
    page = project_dir(slug) / "index.html"
    if page.exists():
        return page.read_text()
    template = TEMPLATE_PATH.read_text().replace("__SLUG__", slug)
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text(template)
    log.info("created %s from template", page)
    return template


def copy_media(intake: dict, slug: str) -> str | None:
    src = intake.get("media_path")
    if not src:
        return None
    sha = intake["media_sha256"]
    ext = Path(src).suffix.lower() or ".bin"
    dest_dir = project_dir(slug) / "media"
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / f"{sha}{ext}"
    if not dest.exists():
        shutil.copy2(src, dest)
    return f"/projects/{slug}/media/{sha}{ext}"


def build_user_content(intake: dict, current_html: str, media_url: str | None) -> list[dict]:
    text = (
        f"Current `projects/{intake['project_slug']}/index.html`:\n\n"
        f"```html\n{current_html}\n```\n\n"
        f"New intake to integrate (ts={intake['ts']}):\n"
        f"- text: {intake.get('body') or '(none)'}\n"
        f"- media URL (use exactly in <img src>): {media_url or '(none)'}\n"
    )
    content: list[dict] = [{"type": "text", "text": text}]
    src = intake.get("media_path")
    mime = intake.get("media_mime") or ""
    if src and mime.startswith("image/"):
        with open(src, "rb") as f:
            data = base64.b64encode(f.read()).decode("ascii")
        content.append(
            {"type": "image", "source": {"type": "base64", "media_type": mime, "data": data}}
        )
        content.append(
            {"type": "text", "text": "The image above is the new media. Reference it via the URL given (not base64)."}
        )
    content.append({"type": "text", "text": "Output the complete updated HTML file."})
    return content


def claude_edit(intake: dict, current_html: str, media_url: str | None, system_prompt: str) -> str:
    client = anthropic.Anthropic(api_key=ANTHROPIC_KEY)
    msg = client.messages.create(
        model=MODEL,
        max_tokens=MAX_TOKENS,
        system=system_prompt,
        messages=[{"role": "user", "content": build_user_content(intake, current_html, media_url)}],
    )
    out = "".join(b.text for b in msg.content if b.type == "text").strip()
    if out.startswith("```"):
        first_nl = out.find("\n")
        out = out[first_nl + 1 :] if first_nl != -1 else out
        if out.endswith("```"):
            out = out[: out.rfind("```")].rstrip()
    if not out.lstrip().lower().startswith("<!doctype"):
        raise RuntimeError(f"claude output missing doctype (first 80: {out[:80]!r})")
    return out


def process(intake: dict, system_prompt: str) -> None:
    slug = intake["project_slug"]
    current = load_or_create_page(slug)
    media_url = copy_media(intake, slug)
    updated = claude_edit(intake, current, media_url, system_prompt)
    page = project_dir(slug) / "index.html"
    page.write_text(updated)
    log.info(
        "intake %s slug=%s → %s (%d → %d bytes, media=%s)",
        intake["id"], slug, page, len(current), len(updated), media_url,
    )


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    system_prompt = PROMPT_PATH.read_text()
    pending = fetch_pending()
    if not pending:
        log.info("no pending intakes")
        return 0
    log.info("draining %d pending intakes", len(pending))
    for intake in pending:
        try:
            process(intake, system_prompt)
            mark_processed(intake["id"])
        except Exception as exc:
            log.exception("intake %s failed: %s", intake["id"], exc)
            try:
                mark_processed(intake["id"], failure_reason=str(exc)[:500])
            except Exception:
                log.exception("also could not mark %s as processed", intake["id"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
