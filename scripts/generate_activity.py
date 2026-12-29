"""Generate ./assets/activity-overview.svg from real GitHub GraphQL contribution data.

Pure Python stdlib. Prefers PROFILE_TOKEN (includes private contributions when configured)
and falls back to GITHUB_TOKEN (public contributions). On any API/network error, leaves
any existing SVG untouched and exits 0.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from pathlib import Path
from xml.sax.saxutils import escape

GITHUB_USER = "mhkh361"
ROOT = Path(__file__).resolve().parent.parent
OUT_PATH = ROOT / "assets" / "activity-overview.svg"

SURFACE = "#111317"
BORDER = "#23262e"
BORDER_SUBTLE = "#30363d"
TEXT_PRIMARY = "#e6edf3"
TEXT_MUTED = "#8b949e"
TEXT_QUIET = "#6e7681"
BAR_EMPTY = "#1c2026"
ACCENT = "#58a6ff"
GREEN = "#3fb950"

LANG_COLORS = [ACCENT, GREEN, TEXT_MUTED, TEXT_QUIET]

MONO_FONT = "'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"
SANS_FONT = "'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
          }
        }
      }
    }
    repositories(first: 100, privacy: PUBLIC, isFork: false, ownerAffiliations: OWNER) {
      totalCount
      nodes {
        name
        languages(first: 5, orderBy: {field: SIZE, direction: DESC}) {
          edges {
            size
            node { name }
          }
        }
      }
    }
  }
}
"""


def _fetch_graphql(token: str) -> dict:
    payload = json.dumps({"query": QUERY, "variables": {"login": GITHUB_USER}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "Content-Type": "application/json",
            "User-Agent": "mhkh361-profile-activity",
        },
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if data.get("errors"):
        raise RuntimeError(f"GraphQL errors: {data['errors']}")
    user = (data.get("data") or {}).get("user")
    if not user:
        raise RuntimeError("GraphQL response missing user payload.")
    return user


def _compute_metrics(user: dict) -> dict:
    cal = user["contributionsCollection"]["contributionCalendar"]
    total_contribs = int(cal["totalContributions"])
    weeks = cal.get("weeks") or []

    days = []
    weekly_totals: list[int] = []
    for w in weeks:
        w_sum = 0
        for d in w.get("contributionDays") or []:
            c = int(d["contributionCount"])
            days.append(c)
            w_sum += c
        weekly_totals.append(w_sum)

    active_days = sum(1 for c in days if c > 0)
    longest_streak = 0
    current_run = 0
    for c in days:
        if c > 0:
            current_run += 1
            if current_run > longest_streak:
                longest_streak = current_run
        else:
            current_run = 0

    repos = user["repositories"]
    nodes = repos.get("nodes") or []
    # Exclude profile repository itself from language share so bars reflect project code.
    lang_bytes: dict[str, int] = {}
    project_repo_count = 0
    for node in nodes:
        name = str(node.get("name") or "")
        if name.lower() == GITHUB_USER.lower():
            continue
        project_repo_count += 1
        for edge in (node.get("languages") or {}).get("edges") or []:
            lang = str((edge.get("node") or {}).get("name") or "")
            size = int(edge.get("size") or 0)
            if lang and size > 0:
                lang_bytes[lang] = lang_bytes.get(lang, 0) + size

    # Show real total non-fork public repository count from GitHub.
    public_repos = int(repos.get("totalCount", project_repo_count))

    top_langs = sorted(lang_bytes.items(), key=lambda kv: (-kv[1], kv[0]))[:4]
    total_bytes = sum(v for _, v in top_langs) or 1
    languages = [
        (name, round((size / total_bytes) * 100.0, 1))
        for name, size in top_langs
    ]

    last_16_weeks = weekly_totals[-16:]
    if len(last_16_weeks) < 16:
        last_16_weeks = [0] * (16 - len(last_16_weeks)) + last_16_weeks

    return {
        "total_contributions": total_contribs,
        "active_days": active_days,
        "longest_streak": longest_streak,
        "public_repos": public_repos,
        "languages": languages,
        "last_16_weeks": last_16_weeks,
    }


def _render_svg(metrics: dict, contrib_label: str) -> str:
    w, h = 860, 186
    cols = [
        (contrib_label, f"{metrics['total_contributions']:,}"),
        ("Active days", str(metrics["active_days"])),
        ("Longest streak", f"{metrics['longest_streak']}d"),
        ("Public repos", str(metrics["public_repos"])),
    ]

    col_w = w / 4.0
    metric_nodes: list[str] = []
    for idx, (label, val) in enumerate(cols):
        x0 = idx * col_w
        if idx > 0:
            metric_nodes.append(
                f'<line x1="{x0:.1f}" y1="16" x2="{x0:.1f}" y2="66" stroke="{BORDER}" stroke-width="1" />'
            )
        metric_nodes.append(
            f'<text x="{x0 + 24:.1f}" y="41" fill="{TEXT_PRIMARY}" font-family="{MONO_FONT}" '
            f'font-size="22" font-weight="600">{escape(val)}</text>'
        )
        metric_nodes.append(
            f'<text x="{x0 + 24:.1f}" y="61" fill="{TEXT_QUIET}" font-family="{SANS_FONT}" '
            f'font-size="11.5">{escape(label)}</text>'
        )

    # Bottom-left: stacked horizontal language share bar + clean 2-col legend.
    bar_x, bar_y, bar_w, bar_h = 24.0, 114.0, 380.0, 8.0
    lang_segs: list[str] = []
    legend_nodes: list[str] = []
    langs = metrics["languages"]
    if langs:
        cur_x = bar_x
        total_pct = sum(p for _, p in langs) or 100.0
        for i, (name, pct) in enumerate(langs):
            color = LANG_COLORS[i % len(LANG_COLORS)]
            seg_w = (bar_w * (pct / total_pct)) if i < len(langs) - 1 else (bar_x + bar_w - cur_x)
            if seg_w > 0.5:
                lang_segs.append(
                    f'<rect x="{cur_x:.1f}" y="{bar_y:.1f}" width="{seg_w:.1f}" height="{bar_h:.1f}" fill="{color}" />'
                )
            cur_x += seg_w

            lx = 24.0 + (i % 2) * 194.0
            ly = 144.0 + (i // 2) * 20.0
            legend_nodes.append(
                f'<circle cx="{lx + 4:.1f}" cy="{ly - 3.5:.1f}" r="3.2" fill="{color}" />'
                f'<text x="{lx + 14:.1f}" y="{ly:.1f}" fill="{TEXT_MUTED}" font-family="{SANS_FONT}" font-size="11.5">{escape(name)}</text>'
                f'<text x="{lx + 174:.1f}" y="{ly:.1f}" text-anchor="end" fill="{TEXT_QUIET}" font-family="{MONO_FONT}" font-size="11">{pct:.1f}%</text>'
            )
    else:
        lang_segs.append(
            f'<rect x="{bar_x:.1f}" y="{bar_y:.1f}" width="{bar_w:.1f}" height="{bar_h:.1f}" fill="{BAR_EMPTY}" />'
        )
        legend_nodes.append(
            f'<text x="24" y="148" fill="{TEXT_QUIET}" font-family="{SANS_FONT}" font-size="11.5">No language bytes reported yet.</text>'
        )

    # Bottom-right: 16-week contribution mini bar sparkline.
    weeks = metrics["last_16_weeks"]
    peak = max(weeks) if weeks else 0
    sp_x, sp_bottom, sp_max_h = 456.0, 162.0, 44.0
    slot_w = 380.0 / 16.0
    bar_bw = 16.0
    spark_nodes: list[str] = []
    for i, count in enumerate(weeks):
        is_current = i == 15
        if count <= 0 or peak == 0:
            bh = 3.0
            fill = GREEN if is_current else BAR_EMPTY
        else:
            bh = max(5.0, (count / peak) * sp_max_h)
            if is_current:
                fill = GREEN
            elif count == peak:
                fill = ACCENT
            else:
                fill = BORDER_SUBTLE
        bx = sp_x + i * slot_w + (slot_w - bar_bw) / 2.0
        by = sp_bottom - bh
        anim = (
            '<animate attributeName="opacity" values="0.72;1;0.72" dur="4.2s" repeatCount="indefinite" />'
            if is_current
            else ""
        )
        spark_nodes.append(
            f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bar_bw:.1f}" height="{bh:.1f}" rx="2" fill="{fill}">'
            f"<title>{escape(str(count))} contributions</title>{anim}</rect>"
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="Activity overview">
  <title>Activity overview</title>
  <defs>
    <clipPath id="langBarClip">
      <rect x="{bar_x:.1f}" y="{bar_y:.1f}" width="{bar_w:.1f}" height="{bar_h:.1f}" rx="4" />
    </clipPath>
  </defs>

  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="6" fill="{SURFACE}" stroke="{BORDER}" stroke-width="1" />

  <!-- Single connected metric strip -->
  {"".join(metric_nodes)}

  <line x1="24" y1="82" x2="{w - 24}" y2="82" stroke="{BORDER}" stroke-width="1" />
  <line x1="430" y1="98" x2="430" y2="168" stroke="{BORDER}" stroke-width="1" />

  <!-- Left: language share -->
  <text x="24" y="103" fill="{TEXT_QUIET}" font-family="{SANS_FONT}" font-size="11">Language share (public repos)</text>
  <g clip-path="url(#langBarClip)">
    {"".join(lang_segs)}
  </g>
  {"".join(legend_nodes)}

  <!-- Right: 16-week contribution sparkline -->
  <text x="456" y="103" fill="{TEXT_QUIET}" font-family="{SANS_FONT}" font-size="11">Last 16 weeks</text>
  {"".join(spark_nodes)}
</svg>
"""


def main() -> None:
    profile_token = os.environ.get("PROFILE_TOKEN", "").strip()
    github_token = os.environ.get("GITHUB_TOKEN", "").strip()
    token = profile_token or github_token
    if not token:
        print("Warning: neither PROFILE_TOKEN nor GITHUB_TOKEN is set; leaving activity-overview.svg unchanged.")
        return

    contrib_label = "Total contributions (12 mo)" if profile_token else "Public contributions (12 mo)"
    try:
        user = _fetch_graphql(token)
        metrics = _compute_metrics(user)
    except (urllib.error.URLError, RuntimeError, KeyError, ValueError) as err:
        print(f"Warning: unable to fetch GraphQL activity ({err}); leaving activity-overview.svg unchanged.")
        return

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    svg = _render_svg(metrics, contrib_label)
    OUT_PATH.write_text(svg, encoding="utf-8")
    print(
        f"Generated {OUT_PATH} ({OUT_PATH.stat().st_size} bytes) — "
        f"{contrib_label}={metrics['total_contributions']}, "
        f"active_days={metrics['active_days']}, "
        f"longest_streak={metrics['longest_streak']}d, "
        f"public_repos={metrics['public_repos']}, "
        f"languages={metrics['languages']}"
    )


if __name__ == "__main__":
    main()
