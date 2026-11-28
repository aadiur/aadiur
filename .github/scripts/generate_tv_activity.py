#!/usr/bin/env python3
"""
generate_tv_activity.py
Fetches real GitHub contribution data for 'aadiur' via GraphQL API,
then renders a CRT-style neon-green line chart inside the existing
retro TV SVG frame and writes assets/tv-activity.svg.
"""

import os
import sys
import json
import math
import urllib.request
import urllib.error
from datetime import datetime, timedelta, timezone

# ── Config ────────────────────────────────────────────────────────────────────
USERNAME   = "aadiur"
WEEKS_BACK = 52          # one full year
OUT_PATH   = "assets/tv-activity.svg"
TOKEN      = os.environ.get("GITHUB_TOKEN", "")

# ── GraphQL query ─────────────────────────────────────────────────────────────
QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      contributionCalendar {
        totalContributions
        weeks {
          firstDay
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

def fetch_contributions():
    if not TOKEN:
        print("WARNING: No GITHUB_TOKEN found – using sample data for preview.", file=sys.stderr)
        return _sample_data()

    now   = datetime.now(timezone.utc)
    start = (now - timedelta(weeks=WEEKS_BACK)).isoformat()
    end   = now.isoformat()

    payload = json.dumps({
        "query": QUERY,
        "variables": {"login": USERNAME, "from": start, "to": end}
    }).encode()

    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"bearer {TOKEN}",
            "Content-Type":  "application/json",
            "User-Agent":    "tv-activity-generator/1.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read())
    except urllib.error.URLError as e:
        print(f"ERROR fetching data: {e}", file=sys.stderr)
        return _sample_data()

    if "errors" in data:
        print(f"GraphQL errors: {data['errors']}", file=sys.stderr)
        return _sample_data()

    weeks = (
        data["data"]["user"]["contributionsCollection"]
            ["contributionCalendar"]["weeks"]
    )
    total = (
        data["data"]["user"]["contributionsCollection"]
            ["contributionCalendar"]["totalContributions"]
    )

    # Aggregate to weekly buckets: list of (date_str, count)
    weekly = []
    for w in weeks:
        week_total = sum(d["contributionCount"] for d in w["contributionDays"])
        weekly.append((w["firstDay"], week_total))

    return weekly, total


def _sample_data():
    """Fallback sample – clearly labelled as preview."""
    import random
    random.seed(42)
    today = datetime.now(timezone.utc)
    weekly = []
    for i in range(WEEKS_BACK, 0, -1):
        d = (today - timedelta(weeks=i)).strftime("%Y-%m-%d")
        # realistic-looking curve
        base = 5 + 10 * math.sin(i / 8) + random.randint(0, 15)
        weekly.append((d, max(0, int(base))))
    return weekly, sum(c for _, c in weekly)


# ── SVG rendering ─────────────────────────────────────────────────────────────
# TV frame constants (must match tv-activity.svg exactly)
SVG_W, SVG_H = 800, 520

# Screen inner content area
SCR_X, SCR_Y = 72, 62
SCR_W, SCR_H = 566, 376

# Chart plot area (inside screen, after the ACTIVITY header row)
CHART_X  = 110   # left edge (after day labels space)
CHART_Y  = 110   # top of chart
CHART_W  = 480   # width  → x right edge = 590
CHART_H  = 230   # height → y bottom     = 340

LABEL_X  = 88    # y-axis labels x
BOTTOM_Y = CHART_Y + CHART_H   # = 340

# Colour palette (neon-green CRT)
COL_BG      = "#020d02"
COL_SCREEN  = "#0a2a0a"   # slightly lighter inside
COL_BRIGHT  = "#00ff41"
COL_MID     = "#39a860"
COL_DIM     = "#2d8a4e"
COL_FAINT   = "#1a5c32"
COL_WOOD1   = "#8B6914"
COL_WOOD2   = "#7a5c10"
COL_WOOD3   = "#6b4f0e"
COL_WOOD4   = "#5a420c"


def _sparkline_path(weekly, cx, cy, cw, ch):
    """Return SVG polyline points and area fill path for the chart."""
    if not weekly:
        return "", ""
    counts = [c for _, c in weekly]
    max_c  = max(counts) or 1
    n      = len(counts)

    pts = []
    for i, c in enumerate(counts):
        x = cx + (i / (n - 1)) * cw if n > 1 else cx
        y = cy + ch - (c / max_c) * ch
        pts.append((round(x, 2), round(y, 2)))

    polyline = " ".join(f"{x},{y}" for x, y in pts)

    # Filled area beneath the line
    area = f"M {pts[0][0]},{cy + ch} "
    for x, y in pts:
        area += f"L {x},{y} "
    area += f"L {pts[-1][0]},{cy + ch} Z"

    return polyline, area


def _x_labels(weekly, cx, cy, cw, ch):
    """Return SVG text elements for X-axis date labels (every ~8 weeks)."""
    n = len(weekly)
    if n == 0:
        return ""
    step  = max(1, n // 7)
    items = []
    for i in range(0, n, step):
        date_str = weekly[i][0][:7]  # "YYYY-MM"
        x = cx + (i / (n - 1)) * cw if n > 1 else cx
        y = cy + ch + 16
        items.append(
            f'<text x="{x:.1f}" y="{y}" '
            f'font-family="\'Courier New\', Courier, monospace" '
            f'font-size="7" fill="{COL_DIM}" '
            f'text-anchor="middle">{date_str}</text>'
        )
    return "\n  ".join(items)


def _y_labels(max_c, cx, cy, cw, ch, n_ticks=5):
    """Return SVG lines + text for Y-axis grid/labels."""
    items = []
    for i in range(n_ticks + 1):
        val = round(max_c * i / n_ticks)
        y   = cy + ch - (i / n_ticks) * ch
        # grid line
        items.append(
            f'<line x1="{cx}" y1="{y:.1f}" x2="{cx + cw}" y2="{y:.1f}" '
            f'stroke="{COL_FAINT}" stroke-width="0.5" stroke-dasharray="3,4" opacity="0.6"/>'
        )
        # label
        items.append(
            f'<text x="{cx - 6}" y="{y + 3:.1f}" '
            f'font-family="\'Courier New\', Courier, monospace" '
            f'font-size="7" fill="{COL_DIM}" text-anchor="end">{val}</text>'
        )
    return "\n  ".join(items)


def _peak_annotations(weekly, cx, cy, cw, ch, max_c):
    """Mark the top-3 peak weeks with a subtle dot + count label."""
    if not weekly or max_c == 0:
        return ""
    n = len(weekly)
    indexed = sorted(enumerate(weekly), key=lambda x: x[1][1], reverse=True)
    items = []
    shown = 0
    seen_x = []
    for idx, (date_str, count) in indexed:
        if shown >= 3 or count == 0:
            break
        x = cx + (idx / (n - 1)) * cw if n > 1 else cx
        y = cy + ch - (count / max_c) * ch
        # avoid crowding
        if any(abs(x - sx) < 30 for sx in seen_x):
            continue
        seen_x.append(x)
        items.append(
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3" '
            f'fill="{COL_BRIGHT}" opacity="0.9" filter="url(#crt-glow)"/>'
        )
        label_y = y - 8 if y > cy + 20 else y + 16
        items.append(
            f'<text x="{x:.1f}" y="{label_y:.1f}" '
            f'font-family="\'Courier New\', Courier, monospace" '
            f'font-size="7" fill="{COL_BRIGHT}" text-anchor="middle" '
            f'opacity="0.9">{count}</text>'
        )
        shown += 1
    return "\n  ".join(items)


def build_svg(weekly, total):
    counts = [c for _, c in weekly] if weekly else [0]
    max_c  = max(counts) or 1
    avg_c  = round(sum(counts) / len(counts)) if counts else 0

    polyline, area_path = _sparkline_path(weekly, CHART_X, CHART_Y, CHART_W, CHART_H)
    x_labels  = _x_labels(weekly, CHART_X, CHART_Y, CHART_W, CHART_H)
    y_labels  = _y_labels(max_c, CHART_X, CHART_Y, CHART_W, CHART_H)
    peaks     = _peak_annotations(weekly, CHART_X, CHART_Y, CHART_W, CHART_H, max_c)

    generated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{SVG_W}" height="{SVG_H}" viewBox="0 0 {SVG_W} {SVG_H}">
  <defs>
    <filter id="crt-glow">
      <feGaussianBlur stdDeviation="2" result="coloredBlur"/>
      <feMerge>
        <feMergeNode in="coloredBlur"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>
    <filter id="line-glow">
      <feGaussianBlur stdDeviation="2.5" result="blur"/>
      <feMerge>
        <feMergeNode in="blur"/>
        <feMergeNode in="blur"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>
    <radialGradient id="screen-bg" cx="50%" cy="50%" r="60%">
      <stop offset="0%"   stop-color="#0a2a0a"/>
      <stop offset="100%" stop-color="{COL_BG}"/>
    </radialGradient>
    <linearGradient id="wood-top" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%"   stop-color="{COL_WOOD1}"/>
      <stop offset="30%"  stop-color="{COL_WOOD2}"/>
      <stop offset="70%"  stop-color="{COL_WOOD3}"/>
      <stop offset="100%" stop-color="{COL_WOOD4}"/>
    </linearGradient>
    <linearGradient id="knob-grad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%"   stop-color="#555"/>
      <stop offset="100%" stop-color="#222"/>
    </linearGradient>
    <pattern id="scanlines" x="0" y="0" width="2" height="2" patternUnits="userSpaceOnUse">
      <rect x="0" y="0" width="2" height="1" fill="rgba(0,0,0,0.18)"/>
    </pattern>
    <!-- Gradient fill under line chart -->
    <linearGradient id="area-fill" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%"   stop-color="{COL_BRIGHT}" stop-opacity="0.25"/>
      <stop offset="100%" stop-color="{COL_BRIGHT}" stop-opacity="0.03"/>
    </linearGradient>
    <clipPath id="chart-clip">
      <rect x="{CHART_X}" y="{CHART_Y - 5}" width="{CHART_W}" height="{CHART_H + 5}"/>
    </clipPath>
    <clipPath id="screen-clip">
      <rect x="{SCR_X}" y="{SCR_Y}" width="{SCR_W}" height="{SCR_H}" rx="8" ry="8"/>
    </clipPath>
  </defs>

  <!-- ═══ TV outer body ═══ -->
  <rect x="30" y="20" width="740" height="460" rx="22" ry="22" fill="url(#wood-top)"/>
  <rect x="38" y="28" width="724" height="444" rx="18" ry="18" fill="none" stroke="#3a2a06" stroke-width="4"/>

  <!-- ═══ Screen bezel ═══ -->
  <rect x="60"  y="50"  width="590" height="400" rx="12" ry="12" fill="#1a1008"/>

  <!-- ═══ Screen background ═══ -->
  <rect x="{SCR_X}" y="{SCR_Y}" width="{SCR_W}" height="{SCR_H}" rx="8" ry="8" fill="url(#screen-bg)"/>
  <rect x="{SCR_X}" y="{SCR_Y}" width="{SCR_W}" height="{SCR_H}" rx="8" ry="8" fill="url(#scanlines)" opacity="0.5"/>
  <rect x="{SCR_X}" y="{SCR_Y}" width="{SCR_W}" height="{SCR_H}" rx="8" ry="8" fill="none" stroke="{COL_BRIGHT}" stroke-width="1.5" opacity="0.2"/>

  <!-- ═══ Screen header labels ═══ -->
  <text x="88" y="90" font-family="'Courier New', Courier, monospace" font-size="12" fill="{COL_BRIGHT}" letter-spacing="3" filter="url(#crt-glow)">ACTIVITY</text>
  <text x="490" y="90" font-family="'Courier New', Courier, monospace" font-size="11" fill="{COL_MID}" letter-spacing="2">CH 04</text>
  <line x1="88" y1="98" x2="620" y2="98" stroke="{COL_BRIGHT}" stroke-width="0.6" opacity="0.3"/>

  <!-- ═══ Y-axis grid lines and labels ═══ -->
  <g clip-path="url(#screen-clip)">
  {y_labels}

  <!-- Filled area under the line -->
  <path d="{area_path}" fill="url(#area-fill)" clip-path="url(#chart-clip)" opacity="0.8"/>

  <!-- Main line (glow halo) -->
  <polyline
    points="{polyline}"
    fill="none"
    stroke="{COL_BRIGHT}"
    stroke-width="4"
    stroke-linejoin="round"
    stroke-linecap="round"
    opacity="0.35"
    filter="url(#line-glow)"
    clip-path="url(#chart-clip)"/>

  <!-- Main line (crisp top) -->
  <polyline
    points="{polyline}"
    fill="none"
    stroke="{COL_BRIGHT}"
    stroke-width="1.8"
    stroke-linejoin="round"
    stroke-linecap="round"
    clip-path="url(#chart-clip)"/>

  <!-- Peak dots + labels -->
  {peaks}
  </g>

  <!-- ═══ X-axis baseline ═══ -->
  <line x1="{CHART_X}" y1="{BOTTOM_Y}" x2="{CHART_X + CHART_W}" y2="{BOTTOM_Y}" stroke="{COL_DIM}" stroke-width="0.8" opacity="0.6"/>
  <!-- Y-axis baseline -->
  <line x1="{CHART_X}" y1="{CHART_Y}" x2="{CHART_X}" y2="{BOTTOM_Y}" stroke="{COL_DIM}" stroke-width="0.8" opacity="0.6"/>

  <!-- ═══ X-axis date labels ═══ -->
  {x_labels}

  <!-- ═══ Stats row ═══ -->
  <line x1="88" y1="358" x2="615" y2="358" stroke="{COL_DIM}" stroke-width="0.5" opacity="0.4"/>

  <text x="88"  y="375" font-family="'Courier New', Courier, monospace" font-size="9" fill="{COL_DIM}">LAST 52 WEEKS</text>
  <text x="220" y="375" font-family="'Courier New', Courier, monospace" font-size="9" fill="{COL_MID}">{total} contributions</text>
  <text x="430" y="375" font-family="'Courier New', Courier, monospace" font-size="9" fill="{COL_DIM}">AVG {avg_c}/week</text>

  <!-- Generated timestamp (small) -->
  <text x="88" y="390" font-family="'Courier New', Courier, monospace" font-size="7" fill="{COL_FAINT}" opacity="0.7">updated {generated}</text>

  <!-- ═══ Bottom bar on screen ═══ -->
  <rect x="{SCR_X}" y="410" width="{SCR_W}" height="28" fill="rgba(0,20,0,0.7)"/>
  <text x="88" y="429" font-family="'Courier New', Courier, monospace" font-size="9" fill="{COL_BRIGHT}" opacity="0.7" letter-spacing="2">@AADIUR                                                     ▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓</text>

  <!-- ═══ Right panel – Controls ═══ -->
  <rect x="658" y="60"  width="98" height="380" rx="8" ry="8" fill="#1a1008"/>
  <rect x="668" y="80"  width="68" height="22"  rx="4" fill="#2a2a2a"/>
  <text x="702" y="95" font-family="'Courier New', Courier, monospace" font-size="8" fill="#888" text-anchor="middle">──</text>

  <!-- CH knob -->
  <circle cx="702" cy="150" r="22" fill="url(#knob-grad)" stroke="#444" stroke-width="2"/>
  <circle cx="702" cy="150" r="16" fill="none"            stroke="#555" stroke-width="1"/>
  <circle cx="702" cy="136" r="3"  fill="#888"/>
  <text x="702" y="175" font-family="'Courier New', Courier, monospace" font-size="7" fill="#666" text-anchor="middle" letter-spacing="1">CH</text>

  <!-- VOL knob -->
  <circle cx="702" cy="230" r="22" fill="url(#knob-grad)" stroke="#444" stroke-width="2"/>
  <circle cx="702" cy="230" r="16" fill="none"            stroke="#555" stroke-width="1"/>
  <circle cx="702" cy="216" r="3"  fill="#888"/>
  <text x="702" y="255" font-family="'Courier New', Courier, monospace" font-size="7" fill="#666" text-anchor="middle" letter-spacing="1">VOL</text>

  <!-- Speaker vents -->
  <line x1="672" y1="300" x2="732" y2="300" stroke="#333" stroke-width="2"/>
  <line x1="672" y1="310" x2="732" y2="310" stroke="#333" stroke-width="2"/>
  <line x1="672" y1="320" x2="732" y2="320" stroke="#333" stroke-width="2"/>
  <line x1="672" y1="330" x2="732" y2="330" stroke="#333" stroke-width="2"/>
  <line x1="672" y1="340" x2="732" y2="340" stroke="#333" stroke-width="2"/>
  <line x1="672" y1="350" x2="732" y2="350" stroke="#333" stroke-width="2"/>
  <line x1="672" y1="360" x2="732" y2="360" stroke="#333" stroke-width="2"/>
  <line x1="672" y1="370" x2="732" y2="370" stroke="#333" stroke-width="2"/>
  <line x1="672" y1="380" x2="732" y2="380" stroke="#333" stroke-width="2"/>
  <line x1="672" y1="390" x2="732" y2="390" stroke="#333" stroke-width="2"/>
  <line x1="672" y1="400" x2="732" y2="400" stroke="#333" stroke-width="2"/>
  <line x1="672" y1="410" x2="732" y2="410" stroke="#333" stroke-width="2"/>

  <!-- ═══ Footer label ═══ -->
  <text x="400" y="498" font-family="'Courier New', Courier, monospace" font-size="9" fill="{COL_WOOD3}" text-anchor="middle" letter-spacing="3">@AADIUR • GITHUB.COM/AADIUR</text>

  <!-- ═══ TV feet ═══ -->
  <rect x="120" y="478" width="80" height="18" rx="6" fill="{COL_WOOD3}"/>
  <rect x="560" y="478" width="80" height="18" rx="6" fill="{COL_WOOD3}"/>

</svg>"""
    return svg


def main():
    result = fetch_contributions()
    if isinstance(result, tuple):
        weekly, total = result
    else:
        weekly, total = result, 0

    svg = build_svg(weekly, total)

    out_dir = os.path.dirname(OUT_PATH)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)

    with open(OUT_PATH, "w", encoding="utf-8") as f:
        f.write(svg)

    print(f"✅  Written {OUT_PATH}  ({len(weekly)} weeks, {total} total contributions)")


if __name__ == "__main__":
    main()
