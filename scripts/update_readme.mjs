import { readFile, writeFile } from "node:fs/promises";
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

const REQUIRED_MARKERS = [
  ["<!-- AUTO-CURRENT-WORK:START -->", "<!-- AUTO-CURRENT-WORK:END -->"],
  ["<!-- AUTO-TOPICS:START -->", "<!-- AUTO-TOPICS:END -->"],
  ["<!-- AUTO-PAST-WORK:START -->", "<!-- AUTO-PAST-WORK:END -->"],
  ["<!-- AUTO-SYNC-TIME:START -->", "<!-- AUTO-SYNC-TIME:END -->"],
];

const FEATURE_HEADING_RE =
  /^(?:key\s+)?features?$|^core\s+features?$|^highlights?$|^core\s+highlights\b|^capabilities$|^what\s+it\s+does$|^architecture$/i;

function normalizeKey(value) {
  return String(value || "")
    .toLowerCase()
    .replace(/[^a-z0-9]/g, "");
}

function escapeText(value) {
  return String(value || "")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll("|", "\\|");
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
  if (res.status === 404) return "";
  if (!res.ok) return "";
  const text = await res.text();
  return text || "";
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
  const stripped = String(text || "")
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
  return stripped;
}

function trimAtWord(text, maxLen = MAX_FEATURE_LEN) {
  const clean = text.trim();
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

  // Prefer the best matching feature/highlights heading; include child subheadings.
  let bestBullets = [];
  for (let i = 0; i < sections.length; i += 1) {
    const sec = sections[i];
    if (!sec.heading) continue;
    const normalizedHeading = sec.heading.replace(/&/g, "and").trim();
    if (!FEATURE_HEADING_RE.test(sec.heading) && !/features|highlights|capabilities|what it does|architecture/i.test(normalizedHeading)) {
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

  // Fallback 1: leading bullets anywhere in the README.
  const leadingBullets = extractBulletsFromLines(lines);
  if (leadingBullets.length > 0) return leadingBullets;

  // Fallback 2: first 1-2 declarative sentences.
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
      id: entry.id || normalizeKey(entry.title || entry.repoName),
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
      id: normalizeKey(repo.name),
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

function formatMetaRow(project) {
  const links = [];
  if (project.repoUrl) links.push(`[Repository](${project.repoUrl})`);
  if (project.liveUrl) links.push(`[Live Demo](${project.liveUrl})`);

  const tags = [];
  if (project.language) tags.push(`\`${escapeText(project.language.toLowerCase())}\``);
  for (const topic of project.topics) {
    const clean = String(topic || "").trim().toLowerCase();
    if (clean && !tags.includes(`\`${escapeText(clean)}\``)) {
      tags.push(`\`${escapeText(clean)}\``);
    }
  }

  const parts = [];
  if (project.status) parts.push(`**${escapeText(project.status)}**`);
  if (links.length) parts.push(links.join(" · "));
  if (tags.length) parts.push(tags.join(" · "));
  return parts.join(" — ");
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
      const lines = [`### ${escapeText(project.title)}`, formatMetaRow(project)];
      if (project.description) {
        lines.push("", escapeText(project.description));
      }
      lines.push("", "<details open>", "<summary>Key Features & Highlights</summary>", "");
      if (project.features.length > 0) {
        for (const feat of project.features) {
          lines.push(`- ${feat}`);
        }
      } else {
        lines.push("- Feature summary will populate automatically once a public README defines highlights.");
      }
      lines.push("", "</details>");
      return lines.join("\n");
    })
    .join("\n\n---\n\n");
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
      const summaryParts = [escapeText(project.title), `updated ${dateLabel}`];
      const meta = formatMetaRow(project);
      const lines = [
        "<details>",
        `<summary><strong>${summaryParts[0]}</strong> · ${summaryParts[1]}</summary>`,
        "",
        meta,
      ];
      if (project.description) {
        lines.push("", escapeText(project.description));
      }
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
    return "`systems` · `web-architecture` · `local-first` · `byok`";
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
    console.log(`Updated README.md (${publicRepos.length} public repo(s), ${current.length} current, ${past.length} past).`);
  } else {
    console.log("README.md is already up to date.");
  }
}

main().catch((err) => {
  console.error(`Fatal error: ${err.message}`);
  process.exit(1);
});
