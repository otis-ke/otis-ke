#!/usr/bin/env python3
"""Draws the animated 3D analytics for the otis-ke profile README.

    GITHUB_TOKEN=... python scripts/profile3d.py            # live data from GitHub
    python scripts/profile3d.py --data some-snapshot.json   # redraw from a saved file

Standard library only. Writes assets/skyline-3d.svg, languages-3d.svg, stack-3d.svg.
"""
import json, os, sys, urllib.request
from collections import Counter
from datetime import date, timedelta
from html import escape
from pathlib import Path

USER = os.environ.get("PROFILE_USER", "otis-ke")
OUT = Path(__file__).resolve().parent.parent / "assets"
# Edit this list to change the keycaps.
STACK = [["C", "Python", "HTML", "CSS", "JavaScript", "React", "Next.js"],
         ["Node.js", "Flask", "Linux", "SQL", "Nginx", "Git"]]

INK, MUTED = "#f6f0ff", "#b9abe8"
RAMP = ["#8f5688", "#c9658c", "#f5836f", "#ffc0a6"]  # few -> many contributions
FONT = "font-family=\"'Segoe UI',Ubuntu,'Helvetica Neue',Arial,sans-serif\""


# ---------- data ----------
QUERY = """query($u:String!,$c:String){user(login:$u){followers{totalCount}
 repositories(first:100,after:$c,ownerAffiliations:OWNER,privacy:PUBLIC,isFork:false){
  totalCount pageInfo{hasNextPage endCursor} nodes{stargazerCount primaryLanguage{name}}}
 contributionsCollection{contributionCalendar{totalContributions
  weeks{contributionDays{date contributionCount}}}}}}"""


def fetch():
    token = os.environ.get("GITHUB_TOKEN") or sys.exit("GITHUB_TOKEN is not set")
    langs, stars, cursor = Counter(), 0, None
    while True:
        body = json.dumps({"query": QUERY, "variables": {"u": USER, "c": cursor}}).encode()
        req = urllib.request.Request("https://api.github.com/graphql", body, {
            "Authorization": f"Bearer {token}", "User-Agent": USER})
        with urllib.request.urlopen(req, timeout=30) as res:
            reply = json.load(res)
        if reply.get("errors") or not reply["data"]["user"]:
            sys.exit(f"GitHub API error: {reply.get('errors')}")
        user = reply["data"]["user"]
        repos = user["repositories"]
        for n in repos["nodes"]:
            stars += n["stargazerCount"]
            if n["primaryLanguage"]:
                langs[n["primaryLanguage"]["name"]] += 1
        if not repos["pageInfo"]["hasNextPage"]:
            break
        cursor = repos["pageInfo"]["endCursor"]
    cal = user["contributionsCollection"]["contributionCalendar"]
    days = {d["date"]: d["contributionCount"] for w in cal["weeks"] for d in w["contributionDays"]}
    return dict(days=days, langs=dict(langs), repos=repos["totalCount"], stars=stars,
                followers=user["followers"]["totalCount"], total=cal["totalContributions"])


# ---------- drawing ----------
def shade(hexcol, k):
    """Darken a face by leaning it towards the scene's deep violet."""
    mix = lambda i, dark: int(int(hexcol[i:i+2], 16) * k + dark * (1 - k))
    return f"#{mix(1, 0x5c):02x}{mix(3, 0x10):02x}{mix(5, 0x78):02x}"


def pts(*p):
    return " ".join(f"{x:.1f},{y:.1f}" for x, y in p)


def text(x, y, s, size=14, fill=INK, weight=400, anchor="start", extra=""):
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" font-weight="{weight}" '
            f'fill="{fill}" text-anchor="{anchor}" {extra}>{escape(str(s))}</text>')


def card(w, h, label, css, body):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{escape(label, True)}" {FONT}>
<title>{escape(label)}</title>
<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#3a2a86"/><stop offset="1" stop-color="#1a0e4a"/></linearGradient>
<radialGradient id="glow"><stop offset="0" stop-color="#ff5fe0" stop-opacity=".28"/><stop offset="1" stop-color="#ff5fe0" stop-opacity="0"/></radialGradient></defs>
<style>{css}@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>
<rect width="{w}" height="{h}" rx="18" fill="url(#bg)"/>
{body}
</svg>
"""


# Bars grow once on load, then a wave rolls through every few seconds.
BAR_CSS = """
.s,.t{animation:gs 1s cubic-bezier(.2,1.3,.4,1) both,hs var(--T) ease-in-out infinite}
.t{animation-name:gt,ht}
@keyframes gs{from{transform:scaleY(0)}}
@keyframes gt{from{transform:translateY(var(--h))}}
@keyframes hs{0%,12%,100%{transform:scaleY(1)}5%{transform:scaleY(1.22)}}
@keyframes ht{0%,12%,100%{transform:translateY(0)}5%{transform:translateY(calc(var(--h)*-.22))}}
.f{animation:f 7s ease-in-out infinite}@keyframes f{50%{transform:translateY(-6px)}}
.sh{animation:sh 7s ease-in-out infinite}@keyframes sh{50%{opacity:.55}}
"""


def bar(x, y, W, D, h, col, i, period):
    """Isometric box whose footprint is x,y + W + D, rising h pixels."""
    A, B = (x, y), (x + W[0], y + W[1])
    C, E = (B[0] + D[0], B[1] + D[1]), (x + D[0], y + D[1])
    top = pts(*[(px, py - h) for px, py in (A, B, C, E)])
    if h < 1:
        return f'<polygon points="{top}" fill="{col}"/>'
    st = f'style="--h:{h:.1f}px;--T:{period}s;animation-delay:{i:.2f}s,{i * 1.6 + 2:.2f}s"'
    return (f'<g>'
            f'<g transform="matrix({W[0]} {W[1]} 0 -1 {E[0]:.1f} {E[1]:.1f})"><rect class="s" width="1" height="{h:.1f}" fill="{shade(col, .74)}" {st}/></g>'
            f'<g transform="matrix({-D[0]} {-D[1]} 0 -1 {C[0]:.1f} {C[1]:.1f})"><rect class="s" width="1" height="{h:.1f}" fill="{shade(col, .52)}" {st}/></g>'
            f'<polygon class="t" points="{top}" fill="{col}" {st}/></g>')


def slab(x, y, W, D, t=12):
    A, B = (x, y), (x + W[0], y + W[1])
    C, E = (B[0] + D[0], B[1] + D[1]), (x + D[0], y + D[1])
    dn = lambda p: (p[0], p[1] + t)
    return (f'<polygon points="{pts(E, C, dn(C), dn(E))}" fill="#1f1159"/>'
            f'<polygon points="{pts(C, B, dn(B), dn(C))}" fill="#150a3f"/>'
            f'<polygon points="{pts(A, B, C, E)}" fill="#33227a"/>')


def nice(d):
    return f"{d:%b} {d.day}"


def skyline(data):
    days = {date.fromisoformat(k): v for k, v in sorted(data["days"].items())}
    first, last = min(days), max(days)
    start = first - timedelta(days=(first.weekday() + 1) % 7)      # Sunday column start
    weeks = (last - start).days // 7 + 1
    peak = max(days.values()) or 1
    W, D = (720 / weeks, 226 / weeks), (-9.2, 7.4)
    ox, oy, hmax = 92, 150, 118
    cw, cd = (W[0] * .8, W[1] * .8), (D[0] * .8, D[1] * .8)

    # streaks
    best, run, brange = 0, 0, (first, first)
    for d, v in days.items():
        run = run + 1 if v else 0
        if run > best:
            best, brange = run, (d - timedelta(days=run - 1), d)
    active = sum(v > 0 for v in days.values())
    busiest = max(days, key=days.get)

    g = [slab(ox - 8, oy - 1, (W[0] * weeks + 10, W[1] * weeks + 3), (D[0] * 7 - 6, D[1] * 7 + 5))]
    month, flag = None, ""
    for w in range(weeks):
        for k in range(7):
            d = start + timedelta(days=w * 7 + k)
            if d not in days:
                continue
            v = days[d]
            x, y = ox + w * W[0] + k * D[0], oy + w * W[1] + k * D[1]
            h = v / peak * hmax
            col = RAMP[min(3, int((v - 1) / peak * 4))] if v else "#45328f"
            g.append(bar(x, y, cw, cd, h, col, w * .03, 9))
            if d == busiest and v:
                fx, fy = x + (cw[0] + cd[0]) / 2, y - h - 6
                flag = (f'<g class="fl"><path d="M{fx:.1f} {fy:.1f}l-6 -9h12z" fill="{INK}"/>'
                        + text(fx, fy - 15, f"{v} on {nice(d)}", 14, INK, 700, "middle") + "</g>")
        first_day = start + timedelta(days=w * 7)
        if first_day.month != month and w < weeks - 1:
            if month is not None or first_day.day < 15:
                g.append(text(ox + w * W[0] + 7 * D[0] - 2, oy + w * W[1] + 7 * D[1] + 34,
                              f"{first_day:%b}", 13, MUTED, 400, "middle"))
            month = first_day.month
    css = BAR_CSS + ".fl{animation:fl 1.8s ease-in-out infinite}@keyframes fl{50%{transform:translateY(-5px)}}"

    def stat(x, y, big, small, note=""):
        return (text(x, y, big, 32, INK, 700) + text(x, y + 21, small, 14, MUTED)
                + (text(x, y + 39, note, 13, MUTED) if note else ""))
    plural = lambda n, s: s if n == 1 else s + "s"
    body = (f'<ellipse cx="620" cy="250" rx="330" ry="170" fill="url(#glow)"/>'
            + text(28, 42, "A year of contributions", 20, INK, 700)
            + stat(420, 60, data["total"], "contributions")
            + stat(560, 60, active, f"active {plural(active, 'day')}")
            + stat(690, 60, f"{best} {plural(best, 'day')}", "best streak",
                   f"{nice(brange[0])} – {nice(brange[1])}" if best else "")
            + stat(28, 396, data["repos"], "public repos")
            + stat(158, 396, data["stars"], plural(data["stars"], "star"))
            + stat(248, 396, data["followers"], plural(data["followers"], "follower"))
            + f'<ellipse class="sh" cx="430" cy="352" rx="350" ry="26" transform="rotate(17 430 352)" fill="#0d0630" opacity=".35"/>'
            + f'<g class="f">{"".join(g)}{flag}</g>')
    label = (f"3D contribution skyline: {data['total']} contributions, {active} active days, "
             f"best streak {best} days, busiest day {busiest:%b} {busiest.day} with {days[busiest]}")
    return card(840, 460, label, css, body)


def languages(data):
    ranked = sorted(data["langs"].items(), key=lambda kv: (-kv[1], kv[0]))
    top, rest = ranked[:6], sum(v for _, v in ranked[6:])
    if rest:
        top.append(("Other", rest))
    peak = max((v for _, v in top), default=1)
    W, D = (40, 15), (-40, 15)
    step = 744 / max(1, len(top))
    g = []
    for i, (name, v) in enumerate(top):
        cx, y, h = 48 + step * (i + .5), 250, max(4, v / peak * 158)
        g.append(f'<polygon points="{pts((cx, y - 9), (cx + 58, y + 15), (cx, y + 39), (cx - 58, y + 15))}" fill="#33227a"/>'
                 f'<polygon points="{pts((cx - 58, y + 15), (cx, y + 39), (cx + 58, y + 15), (cx + 58, y + 22), (cx, y + 46), (cx - 58, y + 22))}" fill="#1a0e4c"/>')
        g.append(bar(cx, y, W, D, h, "#ff9c7d" if name != "Other" else "#8d7bd6", i * .14, 8))
        g.append(text(cx, y - h - 14, v, 22, INK, 700, "middle",
                      f'class="t" style="--h:{h:.1f}px;--T:8s;animation-delay:{i*.14:.2f}s,{i*.224+2:.2f}s"'))
        g.append(text(cx, y + 70, name, 16, INK, 600, "middle"))
    body = ('<ellipse cx="200" cy="200" rx="300" ry="150" fill="url(#glow)"/>'
            + text(812, 42, "What I build with", 20, INK, 700, "end")
            + text(812, 64, "Public repos by main language", 14, MUTED, 400, "end")
            + f'<g class="f">{"".join(g)}</g>')
    label = "Public repos by main language: " + ", ".join(f"{n} {v}" for n, v in top)
    return card(840, 350, label, BAR_CSS, body)


def stack():
    css = (".k{animation:k 5.2s ease-in-out infinite}"
           "@keyframes k{0%,9%,100%{transform:translateY(0)}4%{transform:translateY(9px)}}"
           ".l{opacity:0;animation:l 5.2s ease-in-out infinite}@keyframes l{0%,14%,100%{opacity:0}4%{opacity:1}}")
    out, i = [], 0
    for r, row in enumerate(STACK):
        widths = [max(74, 34 + 10.2 * len(s)) for s in row]
        x = (840 - sum(widths) - 12 * (len(row) - 1)) / 2
        y = 26 + r * 84
        for name, w in zip(row, widths):
            d = f'style="animation-delay:{i * .3:.2f}s"'
            out.append(
                f'<rect x="{x-3:.1f}" y="{y+13}" width="{w+6:.1f}" height="59" rx="13" fill="#0f0736"/>'
                f'<rect class="l" x="{x-3:.1f}" y="{y+13}" width="{w+6:.1f}" height="59" rx="13" fill="#ff5fe0" {d}/>'
                f'<g class="k" {d}><rect x="{x:.1f}" y="{y}" width="{w:.1f}" height="66" rx="11" fill="#5b43bd"/>'
                f'<rect x="{x:.1f}" y="{y}" width="{w:.1f}" height="54" rx="11" fill="#7a62dc"/>'
                f'<rect x="{x+5:.1f}" y="{y+3}" width="{w-10:.1f}" height="44" rx="9" fill="url(#cap)"/>'
                + text(x + w / 2, y + 31, name, 17, "#1d0f4f", 700, "middle") + "</g>")
            x, i = x + w + 12, i + 1
    grad = '<linearGradient id="cap" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#d8ccff"/><stop offset="1" stop-color="#f3edff"/></linearGradient>'
    return card(840, 194, "Tech stack: " + ", ".join(sum(STACK, [])), css, f"<defs>{grad}</defs>" + "".join(out))


if __name__ == "__main__":
    data = json.loads(Path(sys.argv[2]).read_text()) if sys.argv[1:2] == ["--data"] else fetch()
    OUT.mkdir(exist_ok=True)
    for name, svg in (("skyline", skyline(data)), ("languages", languages(data)), ("stack", stack())):
        (OUT / f"{name}-3d.svg").write_text(svg, encoding="utf-8")
        print(f"assets/{name}-3d.svg  {len(svg) // 1024} KB")
