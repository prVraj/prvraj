"""
Builds dark_mode.svg and light_mode.svg: ASCII portrait on the left,
neofetch-style facts on the right. Run by .github/workflows/build.yaml
every day; also works locally (without a token it reuses stats.json).

Edit the PROFILE / CONTACT lists below to change what the card says.
"""
import datetime, json, os, time, urllib.request, urllib.error
from xml.sax.saxutils import escape

USER = os.environ.get("USER_NAME", "prVraj")
TOKEN = os.environ.get("ACCESS_TOKEN", "")
START = datetime.date(2024, 12, 1)   # "Uptime" counts from here. Swap in your birthday if you prefer.
WIDTH = 58                           # characters per line in the right column

def uptime():
    t = datetime.date.today()
    y, m, d = t.year - START.year, t.month - START.month, t.day - START.day
    if d < 0:
        m -= 1
        prev = (t.replace(day=1) - datetime.timedelta(days=1))
        d += prev.day
    if m < 0:
        y -= 1; m += 12
    p = lambda n, w: f"{n} {w}{'' if n == 1 else 's'}"
    return f"{p(y,'year')}, {p(m,'month')}, {p(d,'day')}"

PROFILE = [
    ("Uptime", lambda: uptime()),
    ("Host", "Freelance, since Jun 2026"),
    ("Kernel", "Product Designer -> Design Engineer"),
    ("IDE", "Figma, Framer, VS Code, Claude Code"),
    None,
    ("Languages.Design", "Figma, Framer, Motion"),
    ("Languages.Code", "React, Next.js, TypeScript, JavaScript"),
    ("Languages.Real", "English, Hindi, Gujarati"),
    None,
    ("Building.Now", "Impeccable UI"),
    ("Hobbies.Creative", "Motion films, AI brand visuals"),
]
CONTACT = [
    ("Portfolio", "parikhvraj.framer.website"),
    ("X", "@vrajsensei"),
    ("LinkedIn", "vraj-parikh-b64b61257"),
    ("YouTube", "@SenseiVraj"),
    ("Peerlist", "vrajsensei"),
]

THEMES = {
    "dark_mode.svg":  dict(bg="#161b22", text="#c9d1d9", key="#ffa657", value="#a5d6ff", add="#3fb950", dele="#f85149", cc="#616e7f"),
    "light_mode.svg": dict(bg="#f6f8fa", text="#24292f", key="#953800", value="#0a3069", add="#1a7f37", dele="#cf222e", cc="#c2cfde"),
}

# ---------------------------------------------------------------- GitHub stats
def gql(query, variables):
    req = urllib.request.Request("https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Authorization": f"bearer {TOKEN}", "User-Agent": USER})
    data = json.load(urllib.request.urlopen(req, timeout=60))
    if "errors" in data:
        raise RuntimeError(data["errors"])
    return data["data"]

def rest(path):
    req = urllib.request.Request("https://api.github.com" + path,
        headers={"Authorization": f"bearer {TOKEN}", "User-Agent": USER, "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.status, (json.load(r) if r.status == 200 else None)

def fetch_stats():
    repos, cursor = [], None
    while True:
        d = gql("""query($login:String!,$cursor:String){user(login:$login){
            createdAt followers{totalCount} repositoriesContributedTo(includeUserRepositories:true){totalCount}
            repositories(first:100,after:$cursor,ownerAffiliations:OWNER){totalCount
              pageInfo{hasNextPage endCursor} nodes{nameWithOwner stargazerCount isFork}}}}""",
            {"login": USER, "cursor": cursor})["user"]
        repos += d["repositories"]["nodes"]
        if not d["repositories"]["pageInfo"]["hasNextPage"]:
            break
        cursor = d["repositories"]["pageInfo"]["endCursor"]

    commits = 0
    year = int(d["createdAt"][:4])
    while year <= datetime.date.today().year:
        c = gql("""query($login:String!,$from:DateTime!,$to:DateTime!){user(login:$login){
            contributionsCollection(from:$from,to:$to){totalCommitContributions restrictedContributionsCount}}}""",
            {"login": USER, "from": f"{year}-01-01T00:00:00Z", "to": f"{year}-12-31T23:59:59Z"})
        cc = c["user"]["contributionsCollection"]
        commits += cc["totalCommitContributions"] + cc["restrictedContributionsCount"]
        year += 1

    add = dele = 0
    for r in repos:
        if r["isFork"]:
            continue
        for attempt in range(6):          # GitHub returns 202 while it computes stats
            try:
                status, body = rest(f"/repos/{r['nameWithOwner']}/stats/contributors")
            except urllib.error.HTTPError:
                break
            if status == 200 and body:
                for c in body:
                    if c.get("author") and c["author"]["login"].lower() == USER.lower():
                        add += sum(w["a"] for w in c["weeks"]); dele += sum(w["d"] for w in c["weeks"])
                break
            time.sleep(3)

    return dict(repos=d["repositories"]["totalCount"], contrib=d["repositoriesContributedTo"]["totalCount"],
                stars=sum(r["stargazerCount"] for r in repos), commits=commits,
                followers=d["followers"]["totalCount"], loc_add=add, loc_del=dele)

def load_stats():
    cached = json.load(open("stats.json")) if os.path.exists("stats.json") else dict(
        repos=0, contrib=0, stars=0, commits=0, followers=0, loc_add=0, loc_del=0)
    if not TOKEN:
        return cached
    try:
        fresh = fetch_stats()
    except Exception as e:                 # keep yesterday's numbers rather than fail the build
        print("stats fetch failed:", e); return cached
    json.dump(fresh, open("stats.json", "w"), indent=2)
    return fresh

# ---------------------------------------------------------------- SVG
def seg(cls, s):  return f'<tspan class="{cls}">{escape(s)}</tspan>' if cls else escape(s)

DOTS = object()   # placeholder, filled so the line reaches its target width

def line(parts, width=WIDTH):
    """parts: list of (class, text) or DOTS. Pads DOTS so the plain text is exactly `width` chars."""
    used = sum(len(t) for p in parts if p is not DOTS for _, t in [p])
    n = max(1, width - used - 2)
    return "".join(seg("cc", " " + "." * n + " ") if p is DOTS else seg(*p) for p in parts)

def keyparts(k):   # "Languages.Code" -> key . key
    out = []
    for i, piece in enumerate(k.split(".")):
        if i: out.append(("", "."))
        out.append(("key", piece))
    return out

def fact(k, v, width=WIDTH):
    return line([("cc", ". ")] + keyparts(k) + [("", ":"), DOTS, ("value", v)], width)

def header(title):
    return escape(title) + " -" + "—" * (WIDTH - len(title) - 5) + "-—-"

def render(stats):
    n = lambda x: f"{x:,}"
    lines = [header("vraj@sensei")]
    for item in PROFILE:
        if item is None:
            lines.append(seg("cc", ". ")); continue
        k, v = item
        lines.append(fact(k, v() if callable(v) else v))
    lines.append(seg("cc", ". "))
    lines.append(header("- Contact"))
    lines += [fact(k, v) for k, v in CONTACT]
    lines.append(seg("cc", ". "))
    lines.append(header("- GitHub Stats"))

    LEFT = 32   # the " | " divider sits at this column on both stat rows
    lines.append(line([("cc", ". "), ("key", "Repos"), ("", ":"), DOTS, ("value", n(stats["repos"])),
                       ("", " {"), ("key", "Contributed"), ("", ": "), ("value", n(stats["contrib"])), ("", "}")], LEFT)
                 + " | " + line([("key", "Stars"), ("", ":"), DOTS, ("value", n(stats["stars"]))], WIDTH - LEFT - 3))
    lines.append(line([("cc", ". "), ("key", "Commits"), ("", ":"), DOTS, ("value", n(stats["commits"]))], LEFT)
                 + " | " + line([("key", "Followers"), ("", ":"), DOTS, ("value", n(stats["followers"]))], WIDTH - LEFT - 3))
    lines.append(line([("cc", ". "), ("key", "Lines of Code"), ("", ":"), DOTS,
                       ("value", n(stats["loc_add"] - stats["loc_del"])), ("", " ( "),
                       ("add", n(stats["loc_add"]) + "++"), ("", ", "), ("del", n(stats["loc_del"]) + "--"), ("", " )")]))
    return lines

def write_svg(name, t, right, ascii_rows):
    # The left art is scaled to fit a 370 x 500 px box and centred vertically in it.
    rows, cols = len(ascii_rows), max(1, max(map(len, ascii_rows)))
    fs = min(16.0, 370 / (cols * 0.6), 500 / (rows * 1.25))
    lh = fs * 1.25
    top = 30 + (480 - (rows - 1) * lh) / 2
    h = 30 + (len(right) - 1) * 20 + 20
    out = [f"""<?xml version='1.0' encoding='UTF-8'?>
<svg xmlns="http://www.w3.org/2000/svg" font-family="ConsolasFallback,Consolas,'SF Mono',Menlo,'DejaVu Sans Mono',monospace" width="985px" height="{h}px" font-size="16px">
<style>
@font-face {{ src: local('Consolas'), local('Consolas Bold'); font-family: 'ConsolasFallback'; font-display: swap; -webkit-size-adjust: 109%; size-adjust: 109%; }}
.key {{fill: {t['key']};}} .value {{fill: {t['value']};}} .add {{fill: {t['add']};}} .del {{fill: {t['dele']};}} .cc {{fill: {t['cc']};}}
text, tspan {{white-space: pre;}}
</style>
<rect width="985px" height="{h}px" fill="{t['bg']}" rx="15"/>
<text x="15" y="{top:.2f}" fill="{t['text']}" class="ascii" font-size="{fs:g}px" xml:space="preserve">"""]
    for i, r in enumerate(ascii_rows):
        out.append(f'<tspan x="15" y="{top + i*lh:.2f}">{escape(r)}</tspan>')
    out.append(f'</text>\n<text x="400" y="30" fill="{t["text"]}" xml:space="preserve">')
    for i, r in enumerate(right):
        out.append(f'<tspan x="400" y="{30 + i*20}">{r}</tspan>')
    out.append("</text>\n</svg>\n")
    open(name, "w", encoding="utf-8").write("\n".join(out))

if __name__ == "__main__":
    ascii_rows = open("ascii.txt", encoding="utf-8").read().rstrip("\n").split("\n")
    right = render(load_stats())
    for name, theme in THEMES.items():
        write_svg(name, theme, right, ascii_rows)
    print("wrote", ", ".join(THEMES))
