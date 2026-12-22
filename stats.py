"""Builds the profile cards in assets/ from the GitHub GraphQL API. No extra packages needed."""
import datetime as dt, json, os, urllib.request
from xml.sax.saxutils import escape

USER = os.environ.get("GH_USER", "Debjit-prime")
BG, BORDER, TEXT, MUTED, ACCENT = "#0d1117", "#30363d", "#e6edf3", "#8b949e", "#38bdf8"

def gql(query, **variables):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Authorization": "bearer " + os.environ["GH_TOKEN"]})
    with urllib.request.urlopen(req, timeout=30) as r:
        out = json.load(r)
    if "errors" in out:
        raise SystemExit(out["errors"])
    return out["data"]["user"]

def fetch_repos():
    repos, cursor = [], None
    while True:
        u = gql("""query($u:String!,$c:String){user(login:$u){createdAt
          repositories(first:100,after:$c,ownerAffiliations:OWNER,privacy:PUBLIC,isFork:false){
            pageInfo{hasNextPage endCursor}
            nodes{stargazerCount languages(first:10){edges{size node{name color}}}}}}}""",
          u=USER, c=cursor)
        page = u["repositories"]
        repos += page["nodes"]
        if not page["pageInfo"]["hasNextPage"]:
            return u["createdAt"], repos
        cursor = page["pageInfo"]["endCursor"]

def contributions(start, end):
    return gql("""query($u:String!,$f:DateTime!,$t:DateTime!){user(login:$u){
      contributionsCollection(from:$f,to:$t){totalCommitContributions
        contributionCalendar{weeks{contributionDays{date contributionCount}}}}}}""",
      u=USER, f=start.isoformat() + "T00:00:00Z", t=end.isoformat() + "T23:59:59Z")["contributionsCollection"]

def streaks(days, today):
    longest = run = 0
    for d in sorted(days):
        run = run + 1 if days[d] else 0
        longest = max(longest, run)
    d = today if days.get(today) else today - dt.timedelta(1)  # today is not over yet
    current = 0
    while days.get(d):
        current, d = current + 1, d - dt.timedelta(1)
    return current, longest

def text(x, y, s, size=13, fill=MUTED, anchor="middle", weight=400):
    return (f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" '
            f'font-weight="{weight}">{escape(str(s))}</text>')

def card(name, height, title, body):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="840" height="{height}" viewBox="0 0 840 {height}" '
           f'font-family="Segoe UI,Helvetica,Arial,sans-serif">'
           f'<rect x="1" y="1" width="838" height="{height-2}" rx="12" fill="{BG}" stroke="{BORDER}"/>'
           f'{text(28, 34, title, 17, TEXT, "start", 600)}{body}</svg>')
    with open(f"assets/{name}.svg", "w", encoding="utf-8") as f:
        f.write(svg)

def stats_card(items):
    body = ""
    for i, (label, value) in enumerate(items):
        x, y = 140 + (i % 3) * 280, 90 + (i // 3) * 82
        body += text(x, y, value, 30, ACCENT, weight=700) + text(x, y + 24, label)
    card("stats", 224, "GitHub analytics", body)

def activity_card(days, today):
    dates = [today - dt.timedelta(30 - i) for i in range(31)]
    vals = [days.get(d, 0) for d in dates]
    top = max(vals + [4])
    pts = [(40 + i * 760 / 30, 200 - v * 130 / top) for i, v in enumerate(vals)]
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    body = (f'<polygon points="40,200 {line} 800,200" fill="{ACCENT}" opacity="0.15"/>'
            f'<polyline points="{line}" fill="none" stroke="{ACCENT}" stroke-width="2.5"/>')
    body += "".join(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3" fill="{ACCENT}"/>' for x, y in pts)
    body += "".join(text(pts[i][0], 222, dates[i].strftime("%d %b"), 11) for i in range(0, 31, 5))
    body += text(812, 34, f"{sum(vals)} contributions, peak {max(vals)} a day", anchor="end")
    card("activity", 238, "Contribution activity (last 31 days)", body)

def commits_card(months):
    top = max([v for _, v in months] + [1])
    body = ""
    for i, (label, v) in enumerate(months):
        x, h = 40 + i * 64, v * 120 / top
        body += (f'<rect x="{x}" y="{190-h:.1f}" width="40" height="{h:.1f}" rx="4" fill="{ACCENT}"/>'
                 + text(x + 20, 182 - h, v, 12, TEXT) + text(x + 20, 212, label, 11))
    card("commits", 230, "Commits per month", body)

def languages_card(repos):
    sizes, colors = {}, {}
    for r in repos:
        for e in r["languages"]["edges"]:
            n = e["node"]["name"]
            sizes[n] = sizes.get(n, 0) + e["size"]
            colors[n] = e["node"]["color"] or MUTED
    total = sum(sizes.values()) or 1
    body, x = "", 28.0
    for i, (n, s) in enumerate(sorted(sizes.items(), key=lambda kv: -kv[1])[:6]):
        w = 784 * s / total
        body += f'<rect x="{x:.1f}" y="52" width="{w:.1f}" height="14" fill="{colors[n]}"/>'
        x += w
        lx, ly = 36 + (i % 3) * 270, 96 + (i // 3) * 28
        body += (f'<circle cx="{lx}" cy="{ly-4}" r="6" fill="{colors[n]}"/>'
                 + text(lx + 14, ly, f"{n}  {100*s/total:.1f}%", anchor="start"))
    card("languages", 146, "Languages in my public repositories", body or text(420, 90, "No code yet"))

def main():
    today = dt.datetime.now(dt.timezone.utc).date()
    created, repos = fetch_repos()
    days = {}
    for year in range(int(created[:4]), today.year + 1):
        data = contributions(dt.date(year, 1, 1), min(dt.date(year, 12, 31), today))
        for week in data["contributionCalendar"]["weeks"]:
            for d in week["contributionDays"]:
                date = dt.date.fromisoformat(d["date"])
                if date <= today:
                    days[date] = d["contributionCount"]
    months = []
    for back in range(11, -1, -1):
        y, m = divmod(today.year * 12 + today.month - 1 - back, 12)
        start = dt.date(y, m + 1, 1)
        end = (start + dt.timedelta(32)).replace(day=1) - dt.timedelta(1)
        months.append((start.strftime("%b"), contributions(start, min(end, today))["totalCommitContributions"]))
    current, longest = streaks(days, today)
    os.makedirs("assets", exist_ok=True)
    stats_card([("Public repos", len(repos)), ("Stars earned", sum(r["stargazerCount"] for r in repos)),
                ("Total contributions", sum(days.values())), ("Current streak (days)", current),
                ("Longest streak (days)", longest), ("Commits, last 12 months", sum(v for _, v in months))])
    activity_card(days, today)
    commits_card(months)
    languages_card(repos)

if __name__ == "__main__":
    main()
