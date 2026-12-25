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
import hashlib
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
BLUE, CREAM, INK = "#3873a3", "#f0e8d6", "#1b1d23"
SOFT = "#5b5a55"
# every panel: same surface, border, margins and one accent colour
PANEL, EDGE, TEXT, MUTE, ACCENT = "#0d1117", "#2a313c", "#e6edf3", "#8b949e", "#5fa3d9"
LEFT, RIGHT = 32, W - 32
SANS = "'Segoe UI',-apple-system,BlinkMacSystemFont,'Noto Sans',Helvetica,Arial,sans-serif"
MONO = "ui-monospace,SFMono-Regular,Consolas,'Liberation Mono',Menlo,monospace"
LANG = {  # icon, badge colour, bar colour
    "Python": ("python", "#3873a3"), "JavaScript": ("javascript", "#9a953c"), "HTML": ("html5", "#d63d26"),
    "C#": ("dotnet", "#7347d6"), "C": ("c", "#7d8590"), "C++": ("cplusplus", "#c2457a"),
}


def t(x, y, s, size=13, fill=INK, w=400, font="s", anchor="start", sp=0):
    return (f'<text x="{x}" y="{y}" class="{font}" font-size="{size}" font-weight="{w}" fill="{fill}"'
            + (f' text-anchor="{anchor}"' if anchor != "start" else "")
            + (f' letter-spacing="{sp}"' if sp else "") + f'>{escape(s)}</text>')


def fit(s, n):
    return s if len(s) <= n else s[:n - 1].rstrip() + "…"


def svg(h, label, body, css="", w=W, x=0, y=0):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{w}" '
            f'height="{h}" viewBox="{x} {y} {w} {h}" preserveAspectRatio="none" role="img" aria-label="{escape(label, quote=True)}">'
            f'<style>.s{{font-family:{SANS}}}.m{{font-family:{MONO}}}{css}'
            f'@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>{body}</svg>')


def title(s, x=LEFT, y=36):
    return t(x, y, s, 14, TEXT, 600)


MAP_H = 452  # the diagram card


def card_body(name, h=MAP_H):
    return f'<rect x=".5" y=".5" width="{W - 1}" height="{h - 1}" rx="12" fill="{PANEL}" stroke="{EDGE}"/>' + title(name)


def card(h, name, label, body, css=""):
    return svg(h, label, card_body(name, h) + body, css)


def turn(j, shift, n):
    """The class of track j in a picture that runs `shift` tracks ahead of the clock."""
    return f"k k{(j - shift) % n}"


# ── CARDS ────────────────────────────────────────────────────────────────────
def slot_css(n):
    """Class k0 shows for the first SLOT seconds, k1 for the next ones, and so on, forever."""
    if n < 2:
        return ".k0{opacity:1}"
    share = 100 / n
    # each fade ends exactly on the slot boundary, so the very first frame shows track 01 and nothing else
    css = (f"@keyframes s{{0%,{share - .4:.3f}%,100%{{opacity:1}}{share:.3f}%,99.6%{{opacity:0}}}}"
           f".k{{opacity:0;animation:s {n * SLOT}s linear infinite}}.k0{{opacity:1}}")
    return css + "".join(f".k{i}{{animation-delay:{-((n - i) % n) * SLOT}s}}" for i in range(n))


# The cassette is cut into slices, top to bottom: (first line, height). What changes with the track sits in the
# shared film strip; the reels and the progress bar move all the time, and redrawing the film for them would be slow.
# The slices are 156, 48, 8 and 28 pixels high at GitHub's full README width: whole pixels leave no lines between
# them, also on screens at 125% or 150%.
PX = 416 / (846 * .44)
LABEL, SONG, BAR, KEYS = [(round(a * PX, 2), round(h * PX, 2)) for a, h in ((0, 156), (156, 48), (204, 8), (212, 28))]
TAPE_H = round(240 * PX, 2)
SHELL = (f'<rect width="416" height="{TAPE_H}" rx="16" fill="#1d1f29"/>'
         f'<rect x="7" y="7" width="402" height="{TAPE_H - 14:.2f}" rx="11" fill="#21232e" stroke="#3a3d4d"/>')
STRIP = {"deck-left": (0, 160), "prev": (160, 48), "next": (208, 48), "deck-right": (256, 160)}  # x, width


def strip(kind):
    """One piece of the cassette's bottom edge. Pieces touch, so together they look like one cassette."""
    x, w = STRIP[kind]
    dots = "".join(f'<circle cx="{c}" cy="250" r="5.5" fill="#15161d"/>' for c in (68, 348))
    keys = "".join(f'<circle cx="{c}" cy="249.5" r="11.5" fill="#2b2e3b" stroke="#4a4e61"/>' for c in (184, 232))
    icons = ('<g fill="#f0f6fc"><path d="M188 245v9l-6.5-4.5zM179.5 245h1.8v9h-1.8z"/>'
             '<path d="M228 245v9l6.5-4.5zM234.7 245h1.8v9h-1.8z"/></g>')
    label = {"prev": "Previous track", "next": "Next track"}.get(kind, "")
    return svg(KEYS[1], label, SHELL + dots + keys + icons, "", w, x, KEYS[0])


def tape_slice(cut, body, label="", css=""):
    return svg(cut[1], label, body, css, 416, 0, cut[0])


def label(d, year=None):
    """The paper label and the reels. A reel looks the same every 60 degrees. The page shows this as an animated
    picture (see reels), because browsers repaint the page for every step of a moving SVG but not for a moving WebP."""
    o = [SHELL, '<clipPath id="l"><rect x="29" y="25" width="358" height="142" rx="7"/></clipPath>'
         f'<g clip-path="url(#l)"><rect x="29" y="25" width="358" height="142" fill="{CREAM}"/>'
         f'<rect x="29" y="25" width="358" height="25" fill="{BLUE}"/></g>',
         t(45, 42, "SIDE A · MIXTAPE", 11.5, "#fff", 700, "m", sp=1),
         t(45, 81, NAME, 23, INK, 800), t(45, 104, f'Selected projects, {year or date.today().year}', 14, SOFT),
         avatar(346, 82, 26, "#fff", 3, d["avatar"], "a"),
         '<rect x="87" y="115" width="243" height="45" rx="22.5" fill="#14151b"/>'
         '<path d="M116 154 L300 155" stroke="#3b2620" stroke-width="2.5"/>']
    for cx, r in ((116, 14), (300, 18)):  # the take-up reel holds more tape
        teeth = "".join(f'<rect x="-1.6" y="-9" width="3.2" height="6" rx="1" transform="rotate({a})"/>' for a in range(0, 360, 60))
        o.append(f'<circle cx="{cx}" cy="137.5" r="{r}" fill="#3b2620"/><g transform="translate({cx} 137.5)">'
                 f'<g class="reel" fill="{CREAM}"><circle r="4.6"/>{teeth}</g></g>')
    return tape_slice(LABEL, "".join(o), f"{NAME}, selected projects",
                      "@keyframes r{to{transform:rotate(60deg)}}.reel{animation:r 3s steps(15) infinite}")


def reels(d, year=None):
    """Name of the animated picture of label(d), made by scripts/render_reels.py. The name depends on what the label
    shows, so after a new photo the file is missing and the README uses label.svg until it is made again."""
    return f"reels-{hashlib.sha256(label(d, year).encode()).hexdigest()[:10]}.webp"


def progress():
    return tape_slice(BAR, SHELL + '<rect x="39" y="229" width="338" height="4" rx="2" fill="#3a3d4d"/>'
                      f'<rect class="prog" x="39" y="229" width="338" height="4" rx="2" fill="{BLUE}"/>', "",
                      "@keyframes p{from{transform:scaleX(0)}}.prog{transform-box:fill-box;transform-origin:left;"
                      f"animation:p {SLOT}s steps({SLOT * 12}) infinite}}")


def songs(d):
    """The part of the cassette that names the track, once per track."""
    out = []
    for i, r in enumerate(d["deck"]):
        lang = r["lang"] if r["lang"] in LANG else d["langs"][0][0]
        # the icon sits left of the language name; a monospaced letter is about 6.6 wide at this size
        out.append(f'<path transform="translate({377 - 6.6 * len(lang) - 20:.1f} 187) scale(.55)" fill="#9aa0ac" d="{ICONS[LANG[lang][0]]}"/>'
                   + t(377, 198, lang, 11, "#9aa0ac", 400, "m", "end")
                   + t(39, 219, fit(r["name"], 30), 15, "#fff", 700)
                   + t(377, 219, f"{i + 1:02d}/{len(d['deck']):02d}", 11, "#9aa0ac", 400, "m", "end"))
    return out


NOW = SHELL + f'<path d="M39 189 l8 4.5 -8 4.5z" fill="{ACCENT}"/>' + t(55, 198, "NOW PLAYING", 11, ACCENT, 400, "m", sp=1)


def song(d, shift):
    n = len(d["deck"])
    return tape_slice(SONG, NOW + "".join(f'<g class="{turn(j, shift, n)}">{x}</g>' for j, x in enumerate(songs(d))),
                      "Now playing: " + ", ".join(r["name"] for r in d["deck"]), slot_css(n))


# Widths in README.md, in percent. A row plus the cassette fit side by side, but two rows never do, at any
# screen size (GitHub adds 20px beside each row). That is what keeps the rows in one column.
TAPE_PC, ROW_PC = 44, 48.5
ROW_W, ROW_H, HEAD_H = 448, 27, 38
PANEL_H = 262  # as tall as the cassette beside it


def slice_(h, body="", corners=""):
    """One strip of the tracklist panel. Strips stack without gaps, and each is its own link."""
    r, a, b = 13, .5, ROW_W - .5
    path = {"top": f"M{a} {h}V{r}a{r} {r} 0 0 1 {r} -{r - .5}H{b - r}a{r} {r} 0 0 1 {r} {r - .5}V{h}",
            "bottom": f"M{a} 0V{h - r}a{r} {r} 0 0 0 {r} {r - .5}H{b - r}a{r} {r} 0 0 0 {r} -{r - .5}V0",
            "": f"M{a} 0V{h}M{b} 0V{h}"}[corners]
    back = f'<path d="M1 0H{ROW_W - 1}V{h}H1z" fill="{PANEL}"/>' if not corners else ""
    return back + f'<path d="{path}" fill="{PANEL if corners else "none"}" stroke="{EDGE}"/>' + body


def track_row(r, i):
    """A tracklist row, and the highlight that covers it while its track plays."""
    def words(name, side):
        return t(52, 18.5, fit(r["name"], 28), 14.5, name, 600) + t(ROW_W - 22, 18.5, r["lang"] or "", 12, side, 400, "s", "end")

    return (t(22, 18.5, f"{i + 1:02d}", 11, MUTE, 400, "m") + words(TEXT, MUTE),
            f'<rect x="10" y="1" width="{ROW_W - 20}" height="{ROW_H - 2}" rx="6" fill="#182c3d"/>'
            f'<path d="M23 9l8 4.5-8 4.5z" fill="{ACCENT}"/>' + words("#fff", ACCENT))


def film(d, pitch, still, frame, windows, w, h, behind=""):
    """A film strip with one frame per track, which jumps up by a frame when the next track starts. Every shift looks
    at the strip through its own windows (<view>s), one frame further down, so previous / next only switch to another
    window and everything keeps playing. One moving strip is also far lighter than fading each part. What never
    changes (still) stands behind the strip, once per window."""
    n = len(d["deck"])
    defs = f'<g id="b">{still}</g>' + "".join(f'<g id="f{j}">{frame(j)}</g>' for j in range(n))
    strip_ = "".join(f'<use href="#f{f % n}" y="{f * pitch}"/>' for f in range(2 * n - 1))
    behind += "".join(f'<use href="#b" y="{k * pitch}"/>' for k in range(n))
    views = "".join(f'<view id="{name}-{k + 1:02d}" viewBox="{x} {y + k * pitch} {vw} {vh}"/>'
                    for k in range(n) for name, x, y, vw, vh in windows)
    css = (f"@keyframes f{{to{{transform:translateY({-n * pitch}px)}}}}.film{{animation:f {n * SLOT}s steps({n}) infinite}}" if n > 1 else "")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}"><style>.s{{font-family:{SANS}}}.m{{font-family:{MONO}}}{css}'
            f'@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style><defs>{ARROW}{defs}</defs>{views}'
            f'{behind}<g class="film">{strip_}</g></svg>')


def sheet(d):
    """The cassette's track name and the project list in one file, because browsers run one clock per file: the two
    can never disagree. Keep it small: Firefox reads the whole file again for each row of each shift, 64 times. Safari
    shapes every part like the outer viewBox, so that one has the shape of a row, the only part Safari takes from here."""
    names, rows = songs(d), [track_row(r, j) for j, r in enumerate(d["deck"])]
    x, ys = 416 + 8, [j * (ROW_H + 8) for j in range(len(rows))]

    def put(y, inner):
        return f'<g transform="translate({x} {y})">{inner}</g>'

    pitch = max(SONG[0] + SONG[1], ys[-1] + ROW_H) + 8
    return film(d, pitch, NOW + "".join(put(y, plain) for y, (plain, _) in zip(ys, rows)),
                lambda j: names[j] + put(ys[j], rows[j][1]),
                [("song", 0, SONG[0], 416, SONG[1])] + [(f"row-{j + 1:02d}", x, y, ROW_W, ROW_H) for j, y in enumerate(ys)], ROW_W, ROW_H,
                put(0, slice_(2 * len(rows) * pitch)))


def list_end(d):
    """The bottom edge of the project list: (height, drawing)."""
    h = PANEL_H - HEAD_H - ROW_H * len(d["deck"])
    return h, slice_(h, "", "bottom")


def diagrams(d):
    """The diagram's own film strip, for Chromium. It is much bigger than the rest, so it has its own file. Chromium
    starts a file's clock when part of it first comes on screen. So the bottom edge of the project list is in here too:
    it starts this file together with the cassette, and not whenever somebody scrolls down to the diagram."""
    h, edge = list_end(d)
    return film(d, MAP_H + 8, card_body(""), lambda j: slide(d, j),
                [("diagram", 0, 0, W, MAP_H), ("list-end", W + 16, 0, ROW_W, h)], W, MAP_H,
                "".join(f'<g transform="translate({W + 16} {k * (MAP_H + 8)})">{edge}</g>' for k in range(len(d["deck"]))))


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


def languages(d):
    """One bar for all languages, then a legend on a three-column grid."""
    total = sum(share for _, share in d["langs"])
    x, o = LEFT, [f'<clipPath id="b"><rect x="{LEFT}" y="58" width="{RIGHT - LEFT}" height="10" rx="5"/></clipPath><g clip-path="url(#b)">']
    for name, share in d["langs"]:
        w = (RIGHT - LEFT) * share / total
        o.append(f'<rect x="{x:.1f}" y="58" width="{max(w - 2, 1):.1f}" height="10" fill="{LANG[name][1]}"/>')
        x += w
    o.append("</g>")
    col = (RIGHT - LEFT + 48) / 3
    for i, (name, share) in enumerate(d["langs"]):
        x, y = LEFT + i % 3 * col, 100 + i // 3 * 28
        o += [f'<circle cx="{x + 5:.1f}" cy="{y - 4.5}" r="5" fill="{LANG[name][1]}"/>', t(round(x + 20, 1), y, name, 13.5, TEXT),
              t(round(x + col - 48, 1), y, f"{share:.0%}", 13, MUTE, 400, "s", "end")]
    return card(100 + (len(d["langs"]) - 1) // 3 * 28 + 28, "Languages", "Languages: " + ", ".join(f"{n} {s:.0%}" for n, s in d["langs"]), "".join(o))


def contributions(d):
    o, x = [], RIGHT
    for v, k, w in ((d["active"], "active days", 116), (d["longest"], "days best streak", 146), (d["total"], "in the last year", 0)):  # right to left
        o.append(f'<text x="{x}" y="36" class="s" font-size="13" text-anchor="end" fill="{MUTE}">'
                 f'<tspan font-weight="600" fill="{TEXT}">{v}</tspan> {k}</text>')
        x -= w
    ramp = ["#1a2029", "#1d3b54", "#2a5f8a", "#3f87bd", "#7dbcec"]
    cal = d["calendar"][-53:]
    x0, y0, size, seen = LEFT + 36, 82, 11.4, None
    step = (RIGHT - x0 - size) / (len(cal) - 1)  # the last week ends exactly on the right margin
    for c, week in enumerate(cal):
        month = date.fromisoformat(week[0]["date"]).strftime("%b")
        if month != seen and all(date.fromisoformat(w[0]["date"]).strftime("%b") == month for w in cal[c:c + 3]) and c < len(cal) - 2:
            o.append(t(round(x0 + c * step, 1), 72, month, 11, MUTE))
        seen = month
        for day in week:
            n = day["contributionCount"]
            r = (date.fromisoformat(day["date"]).weekday() + 1) % 7
            lvl = 0 if not n else 1 if n < 3 else 2 if n < 6 else 3 if n < 12 else 4
            o.append(f'<rect x="{x0 + c * step:.1f}" y="{y0 + r * step:.1f}" width="{size}" height="{size}" rx="2.5" fill="{ramp[lvl]}"/>')
    o += [t(LEFT, round(y0 + r * step + 9.5, 1), s, 11, MUTE) for r, s in ((1, "Mon"), (3, "Wed"), (5, "Fri"))]
    return card(208, "Contributions", f"{d['total']} contributions in the last year, longest streak {d['longest']} days", "".join(o))


def experience(_):
    """A timeline: dates on the left, a line with one dot per entry, details on the right."""
    rail, x, y, dots, o = 172, 204, 78, [], []
    for when, role, org, points in EXPERIENCE:
        dots.append(y - 5)
        o += [t(LEFT, y, when, 13, MUTE), t(x, y, role, 15, TEXT, 600), t(x, y + 21, org, 13, ACCENT)]
        o += [t(x, y + 45 + i * 19, p, 13, MUTE) for i, p in enumerate(points)]
        y += 45 + len(points) * 19 + 20
    marks = f'<path d="M{rail} {dots[0]}V{dots[-1]}" stroke="{EDGE}" stroke-width="2"/>' + "".join(
        f'<circle cx="{rail}" cy="{c}" r="6.5" fill="{ACCENT}" stroke="{PANEL}" stroke-width="4"/>' for c in dots)
    return card(y - 10, "Experience and education", "; ".join(f"{r}, {g}, {w}" for w, r, g, _ in EXPERIENCE), marks + "".join(o))


def box(x, y, a, b="", main=False, w=170, h=38):
    mid = y + h / 2
    fill, edge, ink, sub = (BLUE, BLUE, "#fff", "#dbe9f4") if main else ("#161b22", "#30363d", TEXT, MUTE)
    return (f'<rect x="{x + .5}" y="{y + .5}" width="{w}" height="{h}" rx="7" fill="{fill}" stroke="{edge}"/>'
            + t(x + w / 2, mid - 2 if b else mid + 5, fit(a, 24), 12.5, ink, 600, anchor="middle")
            + (t(x + w / 2, mid + 12, fit(b, 28), 10.5, sub, anchor="middle") if b else ""))


WIRE = "#56697d"


def line(p, arrow=True):
    return f'<path d="{p}" fill="none" stroke="{WIRE}" stroke-width="1.3"' + (' marker-end="url(#h)"' if arrow else "") + "/>"


def note(x, y, s, anchor="middle"):
    return t(x, y, s, 11, MUTE, anchor=anchor)


def draw(top, low, link, back=None, reverse=False):
    """Two lanes on a four-column grid. The main box reads from, or writes to, the store below it."""
    xs, w, h = (32, 238, 445, 651), 170, 38
    A, B, C, D = xs
    rows = lambda n, mid: [mid + (k - (n - 1) / 2) * 50 for k in range(n)]  # box centres
    name, first, second, hub, outs = top
    o = [t(LEFT, 78, name.capitalize(), 12, ACCENT, 600), line(f"M{A + w} 149H{B}"), line(f"M{B + w} 149H{C}")]
    ys = rows(len(outs), 149)
    o += [line(f"M{C + w} 149H{D}" if y == 149 else f"M{C + w} 149H{D - 18}V{y}H{D}") for y in ys]
    if back:
        o += [line(f"M{D + 85} {ys[0] - 19}V66H{B + 85}V130"), note((B + D) / 2 + 85, 59, back)]
    o += [box(A, 130, *first), box(B, 130, *second), box(C, 130, *hub, main=True)]
    o += [box(D, y - 19, *b) for y, b in zip(ys, outs)]

    lane, cols, store = low
    at = xs[:3] if len(cols) == 3 else (B, C)[-len(cols):]
    o += [t(LEFT, 290, lane.capitalize(), 12, ACCENT, 600),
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
    o += [f'<path d="M{D} 334V386a85 11 0 0 0 170 0V334" fill="{BLUE}" stroke="{BLUE}"/>'
          f'<ellipse cx="{D + 85}" cy="334" rx="85" ry="11" fill="#5b8fba" stroke="{BLUE}"/>',
          t(D + 85, 368, fit(store[0], 24), 12.5, "#fff", 600, anchor="middle"), t(D + 85, 384, fit(store[1], 28), 10.5, "#dbe9f4", anchor="middle")]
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
    return (title(f'How {fit(r["name"], 40)} works') + t(RIGHT, 36, f"{i + 1:02d}/{n:02d}", 12, MUTE, 400, "m", "end")
            + draw(**(DIAGRAMS.get(r["name"]) or auto_diagram(r))))


ARROW = ('<defs><marker id="h" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto">'
         f'<path d="M0 0L8 4L0 8z" fill="{WIRE}"/></marker></defs>')


def diagram(d, shift):
    n = len(d["deck"])
    return card(MAP_H, "", "How each project works: " + ", ".join(r["name"] for r in d["deck"]),
                ARROW + "".join(f'<g class="{turn(j, shift, n)}">{slide(d, j)}</g>' for j in range(n)), slot_css(n))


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
    n = len(d["deck"])
    end, edge = list_end(d)
    files = {"player": sheet(d), "diagrams": diagrams(d), "tracklist": svg(HEAD_H, "Projects", slice_(HEAD_H, title("Projects", 22, 26), "top"), "", ROW_W),
             "label": label(d), "bar": progress(), "tracklist-end": svg(end, "", edge, "", ROW_W)}
    files.update({kind: strip(kind) for kind in STRIP})
    files.update({"wave": wave(d), "experience": experience(d), "contributions": contributions(d), "languages": languages(d)})
    for k in range(n):
        files.update({f"song-{k + 1:02d}": song(d, k), f"diagram-{k + 1:02d}": diagram(d, k)})
    return {f"{k}.svg": v for k, v in files.items()}


# The shared files. Their addresses must be identical everywhere, or the browser starts a second clock for them.
SHEET = f"https://raw.githubusercontent.com/{USER}/{USER}/main/assets/player.svg"
MAPS = SHEET.replace("player", "diagrams")
# Only Chromium knows this query, and only Chromium shapes unequal parts of one file correctly. Other browsers get
# the separate cassette and diagram. Never put <picture> inside a link: GitHub moves the image out of the link.
CHROMIUM = "(device-posture)"
STILL = [("wave", "Equalizer: 52 weeks of contributions"),
         ("experience", "Experience and education: " + "; ".join(f"{e[1]}, {e[2]}, {e[0]}" for e in EXPERIENCE)),
         ("contributions", "Contribution calendar for the last year"), ("languages", "Most used languages across my repositories")]


def panel(d, k):
    """The whole mixtape, running k tracks ahead of the clock. No blank lines: Markdown would end the HTML."""
    n = len(d["deck"])

    def img(name, width, alt="", more="", src=""):
        return f'<img {more}width="{width}" src="{src or f"assets/{name}.svg"}" alt="{escape(alt, quote=True)}">'

    def shared(sheet_, part, fallback):
        return f'<picture><source media="{CHROMIUM}" srcset="{sheet_}#{part}-{k + 1:02d}">{fallback}</picture>'

    def moving(name, sheet_, *args):
        return shared(sheet_, name, img(f"{name}-{k + 1:02d}", *args))

    def key(name, step, alt):
        return (f'<a href="#user-content-track-{(k + step) % n + 1:02d}">'
                + img(name, f"{TAPE_PC * STRIP[name][1] / 416:.4f}%", alt, 'align="top" ') + "</a>")

    side = f"{TAPE_PC * 160 / 416:.4f}%"
    still = img("label", f"{TAPE_PC}%", "Cassette", 'align="top" ')
    moving_label = img("", f"{TAPE_PC}%", "Cassette", 'align="top" ', f"assets/{reels(d)}")
    tape_label = (f'<picture><source media="(prefers-reduced-motion: reduce)" srcset="assets/label.svg">{moving_label}</picture>'
                  if (OUT / reels(d)).exists() else still)
    rows = "".join(f'<a href="https://github.com/{r["full"]}">'
                   + img("", f"{ROW_PC}%", f"{j + 1:02d} {r['name']}", 'align="right" ', f"{SHEET}#row-{j + 1:02d}-{k + 1:02d}")
                   + "</a>" for j, r in enumerate(d["deck"]))
    # No spaces between the pieces of the cassette, so its round buttons can be links. The rows get a <div> of their
    # own without line breaks, or Safari pushes the cassette below them. The diagram floats (align), so the closed
    # tracks that follow it take no space.
    return (f'<div id="track-{k + 1:02d}">' + img("tracklist", f"{ROW_PC}%", "Projects", 'align="right" ') + rows
            + shared(MAPS, "list-end", img("tracklist-end", f"{ROW_PC}%", "", 'align="right" ')) + "</div>\n<p>"
            + tape_label + "<br>\n"
            + moving("song", SHEET, f"{TAPE_PC}%", "Now playing", 'align="top" ') + "<br>\n"
            + img("bar", f"{TAPE_PC}%", "", 'align="top" ') + "<br>\n"
            + img("deck-left", side, "", 'align="top" ') + key("prev", -1, "Previous track")
            + key("next", 1, "Next track") + img("deck-right", side, "", 'align="top" ') + "</p>\n"
            + "".join(f"<p>{img(name, W, alt)}</p>\n" for name, alt in STILL)
            + moving("diagram", MAPS, W, "How each project works, in turn", 'align="left" '))


TINY = 45
# Chrome pauses pictures that arrive before the page is first painted (often, when they are cached), and only restarts
# them when something moves them. GitHub draws formulas late, with a script. This one is blank and sits in the shrunk
# heading of each track; drawing it moves everything below by a hair (0.02 pixels), which is enough.
WAKE = "$\\rule{0pt}{2em}$"


def player(d):
    """Previous / next without JavaScript. Every shift is a <details>; following a link to something inside one opens
    it and closes the one that shares its name.

    GitHub leaves 16px below each <details>, open or closed. So they are nested in pairs, (((1 2) 3) 4) and so on:
    whichever is open, at most one closed one is above it. The nested <samp> tags, each 85% of the last, shrink the
    triangles that come with <details> to a third of a pixel."""
    deck = ""
    for k in range(len(d["deck"])):
        one = f'<details name="side-{max(k, 1)}"{"" if k else " open"}><summary>{WAKE}</summary>\n{panel(d, k)}\n</details>'
        deck = one if not k else (f'<details name="side-{k}" open><summary></summary>\n{deck}\n</details>' if k > 1 else deck) + "\n" + one
    return "<div>" + "<samp>" * TINY + "\n" + deck + "\n" + "</samp>" * TINY + "</div>"


def readme(text, d):
    """Rewrites the part of README.md between the mixtape markers."""
    text, n = re.subn(r"(<!-- mixtape:start -->\n).*?(\n<!-- mixtape:end -->)", lambda m: m[1] + player(d) + m[2], text, flags=re.S)
    if n != 1:
        raise SystemExit("README.md needs one pair of mixtape:start / mixtape:end markers")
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
    sync(OUT, "*.svg", files)
    (ROOT / "README.md").write_text(page, encoding="utf-8", newline="\n")
    print(f"{len(files)} images, {info['total']} contributions, tracks: " + ", ".join(r["name"] for r in info["deck"]))
