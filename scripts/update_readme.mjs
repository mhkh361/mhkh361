import { mkdir, readFile, readdir, unlink, writeFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";

const GITHUB_USER = "mhkh361";
const PROFILE_REPO = "mhkh361";
const ACTIVE_WINDOW_DAYS = 30;
const MAX_FEATURES = 4;
const MAX_FEATURE_LEN = 160;

const ROOT_DIR = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const README_PATH = path.join(ROOT_DIR, "README.md");
const CUSTOM_PATH = path.join(ROOT_DIR, "custom-projects.json");
const CARDS_DIR = path.join(ROOT_DIR, "assets", "cards");

const REQUIRED_MARKERS = [
  ["<!-- AUTO-CURRENT-WORK:START -->", "<!-- AUTO-CURRENT-WORK:END -->"],
  ["<!-- AUTO-TOPICS:START -->", "<!-- AUTO-TOPICS:END -->"],
  ["<!-- AUTO-PAST-WORK:START -->", "<!-- AUTO-PAST-WORK:END -->"],
  ["<!-- AUTO-SYNC-TIME:START -->", "<!-- AUTO-SYNC-TIME:END -->"],
];

const FEATURE_HEADING_RE =
  /^(?:key\s+)?features?$|^core\s+features?$|^highlights?$|^core\s+highlights\b|^capabilities$|^what\s+it\s+does$|^architecture$/i;

const MONO_FONT = "'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, Consolas, monospace";
const SANS_FONT = "'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif";

function normalizeKey(value) {
  return String(value || "")
    .toLowerCase()
    .replace(/[^a-z0-9]/g, "");
}

function slugId(value) {
  return String(value || "project")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "") || "project";
}

function escapeText(value) {
  return String(value || "")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll("|", "\\|");
}

function escapeXml(value) {
  return String(value || "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&apos;");
}

function buildHeaders(accept = "application/vnd.github+json") {
  const headers = {
    Accept: accept,
    "User-Agent": "mhkh361-profile-sync",
  };
  if (process.env.GITHUB_TOKEN) {
    headers.Authorization = `Bearer ${process.env.GITHUB_TOKEN}`;
  }
  return headers;
}

function parseNextLink(linkHeader) {
  if (!linkHeader) return null;
  for (const part of linkHeader.split(",")) {
    const match = part.match(/<([^>]+)>;\s*rel="next"/);
    if (match) return match[1];
  }
  return null;
}

async function fetchAllPublicRepos() {
  const repos = [];
  let url = `https://api.github.com/users/${GITHUB_USER}/repos?per_page=100&type=public&sort=pushed`;
  while (url) {
    const res = await fetch(url, { headers: buildHeaders() });
    if (!res.ok) {
      const body = await res.text().catch(() => "");
      throw new Error(`GitHub repos API returned ${res.status}: ${body.slice(0, 200)}`);
    }
    const page = await res.json();
    if (!Array.isArray(page)) {
      throw new Error("GitHub repos API returned unexpected payload.");
    }
    repos.push(...page);
    url = parseNextLink(res.headers.get("link"));
  }
  return repos.filter(
    (repo) =>
      !repo.fork &&
      !repo.private &&
      String(repo.name || "").toLowerCase() !== PROFILE_REPO
  );
}

async function fetchRawReadme(repoName) {
  const url = `https://api.github.com/repos/${GITHUB_USER}/${encodeURIComponent(repoName)}/readme`;
  const res = await fetch(url, { headers: buildHeaders("application/vnd.github.raw") });
  if (res.status === 404 || !res.ok) return "";
  return (await res.text()) || "";
}

function stripMarkdownNoise(md) {
  return String(md || "")
    .replace(/<!--[\s\S]*?-->/g, "")
    .replace(/```[\s\S]*?```/g, "")
    .replace(/~~~[\s\S]*?~~~/g, "")
    .replace(/\[!\[[^\]]*\]\([^)]*\)\]\([^)]*\)/g, "")
    .replace(/!\[[^\]]*\]\([^)]*\)/g, "")
    .replace(/<[^>]+>/g, " ")
    .replace(/^\s*>\s*\[![A-Z]+\]\s*$/gm, "")
    .replace(/\[([^\]]+)\]\((?:https?:\/\/|#|\/)[^)]*\)/g, "$1");
}

function cleanLine(text) {
  return String(text || "")
    .replace(/\*\*([^*]+)\*\*/g, "$1")
    .replace(/__([^_]+)__/g, "$1")
    .replace(/\*([^*]+)\*/g, "$1")
    .replace(/`([^`]+)`/g, "$1")
    .replace(/[\p{Extended_Pictographic}\u200d\ufe0f]/gu, "")
    .replace(/^[•▪▸▹◆◇✦✧\-*\s]+/gu, "")
    .replace(/\(\s+/g, "(")
    .replace(/\s+\)/g, ")")
    .replace(/:\s+/, ": ")
    .replace(/\s+/g, " ")
    .trim();
}

function trimAtWord(text, maxLen = MAX_FEATURE_LEN) {
  const clean = String(text || "").trim();
  if (clean.length <= maxLen) return clean;
  const sliced = clean.slice(0, maxLen - 1);
  const lastSpace = sliced.lastIndexOf(" ");
  const base = lastSpace > maxLen * 0.6 ? sliced.slice(0, lastSpace) : sliced;
  return `${base.replace(/[,;:\s]+$/, "")}…`;
}

function extractBulletsFromLines(lines) {
  const items = [];
  for (const raw of lines) {
    const match = raw.match(/^\s*(?:[-*]|\d+\.)\s+(.+)$/);
    if (!match) continue;
    const cleaned = cleanLine(match[1]);
    if (cleaned.length < 18 || /^https?:\/\//i.test(cleaned)) continue;
    items.push(escapeText(trimAtWord(cleaned)));
    if (items.length >= MAX_FEATURES) break;
  }
  return items;
}

function extractFeatures(rawReadme) {
  if (!rawReadme) return [];
  const cleaned = stripMarkdownNoise(rawReadme);
  const lines = cleaned.split(/\r?\n/);

  const sections = [];
  let currentHeading = "";
  let currentLevel = 0;
  let buffer = [];

  const flush = () => {
    if (currentHeading || buffer.length) {
      sections.push({ heading: currentHeading, level: currentLevel, lines: buffer });
    }
    buffer = [];
  };

  for (const line of lines) {
    const h = line.match(/^(#{1,6})\s+(.+?)\s*$/);
    if (h) {
      flush();
      currentLevel = h[1].length;
      currentHeading = cleanLine(h[2]);
    } else {
      buffer.push(line);
    }
  }
  flush();

  let bestBullets = [];
  for (let i = 0; i < sections.length; i += 1) {
    const sec = sections[i];
    if (!sec.heading) continue;
    const normalizedHeading = sec.heading.replace(/&/g, "and").trim();
    if (
      !FEATURE_HEADING_RE.test(sec.heading) &&
      !/features|highlights|capabilities|what it does|architecture/i.test(normalizedHeading)
    ) {
      continue;
    }
    const collectedLines = [...sec.lines];
    for (let j = i + 1; j < sections.length; j += 1) {
      if (sections[j].level <= sec.level) break;
      collectedLines.push(...sections[j].lines);
    }
    const bullets = extractBulletsFromLines(collectedLines);
    if (bullets.length > bestBullets.length) {
      bestBullets = bullets;
    }
    if (bestBullets.length >= MAX_FEATURES) return bestBullets.slice(0, MAX_FEATURES);
  }
  if (bestBullets.length > 0) return bestBullets;

  const leadingBullets = extractBulletsFromLines(lines);
  if (leadingBullets.length > 0) return leadingBullets;

  const prose = lines
    .filter((l) => l.trim() && !l.trim().startsWith("#") && !l.trim().startsWith(">") && !l.trim().startsWith("|"))
    .map(cleanLine)
    .filter((l) => l.length > 25 && !/^[-*_]{3,}$/.test(l))
    .join(" ");
  if (!prose) return [];
  const sentences = prose.match(/[^.!?]+[.!?]/g) || [prose];
  return sentences
    .slice(0, 2)
    .map((s) => escapeText(trimAtWord(s)))
    .filter(Boolean);
}

function nonEmptyString(customVal, fallbackVal) {
  return typeof customVal === "string" && customVal.trim() !== ""
    ? customVal.trim()
    : fallbackVal || "";
}

function nonEmptyArray(customArr, fallbackArr) {
  return Array.isArray(customArr) && customArr.length > 0
    ? customArr
    : Array.isArray(fallbackArr)
      ? fallbackArr
      : [];
}

function mergeProjects(customList, publicRepos) {
  const merged = [];
  const matchedRepoNames = new Set();

  for (const entry of customList) {
    const targetRepoKey = normalizeKey(entry.repoName);
    const targetTitleKey = normalizeKey(entry.title);
    const repo = publicRepos.find((r) => {
      const rKey = normalizeKey(r.name);
      return (targetRepoKey && rKey === targetRepoKey) || (targetTitleKey && rKey === targetTitleKey);
    });
    if (repo) {
      matchedRepoNames.add(repo.name.toLowerCase());
    }
    const repoTopics = repo && Array.isArray(repo.topics) ? repo.topics : [];
    const repoFeatures = repo ? repo.extractedFeatures || [] : [];

    merged.push({
      id: slugId(entry.id || entry.title || entry.repoName),
      title: nonEmptyString(entry.title, repo?.name || "Untitled Project"),
      repoName: nonEmptyString(entry.repoName, repo?.name || ""),
      repoUrl: nonEmptyString(entry.repoUrl, repo?.html_url || ""),
      liveUrl: nonEmptyString(entry.liveUrl, repo?.homepage || ""),
      status: nonEmptyString(
        entry.status,
        repo?.archived ? "Archived" : nonEmptyString(entry.liveUrl, repo?.homepage) ? "Live" : "Active"
      ),
      group: nonEmptyString(entry.group, repo?.archived ? "past" : "current"),
      description: nonEmptyString(entry.description, repo?.description || ""),
      language: repo?.language || "",
      topics: nonEmptyArray(entry.topics, repoTopics),
      features: nonEmptyArray(entry.features, repoFeatures),
      pushedAt: repo?.pushed_at || "",
      archived: Boolean(repo?.archived),
      isCustom: true,
    });
  }

  const cutoffMs = Date.now() - ACTIVE_WINDOW_DAYS * 24 * 60 * 60 * 1000;
  for (const repo of publicRepos) {
    if (matchedRepoNames.has(repo.name.toLowerCase())) continue;
    const pushedMs = repo.pushed_at ? Date.parse(repo.pushed_at) : 0;
    const isActive = !repo.archived && pushedMs >= cutoffMs;
    merged.push({
      id: slugId(repo.name),
      title: repo.name,
      repoName: repo.name,
      repoUrl: repo.html_url || "",
      liveUrl: repo.homepage || "",
      status: repo.archived ? "Archived" : repo.homepage ? "Live" : isActive ? "Active" : "Maintained",
      group: isActive ? "current" : "past",
      description: repo.description || "",
      language: repo.language || "",
      topics: Array.isArray(repo.topics) ? repo.topics : [],
      features: repo.extractedFeatures || [],
      pushedAt: repo.pushed_at || "",
      archived: Boolean(repo.archived),
      isCustom: false,
    });
  }

  return merged;
}

function collectTags(project, limit = 4) {
  const seen = new Set();
  const tags = [];
  const push = (val) => {
    const clean = String(val || "").trim().toLowerCase();
    if (!clean || seen.has(clean)) return;
    seen.add(clean);
    tags.push(clean);
  };
  if (project.language) push(project.language);
  for (const t of project.topics || []) push(t);
  return tags.slice(0, limit);
}

function renderCardSvg(project) {
  const width = 860;
  const height = 132;
  const isLive = project.status.toLowerCase() === "live";
  const statusColor = isLive ? "#3fb950" : "#58a6ff";
  const statusLabel = isLive ? "Live" : escapeXml(project.status || "Active");

  // Status dot gently breathes only for Live deployments.
  const dotAnim = isLive
    ? `<animate attributeName="opacity" values="0.65;1;0.65" dur="4.2s" repeatCount="indefinite" />`
    : "";

  const tags = collectTags(project, 4);
  let cursorX = width - 24;
  const tagNodes = [];
  for (let i = tags.length - 1; i >= 0; i -= 1) {
    const label = tags[i];
    const pillW = Math.round(label.length * 6.9 + 18);
    cursorX -= pillW;
    tagNodes.unshift(
      `<rect x="${cursorX}" y="19" width="${pillW}" height="22" rx="4" fill="#0d0f12" stroke="#23262e" stroke-width="1" />`,
      `<text x="${cursorX + pillW / 2}" y="33.5" text-anchor="middle" fill="#8b949e" font-family="${MONO_FONT}" font-size="10.8">${escapeXml(label)}</text>`
    );
    cursorX -= 7;
  }

  const titleX = 24;
  const titleText = escapeXml(trimAtWord(project.title, 34));
  // Place status indicator right after title using conservative width estimate.
  const statusX = Math.min(cursorX - 88, titleX + Math.round(project.title.length * 9.8) + 18);

  const summaryRaw = project.description || "Repository details sync from GitHub.";
  const summaryText = escapeXml(trimAtWord(summaryRaw, 108));

  const updatedText = project.pushedAt ? `Updated ${project.pushedAt.slice(0, 10)}` : "Active project";
  const actionLabel = project.liveUrl ? "Live demo ↗" : project.repoUrl ? "Source ↗" : "";
  const actionColor = project.liveUrl ? "#58a6ff" : "#8b949e";

  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${width} ${height}" width="${width}" height="${height}" role="img" aria-label="${escapeXml(project.title)}">
  <title>${escapeXml(project.title)}</title>
  <rect x="0.5" y="0.5" width="${width - 1}" height="${height - 1}" rx="6" fill="#111317" stroke="#23262e" stroke-width="1" />

  <!-- Top row: title, quiet status, and up to 4 monospace tags -->
  <text x="${titleX}" y="35.5" fill="#e6edf3" font-family="${SANS_FONT}" font-size="17" font-weight="600" letter-spacing="-0.2">${titleText}</text>
  <g transform="translate(${statusX}, 25)">
    <circle cx="4" cy="5" r="3.2" fill="${statusColor}">${dotAnim}</circle>
    <text x="13" y="8.8" fill="${statusColor}" font-family="${MONO_FONT}" font-size="11">${statusLabel}</text>
  </g>
  ${tagNodes.join("\n  ")}

  <!-- Middle row: concise summary -->
  <text x="24" y="68" fill="#8b949e" font-family="${SANS_FONT}" font-size="13.5">${summaryText}</text>

  <!-- Bottom row: hairline divider and quiet metadata -->
  <line x1="24" y1="90" x2="${width - 24}" y2="90" stroke="#23262e" stroke-width="1" />
  <text x="24" y="112" fill="#6e7681" font-family="${MONO_FONT}" font-size="11">${escapeXml(updatedText)}</text>
  ${actionLabel ? `<text x="${width - 24}" y="112" text-anchor="end" fill="${actionColor}" font-family="${MONO_FONT}" font-size="11">${escapeXml(actionLabel)}</text>` : ""}
</svg>
`;
}

async function syncProjectCards(activeProjects) {
  await mkdir(CARDS_DIR, { recursive: true });
  const keepFiles = new Set();

  for (const project of activeProjects) {
    const filename = `card-${project.id}.svg`;
    keepFiles.add(filename);
    const cardPath = path.join(CARDS_DIR, filename);
    const svg = renderCardSvg(project);
    let existing = "";
    try {
      existing = await readFile(cardPath, "utf8");
    } catch {
      existing = "";
    }
    if (existing !== svg) {
      await writeFile(cardPath, svg, "utf8");
    }
  }

  const entries = await readdir(CARDS_DIR);
  for (const name of entries) {
    if (name.startsWith("card-") && name.endsWith(".svg") && !keepFiles.has(name)) {
      await unlink(path.join(CARDS_DIR, name));
    }
  }
}

function formatMetaRow(project) {
  const links = [];
  if (project.liveUrl) links.push(`[Live Demo](${project.liveUrl})`);
  if (project.repoUrl) links.push(`[Repository](${project.repoUrl})`);
  return links.join(" · ");
}

function renderCurrentWork(projects) {
  const sorted = [...projects].sort((a, b) => {
    const rankA = a.isCustom ? 0 : a.liveUrl ? 1 : 2;
    const rankB = b.isCustom ? 0 : b.liveUrl ? 1 : 2;
    if (rankA !== rankB) return rankA - rankB;
    return Date.parse(b.pushedAt || 0) - Date.parse(a.pushedAt || 0);
  });

  if (sorted.length === 0) {
    return "_No active public projects detected yet._";
  }

  return sorted
    .map((project) => {
      const targetUrl = project.liveUrl || project.repoUrl;
      const imgTag = `<img src="./assets/cards/card-${project.id}.svg" alt="${escapeXml(project.title)}" width="100%" />`;
      const cardBlock = targetUrl ? `<a href="${targetUrl}">${imgTag}</a>` : imgTag;
      const meta = formatMetaRow(project);

      const lines = [cardBlock];
      if (meta) lines.push("", meta);
      lines.push("", "<details open>", "<summary>Key Features & Highlights</summary>", "");
      if (project.features.length > 0) {
        for (const feat of project.features) {
          lines.push(`- ${feat}`);
        }
      } else {
        lines.push("- Highlights will populate automatically once a public README lists key features.");
      }
      lines.push("", "</details>");
      return lines.join("\n");
    })
    .join("\n\n");
}

function renderPastWork(projects) {
  if (projects.length === 0) {
    return "All public repositories are currently active above.";
  }

  const sorted = [...projects].sort(
    (a, b) => Date.parse(b.pushedAt || 0) - Date.parse(a.pushedAt || 0)
  );

  return sorted
    .map((project) => {
      const dateLabel = project.pushedAt ? project.pushedAt.slice(0, 10) : "n/a";
      const metaParts = [];
      const links = formatMetaRow(project);
      if (links) metaParts.push(links);
      const tags = collectTags(project, 4).map((t) => `\`${escapeText(t)}\``).join(" · ");
      if (tags) metaParts.push(tags);

      const lines = [
        "<details>",
        `<summary><strong>${escapeText(project.title)}</strong> · updated ${dateLabel}</summary>`,
        "",
      ];
      if (metaParts.length) lines.push(metaParts.join(" — "));
      if (project.description) lines.push("", escapeText(project.description));
      if (project.features.length > 0) {
        lines.push("");
        for (const feat of project.features) {
          lines.push(`- ${feat}`);
        }
      }
      lines.push("", "</details>");
      return lines.join("\n");
    })
    .join("\n\n");
}

function renderTopics(projects) {
  const counts = new Map();
  for (const project of projects) {
    const items = [];
    if (project.language) items.push(project.language);
    if (Array.isArray(project.topics)) items.push(...project.topics);
    for (const raw of items) {
      const key = String(raw || "").trim().toLowerCase();
      if (!key) continue;
      counts.set(key, (counts.get(key) || 0) + 1);
    }
  }
  const sorted = [...counts.entries()].sort((a, b) => {
    if (b[1] !== a[1]) return b[1] - a[1];
    return a[0].localeCompare(b[0]);
  });
  if (sorted.length === 0) {
    return "`systems` · `web-apps` · `local-first` · `byok`";
  }
  return sorted.map(([tag]) => `\`${escapeText(tag)}\``).join(" · ");
}

function replaceBetweenMarkers(content, startMarker, endMarker, replacement) {
  const startIdx = content.indexOf(startMarker);
  const endIdx = content.indexOf(endMarker);
  if (startIdx === -1 || endIdx === -1 || endIdx < startIdx) {
    throw new Error(`Missing or invalid marker pair: ${startMarker} / ${endMarker}`);
  }
  const before = content.slice(0, startIdx + startMarker.length);
  const after = content.slice(endIdx);
  return `${before}\n${replacement}\n${after}`;
}

async function main() {
  const readme = await readFile(README_PATH, "utf8");
  for (const [start, end] of REQUIRED_MARKERS) {
    const s = readme.indexOf(start);
    const e = readme.indexOf(end);
    if (s === -1 || e === -1 || e < s) {
      console.error(`Error: required marker pair missing or out of order: ${start} ... ${end}`);
      process.exit(1);
    }
  }

  const customData = JSON.parse(await readFile(CUSTOM_PATH, "utf8"));
  const customProjects = Array.isArray(customData.projects) ? customData.projects : [];

  let publicRepos;
  try {
    publicRepos = await fetchAllPublicRepos();
  } catch (err) {
    console.warn(`Warning: unable to fetch public repos (${err.message}). Leaving README.md unchanged.`);
    return;
  }

  for (const repo of publicRepos) {
    try {
      const rawReadme = await fetchRawReadme(repo.name);
      repo.extractedFeatures = extractFeatures(rawReadme);
    } catch {
      repo.extractedFeatures = [];
    }
  }

  const merged = mergeProjects(customProjects, publicRepos);
  const current = merged.filter((p) => p.group === "current");
  const past = merged.filter((p) => p.group === "past");

  await syncProjectCards(current);

  const syncDate = new Date().toISOString().slice(0, 10);
  let updated = readme;
  updated = replaceBetweenMarkers(
    updated,
    "<!-- AUTO-CURRENT-WORK:START -->",
    "<!-- AUTO-CURRENT-WORK:END -->",
    renderCurrentWork(current)
  );
  updated = replaceBetweenMarkers(
    updated,
    "<!-- AUTO-TOPICS:START -->",
    "<!-- AUTO-TOPICS:END -->",
    renderTopics(merged)
  );
  updated = replaceBetweenMarkers(
    updated,
    "<!-- AUTO-PAST-WORK:START -->",
    "<!-- AUTO-PAST-WORK:END -->",
    renderPastWork(past)
  );
  updated = replaceBetweenMarkers(
    updated,
    "<!-- AUTO-SYNC-TIME:START -->",
    "<!-- AUTO-SYNC-TIME:END -->",
    `Last synced: ${syncDate} UTC`
  );

  if (updated !== readme) {
    await writeFile(README_PATH, updated, "utf8");
    console.log(`Updated README.md and ${current.length} card SVG(s) (${publicRepos.length} public repo(s), ${past.length} past).`);
  } else {
    console.log(`README.md is already up to date (${current.length} card SVG(s) checked).`);
  }
}

main().catch((err) => {
  console.error(`Fatal error: ${err.message}`);
  process.exit(1);
});
