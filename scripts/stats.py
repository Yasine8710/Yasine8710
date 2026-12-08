"""Writes assets/status.svg (an RPG player card) from public GitHub data. Needs `gh` logged in.
Adapted from JlassiRafet/JlassiRafet scripts/stats.py. Run: python scripts/stats.py"""
import json, subprocess, calendar, pathlib, shutil
from datetime import date, datetime, timezone
from html import escape
import xml.etree.ElementTree as ET

U = "Yasine8710"
Q = '''{user(login:"%s"){createdAt followers{totalCount}
 contributionsCollection{totalCommitContributions}
 repositories(privacy:PUBLIC,ownerAffiliations:OWNER,isFork:false,first:100){totalCount nodes{stargazerCount
  languages(first:10,orderBy:{field:SIZE,direction:DESC}){edges{size node{name}}}}}}}''' % U
BG, PANEL, LINE, CREAM, MUTED, GREEN, RED, DIM = "#14110F", "#1E1A16", "#3A322A", "#F2DDB4", "#8C7F6E", "#5BE36B", "#E5704F", "#2A241F"
F = 'font-family="JetBrains Mono,Consolas,Menlo,monospace"'


def add_months(a, n):
    y, mo = a.year + (a.month - 1 + n) // 12, (a.month - 1 + n) % 12 + 1
    return date(y, mo, min(a.day, calendar.monthrange(y, mo)[1]))


def age(a, b):
    n = (b.year - a.year) * 12 + b.month - a.month
    if add_months(a, n) > b:
        n -= 1
    return n // 12, n % 12, (b - add_months(a, n)).days


def frame(x, y, w, h, s, fill, stroke):
    """Rectangle with stepped pixel corners."""
    p = [(x + s, y), (x + w - s, y), (x + w - s, y + s), (x + w, y + s), (x + w, y + h - s), (x + w - s, y + h - s),
         (x + w - s, y + h), (x + s, y + h), (x + s, y + h - s), (x, y + h - s), (x, y + s), (x + s, y + s)]
    return f'<polygon points="{" ".join(f"{a},{b}" for a, b in p)}" fill="{fill}" stroke="{stroke}" stroke-width="2"/>'


def svg(u, today):
    created = datetime.fromisoformat(u["createdAt"].replace("Z", "+00:00")).date()
    y, m, d = age(created, today)
    repos = u["repositories"]["nodes"]
    langs = {}
    for r in repos:
        for e in r["languages"]["edges"]:
            langs[e["node"]["name"]] = langs.get(e["node"]["name"], 0) + e["size"]
    tot = sum(langs.values()) or 1
    top = sorted(langs.items(), key=lambda kv: -kv[1])[:5]
    rows = [
        ("time played", f"{y}y {m}m {d}d"), ("quests (public repos)", str(u["repositories"]["totalCount"])),
        ("stars collected", str(sum(r["stargazerCount"] for r in repos))),
        ("commits, past year", str(u["contributionsCollection"]["totalCommitContributions"])),
        ("party (followers)", str(u["followers"]["totalCount"])),
    ]
    o = ['<svg xmlns="http://www.w3.org/2000/svg" width="830" height="250" viewBox="0 0 830 250" role="img" font-size="12">',
         '<title>GitHub stats, shown as an RPG player card</title>',
         frame(4, 4, 822, 242, 8, BG, LINE), frame(4, 4, 822, 34, 8, PANEL, LINE),
         f'<text x="24" y="26" fill="{CREAM}" {F} font-weight="700" letter-spacing="3">PLAYER: YASSINE</text>',
         f'<text x="806" y="26" fill="{MUTED}" {F} font-size="11" text-anchor="end" letter-spacing="2">CLASS: WINDOWS APP BUILDER</text>',
         f'<text x="24" y="66" fill="{RED}" {F} font-size="11" letter-spacing="2">STATS</text><line x1="80" y1="62" x2="395" y2="62" stroke="{LINE}"/>',
         f'<text x="440" y="66" fill="{RED}" {F} font-size="11" letter-spacing="2">SKILL XP</text><line x1="516" y1="62" x2="806" y2="62" stroke="{LINE}"/>']
    for i, (k, v) in enumerate(rows):
        yy = 92 + i * 24
        o.append(f'<text x="24" y="{yy}" fill="{MUTED}" {F}>{escape(k)}</text>')
        o.append(f'<line x1="{30 + 7.3 * len(k)}" y1="{yy - 3}" x2="{395 - 8 - 8 * len(v)}" y2="{yy - 3}" stroke="{LINE}" stroke-dasharray="2 4"/>')
        o.append(f'<text x="395" y="{yy}" fill="{CREAM}" {F} font-weight="700" text-anchor="end">{escape(v)}</text>')
    for i, (k, v) in enumerate(top):
        yy = 92 + i * 24
        pct = round(100 * v / tot)
        n = max(1, round(pct / 5))
        o.append(f'<text x="440" y="{yy}" fill="{CREAM}" {F}>{escape(k)}</text>')
        for c in range(20):
            o.append(f'<rect x="{548 + c * 11}" y="{yy - 10}" width="9" height="11" fill="{GREEN if c < n else DIM}"/>')
        o.append(f'<text x="806" y="{yy}" fill="{MUTED}" {F} text-anchor="end">{pct}%</text>')
    o.append(f'<text x="24" y="228" fill="{GREEN}" {F}>&gt;_ press START to continue</text>')
    o.append(f'<text x="806" y="228" fill="{MUTED}" {F} font-size="11" text-anchor="end">public GitHub data, saved {today.isoformat()}</text>')
    o.append("</svg>\n")
    return "\n".join(o)


if __name__ == "__main__":
    assert age(date(2025, 9, 13), date(2026, 11, 30)) == (1, 2, 17)
    assert age(date(2025, 12, 31), date(2026, 3, 1)) == (0, 2, 1)
    gh = shutil.which("gh") or r"C:\Program Files\GitHub CLI\gh.exe"
    u = json.loads(subprocess.check_output([gh, "api", "graphql", "-f", "query=" + Q]))["data"]["user"]
    out = svg(u, datetime.now(timezone.utc).date())
    ET.fromstring(out)  # fail loudly on malformed SVG
    (pathlib.Path(__file__).resolve().parent.parent / "assets" / "status.svg").write_text(out, encoding="utf-8")
