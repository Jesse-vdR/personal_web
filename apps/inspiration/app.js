import { Shell } from "/shell/shell.js";

const API = location.hostname === "localhost" || location.hostname === "127.0.0.1"
  ? "http://localhost:8000"
  : "https://api.jesselab.space";

document.getElementById("year").textContent = new Date().getFullYear();

if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => navigator.serviceWorker.register("./sw.js"));
}

Shell.mount({
  mode: "subapp",
  apiBase: API,
  homeUrl: "https://jesselab.space/",
});

const projectsSection = document.getElementById("projects");
if (projectsSection) renderProjects();

async function renderProjects() {
  let projects;
  try {
    const res = await fetch(`${API}/v1/projects`, { credentials: "include" });
    if (!res.ok) return;
    projects = await res.json();
  } catch {
    return;
  }

  const list = document.getElementById("projects-list");
  if (projects.length === 0) {
    list.innerHTML = `<p class="ins-feed-empty">No projects yet — send a tagged Telegram message to start one.</p>`;
  } else {
    list.innerHTML = projects.map((p) => `
      <a class="shell-feed-item" href="/${escapeAttr(p.slug)}">
        <div class="ins-feed-meta">
          <span class="slug">${escapeHTML(p.slug)}</span>
          <span class="count">${p.entry_count} ${p.entry_count === 1 ? "entry" : "entries"} · ${relTime(p.last_intake_at)}</span>
        </div>
        <span class="ins-feed-title">${escapeHTML(p.title || p.slug)}</span>
      </a>`).join("");
  }
  document.querySelector(".ins-about").hidden = true;
  projectsSection.hidden = false;
}

function relTime(iso) {
  const s = Math.max(0, Math.floor((Date.now() - new Date(iso)) / 1000));
  if (s < 60) return `${s}s ago`;
  if (s < 3600) return `${Math.floor(s / 60)}m ago`;
  if (s < 86400) return `${Math.floor(s / 3600)}h ago`;
  if (s < 2592000) return `${Math.floor(s / 86400)}d ago`;
  if (s < 31536000) return `${Math.floor(s / 2592000)}mo ago`;
  return `${Math.floor(s / 31536000)}y ago`;
}

function escapeHTML(s) {
  return String(s).replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}
function escapeAttr(s) {
  return String(s).replace(/["<>&]/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
}
