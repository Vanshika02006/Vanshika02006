#!/usr/bin/env python3
"""Draw the profile's animated GitHub cards from the GitHub GraphQL API.

Writes three SVGs into assets/generated/:
  contributions.svg  last year's contribution grid, streaks and best day
  stats.svg          stars, commits, PRs, issues, repos, followers
  languages.svg      top languages by code size across owned, non-fork repos
  recent.svg         the public repos most recently pushed to

Standard library only. Needs GITHUB_TOKEN (and optionally GITHUB_USER) in the environment.
"""
import json
import math
import os
import sys
import urllib.request
from datetime import date, datetime, timedelta
from html import escape

USER = os.environ.get("GITHUB_USER", "Vanshika02006")
TOKEN = os.environ.get("GITHUB_TOKEN")
OUT = os.path.join(os.path.dirname(__file__), "..", "..", "assets", "generated")

QUERY = """
query($login: String!) {
  user(login: $login) {
    followers { totalCount }
    pullRequests { totalCount }
    issues { totalCount }
    contributionsCollection {
      totalCommitContributions
      restrictedContributionsCount
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
    recent: repositories(ownerAffiliations: OWNER, isFork: false, first: 8, privacy: PUBLIC,
                         orderBy: {field: PUSHED_AT, direction: DESC}) {
      nodes { name description pushedAt primaryLanguage { name color } }
    }
    repositories(ownerAffiliations: OWNER, isFork: false, first: 100, privacy: PUBLIC) {
      totalCount
      nodes {
        stargazerCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name color } }
        }
      }
    }
  }
}
"""

# ---------- shared look ----------
# Small line icons drawn with SVG paths so nothing depends on emoji fonts.
ICONS = {
    "star":   '<path transform="translate(14 18)" d="M12 2l3 6.3 6.9.9-5 4.8 1.2 6.9L12 17.6 5.9 20.9 7.1 14 2 9.2l6.9-.9z" fill="{c}" fill-opacity=".85"/>',
    "commit": '<g transform="translate(14 18)" fill="none" stroke="{c}" stroke-width="2.2" stroke-linecap="round"><circle cx="12" cy="12" r="4.5"/><path d="M1 12h6.5M16.5 12H23"/></g>',
    "pr":     '<g transform="translate(14 18)" fill="none" stroke="{c}" stroke-width="2.2" stroke-linecap="round"><circle cx="6" cy="5" r="2.6"/><circle cx="6" cy="19" r="2.6"/><circle cx="18" cy="19" r="2.6"/><path d="M6 7.6v8.8M18 16.4V10a4 4 0 0 0-4-4h-3"/><path d="M13 3.5 10.5 6 13 8.5"/></g>',
    "issue":  '<g transform="translate(14 18)" fill="none" stroke="{c}" stroke-width="2.2"><circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="2" fill="{c}"/></g>',
    "repo":   '<g transform="translate(14 18)" fill="none" stroke="{c}" stroke-width="2.2" stroke-linejoin="round"><path d="M4 4.5A2.5 2.5 0 0 1 6.5 2H20v16H6.5A2.5 2.5 0 0 0 4 20.5z"/><path d="M4 20.5A2.5 2.5 0 0 0 6.5 23H20v-5"/></g>',
    "people": '<g transform="translate(14 18)" fill="none" stroke="{c}" stroke-width="2.2" stroke-linecap="round"><circle cx="9" cy="8" r="3.8"/><path d="M2 21c0-4 3-6.5 7-6.5s7 2.5 7 6.5"/><path d="M16 4.5a3.6 3.6 0 0 1 0 7M18.5 14.8c2.2.8 3.5 2.9 3.5 6.2"/></g>',
}


FONT = "'Segoe UI','Helvetica Neue',Ubuntu,Arial,sans-serif"
SERIF = "'Playfair Display','Palatino Linotype','Book Antiqua',Palatino,Georgia,serif"
LEVELS = ["#2a1f4a", "#5b3f8c", "#8f6bd1", "#c79be6", "#ffb3d9"]
ACCENTS = ["#ffb3d9", "#c8b6ff", "#a0e7ff", "#ffd6a5", "#b8f2d0", "#ff9fcf", "#9b7bff", "#7fd6f0"]

DEFS = f"""
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#160d30"/><stop offset="60%" stop-color="#2b1650"/><stop offset="100%" stop-color="#4a2263"/>
    </linearGradient>
    <linearGradient id="edge" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#ffb3d9"/><stop offset="50%" stop-color="#c8b6ff"/><stop offset="100%" stop-color="#a0e7ff"/>
      <animateTransform attributeName="gradientTransform" type="rotate" values="0 .5 .5;360 .5 .5" dur="8s" repeatCount="indefinite"/>
    </linearGradient>
    <linearGradient id="shine" x1="0" x2="1" spreadMethod="repeat">
      <stop offset="0%" stop-color="#ffd6a5"/><stop offset="30%" stop-color="#ffd6e8"/><stop offset="45%" stop-color="#e3d6ff"/><stop offset="50%" stop-color="#fff"/><stop offset="55%" stop-color="#e3d6ff"/><stop offset="75%" stop-color="#ffd6e8"/><stop offset="100%" stop-color="#ffd6a5"/>
      <animateTransform attributeName="gradientTransform" type="translate" values="-1 0;1 0" dur="3.5s" repeatCount="indefinite"/>
    </linearGradient>
    <linearGradient id="glint" x1="0" x2="1">
      <stop offset="0%" stop-color="#fff" stop-opacity="0"/><stop offset="50%" stop-color="#fff" stop-opacity=".6"/><stop offset="100%" stop-color="#fff" stop-opacity="0"/>
    </linearGradient>
    <filter id="glow" x="-50%" y="-50%" width="200%" height="200%">
      <feGaussianBlur stdDeviation="2.5" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
    <path id="spark" d="M0 -7 C1 -2 2 -1 7 0 C2 1 1 2 0 7 C-1 2 -2 1 -7 0 C-2 -1 -1 -2 0 -7Z"/>
"""

BASE_CSS = """
      .t { font-family: %s; }
      .serif { font-family: %s; font-weight: 700; }
      .sp { transform-box: fill-box; transform-origin: center; animation: sp 2.8s ease-in-out infinite; }
      @keyframes sp { 0%%,100%% { transform: scale(.2) rotate(0); opacity: 0 } 50%% { transform: scale(1) rotate(90deg); opacity: 1 } }
      .in { animation: in .9s ease backwards; }
      @keyframes in { from { opacity: 0; transform: translateY(8px) } }
      .bob { animation: bob 4s ease-in-out infinite; }
      @keyframes bob { 0%%,100%% { transform: translateY(0) } 50%% { transform: translateY(-4px) } }
      .sweep { animation: sweep 4.5s ease-in-out infinite; }
      @keyframes sweep { 0%% { transform: translateX(-80px) skewX(-20deg) } 50%%,100%% { transform: translateX(260px) skewX(-20deg) } }
      @media (prefers-reduced-motion: reduce) { * { animation: none !important } }
""" % (FONT, SERIF)


def frame(w, h, body, css=""):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">
  <defs>{DEFS}
    <clipPath id="frame"><rect x="3" y="3" width="{w-6}" height="{h-6}" rx="20"/></clipPath>
    <style>{BASE_CSS}{css}
    </style>
  </defs>
  <g clip-path="url(#frame)"><rect x="3" y="3" width="{w-6}" height="{h-6}" fill="url(#bg)"/></g>
  <rect x="3" y="3" width="{w-6}" height="{h-6}" rx="20" fill="none" stroke="url(#edge)" stroke-width="2.5"/>
{body}
</svg>
"""


def sparkle(x, y, color, delay, scale=1.0):
    return (f'  <g transform="translate({x} {y}) scale({scale})">'
            f'<use href="#spark" class="sp" fill="{color}" style="animation-delay:{delay}s"/></g>\n')


def fmt(n):
    return f"{n/1000:.1f}k".replace(".0k", "k") if n >= 10000 else f"{n:,}"


# ---------- data ----------
def fetch():
    if not TOKEN:
        sys.exit("GITHUB_TOKEN is not set")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": USER}}).encode(),
        headers={"Authorization": f"bearer {TOKEN}", "Content-Type": "application/json",
                 "User-Agent": "profile-readme-stats"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        payload = json.load(r)
    if payload.get("errors"):
        sys.exit(f"GraphQL errors: {payload['errors']}")
    return payload["data"]["user"]


def streaks(days):
    """Current streak (today may still be empty) and longest streak, in days."""
    counts = [d["contributionCount"] for d in days]
    longest = run = 0
    for c in counts:
        run = run + 1 if c > 0 else 0
        longest = max(longest, run)
    i = len(counts) - 1
    if i >= 0 and counts[i] == 0:
        i -= 1  # don't break the streak just because today isn't over
    current = 0
    while i >= 0 and counts[i] > 0:
        current += 1
        i -= 1
    return current, longest


# ---------- cards ----------
def contributions_card(user):
    cal = user["contributionsCollection"]["contributionCalendar"]
    weeks = cal["weeks"]
    days = [d for w in weeks for d in w["contributionDays"]]
    total = cal["totalContributions"]
    current, longest = streaks(days)
    best = max(days, key=lambda d: d["contributionCount"]) if days else None
    active = sum(1 for d in days if d["contributionCount"] > 0)

    nonzero = sorted(d["contributionCount"] for d in days if d["contributionCount"] > 0)

    def level(c):
        if c == 0 or not nonzero:
            return 0
        q = [nonzero[int(len(nonzero) * f) - 1 if int(len(nonzero) * f) else 0] for f in (.25, .5, .75)]
        return 1 if c <= q[0] else 2 if c <= q[1] else 3 if c <= q[2] else 4

    W, H = 1000, 330
    cell, gap = 14, 3.5
    gx = (W - len(weeks) * (cell + gap) + gap) / 2
    gy = 108
    cols = len(weeks)

    css = """
      .c { animation: pop .5s ease backwards; transform-box: fill-box; transform-origin: center; }
      @keyframes pop { from { opacity: 0; transform: scale(.2) } }
      .wave { animation: wave 6s ease-in-out infinite; }
      @keyframes wave { 0%,12%,100% { opacity: 0 } 6% { opacity: .55 } }
      .hot { transform-box: fill-box; transform-origin: center; animation: hot 2.4s ease-in-out infinite; }
      @keyframes hot { 0%,100% { opacity: .0 } 50% { opacity: .9 } }
"""
    body = [f'  <text x="{W/2}" y="44" text-anchor="middle" class="serif" font-size="26" fill="url(#shine)">Contribution Garden</text>\n',
            f'  <text x="{W/2}" y="66" text-anchor="middle" class="t" font-size="13" fill="#cfc4f0">'
            f'<tspan fill="#ffb3d9" font-weight="700">{total:,}</tspan> contributions in the last year</text>\n']

    # month labels
    seen, last_label = None, -9
    for wi, w in enumerate(weeks):
        first = w["contributionDays"][0]["date"]
        m = datetime.strptime(first, "%Y-%m-%d").strftime("%b")
        if m != seen and wi < cols - 2 and wi - last_label >= 3:
            seen, last_label = m, wi
            body.append(f'  <text x="{gx + wi*(cell+gap):.1f}" y="{gy-10}" class="t" font-size="10.5" fill="#a99dd6">{m}</text>\n')
    for wd, name in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        body.append(f'  <text x="{gx-8:.1f}" y="{gy + wd*(cell+gap) + 10.5:.1f}" text-anchor="end" class="t" font-size="10" fill="#a99dd6">{name}</text>\n')

    # cells (top days get a twinkle)
    top = {d["date"] for d in sorted(days, key=lambda d: -d["contributionCount"])[:6] if d["contributionCount"] > 0}
    for wi, w in enumerate(weeks):
        x = gx + wi * (cell + gap)
        delay = wi * 0.025
        for d in w["contributionDays"]:
            wd = datetime.strptime(d["date"], "%Y-%m-%d").weekday()  # Mon=0
            row = (wd + 1) % 7  # Sunday first, like GitHub
            y = gy + row * (cell + gap)
            lv = level(d["contributionCount"])
            tip = f'{d["contributionCount"]} on {d["date"]}'
            body.append(f'  <rect class="c" style="animation-delay:{delay + row*0.02:.3f}s" x="{x:.1f}" y="{y:.1f}" width="{cell}" height="{cell}" rx="3.5" fill="{LEVELS[lv]}"><title>{tip}</title></rect>\n')
            if d["date"] in top:
                body.append(f'  <rect class="hot" style="animation-delay:{(wi%5)*0.4:.1f}s" x="{x-1.5:.1f}" y="{y-1.5:.1f}" width="{cell+3}" height="{cell+3}" rx="4.5" fill="none" stroke="#fff" stroke-width="1.5" filter="url(#glow)"/>\n')
        # shimmer wave travelling across the columns
        body.append(f'  <rect class="wave" style="animation-delay:{wi*0.06:.2f}s" x="{x:.1f}" y="{gy}" width="{cell}" height="{7*(cell+gap)-gap}" rx="3.5" fill="#fff" opacity="0"/>\n')

    # legend
    lx = W - gx - 5 * (cell + 1) - 30
    ly = gy + 7 * (cell + gap) + 6
    body.append(f'  <text x="{lx-6:.1f}" y="{ly+10:.1f}" text-anchor="end" class="t" font-size="10" fill="#a99dd6">less</text>\n')
    for i, col in enumerate(LEVELS):
        body.append(f'  <rect x="{lx + i*(cell+1):.1f}" y="{ly:.1f}" width="{cell-2}" height="{cell-2}" rx="3" fill="{col}"/>\n')
    body.append(f'  <text x="{lx + 5*(cell+1)+4:.1f}" y="{ly+10:.1f}" class="t" font-size="10" fill="#a99dd6">more</text>\n')

    # streak pills
    best_txt = (f'{best["contributionCount"]} on {datetime.strptime(best["date"], "%Y-%m-%d").strftime("%d %b")}'
                if best and best["contributionCount"] else "-")
    pills = [("Current streak", f"{current} day{'s' if current != 1 else ''}", "#ffb3d9"),
             ("Longest streak", f"{longest} day{'s' if longest != 1 else ''}", "#ffd6a5"),
             ("Active days", f"{active}", "#a0e7ff"),
             ("Best day", best_txt, "#c8b6ff")]
    pw, ph, py = 200, 44, 266
    px0 = (W - (4 * pw + 3 * 16)) / 2
    for i, (label, val, col) in enumerate(pills):
        px = px0 + i * (pw + 16)
        body.append(f'''  <g class="bob" style="animation-delay:{i*0.5}s"><svg x="{px:.1f}" y="{py}" width="{pw}" height="{ph}">
    <rect x=".5" y=".5" width="{pw-1}" height="{ph-1}" rx="22" fill="{col}" fill-opacity=".12" stroke="{col}" stroke-opacity=".45"/>
    <rect width="40" height="{ph}" fill="url(#glint)" opacity=".35" class="sweep" style="animation-delay:{i*0.7}s"/>
    <text x="{pw/2}" y="18" text-anchor="middle" class="t" font-size="11" fill="#cfc4f0">{escape(label)}</text>
    <text x="{pw/2}" y="35" text-anchor="middle" class="t" font-size="14" font-weight="700" fill="{col}">{escape(val)}</text>
  </svg></g>\n''')

    body += [sparkle(40, 40, "#ffd6e8", 0), sparkle(960, 40, "#a0e7ff", .9), sparkle(36, 300, "#c8b6ff", 1.6, .8), sparkle(966, 300, "#fff1c1", 2.2, .8)]
    return frame(W, H, "".join(body), css)


def stats_card(user):
    repos = user["repositories"]
    cc = user["contributionsCollection"]
    stars = sum(r["stargazerCount"] for r in repos["nodes"])
    items = [
        ("star", "Stars earned", stars, "#ffd6a5"),
        ("commit", "Commits (last year)", cc["totalCommitContributions"] + cc["restrictedContributionsCount"], "#ffb3d9"),
        ("pr", "Pull requests", user["pullRequests"]["totalCount"], "#c8b6ff"),
        ("issue", "Issues opened", user["issues"]["totalCount"], "#a0e7ff"),
        ("repo", "Public repos", repos["totalCount"], "#b8f2d0"),
        ("people", "Followers", user["followers"]["totalCount"], "#ff9fcf"),
    ]
    W, H = 490, 300
    body = [f'  <text x="{W/2}" y="44" text-anchor="middle" class="serif" font-size="24" fill="url(#shine)">GitHub Stats</text>\n']
    tw, th = 205, 60
    for i, (icon, label, val, col) in enumerate(items):
        cx = 30 + (i % 2) * (tw + 20)
        cy = 70 + (i // 2) * (th + 12)
        body.append(f'''  <g class="bob" style="animation-delay:{i*0.45}s"><svg x="{cx}" y="{cy}" width="{tw}" height="{th}" class="in" style="animation-delay:{i*0.12}s">
    <rect x=".5" y=".5" width="{tw-1}" height="{th-1}" rx="14" fill="{col}" fill-opacity=".1" stroke="{col}" stroke-opacity=".4"/>
    <rect width="40" height="{th}" fill="url(#glint)" opacity=".3" class="sweep" style="animation-delay:{i*0.6}s"/>
    {ICONS[icon].format(c=col)}
    <text x="50" y="25" class="t" font-size="11.5" fill="#cfc4f0">{escape(label)}</text>
    <text x="50" y="46" class="t" font-size="19" font-weight="700" fill="{col}">{fmt(val)}</text>
  </svg></g>\n''')
    body += [sparkle(30, 34, "#ffd6e8", 0, .8), sparkle(460, 34, "#a0e7ff", 1.1, .8)]
    return frame(W, H, "".join(body))


def languages_card(user):
    totals = {}
    colors = {}
    for r in user["repositories"]["nodes"]:
        for e in r["languages"]["edges"]:
            n = e["node"]["name"]
            totals[n] = totals.get(n, 0) + e["size"]
            colors[n] = e["node"]["color"]
    top = sorted(totals.items(), key=lambda kv: -kv[1])[:6]
    grand = sum(v for _, v in top) or 1

    W, H = 490, 300
    cx, cy, r = 130, 170, 72
    circ = 2 * math.pi * r
    css = """
      .arc { animation: arc 1.6s cubic-bezier(.2,.8,.2,1) backwards; }
      @keyframes arc { from { stroke-dasharray: 0 1000 } }
      .spin { transform-origin: 130px 170px; animation: spin 14s linear infinite; }
      @keyframes spin { to { transform: rotate(360deg) } }
      .breathe { transform-origin: 130px 170px; animation: breathe 4s ease-in-out infinite; }
      @keyframes breathe { 0%,100% { transform: scale(1) } 50% { transform: scale(1.04) } }
"""
    body = [f'  <text x="{W/2}" y="44" text-anchor="middle" class="serif" font-size="24" fill="url(#shine)">Most Used Languages</text>\n']
    if not top:
        body.append(f'  <text x="{W/2}" y="160" text-anchor="middle" class="t" font-size="14" fill="#cfc4f0">No public code yet</text>\n')
        return frame(W, H, "".join(body), css)

    body.append(f'  <g class="spin"><circle cx="{cx}" cy="{cy}" r="{r+16}" fill="none" stroke="#ffd6e8" stroke-opacity=".35" stroke-dasharray="2 9"/>'
                f'<circle cx="{cx + r + 16}" cy="{cy}" r="3" fill="#fff1c1" filter="url(#glow)"/></g>\n')
    body.append(f'  <g class="breathe"><circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="#fff" stroke-opacity=".06" stroke-width="22"/>\n')
    offset = 0.0
    for i, (name, size) in enumerate(top):
        frac = size / grand
        seg = max(frac * circ - 3, 0.5)
        col = ACCENTS[i % len(ACCENTS)]
        body.append(f'    <circle class="arc" style="animation-delay:{i*0.18:.2f}s" cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{col}" stroke-width="22" '
                    f'stroke-dasharray="{seg:.2f} {circ:.2f}" stroke-dashoffset="{-offset:.2f}" transform="rotate(-90 {cx} {cy})"><title>{escape(name)} {frac*100:.1f}%</title></circle>\n')
        offset += frac * circ
    body.append('  </g>\n')
    lead_name, lead_size = top[0]
    body.append(f'  <text x="{cx}" y="{cy-2}" text-anchor="middle" class="t" font-size="20" font-weight="700" fill="#fff">{lead_size/grand*100:.0f}%</text>\n')
    body.append(f'  <text x="{cx}" y="{cy+16}" text-anchor="middle" class="t" font-size="11" fill="#cfc4f0">{escape(lead_name)}</text>\n')

    for i, (name, size) in enumerate(top):
        col = ACCENTS[i % len(ACCENTS)]
        y = 92 + i * 32
        pct = size / grand * 100
        body.append(f'''  <g class="in" style="animation-delay:{0.3 + i*0.12:.2f}s">
    <circle cx="262" cy="{y}" r="6" fill="{col}"/>
    <text x="276" y="{y+4.5}" class="t" font-size="13" fill="#f4eeff">{escape(name)}</text>
    <text x="458" y="{y+4.5}" text-anchor="end" class="t" font-size="12.5" font-weight="700" fill="{col}">{pct:.1f}%</text>
    <rect x="276" y="{y+11}" width="182" height="3" rx="1.5" fill="#fff" fill-opacity=".07"/>
    <rect x="276" y="{y+11}" width="{max(182*pct/100, 3):.1f}" height="3" rx="1.5" fill="{col}"/>
  </g>\n''')
    body += [sparkle(30, 34, "#ffd6e8", .4, .8), sparkle(460, 34, "#c8b6ff", 1.5, .8)]
    return frame(W, H, "".join(body), css)


def ago(iso):
    when = datetime.strptime(iso[:10], "%Y-%m-%d").date()
    days = (date.today() - when).days
    if days <= 0:
        return "today"
    if days == 1:
        return "yesterday"
    if days < 30:
        return f"{days} days ago"
    if days < 365:
        m = days // 30
        return f"{m} month{'s' if m > 1 else ''} ago"
    y = days // 365
    return f"{y} year{'s' if y > 1 else ''} ago"


def clip(text, n):
    text = " ".join((text or "").split())
    return text if len(text) <= n else text[: n - 3].rstrip() + "..."


def recent_card(user):
    profile_repo = USER.lower()
    repos = [r for r in user["recent"]["nodes"] if r["name"].lower() != profile_repo][:5]
    W = 1000
    H = 100 + max(len(repos), 1) * 48 + 14
    css = """
      .row { animation: row .8s cubic-bezier(.2,.8,.2,1) backwards; }
      @keyframes row { from { opacity: 0; transform: translateX(-24px) } }
      .ping { transform-box: fill-box; transform-origin: center; animation: ping 1.8s ease-out infinite; }
      @keyframes ping { 0% { transform: scale(1); opacity: .8 } 100% { transform: scale(2.6); opacity: 0 } }
      .bigsweep { animation: bigsweep 6s ease-in-out infinite; }
      @keyframes bigsweep { 0% { transform: translateX(-120px) skewX(-20deg) } 40%,100% { transform: translateX(1000px) skewX(-20deg) } }
"""
    body = [f'  <g clip-path="url(#frame)"><rect width="70" height="{H}" fill="url(#glint)" opacity=".18" class="bigsweep"/></g>\n',
            f'  <text x="{W/2}" y="46" text-anchor="middle" class="serif" font-size="26" fill="url(#shine)">Recently Worked On</text>\n',
            f'  <text x="{W/2}" y="68" text-anchor="middle" class="t" font-size="12.5" fill="#a99dd6">my latest pushes, refreshed every day</text>\n']
    if not repos:
        body.append(f'  <text x="{W/2}" y="130" text-anchor="middle" class="t" font-size="14" fill="#cfc4f0">Nothing public yet</text>\n')
    for i, r in enumerate(repos):
        y = 92 + i * 48
        lang = r["primaryLanguage"] or {}
        col = lang.get("color") or "#c8b6ff"
        when = ago(r["pushedAt"])
        fresh = when in ("today", "yesterday") or when.endswith("days ago") and int(when.split()[0]) <= 7
        dot = (f'<circle cx="60" cy="{y+20}" r="5" fill="#b8f2d0" class="ping"/><circle cx="60" cy="{y+20}" r="5" fill="#b8f2d0"/>'
               if fresh else f'<circle cx="60" cy="{y+20}" r="5" fill="#c8b6ff"/>')
        body.append(f'''  <g class="row" style="animation-delay:{0.1 + i*0.15:.2f}s">
    <rect x="40" y="{y}" width="920" height="40" rx="12" fill="#fff" fill-opacity=".04"/>
    {dot}
    <text x="76" y="{y+25}" class="t" font-size="14" font-weight="700" fill="#fff">{escape(clip(r["name"], 30))}</text>
    <text x="330" y="{y+25}" class="t" font-size="12.5" fill="#e3d6ff">{escape(clip(r["description"], 62))}</text>
    <circle cx="790" cy="{y+20}" r="5" fill="{col}"/>
    <text x="801" y="{y+24.5}" class="t" font-size="12" fill="#cfc4f0">{escape(clip(lang.get("name") or "-", 14))}</text>
    <text x="944" y="{y+24.5}" text-anchor="end" class="t" font-size="12" font-weight="700" fill="{'#b8f2d0' if fresh else '#a99dd6'}">{when}</text>
  </g>\n''')
    body += [sparkle(40, 40, "#ffd6e8", 0), sparkle(960, 40, "#a0e7ff", 1.2)]
    return frame(W, H, "".join(body), css)


def main():
    user = fetch()
    os.makedirs(OUT, exist_ok=True)
    for name, card in (("contributions.svg", contributions_card), ("stats.svg", stats_card), ("languages.svg", languages_card),
                       ("recent.svg", recent_card)):
        with open(os.path.join(OUT, name), "w", encoding="utf-8") as f:
            f.write(card(user))
        print("wrote", name)


if __name__ == "__main__":
    main()
