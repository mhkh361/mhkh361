"""Generate ./assets/profile-hero.svg (Dark Matte Carbon HUD or halftone face-dots mode).

Mode 1 (default, stdlib only): animated orbital ring, twinkling particle field,
and rotating wireframe prismatic octahedron crystal core.
Mode 2 (auto when ./assets/source-face.{jpg,jpeg,png} exists and Pillow + NumPy
are installed): halftone dot-matrix portrait embedded in the HUD card and also
saved standalone to ./assets/face-dots.svg.
"""

from __future__ import annotations

import math
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT / "assets"
HERO_PATH = ASSETS_DIR / "profile-hero.svg"
FACE_DOTS_PATH = ASSETS_DIR / "face-dots.svg"

# Dark Matte Carbon palette matching Obhin-web
CANVAS = "#0b0c0e"
SURFACE = "#111317"
ELEVATED = "#16181d"
BORDER = "#23262e"
TEXT_PRIMARY = "#e6edf3"
TEXT_MUTED = "#8b949e"
ACCENT = "#58a6ff"
ACTIVE = "#238636"

WIDTH = 920
HEIGHT = 300
HUD_X, HUD_Y, HUD_W, HUD_H = 594, 24, 302, 252
HUD_CX = HUD_X + HUD_W / 2
HUD_CY = HUD_Y + HUD_H / 2

MONO_FONT = "'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"
SANS_FONT = "'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"


def _find_source_face() -> Path | None:
    for ext in ("jpg", "jpeg", "png", "JPG", "JPEG", "PNG"):
        candidate = ASSETS_DIR / f"source-face.{ext}"
        if candidate.is_file():
            return candidate
    return None


def _build_grid_lines() -> str:
    lines: list[str] = []
    for x in range(40, WIDTH, 40):
        lines.append(
            f'<line x1="{x}" y1="0" x2="{x}" y2="{HEIGHT}" stroke="{BORDER}" stroke-width="0.6" stroke-opacity="0.32" />'
        )
    for y in range(36, HEIGHT, 36):
        lines.append(
            f'<line x1="0" y1="{y}" x2="{WIDTH}" y2="{y}" stroke="{BORDER}" stroke-width="0.6" stroke-opacity="0.32" />'
        )
    return "\n    ".join(lines)


def _build_particles(cx: float, cy: float) -> str:
    # Deterministic ring-scattered particles so output stays reproducible.
    specs = [
        (-112, -72, 1.3, 0.25, 0.75, 4.2, 0.0, ACCENT),
        (106, -68, 1.1, 0.2, 0.65, 5.1, 0.8, TEXT_MUTED),
        (-118, 48, 1.0, 0.18, 0.6, 4.8, 1.3, TEXT_MUTED),
        (116, 62, 1.4, 0.28, 0.82, 3.9, 0.4, ACCENT),
        (-74, -92, 0.9, 0.15, 0.55, 5.6, 1.7, TEXT_PRIMARY),
        (68, -90, 1.2, 0.22, 0.72, 4.5, 2.1, ACCENT),
        (-62, 88, 1.1, 0.2, 0.6, 5.3, 0.9, TEXT_MUTED),
        (78, 86, 1.0, 0.18, 0.58, 4.4, 1.5, TEXT_PRIMARY),
        (-130, -8, 0.9, 0.15, 0.5, 6.0, 2.4, ACCENT),
        (132, -4, 1.1, 0.22, 0.66, 4.7, 0.6, TEXT_MUTED),
        (-34, -104, 0.8, 0.12, 0.48, 5.8, 1.1, TEXT_MUTED),
        (36, 102, 0.9, 0.15, 0.55, 5.0, 1.9, ACCENT),
        (-92, 18, 1.0, 0.2, 0.62, 4.3, 2.6, TEXT_PRIMARY),
        (94, -26, 0.85, 0.16, 0.52, 5.5, 0.2, ACCENT),
    ]
    out: list[str] = []
    for dx, dy, r, o_min, o_max, dur, begin, color in specs:
        px = cx + dx
        py = cy + dy
        out.append(
            f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{r:.1f}" fill="{color}" opacity="{o_min:.2f}">'
            f'<animate attributeName="opacity" values="{o_min:.2f};{o_max:.2f};{o_min:.2f}" '
            f'dur="{dur:.1f}s" begin="{begin:.1f}s" repeatCount="indefinite" />'
            f"</circle>"
        )
    return "\n      ".join(out)


def _build_orbital_rings(cx: float, cy: float, radius: float = 88.0) -> str:
    outer_r = radius
    inner_r = radius - 17.0
    return f"""<g>
        <circle cx="{cx:.1f}" cy="{cy:.1f}" r="{outer_r:.1f}" fill="none" stroke="{BORDER}" stroke-width="1" />
        <g>
          <circle cx="{cx:.1f}" cy="{cy:.1f}" r="{outer_r:.1f}" fill="none" stroke="{ACCENT}" stroke-width="1.15"
            stroke-opacity="0.55" stroke-dasharray="14 9 3 9" />
          <circle cx="{cx + outer_r:.1f}" cy="{cy:.1f}" r="3.1" fill="{ACCENT}">
            <animate attributeName="opacity" values="1;0.45;1" dur="2.8s" repeatCount="indefinite" />
          </circle>
          <circle cx="{cx + outer_r:.1f}" cy="{cy:.1f}" r="6.2" fill="none" stroke="{ACCENT}" stroke-width="0.8" stroke-opacity="0.35" />
          <animateTransform attributeName="transform" type="rotate"
            from="0 {cx:.1f} {cy:.1f}" to="360 {cx:.1f} {cy:.1f}" dur="22s" repeatCount="indefinite" />
        </g>
        <g>
          <circle cx="{cx:.1f}" cy="{cy:.1f}" r="{inner_r:.1f}" fill="none" stroke="{TEXT_MUTED}" stroke-width="0.9"
            stroke-opacity="0.38" stroke-dasharray="4 7" />
          <circle cx="{cx - inner_r:.1f}" cy="{cy:.1f}" r="2.0" fill="{TEXT_PRIMARY}" fill-opacity="0.75" />
          <animateTransform attributeName="transform" type="rotate"
            from="360 {cx:.1f} {cy:.1f}" to="0 {cx:.1f} {cy:.1f}" dur="16s" repeatCount="indefinite" />
        </g>
      </g>"""


def _project_octahedron(angle_deg: float, scale: float = 48.0, tilt_deg: float = 24.0) -> tuple[list[tuple[float, float, float]], list[tuple[int, int]]]:
    verts = [
        (0.0, -1.28, 0.0),   # 0 top
        (0.0, 1.28, 0.0),    # 1 bottom
        (1.0, 0.0, 0.0),     # 2 eq +x
        (0.0, 0.0, 1.0),     # 3 eq +z
        (-1.0, 0.0, 0.0),    # 4 eq -x
        (0.0, 0.0, -1.0),    # 5 eq -z
    ]
    edges = [
        (0, 2), (0, 3), (0, 4), (0, 5),
        (1, 2), (1, 3), (1, 4), (1, 5),
        (2, 3), (3, 4), (4, 5), (5, 2),
    ]
    rad_y = math.radians(angle_deg)
    rad_x = math.radians(tilt_deg)
    cy, sy = math.cos(rad_y), math.sin(rad_y)
    cx, sx = math.cos(rad_x), math.sin(rad_x)
    projected: list[tuple[float, float, float]] = []
    for x, y, z in verts:
        x1 = x * cy + z * sy
        z1 = -x * sy + z * cy
        y2 = y * cx - z1 * sx
        z2 = y * sx + z1 * cx
        persp = 3.8 / (3.8 - z2)
        projected.append((x1 * scale * persp, y2 * scale * persp, z2))
    return projected, edges


def _build_crystal_core(cx: float, cy: float) -> str:
    # Layered octahedron wireframe snapshots cross-faded smoothly with gentle rotation.
    outer_pts, edges = _project_octahedron(28.0, scale=49.0, tilt_deg=22.0)
    ghost_pts, _ = _project_octahedron(72.0, scale=42.0, tilt_deg=22.0)
    inner_pts, _ = _project_octahedron(28.0, scale=24.0, tilt_deg=-18.0)

    def _edge_lines(
        pts: list[tuple[float, float, float]],
        front_color: str,
        back_color: str,
        width: float,
        front_op: float,
        back_op: float,
    ) -> list[str]:
        segs: list[str] = []
        for a, b in edges:
            x1, y1, z1 = pts[a]
            x2, y2, z2 = pts[b]
            is_front = (z1 + z2) >= 0.0
            color = front_color if is_front else back_color
            op = front_op if is_front else back_op
            segs.append(
                f'<line x1="{cx + x1:.1f}" y1="{cy + y1:.1f}" '
                f'x2="{cx + x2:.1f}" y2="{cy + y2:.1f}" '
                f'stroke="{color}" stroke-width="{width:.2f}" stroke-opacity="{op:.2f}" />'
            )
        return segs

    def _facet_poly(pts: list[tuple[float, float, float]], indices: tuple[int, int, int], fill: str, op: float) -> str:
        coord = " ".join(f"{cx + pts[i][0]:.1f},{cy + pts[i][1]:.1f}" for i in indices)
        return f'<polygon points="{coord}" fill="{fill}" fill-opacity="{op:.2f}" />'

    node_dots = [
        f'<circle cx="{cx + x:.1f}" cy="{cy + y:.1f}" r="{2.1 if z >= 0 else 1.4:.1f}" '
        f'fill="{ACCENT if z >= 0 else TEXT_MUTED}" fill-opacity="{0.92 if z >= 0 else 0.45:.2f}" />'
        for x, y, z in outer_pts
    ]

    # Precompute 3 horizontal diamond cross-sections for subtle animated prismatic shimmer.
    outer_lines = "\n          ".join(_edge_lines(outer_pts, ACCENT, TEXT_MUTED, 1.35, 0.9, 0.35))
    ghost_lines = "\n          ".join(_edge_lines(ghost_pts, TEXT_MUTED, BORDER, 0.9, 0.45, 0.25))
    inner_lines = "\n          ".join(_edge_lines(inner_pts, TEXT_PRIMARY, ACCENT, 1.0, 0.72, 0.35))
    facets = "\n          ".join([
        _facet_poly(outer_pts, (0, 2, 3), ACCENT, 0.14),
        _facet_poly(outer_pts, (0, 3, 4), TEXT_PRIMARY, 0.06),
        _facet_poly(outer_pts, (1, 2, 3), ACCENT, 0.08),
        _facet_poly(outer_pts, (1, 3, 4), ELEVATED, 0.22),
    ])

    return f"""<g>
        <circle cx="{cx:.1f}" cy="{cy:.1f}" r="50" fill="url(#coreGlow)" opacity="0.72">
          <animate attributeName="opacity" values="0.52;0.88;0.52" dur="4.2s" repeatCount="indefinite" />
        </circle>
        <g>
          {ghost_lines}
          <animateTransform attributeName="transform" type="rotate"
            from="360 {cx:.1f} {cy:.1f}" to="0 {cx:.1f} {cy:.1f}" dur="32s" repeatCount="indefinite" />
        </g>
        <g>
          {facets}
          {outer_lines}
          {"".join(node_dots)}
          <animateTransform attributeName="transform" type="rotate"
            from="0 {cx:.1f} {cy:.1f}" to="360 {cx:.1f} {cy:.1f}" dur="26s" repeatCount="indefinite" />
        </g>
        <g>
          {inner_lines}
          <circle cx="{cx:.1f}" cy="{cy:.1f}" r="3.4" fill="{TEXT_PRIMARY}">
            <animate attributeName="r" values="2.9;3.9;2.9" dur="3.0s" repeatCount="indefinite" />
            <animate attributeName="opacity" values="0.75;1;0.75" dur="3.0s" repeatCount="indefinite" />
          </circle>
          <animateTransform attributeName="transform" type="rotate"
            from="360 {cx:.1f} {cy:.1f}" to="0 {cx:.1f} {cy:.1f}" dur="14s" repeatCount="indefinite" />
        </g>
      </g>"""


def _try_build_face_dots(source_path: Path) -> tuple[str, str] | None:
    """Return (embedded_group_svg, standalone_face_svg) if Pillow + NumPy are available."""
    try:
        import numpy as np
        from PIL import Image, ImageOps
    except ImportError:
        return None

    img = Image.open(source_path).convert("L")
    img = ImageOps.autocontrast(img, cutoff=2)

    cols, rows = 38, 42
    w, h = img.size
    side = min(w, h)
    left = (w - side) // 2
    top = (h - side) // 2
    img = img.crop((left, top, left + side, top + side)).resize((cols, rows), Image.Resampling.LANCZOS)
    arr = np.asarray(img, dtype=np.float32) / 255.0

    # Embedded circle cloud inside the HUD orbital ring.
    emb_radius = 66.0
    step_x = (emb_radius * 2) / (cols - 1)
    step_y = (emb_radius * 2) / (rows - 1)
    max_dot_emb = min(step_x, step_y) * 0.44

    # Standalone 320x352 halftone portrait canvas.
    st_w, st_h = 320, 352
    st_pad = 24
    st_dx = (st_w - 2 * st_pad) / (cols - 1)
    st_dy = (st_h - 2 * st_pad) / (rows - 1)
    max_dot_st = min(st_dx, st_dy) * 0.46

    emb_dots: list[str] = []
    st_dots: list[str] = []

    for r in range(rows):
        ny = (r / (rows - 1)) * 2.0 - 1.0
        for c in range(cols):
            nx = (c / (cols - 1)) * 2.0 - 1.0
            dist = math.hypot(nx, ny)
            lum = float(arr[r, c])
            if lum < 0.14:
                continue
            color = ACCENT if (lum > 0.62 and dist > 0.58) else (TEXT_PRIMARY if lum > 0.5 else ACCENT)
            op = min(0.95, 0.25 + lum * 0.72)

            st_x = st_pad + c * st_dx
            st_y = st_pad + r * st_dy
            st_r = max(0.45, lum * max_dot_st)
            st_dots.append(
                f'<circle cx="{st_x:.1f}" cy="{st_y:.1f}" r="{st_r:.2f}" fill="{color}" fill-opacity="{op:.2f}" />'
            )

            if dist <= 1.0:
                edge_fade = 1.0 - max(0.0, (dist - 0.78) / 0.22)
                ex = HUD_CX - emb_radius + c * step_x
                ey = HUD_CY - emb_radius + r * step_y
                er = max(0.35, lum * max_dot_emb * (0.35 + 0.65 * edge_fade))
                emb_dots.append(
                    f'<circle cx="{ex:.1f}" cy="{ey:.1f}" r="{er:.2f}" fill="{color}" '
                    f'fill-opacity="{op * edge_fade:.2f}" />'
                )

    embedded = f'<g id="face-dot-matrix">\n        {"".join(emb_dots)}\n      </g>'
    standalone = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {st_w} {st_h}" '
        f'width="{st_w}" height="{st_h}" role="img" aria-label="Mahamud Hasan Fahad Dot-Matrix Portrait">\n'
        f'  <rect width="{st_w}" height="{st_h}" rx="12" fill="{CANVAS}" stroke="{BORDER}" stroke-width="1" />\n'
        f'  <g>\n    {"".join(st_dots)}\n  </g>\n'
        f'</svg>\n'
    )
    return embedded, standalone


def _corner_brackets(x: float, y: float, w: float, h: float, size: float = 12.0) -> str:
    x2, y2 = x + w, y + h
    return "\n      ".join([
        f'<path d="M {x} {y + size} L {x} {y} L {x + size} {y}" fill="none" stroke="{ACCENT}" stroke-width="1.6" />',
        f'<path d="M {x2 - size} {y} L {x2} {y} L {x2} {y + size}" fill="none" stroke="{TEXT_MUTED}" stroke-width="1.3" />',
        f'<path d="M {x} {y2 - size} L {x} {y2} L {x + size} {y2}" fill="none" stroke="{TEXT_MUTED}" stroke-width="1.3" />',
        f'<path d="M {x2 - size} {y2} L {x2} {y2} L {x2} {y2 - size}" fill="none" stroke="{ACCENT}" stroke-width="1.6" />',
    ])


def build_hero_svg(core_visual: str) -> str:
    eyebrow = escape("MHKH361 // PROFILE")
    title = escape("Mahamud Hasan Fahad")
    subtitle = escape("CSE @ Feni University · Systems & AI Workspace Builder")
    status_label = escape("ACTIVE BUILDER")
    hud_top = escape("MH-CORE // 4.0")
    hud_bottom = escape("SYSTEMS & AI")
    foot_note = escape("ARCHITECTURE-FIRST  ·  LOCAL-FIRST  ·  LOW-RESOURCE")

    grid = _build_grid_lines()
    brackets = _corner_brackets(HUD_X, HUD_Y, HUD_W, HUD_H)
    particles = _build_particles(HUD_CX, HUD_CY)
    rings = _build_orbital_rings(HUD_CX, HUD_CY)

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" width="{WIDTH}" height="{HEIGHT}" role="img" aria-label="{title} — Profile Hero">
  <title>{title} — Profile Hero</title>
  <defs>
    <radialGradient id="canvasGlow" cx="76%" cy="50%" r="48%">
      <stop offset="0%" stop-color="{ACCENT}" stop-opacity="0.11" />
      <stop offset="65%" stop-color="{SURFACE}" stop-opacity="0" />
    </radialGradient>
    <radialGradient id="coreGlow" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{ACCENT}" stop-opacity="0.28" />
      <stop offset="55%" stop-color="{ACCENT}" stop-opacity="0.07" />
      <stop offset="100%" stop-color="{SURFACE}" stop-opacity="0" />
    </radialGradient>
    <linearGradient id="accentRule" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{ACCENT}" stop-opacity="0.9" />
      <stop offset="45%" stop-color="{BORDER}" stop-opacity="0.9" />
      <stop offset="100%" stop-color="{BORDER}" stop-opacity="0.2" />
    </linearGradient>
    <clipPath id="outerClip">
      <rect x="0.5" y="0.5" width="{WIDTH - 1}" height="{HEIGHT - 1}" rx="12" />
    </clipPath>
    <clipPath id="hudClip">
      <rect x="{HUD_X + 1}" y="{HUD_Y + 1}" width="{HUD_W - 2}" height="{HUD_H - 2}" rx="9" />
    </clipPath>
  </defs>

  <g clip-path="url(#outerClip)">
    <rect width="{WIDTH}" height="{HEIGHT}" fill="{CANVAS}" />
    {grid}
    <rect width="{WIDTH}" height="{HEIGHT}" fill="url(#canvasGlow)" />

    <!-- Left Identity Panel -->
    <line x1="40" y1="62" x2="544" y2="62" stroke="{BORDER}" stroke-width="0.9" stroke-opacity="0.7" />
    <text x="40" y="52" fill="{ACCENT}" font-family="{MONO_FONT}" font-size="11.5" font-weight="600" letter-spacing="2.2">{eyebrow}</text>

    <text x="40" y="124" fill="{TEXT_PRIMARY}" font-family="{SANS_FONT}" font-size="40" font-weight="700" letter-spacing="-0.8">{title}</text>
    <text x="40" y="159" fill="{TEXT_MUTED}" font-family="{SANS_FONT}" font-size="16" font-weight="400">{subtitle}</text>

    <rect x="40" y="182" width="490" height="1" fill="url(#accentRule)" />

    <!-- Active Builder Indicator -->
    <g transform="translate(40, 204)">
      <rect x="0" y="0" width="154" height="28" rx="6" fill="{SURFACE}" stroke="{BORDER}" stroke-width="1" />
      <circle cx="16" cy="14" r="4.2" fill="{ACTIVE}">
        <animate attributeName="opacity" values="1;0.42;1" dur="2.2s" repeatCount="indefinite" />
      </circle>
      <circle cx="16" cy="14" r="4.2" fill="none" stroke="{ACTIVE}" stroke-width="1.2" opacity="0.7">
        <animate attributeName="r" values="4.2;8.8;4.2" dur="2.2s" repeatCount="indefinite" />
        <animate attributeName="opacity" values="0.75;0;0.75" dur="2.2s" repeatCount="indefinite" />
      </circle>
      <text x="30" y="18" fill="{TEXT_PRIMARY}" font-family="{MONO_FONT}" font-size="10.8" font-weight="600" letter-spacing="1.4">{status_label}</text>
    </g>

    <text x="40" y="264" fill="{TEXT_MUTED}" font-family="{MONO_FONT}" font-size="10.2" letter-spacing="1.2" opacity="0.82">{foot_note}</text>

    <!-- Vertical separator -->
    <line x1="566" y1="36" x2="566" y2="{HEIGHT - 36}" stroke="{BORDER}" stroke-width="0.9" stroke-opacity="0.75" />

    <!-- Right HUD Panel -->
    <rect x="{HUD_X}" y="{HUD_Y}" width="{HUD_W}" height="{HUD_H}" rx="10" fill="{SURFACE}" stroke="{BORDER}" stroke-width="1" />
    <rect x="{HUD_X + 10}" y="{HUD_Y + 10}" width="{HUD_W - 20}" height="{HUD_H - 20}" rx="6" fill="{ELEVATED}" fill-opacity="0.35" stroke="{BORDER}" stroke-width="0.7" stroke-opacity="0.55" />

    <g clip-path="url(#hudClip)">
      {particles}
      {rings}
      {core_visual}
    </g>

    <g>
      {brackets}
    </g>
    <text x="{HUD_X + 16}" y="{HUD_Y + 23}" fill="{TEXT_MUTED}" font-family="{MONO_FONT}" font-size="9.5" letter-spacing="1.3">{hud_top}</text>
    <text x="{HUD_X + HUD_W - 16}" y="{HUD_Y + HUD_H - 15}" text-anchor="end" fill="{TEXT_MUTED}" font-family="{MONO_FONT}" font-size="9.5" letter-spacing="1.3">{hud_bottom}</text>
  </g>

  <rect x="0.5" y="0.5" width="{WIDTH - 1}" height="{HEIGHT - 1}" rx="12" fill="none" stroke="{BORDER}" stroke-width="1" />
</svg>
"""


def main() -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    source_face = _find_source_face()
    mode = "Mode 1 (HUD Crystal Core)"
    core_visual = _build_crystal_core(HUD_CX, HUD_CY)

    if source_face is not None:
        result = _try_build_face_dots(source_face)
        if result is not None:
            core_visual, standalone_svg = result
            FACE_DOTS_PATH.write_text(standalone_svg, encoding="utf-8")
            mode = f"Mode 2 (Face Dots from {source_face.name})"
            print(f"Wrote {FACE_DOTS_PATH} ({FACE_DOTS_PATH.stat().st_size} bytes)")
        else:
            print(
                f"Found {source_face.name}, but Pillow/NumPy are not installed; "
                "falling back to Mode 1."
            )

    svg = build_hero_svg(core_visual)
    HERO_PATH.write_text(svg, encoding="utf-8")
    size = HERO_PATH.stat().st_size
    print(f"Generated {HERO_PATH} using {mode} ({size} bytes)")


if __name__ == "__main__":
    main()
