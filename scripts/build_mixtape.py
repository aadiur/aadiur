#!/usr/bin/env python3
"""Builds the mixtape profile cards, and the README tracklist, from live GitHub data.

Usage:  GITHUB_TOKEN=... python scripts/build_mixtape.py
Only the standard library is needed. If GitHub cannot be reached the script
fails and the existing cards are left as they are; it never invents numbers.

New public repositories join the tracklist by themselves, right after track 01.
Deleted, private or renamed ones are dropped or renamed. A repository without an
entry in DIAGRAMS gets a diagram drawn from its real folders and languages.
"""
import base64
import json
import os
import re
import urllib.request
from datetime import date
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets"
ICONS = json.loads((ROOT / "scripts/icons.json").read_text(encoding="utf-8"))

# ── CONTENT ──────────────────────────────────────────────────────────────────
USER = "aadiur"
NAME = "Aadi Ur"
BIO = ["B.Tech CSE @ Amrita Vishwa Vidyapeetham. Exploring computer",
       "networks, DSA & modern C++. Building AI-powered projects.",
       "Open to internships & collaboration."]

SLOT = 10       # seconds each track plays
MAX_TRACKS = 8  # rows that fit beside the cassette
FEATURED = [    # playing order; new repositories slot in after the first
    "IDEA-Amrita/Campus-Knowledge-OS", "karthikm-ux/ZeroTray", "S-BIT06/VIGILANTE", "Minnolter12/SortSense",
    "aadiur/Findora", "aadiur/DevFind", "aadiur/LeetCode-Visualizer", "aadiur/Rubiks-cube-solver",
]
HIDDEN = {"aadiur/aadiur", "aadiur/Coding-Challenge", "aadiur/ReviewPulse", "aadiur/FileParserProj"}

# Every project is drawn on the same two-lane layout:
#   top     (lane name, first box, second box, main blue box, up to 3 result boxes)
#   back    label of the arrow from the first result back to the second box, or None
#   link    label of the arrow from the main box down to the store
#   low     (lane name, 2 or 3 columns of up to 3 boxes, store)
#   reverse True when the lower lane reads right to left, out of the store
DIAGRAMS = {
    "Campus-Knowledge-OS": dict(
        top=("ASK", ("Student or staff", "asks a question"), ("Next.js frontend", "calls the API"), ("FastAPI RAG backend", ""),
             [("Evaluation", "cites or abstains"), ("LLM synthesis", "from evidence only"), ("Access control", "checks every query")]),
        back="returns a cited answer, or abstains", link="retrieves evidence",
        low=("INGEST", [[("Institutional documents", "official sources")], [("Shared ingestion", "extract · chunk · embed")],
                        [("Curriculum engine", "writes chunks"), ("Notice engine", "writes versions"), ("PYQ engine", "writes questions")]],
             ("PostgreSQL + pgvector", "knowledge store"))),
    "ZeroTray": dict(
        top=("SEND", ("Customer", "scans the shop's QR"), ("Web app", "encrypts in the browser"), ("Relay", "never holds a key"),
             [("Job status", "watched while printing"), ("Single-use QR", "one job per code"), ("Early deletion", "before decryption")]),
        back="warns the customer if printing goes wrong", link="stores encrypted files only",
        low=("PRINT", [[("Printer", "silent, chosen pages only")],
                       [("Full Blind", "document never shown"), ("Safe Preview", "marked parts blacked out")],
                       [("Shop app", "decrypts in memory")]], ("Encrypted files", "deleted after download")), reverse=True),
    "VIGILANTE": dict(
        top=("PLAN", ("You", "set window and budget"), ("Web dashboard", "Fastify + React"), ("Control", "runs the night"),
             [("Reporter", "morning report"), ("Planner", "safe issues, every hour"), ("Pre-scan", "checks before the start")]),
        back="shows the morning report", link="queues safe tasks",
        low=("FIX", [[("Worker A", "active"), ("Worker B", "standby, takes over")], [("Tirion agent", "small, guarded fixes")],
                     [("Test suite", "must pass"), ("SonarQube gate", "checks the exact commit"), ("Pull request", "only if all checks pass")]],
             ("PostgreSQL", "tasks + checkpoints"))),
    "SortSense": dict(
        top=("INSTRUCT", ("You", "describe how to organise"), ("Instruction parser", "local Gemma 4"), ("Organisation planner", ""),
             [("Preview", "approve, edit or reject"), ("Path validator", "blocks unsafe folders"), ("Undo history", "1-click rollback")]),
        back=None, link="moves approved files",
        low=("WATCH", [[("New download", "browser or WhatsApp")], [("Text + Gemma 4", "analysed offline")],
                       [("Folder search", "confident match"), ("Review queue", "when unsure")]], ("Sorted folders", "on your own disk"))),
    "Findora": dict(
        top=("SEARCH", ("You", "press Ctrl + Alt + F"), ("WPF desktop app", "C# .NET 8"), ("Python search engine", ""),
             [("Exact + prefix", "B+ Tree lookup"), ("Substring", "anywhere in the name"), ("Fuzzy match", "forgives typos")]),
        back="returns ranked files as you type", link="looks up the index",
        low=("INDEX", [[("Windows drives", "files and folders")],
                       [("Scanner", "first full index"), ("Watcher", "live file events"), ("Reconciler", "changes while closed")],
                       [("Mutation queue", "one writer at a time")]], ("B+ Tree + SQLite", "in memory + saved"))),
    "DevFind": dict(
        top=("ASK", ("Developer", "query or bug report"), ("Streamlit app", "search + triage"), ("Search + RAG service", ""),
             [("RAG assistant", "optional LLM"), ("Hybrid search", "vectors + BM25"), ("Duplicate finder", "distance threshold")]),
        back="returns a cited answer", link="retrieves issues + guides",
        low=("INGEST", [[("GitHub issues", "REST sync"), ("Manual issues", "added in the app"), ("Knowledge docs", "guides + incident notes")],
                        [("Validation", "clean + normalise")], [("Stable IDs", "no repeats on re-sync")]],
             ("Weaviate", "vectors + keyword index"))),
    "LeetCode-Visualizer": dict(
        top=("RUN", ("You", "press run or just type"), ("Web app or extension", "one shared engine"), ("Python interpreter", ""),
             [("Renderer", "animated DOM / SVG"), ("Detector", "stack, tree, graph…"), ("Snapshots", "one per step")]),
        back="animates every step on the page", link="walks the syntax tree",
        low=("PARSE", [[("Web editor", "live typing"), ("LeetCode page", "code extractor")], [("Lexer", "indent-aware tokens")],
                       [("Parser", "recursive descent + Pratt")]], ("Syntax tree", "built in the browser"))),
    "Rubiks-cube-solver": dict(
        top=("SOLVE", ("You", "turn a face"), ("3D cube", "Three.js + WebGL"), ("Live rerouter", ""),
             [("Hint overlay", "next best move"), ("IDA* search", "graph solver"), ("Layer by layer", "7-step solver")]),
        back="shows the next move, even after a wrong turn", link="reads the position",
        low=("SET UP", [[("Scrambler", "random WCA moves"), ("State editor", "enter your real cube"), ("Manual turns", "drag or click")],
                        [("Move engine", "permutation maths")]], ("Cube state", "current position"))),
}

EXPERIENCE = [
    ("2026 – Present", "Project Lead & Co-Ideator, Campus Knowledge OS", "iDEA Club, Amrita Vishwa Vidyapeetham",
     ["Leading an academic intelligence platform for curriculum, notices and PYQs.",
      "Scoping the MVP around RAG, vector search and PostgreSQL."]),
    ("2026 – Present", "Technical, Event Management & Resource Teams", "Agentblazer – Salesforce Club, Amrita",
     ["Contributing to technical initiatives, events and resource coordination."]),
    ("Expected 2029", "B.Tech, Computer Science and Engineering", "Amrita Vishwa Vidyapeetham, Coimbatore",
     ["CGPA 7.70. Networks, DSA, OOP, DBMS, operating systems, graph theory."]),
]

# ── STYLE ────────────────────────────────────────────────────────────────────
W = 854
BLUE, NAVY, CREAM, INK = "#3873a3", "#264f72", "#f0e8d6", "#1b1d23"
SOFT, RULE, CELL = "#5b5a55", "#ddd4bf", "#dbd2bc"
SANS = "'Segoe UI',-apple-system,BlinkMacSystemFont,'Noto Sans',Helvetica,Arial,sans-serif"
MONO = "ui-monospace,SFMono-Regular,Consolas,'Liberation Mono',Menlo,monospace"
LANG = {  # icon, badge colour, bar colour
    "Python": ("python", "#3873a3"), "JavaScript": ("javascript", "#9a953c"), "HTML": ("html5", "#d63d26"),
    "C#": ("dotnet", "#7347d6"), "C": ("c", "#555555"), "C++": ("cplusplus", "#c2457a"),
}


def t(x, y, s, size=13, fill=INK, w=400, font="s", anchor="start", sp=0):
    return (f'<text x="{x}" y="{y}" class="{font}" font-size="{size}" font-weight="{w}" fill="{fill}"'
            + (f' text-anchor="{anchor}"' if anchor != "start" else "")
            + (f' letter-spacing="{sp}"' if sp else "") + f'>{escape(s)}</text>')


def badge(x, y, lang, size=18):
    if lang not in LANG:
        return ""
    icon, colour = LANG[lang]
    pad = size * .2
    return (f'<rect x="{x}" y="{y}" width="{size}" height="{size}" rx="4" fill="{colour}"/>'
            f'<path transform="translate({x + pad:.1f} {y + pad:.1f}) scale({(size - 2 * pad) / 24:.4f})" '
            f'fill="#fff" d="{ICONS[icon]}"/>')


def fit(s, n):
    return s if len(s) <= n else s[:n - 1].rstrip() + "…"


def svg(h, label, body, css="", w=W):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{w}" '
            f'height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{escape(label, quote=True)}">'
            f'<style>.s{{font-family:{SANS}}}.m{{font-family:{MONO}}}{css}'
            f'@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>{body}</svg>')


def card(h, title, label, body, css=""):
    frame = (f'<clipPath id="c"><rect width="{W}" height="{h}" rx="13"/></clipPath>'
             f'<g clip-path="url(#c)"><rect width="{W}" height="{h}" fill="{CREAM}"/>'
             f'<rect width="{W}" height="33" fill="{BLUE}"/></g>'
             + t(35, 21, title.upper(), 11.5, "#fff", 700, "m", sp=1))
    return svg(h, label, frame + body, css)


# ── CARDS ────────────────────────────────────────────────────────────────────
def slot_css(n):
    """Shows item i of n for SLOT seconds in turn. Every image uses this same clock."""
    if n < 2:
        return ".k0{opacity:1}"
    share = 100 / n
    css = (f"@keyframes s{{0%{{opacity:0}}.4%,{share:.3f}%{{opacity:1}}{share + .4:.3f}%,100%{{opacity:0}}}}"
           f".k{{opacity:0;animation:s {n * SLOT}s linear infinite}}.k0{{opacity:1}}")
    return css + "".join(f".k{i}{{animation-delay:{-((n - i) % n) * SLOT}s}}" for i in range(n))


def cassette(d, only=None):
    """Plays every track in turn, or stays on one of them for its track page."""
    deck = d["deck"]
    o = ['<rect width="416" height="270" rx="16" fill="#1d1f29"/>',
         '<rect x="7" y="7" width="402" height="256" rx="11" fill="#21232e" stroke="#3a3d4d"/>',
         f'<clipPath id="l"><rect x="29" y="25" width="358" height="145" rx="7"/></clipPath>'
         f'<g clip-path="url(#l)"><rect x="29" y="25" width="358" height="145" fill="{CREAM}"/>'
         f'<rect x="29" y="25" width="358" height="25" fill="{BLUE}"/></g>',
         t(45, 81, NAME, 23, INK, 800), t(45, 104, f'Greatest hits, {date.today().year}', 14, SOFT),
         avatar(346, 82, 26, "#fff", 3, d["avatar"], "a"),
         '<rect x="87" y="116" width="243" height="45" rx="22.5" fill="#14151b"/>'
         '<path d="M116 155 L300 156" stroke="#3b2620" stroke-width="2.5"/>']
    for cx, r in ((116, 14), (300, 18)):  # the take-up reel holds more tape
        teeth = "".join(f'<rect x="-1.6" y="-9" width="3.2" height="6" rx="1" transform="rotate({a})"/>'
                        for a in range(0, 360, 60))
        o.append(f'<circle cx="{cx}" cy="138.5" r="{r}" fill="#3b2620"/><g transform="translate({cx} 138.5)">'
                 f'<g class="reel" fill="{CREAM}"><circle r="4.6"/>{teeth}</g></g>')
    o += ['<path d="M39 189 l8 4.5 -8 4.5z" fill="#3fb950"/>', t(55, 198, "NOW PLAYING", 11, "#3fb950", 400, "m", sp=1),
          '<rect x="39" y="229" width="338" height="4" rx="2" fill="#3a3d4d"/>',
          f'<rect class="prog" x="39" y="229" width="338" height="4" rx="2" fill="{BLUE}"/>']
    for i, r in enumerate(deck):
        if only not in (None, i):
            continue
        lang = r["lang"] if r["lang"] in LANG else d["langs"][0][0]
        o.append(f'<g class="{"" if only == i else f"k k{i}"}"><path transform="translate(43 30.5) scale(.6)" fill="#fff" d="{ICONS[LANG[lang][0]]}"/>'
                 + t(64, 42, f"SIDE A · {lang.upper()}", 11.5, "#fff", 700, "m", sp=1)
                 + t(39, 219, fit(r["name"], 30), 15, "#fff", 700)
                 + t(377, 219, f'{i + 1:02d}/{len(deck):02d}  ★ {r["stars"]}', 11, "#9aa0ac", 400, "m", "end") + "</g>")
    o += [f'<circle cx="{x}" cy="250" r="5.5" fill="#15161d"/>' for x in (68, 165, 262, 359)]
    css = ("@keyframes r{to{transform:rotate(360deg)}}.reel{animation:r 5s linear infinite}"
           "@keyframes p{from{transform:scaleX(0)}}.prog{transform-box:fill-box;transform-origin:left;"
           f"animation:p {SLOT}s linear infinite}}") + slot_css(len(deck))
    return svg(270, "Cassette playing " + ", ".join(r["name"] for r in deck), "".join(o), css, 416)


ROW_W, ROW_H, HEAD_H = 360, 31, 34
PANEL_H = 297  # just taller than the cassette beside it, which keeps the buttons under the cassette


def slice_(h, body, label, css="", corners=""):
    """One strip of the dark tracklist panel. Strips stack without gaps, and each is its own link."""
    r = 13
    path = {"top": f"M0 {h}V{r}a{r} {r} 0 0 1 {r} -{r}H{ROW_W - r}a{r} {r} 0 0 1 {r} {r}V{h}z",
            "bottom": f"M0 0V{h - r}a{r} {r} 0 0 0 {r} {r}H{ROW_W - r}a{r} {r} 0 0 0 {r} -{r}V0z",
            "": f"M0 0H{ROW_W}V{h}H0z"}[corners]
    return svg(h, label, f'<path d="{path}" fill="#0d1117"/>' + body, css, ROW_W)


def track_row(d, i):
    r, n = d["deck"][i], len(d["deck"])
    known = r["lang"] in LANG
    bars = "".join(f'<rect class="eq" style="animation-delay:{k * -.35}s" x="{8 + k * 4}" y="9" width="3" height="12" fill="#4f93cc"/>'
                   for k in range(3))
    body = (f'<g class="k k{i}"><rect x="2" y="1" width="{ROW_W - 4}" height="{ROW_H - 2}" rx="6" fill="#1b2a3a"/>{bars}</g>'
            + t(26, 20.5, f"{i + 1:02d}", 11, "#8b949e", 400, "m") + badge(54, 6.5, r["lang"])
            + t(80 if known else 54, 21, fit(r["name"], 27), 15, "#f0f6fc", 600)
            + t(ROW_W - 12, 20.5, f'★ {r["stars"]}', 11.5, "#8b949e", 400, "m", "end"))
    css = ("@keyframes e{50%{transform:scaleY(.3)}}.eq{transform-box:fill-box;transform-origin:bottom;"
           "animation:e 1s ease-in-out infinite}") + slot_css(n)
    return slice_(ROW_H, body, f'{r["name"]}, {r["stars"]} stars', css)


def wave(d):
    weeks = d["weeks"][-52:]
    top = max(weeks) or 1
    o = [f'<rect width="{W}" height="118" rx="13" fill="#0d1117"/>']
    for i, n in enumerate(weeks):
        h = 4 + 66 * n / top
        o.append(f'<rect class="bar" style="animation-delay:{i * .015:.2f}s" x="{8 + i * 16.13:.1f}" y="{82 - h:.1f}" '
                 f'width="13.3" height="{h:.1f}" rx="1.5" fill="{BLUE if n == top else "#2b5678"}"/>')
    o.append(t(8, 103, f'equalizer: 52 weeks of contributions · {d["total"]} total', 11, "#8b949e", 400, "m"))
    return svg(118, f"52 weeks of contributions, {d['total']} total", "".join(o),
               "@keyframes b{from{transform:scaleY(0)}}.bar{transform-box:fill-box;transform-origin:bottom;animation:b .7s ease-out backwards}")


def avatar(cx, cy, r, ring, width, data, cid):
    return (f'<clipPath id="{cid}"><circle cx="{cx}" cy="{cy}" r="{r}"/></clipPath>'
            f'<image x="{cx - r}" y="{cy - r}" width="{2 * r}" height="{2 * r}" clip-path="url(#{cid})" href="{data}" xlink:href="{data}"/>'
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{ring}" stroke-width="{width}"/>')


def liner(d):
    o = [t(35, 84, NAME, 28, INK, 800)]
    o += [t(35, 114 + i * 22, line, 15.5, SOFT) for i, line in enumerate(BIO)]
    o += [t(35, 191, f'Malappuram · Amrita School of Computing · {d["followers"]} followers · {d["repos"]} repositories',
            12, SOFT, 400, "m"), avatar(758, 122, 62, BLUE, 4, d["avatar"], "a")]
    return card(218, "Liner notes", f"About {NAME}. " + " ".join(BIO), "".join(o))


def genres(d):
    top = d["langs"][0][1]
    o = []
    for i, (name, share) in enumerate(d["langs"]):
        y = 56 + i * 35
        lit = max(1, round(24 * share / top))
        o += [badge(35, y, name, 21), t(67, y + 16, name, 14.5, INK, 600),
              t(819, y + 15, f"{share:.0%}", 13, SOFT, 400, "m", "end")]
        o += [f'<rect x="{223 + k * 21.8:.1f}" y="{y + 1.5}" width="18" height="18" rx="2" '
              f'fill="{LANG[name][1] if k < lit else CELL}"/>' for k in range(24)]
    return card(56 + len(d["langs"]) * 35 + 14, "Genres", "Languages: " + ", ".join(f"{n} {s:.0%}" for n, s in d["langs"]), "".join(o))


def equalizer(d):
    weeks = d["weeks"][-26:]
    top = max(weeks) or 1
    o = []
    for i, n in enumerate(weeks):
        h = 3 + 100 * n / top
        fill = CELL if not n else NAVY if n > top * .6 else "#739dbf" if n > top * .25 else "#a5bfd6"
        o.append(f'<rect x="{35 + i * 20.6:.1f}" y="{165 - h:.1f}" width="15" height="{h:.1f}" rx="1.5" fill="{fill}"/>')
    for i, (k, v) in enumerate((("PLAYS THIS YEAR", str(d["total"])), ("LONGEST PLAY", f'{d["longest"]} days'),
                                ("DAYS IN STUDIO", f'{d["active"]} days'))):
        o += [t(620, 66 + i * 43, k, 10.5, SOFT, 400, "m", sp=1), t(620, 87 + i * 43, v, 19, INK, 800)]
    o.append(f'<path d="M35 194.5H819" stroke="{RULE}"/>')
    # contribution calendar, one column per week
    ramp = [CELL, "#a5bfd6", "#739dbf", BLUE, "#1f4362"]
    cal = d["calendar"][-53:]
    step, x0, y0, seen = 14.15, 70, 226, None
    for c, week in enumerate(cal):
        month = date.fromisoformat(week[0]["date"]).strftime("%b")
        if month != seen and all(date.fromisoformat(w[0]["date"]).strftime("%b") == month for w in cal[c:c + 3]) and c < len(cal) - 2:
            o.append(t(round(x0 + c * step, 1), 217, month, 10, SOFT, 400, "m"))
        seen = month
        for day in week:
            n = day["contributionCount"]
            r = (date.fromisoformat(day["date"]).weekday() + 1) % 7
            lvl = 0 if not n else 1 if n < 3 else 2 if n < 6 else 3 if n < 12 else 4
            o.append(f'<rect x="{x0 + c * step:.1f}" y="{y0 + r * step:.1f}" width="11.4" height="11.4" rx="2" fill="{ramp[lvl]}"/>')
    o += [t(35, round(y0 + r * step + 9.5, 1), s, 10, SOFT, 400, "m") for r, s in ((1, "Mon"), (3, "Wed"), (5, "Fri"))]
    o.append(t(708, 347, "Less", 10, SOFT, 400, "m", "end"))
    o += [f'<rect x="{716 + i * 14.2:.1f}" y="338" width="11.4" height="11.4" rx="2" fill="{c}"/>' for i, c in enumerate(ramp)]
    o.append(t(819, 347, "More", 10, SOFT, 400, "m", "end"))
    return card(368, "Equalizer · Contributions", f"{d['total']} contributions in the last year, longest streak {d['longest']} days", "".join(o))


def experience(_):
    o, y, marks = [], 68, []
    for when, role, org, points in EXPERIENCE:
        marks.append(y - 5)
        o += [t(35, y, when, 12, NAVY, 700, "m"), t(200, y, role, 16, INK, 700), t(200, y + 21, org, 13.5, BLUE, 600)]
        o += [t(200, y + 44 + i * 20, p, 13.5, SOFT) for i, p in enumerate(points)]
        y += 44 + len(points) * 20 + 22
    line = f'<path d="M174 {marks[0]}V{marks[-1]}" stroke="{CELL}" stroke-width="2"/>'
    dots = "".join(f'<circle cx="174" cy="{m}" r="5" fill="{BLUE}" stroke="{CREAM}" stroke-width="3"/>' for m in marks)
    return card(y - 20, "Session credits · Experience & education",
                "; ".join(f"{r}, {g}, {w}" for w, r, g, _ in EXPERIENCE), line + dots + "".join(o))


def box(x, y, a, b="", fill="#f7f1e3", ink=INK, w=170, h=38):
    mid = y + h / 2
    return (f'<rect x="{x + .5}" y="{y + .5}" width="{w}" height="{h}" rx="7" fill="{fill}" stroke="{NAVY if fill != "#f7f1e3" else "#c9bfa6"}"/>'
            + t(x + w / 2, mid - 2 if b else mid + 5, fit(a, 24), 12.5, ink, 700, anchor="middle")
            + (t(x + w / 2, mid + 12, fit(b, 26), 10, ink if ink != INK else SOFT, 400, "m", "middle") if b else ""))


def line(p, arrow=True):
    return f'<path d="{p}" fill="none" stroke="{NAVY}" stroke-width="1.4"' + (' marker-end="url(#h)"' if arrow else "") + "/>"


def note(x, y, s, anchor="middle"):
    return t(x, y, s, 10, SOFT, 400, "m", anchor)


def draw(top, low, link, back=None, reverse=False):
    """Two lanes on a four-column grid. The main box reads from, or writes to, the store below it."""
    xs, w, h = (35, 239, 443, 649), 170, 38
    A, B, C, D = xs
    rows = lambda n, mid: [mid + (k - (n - 1) / 2) * 50 for k in range(n)]  # box centres
    name, first, second, hub, outs = top
    o = [t(35, 62, name, 11, BLUE, 700, "m", sp=1.5), line(f"M{A + w} 149H{B}"), line(f"M{B + w} 149H{C}")]
    ys = rows(len(outs), 149)
    o += [line(f"M{C + w} 149H{D}" if y == 149 else f"M{C + w} 149H{D - 18}V{y}H{D}") for y in ys]
    if back:
        o += [line(f"M{D + 85} {ys[0] - 19}V66H{B + 85}V130"), note((B + D) / 2 + 85, 59, back)]
    o += [box(A, 130, *first), box(B, 130, *second), box(C, 130, *hub, BLUE, "#fff")]
    o += [box(D, y - 19, *b) for y, b in zip(ys, outs)]

    lane, cols, store = low
    at = xs[:3] if len(cols) == 3 else (B, C)[-len(cols):]
    o += [t(35, 279, lane, 11, BLUE, 700, "m", sp=1.5),
          line(f"M{C + 85} 168V248H{D + 85}V322"), note(C + 95, 241, link, "start")]
    stops = [(x, rows(len(c), 359)) for x, c in zip(at, cols)] + [(D, [359])]
    for (x1, y1), (x2, y2) in zip(stops, stops[1:]):
        spine = x2 - 17
        if len(y1) > 1 or len(y2) > 1:
            both = y1 + y2
            o.append(line(f"M{spine} {min(both)}V{max(both)}", False))
        if reverse:
            o += [line(f"M{x2} {y}H{spine}", False) for y in y2] + [line(f"M{spine} {y}H{x1 + w}") for y in y1]
        else:
            o += [line(f"M{x1 + w} {y}H{spine}", False) for y in y1] + [line(f"M{spine} {y}H{x2}") for y in y2]
    for (x, ys), col in zip(stops, cols):
        o += [box(x, y - 19, *b) for y, b in zip(ys, col)]
    o += [f'<path d="M{D} 334V386a85 11 0 0 0 170 0V334" fill="{BLUE}" stroke="{NAVY}"/>'
          f'<ellipse cx="{D + 85}" cy="334" rx="85" ry="11" fill="#5b8fba" stroke="{NAVY}"/>',
          t(D + 85, 368, fit(store[0], 24), 12.5, "#fff", 700, anchor="middle"), t(D + 85, 384, fit(store[1], 26), 10, "#fff", 400, "m", "middle")]
    return "".join(o)


def auto_diagram(r):
    """For a repository nobody has drawn yet: the same layout, filled only with facts from GitHub."""
    shown = [e for e in r["entries"] if not e["name"].startswith(".")]
    folders = [(e["name"], "folder") for e in shown if e["type"] == "tree"][:3]
    files = [(e["name"], "file") for e in shown if e["type"] != "tree"][:3]
    langs = [(n, "language") for n, _ in r["langs"][:3]]
    return dict(top=("PROJECT", (r["full"].split("/")[0], "owner"), (r["lang"] or "Documents", "main content"), (r["name"], "repository"),
                     folders or files or langs), link="lives on GitHub",
                low=("CONTENTS", [c for c in (langs, files) if c] or [[("No files yet", "")]], ("GitHub", r["full"])))


def slide(d, i):
    r, n = d["deck"][i], len(d["deck"])
    return (t(35, 21, f'NOW PLAYING · HOW {fit(r["name"], 40).upper()} WORKS', 11.5, "#fff", 700, "m", sp=1)
            + t(819, 21, f"{i + 1:02d}/{n:02d}", 11.5, "#fff", 700, "m", "end", 1) + draw(**(DIAGRAMS.get(r["name"]) or auto_diagram(r))))


def diagram(d, only=None):
    """All projects in turn, or one of them standing still for its track page."""
    n = len(d["deck"])
    arrow = ('<defs><marker id="h" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto">'
             f'<path d="M0 0L8 4L0 8z" fill="{NAVY}"/></marker></defs>')
    if only is not None:
        return card(452, "", f'How {d["deck"][only]["name"]} works', arrow + slide(d, only))
    body = "".join(f'<g class="k k{i}">{slide(d, i)}</g>' for i in range(n))
    return card(452, "", "How each project works: " + ", ".join(r["name"] for r in d["deck"]), arrow + body, slot_css(n))


def button(kind):
    """Player button for the previous or next track."""
    back = kind == "prev"
    icon = '<path d="M{0} 26l-9 6 9 6zM{1} 26h2.5v12h-2.5z"/>' if back else '<path d="M{0} 26l9 6 -9 6zM{1} 26h2.5v12h-2.5z"/>'
    icon = icon.format(*((66, 53) if back else (131, 142)))
    text = t(76, 36, "PREVIOUS", 12, "#f0f6fc", 700, "m", sp=1) if back else t(121, 36, "NEXT", 12, "#f0f6fc", 700, "m", "end", 1)
    return svg(54, "Previous track" if back else "Next track",
               f'<rect x=".5" y="10.5" width="197" height="43" rx="10" fill="#21232e" stroke="#3a3d4d"/><g fill="#4f93cc">{icon}</g>{text}', "", 198)


# ── DATA ─────────────────────────────────────────────────────────────────────
REPO = ("nameWithOwner name isPrivate isFork createdAt description stargazerCount primaryLanguage{name} "
        "languages(first:20,orderBy:{field:SIZE,direction:DESC}){edges{size node{name}}} "
        'object(expression:"HEAD:"){... on Tree{entries{name type}}}')


def pick(owned, featured):
    """Track 01, then new repositories (newest first), then the rest of FEATURED."""
    featured = [r for r in featured if r and not r["isPrivate"]]
    seen = {r["nameWithOwner"] for r in featured} | HIDDEN
    new = [r for r in owned if r["nameWithOwner"] not in seen and r["object"]]  # skip repositories with no commits
    return [{
        "full": r["nameWithOwner"], "name": r["name"], "stars": r["stargazerCount"],
        "lang": (r["primaryLanguage"] or {}).get("name"), "about": (r["description"] or "").strip(),
        "langs": [(e["node"]["name"], e["size"]) for e in r["languages"]["edges"]],
        "entries": (r["object"] or {}).get("entries", []),
    } for r in (featured[:1] + new + featured[1:])[:MAX_TRACKS]]


def fetch():
    token = os.environ["GITHUB_TOKEN"]
    aliases = " ".join('r%d:repository(owner:"%s",name:"%s"){%s}' % (i, *full.split("/"), REPO) for i, full in enumerate(FEATURED))
    query = f'''{{user(login:"{USER}"){{avatarUrl(size:240) followers{{totalCount}}
      repositories(first:100,ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC,orderBy:{{field:CREATED_AT,direction:DESC}}){{totalCount nodes{{{REPO}}}}}
      contributionsCollection{{contributionCalendar{{totalContributions weeks{{contributionDays{{date contributionCount}}}}}}}}}} {aliases}}}'''
    req = urllib.request.Request("https://api.github.com/graphql", json.dumps({"query": query}).encode(),
                                 {"Authorization": f"bearer {token}", "User-Agent": "mixtape-readme"})
    res = json.load(urllib.request.urlopen(req, timeout=30))
    # a featured repository that was deleted or made private is expected; anything else is a real failure
    bad = [e for e in res.get("errors", []) if e.get("type") != "NOT_FOUND" or not re.fullmatch(r"r\d+", str(e.get("path", [""])[0]))]
    if bad:
        raise SystemExit(f"GitHub returned errors: {bad}")
    data, user = res["data"], res["data"]["user"]
    img = urllib.request.urlopen(user["avatarUrl"], timeout=30)
    mime = img.headers.get_content_type()

    size = {}
    for repo in user["repositories"]["nodes"]:
        for e in repo["languages"]["edges"]:
            size[e["node"]["name"]] = size.get(e["node"]["name"], 0) + e["size"]
    total = sum(size.values())
    langs = sorted(((n, s / total) for n, s in size.items() if n in LANG), key=lambda x: -x[1])[:6]

    cal = user["contributionsCollection"]["contributionCalendar"]
    weeks = [w["contributionDays"] for w in cal["weeks"]]
    longest = run = active = 0
    for day in (x for w in weeks for x in w):
        run = run + 1 if day["contributionCount"] else 0
        active += bool(day["contributionCount"])
        longest = max(longest, run)
    return {
        "avatar": f"data:{mime};base64," + base64.b64encode(img.read()).decode(),
        "followers": user["followers"]["totalCount"], "repos": user["repositories"]["totalCount"],
        "langs": langs, "calendar": weeks, "weeks": [sum(x["contributionCount"] for x in w) for w in weeks],
        "total": cal["totalContributions"], "longest": longest, "active": active,
        "deck": pick(user["repositories"]["nodes"], [data[f"r{i}"] for i in range(len(FEATURED))]),
    }


def build(d):
    """Returns {file name: content} for every generated image."""
    files = {"cassette": cassette(d), "tracklist": slice_(HEAD_H, t(26, 23, "TRACKLIST", 11.5, "#3fb950", 400, "m", sp=1.2), "Tracklist", corners="top"),
             "tracklist-end": slice_(PANEL_H - HEAD_H - ROW_H * len(d["deck"]), "", "", corners="bottom"),
             "wave": wave(d), "liner-notes": liner(d), "experience": experience(d), "equalizer": equalizer(d),
             "genres": genres(d), "diagram": diagram(d), "prev": button("prev"), "next": button("next")}
    for i in range(len(d["deck"])):
        files.update({f"track-{i + 1:02d}": track_row(d, i), f"cassette-{i + 1:02d}": cassette(d, i), f"diagram-{i + 1:02d}": diagram(d, i)})
    return {f"{k}.svg": v for k, v in files.items()}


def controls(n, i, folder, assets):
    """Linked previous / next buttons around track i, wrapping at both ends."""
    return "".join(f'<a href="{folder}{(i + step) % n + 1:02d}.md"><img {{0}} src="{assets}{kind}.svg" alt="{alt}"></a>\n'
                   for step, kind, alt in ((-1, "prev", "Previous track"), (1, "next", "Next track")))


def deck_block(d):
    """Cassette on the left, linked tracklist on the right, buttons under the cassette."""
    rows = "".join(f'<a href="https://github.com/{r["full"]}"><img align="right" width="38%" src="assets/track-{i + 1:02d}.svg" '
                   f'alt="{i + 1:02d} {escape(r["name"])}"></a>\n' for i, r in enumerate(d["deck"]))
    return (f'<p>\n<img align="left" width="48%" src="assets/cassette.svg" alt="Cassette: now playing">\n'
            f'<img align="right" width="38%" src="assets/tracklist.svg" alt="Tracklist">\n{rows}<img align="right" width="38%" src="assets/tracklist-end.svg" alt="">\n'
            + controls(len(d["deck"]), 0, "tracks/", "assets/").format('align="left" width="22.8%"') + '</p>\n<br clear="all">')


def track_page(d, i):
    """tracks/NN.md: one project on its own, where previous / next step through the tape."""
    r, n = d["deck"][i], len(d["deck"])
    return (f'<p align="center">\n<img width="48%" src="../assets/cassette-{i + 1:02d}.svg" alt="Now playing: {escape(r["name"])}"><br>\n'
            + controls(n, i, "", "../assets/").format('width="22.8%"') + "</p>\n\n"
            f'<img src="../assets/diagram-{i + 1:02d}.svg" width="854" alt="How {escape(r["name"])} works"/>\n\n'
            f'[Open {r["name"]}](https://github.com/{r["full"]}) · [Back to the full mixtape](https://github.com/{USER})\n')


def readme(text, d):
    """Rewrites the parts of README.md between the generated-content markers."""
    buttons = controls(len(d["deck"]), 0, "tracks/", "assets/").format('width="22.8%"')
    for mark, block in (("tracklist", deck_block(d)), ("buttons", f'<p align="center">\n{buttons}</p>')):
        text, n = re.subn(rf"(<!-- {mark}:start -->\n).*?(\n<!-- {mark}:end -->)", lambda m: m[1] + block + m[2], text, flags=re.S)
        if n != 1:
            raise SystemExit(f"README.md needs one pair of {mark}:start / {mark}:end markers")
    return text


def sync(folder, pattern, files):
    """Writes the files and removes older generated ones that no longer belong."""
    folder.mkdir(exist_ok=True)
    for old in folder.glob(pattern):
        if old.name not in files:
            old.unlink()
    for name, content in files.items():
        (folder / name).write_text(content, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    info = fetch()
    # build everything first, so a failure writes nothing
    files, page = build(info), readme((ROOT / "README.md").read_text(encoding="utf-8"), info)
    pages = {f"{i + 1:02d}.md": track_page(info, i) for i in range(len(info["deck"]))}
    sync(OUT, "*.svg", files)
    sync(ROOT / "tracks", "[0-9][0-9].md", pages)
    (ROOT / "README.md").write_text(page, encoding="utf-8", newline="\n")
    print(f"{len(files)} images, {info['total']} contributions, tracks: " + ", ".join(r["name"] for r in info["deck"]))
