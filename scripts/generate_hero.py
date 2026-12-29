"""Generate ./assets/profile-hero.svg (quiet editorial Matte Carbon + dot-matrix portrait).

Mode 2 (auto when ./assets/source-face.{jpg,jpeg,png} exists and Pillow + NumPy
are installed): renders a halftone portrait on a dark canvas, saves standalone
./assets/face-dots.svg, and embeds it inside ./assets/profile-hero.svg.
Mode 1 (fallback): restrained rotating wireframe diamond mark with zero HUD labels.
"""

from __future__ import annotations

import math
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT / "assets"
HERO_PATH = ASSETS_DIR / "profile-hero.svg"
FACE_DOTS_PATH = ASSETS_DIR / "face-dots.svg"

CANVAS = "#0b0c0e"
SURFACE = "#111317"
BORDER = "#23262e"
BORDER_SUBTLE = "#30363d"
TEXT_PRIMARY = "#e6edf3"
TEXT_MUTED = "#8b949e"
TEXT_QUIET = "#6e7681"
ACCENT = "#58a6ff"
GREEN = "#3fb950"

# Restrained editorial halftone tones (neutral print grays + rare blue contour ink)
DOT_SHADOW = "#484f58"
DOT_MID = "#8b949e"
DOT_SOFT = "#b1bac4"
DOT_LIGHT = "#d0d7de"

WIDTH = 920
HEIGHT = 300
PORTRAIT_CX = 724.0
PORTRAIT_CY = 150.0
RING_R = 118.0

MONO_FONT = "'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"
SANS_FONT = "'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"


def _find_source_face() -> Path | None:
    for ext in ("jpg", "jpeg", "png", "JPG", "JPEG", "PNG"):
        candidate = ASSETS_DIR / f"source-face.{ext}"
        if candidate.is_file():
            return candidate
    return None


def _build_corner_ticks(cx: float, cy: float, half: float = 128.0, size: float = 6.0) -> str:
    x1, y1 = cx - half, cy - half
    x2, y2 = cx + half, cy + half
    return "\n    ".join([
        f'<path d="M {x1:.1f} {y1 + size:.1f} L {x1:.1f} {y1:.1f} L {x1 + size:.1f} {y1:.1f}" fill="none" stroke="{BORDER}" stroke-width="1" />',
        f'<path d="M {x2 - size:.1f} {y1:.1f} L {x2:.1f} {y1:.1f} L {x2:.1f} {y1 + size:.1f}" fill="none" stroke="{BORDER}" stroke-width="1" />',
        f'<path d="M {x1:.1f} {y2 - size:.1f} L {x1:.1f} {y2:.1f} L {x1 + size:.1f} {y2:.1f}" fill="none" stroke="{BORDER}" stroke-width="1" />',
        f'<path d="M {x2 - size:.1f} {y2:.1f} L {x2:.1f} {y2:.1f} L {x2:.1f} {y2 - size:.1f}" fill="none" stroke="{BORDER}" stroke-width="1" />',
    ])


def _build_ambient_dots(cx: float, cy: float) -> str:
    specs = [
        (-124, -68, 1.2, 0.18, 0.55, 5.2, 0.0, TEXT_QUIET),
        (122, -74, 1.1, 0.15, 0.48, 6.0, 1.4, TEXT_MUTED),
        (-130, 56, 1.1, 0.16, 0.46, 5.6, 2.2, TEXT_QUIET),
        (128, 62, 1.3, 0.20, 0.58, 4.8, 0.8, ACCENT),
        (46, -124, 1.0, 0.14, 0.42, 6.4, 1.9, TEXT_MUTED),
    ]
    out: list[str] = []
    for dx, dy, r, o_min, o_max, dur, begin, color in specs:
        out.append(
            f'<circle cx="{cx + dx:.1f}" cy="{cy + dy:.1f}" r="{r:.1f}" fill="{color}" opacity="{o_min:.2f}">'
            f'<animate attributeName="opacity" values="{o_min:.2f};{o_max:.2f};{o_min:.2f}" '
            f'dur="{dur:.1f}s" begin="{begin:.1f}s" repeatCount="indefinite" />'
            f"</circle>"
        )
    return "\n    ".join(out)


def _build_orbital_ring(cx: float, cy: float, r: float = RING_R) -> str:
    # Faint blue arc spanning ~38 degrees along top-right circumference.
    a0, a1 = math.radians(-62), math.radians(-24)
    sx, sy = cx + r * math.cos(a0), cy + r * math.sin(a0)
    ex, ey = cx + r * math.cos(a1), cy + r * math.sin(a1)
    return f"""<g>
      <circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="none" stroke="{BORDER_SUBTLE}" stroke-width="0.9" stroke-dasharray="4 7" />
      <path d="M {sx:.1f} {sy:.1f} A {r:.1f} {r:.1f} 0 0 1 {ex:.1f} {ey:.1f}" fill="none" stroke="{ACCENT}" stroke-width="1.2" stroke-opacity="0.55" stroke-linecap="round" />
      <animateTransform attributeName="transform" type="rotate" from="0 {cx:.1f} {cy:.1f}" to="360 {cx:.1f} {cy:.1f}" dur="32s" repeatCount="indefinite" />
    </g>"""


def _build_fallback_mark(cx: float, cy: float) -> str:
    verts = [
        (0.0, -1.25, 0.0),
        (0.0, 1.25, 0.0),
        (1.0, 0.0, 0.0),
        (0.0, 0.0, 1.0),
        (-1.0, 0.0, 0.0),
        (0.0, 0.0, -1.0),
    ]
    edges = [
        (0, 2), (0, 3), (0, 4), (0, 5),
        (1, 2), (1, 3), (1, 4), (1, 5),
        (2, 3), (3, 4), (4, 5), (5, 2),
    ]
    rad_y, rad_x = math.radians(30.0), math.radians(22.0)
    cy_r, sy_r = math.cos(rad_y), math.sin(rad_y)
    cx_r, sx_r = math.cos(rad_x), math.sin(rad_x)
    pts: list[tuple[float, float, float]] = []
    for x, y, z in verts:
        x1 = x * cy_r + z * sy_r
        z1 = -x * sy_r + z * cy_r
        y2 = y * cx_r - z1 * sx_r
        z2 = y * sx_r + z1 * cx_r
        persp = 3.8 / (3.8 - z2)
        pts.append((x1 * 48.0 * persp, y2 * 48.0 * persp, z2))

    lines: list[str] = []
    for a, b in edges:
        x1, y1, z1 = pts[a]
        x2, y2, z2 = pts[b]
        color = TEXT_MUTED if (z1 + z2) >= 0 else BORDER_SUBTLE
        if a == 0 and b in (2, 3):
            color = ACCENT
        op = "0.85" if (z1 + z2) >= 0 else "0.45"
        lines.append(
            f'<line x1="{cx + x1:.1f}" y1="{cy + y1:.1f}" x2="{cx + x2:.1f}" y2="{cy + y2:.1f}" '
            f'stroke="{color}" stroke-width="1.15" stroke-opacity="{op}" />'
        )
    return (
        f'<g>\n      {"".join(lines)}\n'
        f'      <animateTransform attributeName="transform" type="rotate" '
        f'from="0 {cx:.1f} {cy:.1f}" to="360 {cx:.1f} {cy:.1f}" dur="40s" repeatCount="indefinite" />\n'
        f'    </g>'
    )


def _group_circles(buckets: dict[str, list[str]], indent: str) -> str:
    parts: list[str] = []
    for color, items in buckets.items():
        if items:
            parts.append(f'{indent}<g fill="{color}">\n{indent}  {"".join(items)}\n{indent}</g>')
    return "\n".join(parts)


def _try_build_face_dots(source_path: Path) -> tuple[str, str, tuple[int, int]] | None:
    """Return (embedded_svg_group, standalone_svg_text, original_size)."""
    try:
        import numpy as np
        from PIL import Image, ImageEnhance, ImageOps
    except ImportError:
        return None

    raw = Image.open(source_path)
    orig_size = raw.size
    img = raw.convert("L")

    # Natural upper-right-biased square crop centers head, hair curls, face, and collar.
    w, h = img.size
    side = int(min(w, h) * 0.74)
    cx_px = int(w * 0.51)
    cy_px = int(h * 0.41)
    left = max(0, min(w - side, cx_px - side // 2))
    top = max(0, min(h - side, cy_px - side // 2))
    img = img.crop((left, top, left + side, top + side))

    # Mild sharpening preserves eyes, nose bridge, beard, and curls at halftone pitch.
    from PIL import ImageFilter
    img = ImageOps.autocontrast(img, cutoff=(0.5, 0.5))
    img = img.filter(ImageFilter.UnsharpMask(radius=2, percent=90, threshold=3))
    img = ImageEnhance.Contrast(img).enhance(1.06)

    cols, rows = 64, 64
    img = img.resize((cols, rows), Image.Resampling.LANCZOS)
    arr = np.asarray(img, dtype=np.float32) / 255.0

    # Compute local luminance gradient so sparse #58a6ff hits only crisp bright edges.
    gy, gx = np.gradient(arr)
    grad = np.hypot(gx, gy)
    grad_max = float(np.percentile(grad, 98)) or 1.0
    grad_norm = np.clip(grad / grad_max, 0.0, 1.0)

    # Gentle gamma keeps skin midtones dimensional without blowing cheeks to flat white.
    arr = np.power(np.clip(arr, 0.0, 1.0), 0.96)

    emb_half = 108.0
    emb_step = (emb_half * 2.0) / (cols - 1)
    emb_max_r = emb_step * 0.44

    st_size = 320.0
    st_pad = 22.0
    st_step = (st_size - 2.0 * st_pad) / (cols - 1)
    st_max_r = st_step * 0.44

    emb_buckets: dict[str, list[str]] = {
        DOT_SHADOW: [],
        DOT_MID: [],
        DOT_SOFT: [],
        DOT_LIGHT: [],
        ACCENT: [],
    }
    st_buckets: dict[str, list[str]] = {
        DOT_SHADOW: [],
        DOT_MID: [],
        DOT_SOFT: [],
        DOT_LIGHT: [],
        ACCENT: [],
    }

    for r in range(rows):
        ny = (r / (rows - 1)) * 2.0 - 1.0
        for c in range(cols):
            nx = (c / (cols - 1)) * 2.0 - 1.0
            dist = math.hypot(nx * 1.06, ny * 0.94)
            if dist > 0.98:
                continue

            lum = float(arr[r, c])
            # Soft radial vignette so portrait dissolves cleanly into #0b0c0e.
            edge_fade = 1.0 if dist <= 0.62 else max(0.0, (0.98 - dist) / 0.36)
            edge_fade = edge_fade * edge_fade * (3.0 - 2.0 * edge_fade)
            val = lum * edge_fade

            # Suppress dim ambient wall stripe on the left side while keeping hair/face detail.
            if nx < -0.36 and lum < 0.28:
                continue
            if val < 0.13:
                continue

            # Rare editorial blue accent strictly on crisp bright rim contours.
            edge_strength = float(grad_norm[r, c])
            is_rim_accent = lum > 0.72 and edge_strength > 0.80 and dist < 0.74
            if is_rim_accent:
                color = ACCENT
            elif val > 0.66:
                color = DOT_LIGHT
            elif val > 0.46:
                color = DOT_SOFT
            elif val > 0.27:
                color = DOT_MID
            else:
                color = DOT_SHADOW

            row_shift = 0.22 if (r % 2 == 1) else -0.22

            er = max(0.32, min(emb_max_r, (0.16 + val * 0.90) * emb_max_r))
            ex = PORTRAIT_CX - emb_half + (c + row_shift) * emb_step
            ey = PORTRAIT_CY - emb_half + r * emb_step
            emb_buckets[color].append(f'<circle cx="{ex:.1f}" cy="{ey:.1f}" r="{er:.2f}"/>')

            sr = max(0.40, min(st_max_r, (0.16 + val * 0.90) * st_max_r))
            sx = st_pad + (c + row_shift) * st_step
            sy = st_pad + r * st_step
            st_buckets[color].append(f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="{sr:.2f}"/>')

    embedded = f'<g id="portrait-halftone">\n{_group_circles(emb_buckets, "      ")}\n    </g>'
    standalone = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {int(st_size)} {int(st_size)}" '
        f'width="{int(st_size)}" height="{int(st_size)}" role="img" '
        f'aria-label="Mahamud Hasan Fahad halftone portrait">\n'
        f'  <rect width="{int(st_size)}" height="{int(st_size)}" rx="10" fill="{CANVAS}" stroke="{BORDER}" stroke-width="1" />\n'
        f'{_group_circles(st_buckets, "  ")}\n'
        f'</svg>\n'
    )
    return embedded, standalone, orig_size


def build_hero_svg(right_visual: str) -> str:
    handle = escape("fahad · kh · mhkh361 · Bangladesh")
    title = escape("Mahamud Hasan Fahad")
    subtitle = escape("Systems & AI Workspace Builder")
    status_label = escape("Building in public")

    phrases = [
        ("Modular web apps", "0s"),
        ("Local-first & Rust tooling", "4s"),
        ("Client-side AI workflows", "8s"),
    ]
    phrase_nodes = "\n    ".join(
        f'<text x="48" y="206" fill="{TEXT_MUTED}" font-family="{MONO_FONT}" font-size="12.5" opacity="0">'
        f"{escape(label)}"
        f'<animate attributeName="opacity" values="0;1;1;0;0" keyTimes="0;0.06;0.27;0.33;1" '
        f'dur="12s" begin="{begin}" repeatCount="indefinite" />'
        f"</text>"
        for label, begin in phrases
    )

    ticks = _build_corner_ticks(PORTRAIT_CX, PORTRAIT_CY)
    ring = _build_orbital_ring(PORTRAIT_CX, PORTRAIT_CY)
    ambient = _build_ambient_dots(PORTRAIT_CX, PORTRAIT_CY)

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" width="{WIDTH}" height="{HEIGHT}" role="img" aria-label="{title}">
  <title>{title}</title>
  <defs>
    <radialGradient id="portraitBackdrop" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{SURFACE}" stop-opacity="0.95" />
      <stop offset="78%" stop-color="{CANVAS}" stop-opacity="0.45" />
      <stop offset="100%" stop-color="{CANVAS}" stop-opacity="0" />
    </radialGradient>
  </defs>

  <rect x="0.5" y="0.5" width="{WIDTH - 1}" height="{HEIGHT - 1}" rx="10" fill="{CANVAS}" stroke="{BORDER}" stroke-width="1" />

  <!-- Left editorial identity panel -->
  <text x="48" y="76" fill="{TEXT_QUIET}" font-family="{MONO_FONT}" font-size="12.5" letter-spacing="0.4">{handle}</text>
  <text x="48" y="128" fill="{TEXT_PRIMARY}" font-family="{SANS_FONT}" font-size="38" font-weight="650" letter-spacing="-0.7">{title}</text>
  <text x="48" y="160" fill="{TEXT_MUTED}" font-family="{SANS_FONT}" font-size="16.5" font-weight="400">{subtitle}</text>

  <line x1="48" y1="181" x2="432" y2="181" stroke="{BORDER}" stroke-width="1" />

  {phrase_nodes}

  <g transform="translate(48, 240)">
    <circle cx="4" cy="-4" r="3.2" fill="{GREEN}" opacity="0.88">
      <animate attributeName="opacity" values="0.62;1;0.62" dur="4.5s" repeatCount="indefinite" />
    </circle>
    <text x="16" y="0" fill="{TEXT_QUIET}" font-family="{MONO_FONT}" font-size="12">{status_label}</text>
  </g>

  <!-- Subtle vertical divider -->
  <line x1="560" y1="42" x2="560" y2="{HEIGHT - 42}" stroke="{BORDER}" stroke-width="1" stroke-opacity="0.65" />

  <!-- Right portrait frame -->
  <circle cx="{PORTRAIT_CX:.1f}" cy="{PORTRAIT_CY:.1f}" r="118" fill="url(#portraitBackdrop)" />
  {ticks}
  {ambient}
  {ring}
  {right_visual}
</svg>
"""


def main() -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    source_face = _find_source_face()
    mode = "Mode 1 (Fallback geometric mark)"
    right_visual = _build_fallback_mark(PORTRAIT_CX, PORTRAIT_CY)

    if source_face is not None:
        result = _try_build_face_dots(source_face)
        if result is not None:
            right_visual, standalone_svg, orig_size = result
            FACE_DOTS_PATH.write_text(standalone_svg, encoding="utf-8")
            mode = f"Mode 2 (Halftone portrait from {source_face.name}, source {orig_size[0]}x{orig_size[1]})"
            print(f"Wrote {FACE_DOTS_PATH} ({FACE_DOTS_PATH.stat().st_size} bytes)")
        else:
            print(f"Found {source_face.name}, but Pillow/NumPy are not installed; using Mode 1.")

    svg = build_hero_svg(right_visual)
    HERO_PATH.write_text(svg, encoding="utf-8")
    print(f"Generated {HERO_PATH} using {mode} ({HERO_PATH.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
