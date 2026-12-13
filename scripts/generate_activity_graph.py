"""Generate an animated Dark Deku themed GitHub Contribution Activity SVG.

Uses only the Python standard library so it runs fast in GitHub Actions with
zero external dependencies.

Environment variables:
    GITHUB_TOKEN    : GitHub token (automatically provided in GitHub Actions)
    GITHUB_USERNAME : GitHub username (default: Dackin)
"""

from __future__ import annotations

import json
import os
import sys
import urllib.request
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT_SVG = ROOT / "assets" / "activity-graph.svg"

GRAPHQL_QUERY = """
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
  }
}
"""


def fetch_contributions(username: str, token: str) -> tuple[list[tuple[str, int]], int]:
    payload = json.dumps({"query": GRAPHQL_QUERY, "variables": {"login": username}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "dackin-profile-activity-graph",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    if "errors" in data:
        raise RuntimeError(f"GitHub GraphQL error: {data['errors']}")

    cal = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    days: list[tuple[str, int]] = []
    for week in cal["weeks"]:
        for day in week["contributionDays"]:
            days.append((day["date"], int(day["contributionCount"])))

    # Keep the most recent 30 days
    return days[-30:], int(cal["totalContributions"])


def demo_contributions() -> tuple[list[tuple[str, int]], int]:
    """Fallback sample data used only for local offline preview (--preview)."""
    today = date.today()
    counts = [1, 3, 2, 0, 4, 6, 3, 2, 5, 8, 4, 1, 0, 3, 7, 5, 4, 9, 6, 2, 3, 5, 4, 7, 10, 6, 3, 4, 8, 5]
    days = [((today - timedelta(days=29 - i)).isoformat(), c) for i, c in enumerate(counts)]
    return days, sum(counts)


def smooth_path(points: list[tuple[float, float]]) -> str:
    """Create a smooth Catmull-Rom / cubic Bezier SVG path through points."""
    if not points:
        return ""
    if len(points) == 1:
        return f"M {points[0][0]:.1f} {points[0][1]:.1f}"

    d = [f"M {points[0][0]:.1f} {points[0][1]:.1f}"]
    for i in range(len(points) - 1):
        p0 = points[i - 1] if i > 0 else points[i]
        p1 = points[i]
        p2 = points[i + 1]
        p3 = points[i + 2] if i + 2 < len(points) else p2

        cp1x = p1[0] + (p2[0] - p0[0]) / 6.0
        cp1y = p1[1] + (p2[1] - p0[1]) / 6.0
        cp2x = p2[0] - (p3[0] - p1[0]) / 6.0
        cp2y = p2[1] - (p3[1] - p1[1]) / 6.0

        # Clamp y so curves don't dip below the baseline
        max_y = max(p1[1], p2[1])
        min_y = min(p1[1], p2[1])
        cp1y = min(max(cp1y, min_y - 12), max_y)
        cp2y = min(max(cp2y, min_y - 12), max_y)

        d.append(f"C {cp1x:.1f} {cp1y:.1f}, {cp2x:.1f} {cp2y:.1f}, {p2[0]:.1f} {p2[1]:.1f}")
    return " ".join(d)


def format_short_date(iso_date: str) -> str:
    months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    _, m, d = iso_date.split("-")
    return f"{int(d)} {months[int(m) - 1]}"


def build_svg(username: str, days: list[tuple[str, int]], total_year: int) -> str:
    W, H = 880, 260
    PAD_L, PAD_R, PAD_T, PAD_B = 54, 28, 62, 42
    PLOT_W = W - PAD_L - PAD_R
    PLOT_H = H - PAD_T - PAD_B

    counts = [c for _, c in days]
    max_val = max(counts) if counts else 1
    y_max = max(4, ((max_val + 3) // 4) * 4)
    recent_total = sum(counts)

    n = len(days)
    points: list[tuple[float, float]] = []
    for i, (_, c) in enumerate(days):
        x = PAD_L + (PLOT_W * i / max(1, n - 1))
        y = PAD_T + PLOT_H - (c / y_max) * PLOT_H
        points.append((x, y))

    line_d = smooth_path(points)
    baseline_y = PAD_T + PLOT_H
    area_d = f"{line_d} L {points[-1][0]:.1f} {baseline_y:.1f} L {points[0][0]:.1f} {baseline_y:.1f} Z"

    # Horizontal gridlines (4 intervals)
    grid_lines = []
    for step in range(5):
        val = int(round(y_max * step / 4))
        y = PAD_T + PLOT_H - (step / 4) * PLOT_H
        grid_lines.append(
            f'    <line x1="{PAD_L}" y1="{y:.1f}" x2="{W - PAD_R}" y2="{y:.1f}" stroke="#162D3E" stroke-width="1" stroke-dasharray="3 4"/>'
        )
        grid_lines.append(
            f'    <text x="{PAD_L - 10}" y="{y + 4:.1f}" text-anchor="end" font-size="10.5" fill="#64748B">{val}</text>'
        )

    # X-axis date labels (every 5 days + last day)
    x_labels = []
    label_indices = sorted(set(list(range(0, n, 5)) + [n - 1]))
    for idx in label_indices:
        x = points[idx][0]
        lbl = format_short_date(days[idx][0])
        x_labels.append(
            f'    <text x="{x:.1f}" y="{H - 16}" text-anchor="middle" font-size="10.5" fill="#64748B">{lbl}</text>'
        )

    # Data points (highlight non-zero points in amber, peak with pulse)
    peak_val = max(counts) if counts else 0
    dots = []
    for i, (dt, c) in enumerate(days):
        x, y = points[i]
        if c == 0:
            dots.append(f'    <circle cx="{x:.1f}" cy="{y:.1f}" r="2.2" fill="#1E3A4C"/>')
        elif c == peak_val and peak_val > 0:
            dots.append(
                f'    <circle cx="{x:.1f}" cy="{y:.1f}" r="6.5" fill="#F59E0B" opacity="0.28" class="peak-ring"/>'
            )
            dots.append(
                f'    <circle cx="{x:.1f}" cy="{y:.1f}" r="3.8" fill="#F59E0B" stroke="#0A1622" stroke-width="1.2"><title>{dt}: {c} contributions</title></circle>'
            )
        else:
            dots.append(
                f'    <circle cx="{x:.1f}" cy="{y:.1f}" r="3.0" fill="#F59E0B" stroke="#0A1622" stroke-width="1"><title>{dt}: {c} contributions</title></circle>'
            )

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="{username}'s Contribution Activity Graph">
  <defs>
    <linearGradient id="card-bg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#07111B"/>
      <stop offset="100%" stop-color="#0D1E2E"/>
    </linearGradient>
    <linearGradient id="area-grad" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#4ADE80" stop-opacity="0.34"/>
      <stop offset="65%" stop-color="#5EEAD4" stop-opacity="0.10"/>
      <stop offset="100%" stop-color="#0A1622" stop-opacity="0.0"/>
    </linearGradient>
    <filter id="line-glow" x="-10%" y="-30%" width="120%" height="160%">
      <feGaussianBlur stdDeviation="2.5" result="blur"/>
      <feMerge>
        <feMergeNode in="blur"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>
  </defs>

  <style><![CDATA[
    .ui {{
      font-family: "JetBrains Mono", "Fira Code", "SFMono-Regular", Consolas, Menlo, monospace;
    }}
    .pulse-beam {{
      stroke-dasharray: 85 1200;
      stroke-dashoffset: 1285;
      animation: beamSweep 4.2s linear infinite;
    }}
    .peak-ring {{
      animation: peakPulse 2.4s ease-in-out infinite;
      transform-box: fill-box;
      transform-origin: center;
    }}
    @keyframes beamSweep {{
      0%   {{ stroke-dashoffset: 1285; }}
      100% {{ stroke-dashoffset: 0; }}
    }}
    @keyframes peakPulse {{
      0%, 100% {{ opacity: 0.18; transform: scale(0.9); }}
      50%      {{ opacity: 0.55; transform: scale(1.35); }}
    }}
    @media (prefers-reduced-motion: reduce) {{
      .pulse-beam, .peak-ring {{ animation: none; }}
    }}
  ]]></style>

  <!-- Card -->
  <rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="12" fill="url(#card-bg)" stroke="#1E3A4C" stroke-width="1.5"/>

  <!-- Header -->
  <g class="ui">
    <text x="24" y="34" font-size="14" font-weight="700" fill="#4ADE80">{username}'s Contribution Activity</text>
    <text x="{W - 24}" y="34" text-anchor="end" font-size="11.5" fill="#5EEAD4">30d: {recent_total} commits · 1y: {total_year} total</text>
  </g>

  <!-- Grid and Axes -->
  <g class="ui">
{chr(10).join(grid_lines)}
{chr(10).join(x_labels)}
  </g>

  <!-- Area Fill -->
  <path d="{area_d}" fill="url(#area-grad)"/>

  <!-- Base Contribution Curve -->
  <path d="{line_d}" fill="none" stroke="#4ADE80" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>

  <!-- Animated Electric Cyan Energy Pulse Travelling Along Curve -->
  <path d="{line_d}" fill="none" stroke="#5EEAD4" stroke-width="3.2" stroke-linecap="round" filter="url(#line-glow)" class="pulse-beam"/>

  <!-- Data Points -->
  <g>
{chr(10).join(dots)}
  </g>
</svg>
'''


def main() -> None:
    username = os.environ.get("GITHUB_USERNAME", "Dackin")
    token = os.environ.get("GITHUB_TOKEN", "")
    preview = "--preview" in sys.argv

    if token and not preview:
        days, total_year = fetch_contributions(username, token)
    elif preview:
        days, total_year = demo_contributions()
    else:
        raise SystemExit("Error: GITHUB_TOKEN is required (or pass --preview for local testing).")

    svg = build_svg(username, days, total_year)
    OUT_SVG.parent.mkdir(parents=True, exist_ok=True)
    OUT_SVG.write_text(svg, encoding="utf-8")
    print(f"Generated {OUT_SVG} ({len(svg)} bytes) for {username}")


if __name__ == "__main__":
    main()
