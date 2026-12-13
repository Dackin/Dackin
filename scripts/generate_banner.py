"""Generate the animated 2-column Dark Deku ASCII terminal banner (assets/banner.svg).

Usage:
    python3 scripts/generate_banner.py
"""

from pathlib import Path
from PIL import Image, ImageEnhance

ROOT = Path(__file__).resolve().parent.parent
IMG_PATH = ROOT / "images.jpeg"
OUT_SVG = ROOT / "assets" / "banner.svg"

COLS = 54
ROWS = 30
RAMP = " .:-=+*#%@"


def rgb_to_hex(r: int, g: int, b: int) -> str:
    return f"#{r:02x}{g:02x}{b:02x}"


def xml_escape(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def is_cyan_lightning(r: int, g: int, b: int, x_norm: float, y_norm: float) -> bool:
    if 0.24 <= x_norm <= 0.36 and 0.40 <= y_norm <= 0.51:
        return False
    return (b >= 150 and g >= 135 and (b - r) >= 42) or (
        b >= 205 and g >= 205 and r >= 145 and x_norm < 0.28
    )


def is_eye(r: int, g: int, b: int, x_norm: float, y_norm: float) -> bool:
    return 0.25 <= x_norm <= 0.35 and 0.41 <= y_norm <= 0.50 and g >= 100 and b >= 100


def is_smoke(r: int, g: int, b: int, x_norm: float, y_norm: float) -> bool:
    if x_norm < 0.56 or y_norm < 0.16:
        return False
    if (r - b) > 52 and y_norm > 0.52:
        return False
    if (b - r) > 35:
        return False
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    return lum > 82


def build_row_tspans(cells: list[tuple[str, str | None]]) -> str:
    if not cells:
        return ""
    parts: list[str] = []
    cur_color: str | None = None
    buf: list[str] = []
    for ch, col in cells:
        if col != cur_color:
            if buf:
                text = xml_escape("".join(buf))
                parts.append(text if cur_color is None else f'<tspan fill="{cur_color}">{text}</tspan>')
            cur_color = col
            buf = [ch]
        else:
            buf.append(ch)
    if buf:
        text = xml_escape("".join(buf))
        parts.append(text if cur_color is None else f'<tspan fill="{cur_color}">{text}</tspan>')
    return "".join(parts)


def quantize_color(r: int, g: int, b: int, step: int = 18) -> str:
    rq = min(255, int(round(r / step) * step))
    gq = min(255, int(round(g / step) * step))
    bq = min(255, int(round(b / step) * step))
    return rgb_to_hex(rq, gq, bq)


def main() -> None:
    img = Image.open(IMG_PATH).convert("RGB")
    img = ImageEnhance.Brightness(img).enhance(1.12)
    img = ImageEnhance.Contrast(img).enhance(1.22)
    img = ImageEnhance.Color(img).enhance(1.28)
    small = img.resize((COLS, ROWS), Image.Resampling.LANCZOS)
    px = small.load()

    static_rows = []
    eye_cells = []
    bolt1_cells = []
    bolt2_cells = []
    bolt3_cells = []

    for row in range(ROWS):
        y_norm = row / float(ROWS - 1)
        row_cells = []
        for col in range(COLS):
            x_norm = col / float(COLS - 1)
            r, g, b = px[col, row]
            lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255.0

            if is_eye(r, g, b, x_norm, y_norm):
                row_cells.append((" ", None))
                eye_cells.append((col, row, "@", "#5EEAD4"))
                continue

            if is_cyan_lightning(r, g, b, x_norm, y_norm):
                row_cells.append((":", "#164E63"))
                ch = "@" if lum > 0.78 else ("#" if lum > 0.62 else ("*" if lum > 0.45 else "+"))
                color = "#CFFAFE" if lum > 0.78 else "#22D3EE"
                if x_norm < 0.35 and y_norm < 0.62:
                    bolt1_cells.append((col, row, ch, color))
                elif x_norm < 0.35:
                    bolt2_cells.append((col, row, ch, color))
                else:
                    bolt3_cells.append((col, row, ch, color))
                continue

            if is_smoke(r, g, b, x_norm, y_norm):
                dim_r = int(r * 0.48 + 10 * 0.52)
                dim_g = int(g * 0.48 + 22 * 0.52)
                dim_b = int(b * 0.48 + 34 * 0.52)
                ch = ":" if lum > 0.55 else "."
                row_cells.append((ch, quantize_color(dim_r, dim_g, dim_b, 18)))
                continue

            if lum < 0.08:
                row_cells.append((" ", None))
            else:
                boosted_lum = min(1.0, lum ** 0.70)
                idx = min(len(RAMP) - 1, max(1, int(boosted_lum * len(RAMP))))
                ch = RAMP[idx]
                rr, gg, bb = r, g, b
                if gg >= rr and lum < 0.45:
                    rr = min(255, int(rr * 1.15 + 8))
                    gg = min(255, int(gg * 1.48 + 26))
                    bb = min(255, int(bb * 1.30 + 18))
                elif abs(rr - gg) < 25 and abs(gg - bb) < 25 and lum >= 0.20:
                    rr = min(255, int(rr * 1.22 + 16))
                    gg = min(255, int(gg * 1.22 + 16))
                    bb = min(255, int(bb * 1.25 + 20))
                row_cells.append((ch, quantize_color(rr, gg, bb, 18)))
        static_rows.append(row_cells)

    W, H = 880, 344
    FONT_SIZE = 10.0
    CHAR_W = 6.02
    LINE_H = 9.45
    ART_X = 24
    ART_Y = 48

    def render_cell_group(cells):
        by_row = {}
        for col, row, ch, color in cells:
            by_row.setdefault(row, {})[col] = (ch, color)
        lines = []
        for row in sorted(by_row):
            y = ART_Y + row * LINE_H
            row_map = by_row[row]
            min_c, max_c = min(row_map), max(row_map)
            seq = [row_map.get(c, (" ", None)) for c in range(min_c, max_c + 1)]
            x = ART_X + min_c * CHAR_W
            lines.append(f'      <text x="{x:.1f}" y="{y:.1f}" xml:space="preserve">{build_row_tspans(seq)}</text>')
        return "\n".join(lines)

    static_svg_lines = []
    for r_idx, r_cells in enumerate(static_rows):
        y = ART_Y + r_idx * LINE_H
        tspans = build_row_tspans(r_cells)
        if tspans.strip():
            static_svg_lines.append(f'      <text x="{ART_X}" y="{y:.1f}" xml:space="preserve">{tspans}</text>')

    smoke_puffs_1 = [
        (36, 26, " . ~ o : .", "#CBD5E1"),
        (39, 23, "o : ~ * °", "#94A3B8"),
        (34, 20, " . : ~ o", "#CBD5E1"),
        (41, 17, "~ ° . : *", "#D6D3D1"),
        (37, 14, " . o ~ :", "#94A3B8"),
        (43, 11, "° . ~ o", "#CBD5E1"),
    ]
    smoke_puffs_2 = [
        (38, 27, " : o ~ . °", "#94A3B8"),
        (35, 22, "~ * . o :", "#CBD5E1"),
        (42, 19, " . ~ o °", "#D6D3D1"),
        (38, 15, "o : ~ . *", "#CBD5E1"),
        (44, 12, " . ° ~ :", "#94A3B8"),
        (40, 9,  "~ . °", "#94A3B8"),
    ]
    smoke_puffs_3 = [
        (40, 26, " ~ ° o .", "#D6D3D1"),
        (36, 24, ". : ~ * o", "#CBD5E1"),
        (43, 18, "o ~ . : °", "#94A3B8"),
        (35, 16, " . ~ ° :", "#CBD5E1"),
        (42, 13, "* . ~ o", "#D6D3D1"),
    ]

    def render_smoke_puffs(puffs):
        return "\n".join(
            f'      <text x="{ART_X + col * CHAR_W:.1f}" y="{ART_Y + row * LINE_H:.1f}" fill="{col_hex}" xml:space="preserve">{xml_escape(txt)}</text>'
            for col, row, txt, col_hex in puffs
        )

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="Dackin's Workshop — Animated Dark Deku ASCII Terminal Banner">
  <defs>
    <filter id="cyan-glow" x="-30%" y="-30%" width="160%" height="160%">
      <feGaussianBlur stdDeviation="2.0" result="blur"/>
      <feMerge>
        <feMergeNode in="blur"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>
    <clipPath id="art-clip">
      <rect x="14" y="36" width="346" height="294" rx="8"/>
    </clipPath>
    <linearGradient id="bg-grad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#07111B"/>
      <stop offset="55%" stop-color="#0A1622"/>
      <stop offset="100%" stop-color="#0D1E2E"/>
    </linearGradient>
  </defs>

  <style><![CDATA[
    .mono {{
      font-family: "JetBrains Mono", "Fira Code", "SFMono-Regular", Consolas, "Liberation Mono", Menlo, monospace;
      font-size: {FONT_SIZE}px;
      letter-spacing: 0px;
    }}
    .ui {{
      font-family: "JetBrains Mono", "Fira Code", "SFMono-Regular", Consolas, Menlo, monospace;
    }}

    .bolt-1 {{ opacity: 0.75; animation: boltFlicker1 2.7s steps(1) infinite; }}
    .bolt-2 {{ opacity: 0.85; animation: boltFlicker2 3.2s steps(1) infinite; }}
    .bolt-3 {{ opacity: 0.95; animation: boltFlicker3 2.3s steps(1) infinite; }}
    .bolt-arc-extra {{ opacity: 0; animation: boltExtra 2.3s steps(1) infinite; }}
    .eye-glow {{ animation: eyePulse 2.4s ease-in-out infinite; }}

    .smoke-1 {{ opacity: 0.55; animation: smokeDrift1 5.0s linear infinite; }}
    .smoke-2 {{ opacity: 0.45; animation: smokeDrift2 5.8s linear infinite; animation-delay: -1.9s; }}
    .smoke-3 {{ opacity: 0.4; animation: smokeDrift3 5.4s linear infinite; animation-delay: -3.6s; }}

    .cursor {{ animation: blink 1.1s steps(1) infinite; }}
    .status-dot {{ animation: statusPulse 2.2s ease-in-out infinite; }}

    @keyframes boltFlicker1 {{
      0%, 100% {{ opacity: 0.75; }}
      8% {{ opacity: 1; }}
      13% {{ opacity: 0.15; }}
      17% {{ opacity: 0.95; }}
      23% {{ opacity: 0.1; }}
      60% {{ opacity: 0.15; }}
      64% {{ opacity: 0.9; }}
      69% {{ opacity: 0.15; }}
    }}
    @keyframes boltFlicker2 {{
      0%, 100% {{ opacity: 0.85; }}
      10% {{ opacity: 0.15; }}
      28% {{ opacity: 1; }}
      33% {{ opacity: 0.12; }}
      37% {{ opacity: 0.95; }}
      43% {{ opacity: 0.1; }}
      80% {{ opacity: 0.9; }}
      85% {{ opacity: 0.15; }}
    }}
    @keyframes boltFlicker3 {{
      0%, 100% {{ opacity: 0.95; }}
      6% {{ opacity: 0.2; }}
      11% {{ opacity: 1; }}
      18% {{ opacity: 0.15; }}
      48% {{ opacity: 0.95; }}
      53% {{ opacity: 0.15; }}
      57% {{ opacity: 1; }}
      63% {{ opacity: 0.18; }}
    }}
    @keyframes boltExtra {{
      0%, 100% {{ opacity: 0; }}
      11% {{ opacity: 0.9; }}
      16% {{ opacity: 0; }}
      57% {{ opacity: 0.85; }}
      62% {{ opacity: 0; }}
    }}
    @keyframes eyePulse {{
      0%, 100% {{ opacity: 0.8; }}
      50% {{ opacity: 1; }}
    }}
    @keyframes smokeDrift1 {{
      0%   {{ transform: translate(0px, 26px); opacity: 0; }}
      20%  {{ transform: translate(4px, 12px); opacity: 0.68; }}
      65%  {{ transform: translate(-3px, -20px); opacity: 0.55; }}
      100% {{ transform: translate(6px, -54px); opacity: 0; }}
    }}
    @keyframes smokeDrift2 {{
      0%   {{ transform: translate(2px, 30px); opacity: 0; }}
      22%  {{ transform: translate(-4px, 12px); opacity: 0.62; }}
      65%  {{ transform: translate(5px, -22px); opacity: 0.5; }}
      100% {{ transform: translate(-2px, -58px); opacity: 0; }}
    }}
    @keyframes smokeDrift3 {{
      0%   {{ transform: translate(-3px, 24px); opacity: 0; }}
      20%  {{ transform: translate(3px, 8px); opacity: 0.58; }}
      70%  {{ transform: translate(-5px, -26px); opacity: 0.45; }}
      100% {{ transform: translate(3px, -52px); opacity: 0; }}
    }}
    @keyframes blink {{
      0%, 49% {{ opacity: 1; }}
      50%, 100% {{ opacity: 0; }}
    }}
    @keyframes statusPulse {{
      0%, 100% {{ opacity: 0.55; }}
      50% {{ opacity: 1; }}
    }}

    @media (prefers-reduced-motion: reduce) {{
      .bolt-1, .bolt-2, .bolt-3, .eye-glow, .smoke-1, .smoke-2, .smoke-3, .cursor, .status-dot {{
        animation: none;
        opacity: 0.85;
      }}
      .bolt-arc-extra {{ animation: none; opacity: 0; }}
    }}
  ]]></style>

  <!-- Outer Terminal Card -->
  <rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="12" fill="url(#bg-grad)" stroke="#1E3A4C" stroke-width="1.5"/>

  <!-- Terminal Header Bar -->
  <path d="M 13 1 L {W - 13} 1 Q {W - 1} 1 {W - 1} 13 L {W - 1} 28 L 1 28 L 1 13 Q 1 1 13 1 Z" fill="#0F2030"/>
  <line x1="1" y1="28" x2="{W - 1}" y2="28" stroke="#1E3A4C" stroke-width="1"/>
  <circle cx="20" cy="14.5" r="4.5" fill="#EF4444" opacity="0.85"/>
  <circle cx="35" cy="14.5" r="4.5" fill="#F59E0B" opacity="0.85"/>
  <circle cx="50" cy="14.5" r="4.5" fill="#4ADE80" opacity="0.85"/>
  <text x="{W / 2:.0f}" y="18.5" text-anchor="middle" class="ui" font-size="11" fill="#64748B">dackin@workshop:~ — neofetch --theme dark-deku</text>

  <!-- Left Column Backdrop -->
  <rect x="14" y="36" width="346" height="294" rx="8" fill="#060D16" stroke="#162D3E" stroke-width="1"/>

  <!-- Left Column: Dark Deku ASCII (Static Character + Animated Lightning & Smoke) -->
  <g clip-path="url(#art-clip)" class="mono">
    <g id="character-static">
{chr(10).join(static_svg_lines)}
    </g>

    <g id="eye-layer" class="eye-glow" filter="url(#cyan-glow)">
{render_cell_group(eye_cells)}
    </g>

    <g class="smoke-1">
{render_smoke_puffs(smoke_puffs_1)}
    </g>
    <g class="smoke-2">
{render_smoke_puffs(smoke_puffs_2)}
    </g>
    <g class="smoke-3">
{render_smoke_puffs(smoke_puffs_3)}
    </g>

    <g class="bolt-1" filter="url(#cyan-glow)">
{render_cell_group(bolt1_cells)}
    </g>
    <g class="bolt-2" filter="url(#cyan-glow)">
{render_cell_group(bolt2_cells)}
    </g>
    <g class="bolt-3" filter="url(#cyan-glow)">
{render_cell_group(bolt3_cells)}
    </g>

    <g class="bolt-arc-extra" filter="url(#cyan-glow)">
      <text x="{ART_X + 2 * CHAR_W:.1f}" y="{ART_Y + 9 * LINE_H:.1f}" fill="#E0F2FE" xml:space="preserve">/⚡</text>
      <text x="{ART_X + 38 * CHAR_W:.1f}" y="{ART_Y + 6 * LINE_H:.1f}" fill="#E0F2FE" xml:space="preserve">/_/</text>
      <text x="{ART_X + 5 * CHAR_W:.1f}" y="{ART_Y + 24 * LINE_H:.1f}" fill="#E0F2FE" xml:space="preserve">\\/</text>
    </g>
  </g>

  <!-- Vertical Divider -->
  <line x1="382" y1="44" x2="382" y2="322" stroke="#1E3A4C" stroke-width="1" stroke-dasharray="3 4"/>

  <!-- Right Column: Neofetch / Terminal Profile Info -->
  <g class="ui" transform="translate(404, 62)">
    <text x="0" y="0" font-size="12" fill="#64748B" xml:space="preserve"><tspan fill="#4ADE80">dackin</tspan><tspan fill="#64748B">@</tspan><tspan fill="#5EEAD4">workshop</tspan><tspan fill="#64748B">:~$ </tspan><tspan fill="#E2E8F0">whoami </tspan><tspan class="cursor" fill="#5EEAD4">█</tspan></text>

    <text x="0" y="34" font-size="24" font-weight="700" fill="#4ADE80">Dackin's Workshop</text>
    <text x="0" y="54" font-size="12.5" fill="#5EEAD4">AI Engineering · Robotics · Computer Vision</text>

    <line x1="0" y1="68" x2="444" y2="68" stroke="#1E3A4C" stroke-width="1"/>

    <g font-size="12.5">
      <text y="94"><tspan x="0" fill="#F59E0B" font-weight="600">campus</tspan><tspan x="72" fill="#475569">│</tspan><tspan x="88" fill="#E2E8F0">AI Engineering @ ITS Surabaya</tspan></text>
      <text y="116"><tspan x="0" fill="#F59E0B" font-weight="600">team</tspan><tspan x="72" fill="#475569">│</tspan><tspan x="88" fill="#E2E8F0">Banyubramanta ITS (Software / AUV)</tspan></text>
      <text y="138"><tspan x="0" fill="#F59E0B" font-weight="600">focus</tspan><tspan x="72" fill="#475569">│</tspan><tspan x="88" fill="#E2E8F0">Deep Learning · RL · AI Agents · CV</tspan></text>
      <text y="160"><tspan x="0" fill="#F59E0B" font-weight="600">robotics</tspan><tspan x="72" fill="#475569">│</tspan><tspan x="88" fill="#E2E8F0">ROS 2 · Gazebo · ArduPilot · MuJoCo</tspan></text>
      <text y="182"><tspan x="0" fill="#F59E0B" font-weight="600">langs</tspan><tspan x="72" fill="#475569">│</tspan><tspan x="88" fill="#E2E8F0">Python · C++ · JavaScript · C#</tspan></text>
      <text y="204"><tspan x="0" fill="#F59E0B" font-weight="600">status</tspan><tspan x="72" fill="#475569">│</tspan><tspan x="88" class="status-dot" fill="#4ADE80">●</tspan><tspan x="102" fill="#CBD5E1">Open for AI &amp; Robotics freelance</tspan></text>
    </g>

    <g transform="translate(0, 230)">
      <rect x="0"   y="0" width="26" height="12" rx="3" fill="#0F293A"/>
      <rect x="32"  y="0" width="26" height="12" rx="3" fill="#15803D"/>
      <rect x="64"  y="0" width="26" height="12" rx="3" fill="#4ADE80"/>
      <rect x="96"  y="0" width="26" height="12" rx="3" fill="#5EEAD4"/>
      <rect x="128" y="0" width="26" height="12" rx="3" fill="#22D3EE"/>
      <rect x="160" y="0" width="26" height="12" rx="3" fill="#F59E0B"/>
      <rect x="192" y="0" width="26" height="12" rx="3" fill="#EA580C"/>
      <rect x="224" y="0" width="26" height="12" rx="3" fill="#94A3B8"/>
      <text x="444" y="10" text-anchor="end" font-size="10.5" fill="#475569">github.com/Dackin</text>
    </g>
  </g>
</svg>
'''

    OUT_SVG.parent.mkdir(parents=True, exist_ok=True)
    OUT_SVG.write_text(svg, encoding="utf-8")
    print(f"Generated {OUT_SVG} ({len(svg)} bytes)")


if __name__ == "__main__":
    main()
