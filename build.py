"""Rebuild Top Shelf's data from the NHL's public stats data (api-web.nhle.com).

Writes, next to this script:
  data/players.json   every rostered player, one record per line, with the
                      other current NHL teams each has played for ("pt")
  data/logos.json     team logo SVGs keyed by team abbreviation
  img/<TEAM>.webp     one sprite sheet of headshots per team

Run:  python3 build.py   (needs Pillow: pip install pillow)
"""
import io, json, os, ssl, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
from PIL import Image

API = "https://api-web.nhle.com/v1"
ROOT = os.path.dirname(os.path.abspath(__file__))
CELL, COLS = 224, 6
try:
    import certifi
    CTX = ssl.create_default_context(cafile=certifi.where())
except ImportError:
    CTX = None
STARS_SKATERS, STARS_GOALIES = 7, 1
TOP_SKATERS, TOP_GOALIES = 90, 10


def get(url, raw=False):
    req = urllib.request.Request(url, headers={"User-Agent": "top-shelf-builder"})
    for _ in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30, context=CTX) as r:
                b = r.read()
                return b if raw else json.loads(b)
        except Exception as e:
            err = e
    raise err


def points(team, season):
    try:
        d = get(f"{API}/club-stats/{team}/{season}/2")
    except Exception:
        return {}
    out = {}
    for s in d.get("skaters", []):
        out[s["playerId"]] = s["points"]
    for g in d.get("goalies", []):
        out[g["playerId"]] = g["gamesPlayed"]
    return out


ALIASES = {"Utah Hockey Club": "UTA", "Utah Mammoth": "UTA"}


def norm(name):
    import unicodedata
    return unicodedata.normalize("NFD", name).encode("ascii", "ignore").decode().lower().replace(".", "")


def team_data(t):
    abbr = t["teamAbbrev"]["default"]
    roster = get(f"{API}/roster/{abbr}/current")
    # current and previous regular seasons, for choosing well-known players
    seasons = get(f"{API}/club-stats-season/{abbr}")
    regs = sorted({s["season"] for s in seasons if 2 in s.get("gameTypes", [])})[-2:]
    score = {}
    for s in regs:
        for pid, v in points(abbr, s).items():
            score[pid] = score.get(pid, 0) + v
    players = []
    for group in ("forwards", "defensemen", "goalies"):
        for p in roster.get(group, []):
            players.append({
                "id": p["id"],
                "n": f'{p["firstName"]["default"]} {p["lastName"]["default"]}',
                "t": abbr,
                "p": {"L": "LW", "R": "RW"}.get(p["positionCode"], p["positionCode"]),
                "b": p.get("birthDate"),
                "h": p.get("heightInInches"),
                "j": p.get("sweaterNumber"),
                "c": p.get("birthCountry"),
                "img": p.get("headshot"),
                "sc": score.get(p["id"], 0),
            })
    sk = sorted([p for p in players if p["p"] != "G"], key=lambda p: -p["sc"])[:STARS_SKATERS]
    gk = sorted([p for p in players if p["p"] == "G"], key=lambda p: -p["sc"])[:STARS_GOALIES]
    stars = {p["id"] for p in sk + gk}
    rank = {p["id"]: i + 1 for i, p in enumerate(sorted([p for p in players if p["p"] != "G"], key=lambda p: -p["sc"]))}
    for p in players:
        p["tr"] = rank.get(p["id"], 0)

    def shot(p):
        try:
            im = Image.open(io.BytesIO(get(p["img"], raw=True))).convert("RGBA")
            return im.resize((CELL, CELL), Image.LANCZOS)
        except Exception:
            return None

    with ThreadPoolExecutor(8) as ex:
        shots = list(ex.map(shot, players))
    rows = (len(players) + COLS - 1) // COLS
    sheet = Image.new("RGBA", (COLS * CELL, max(rows, 1) * CELL), (0, 0, 0, 0))
    for i, (p, im) in enumerate(zip(players, shots)):
        p["s"] = i if im else -1
        if im:
            sheet.paste(im, ((i % COLS) * CELL, (i // COLS) * CELL))
        p["star"] = 1 if p["id"] in stars else 0
        del p["img"]
    sheet.save(os.path.join(ROOT, "img", f"{abbr}.webp"), "WEBP", quality=80, method=6)
    try:
        logo = get(f"https://assets.nhle.com/logos/nhl/svg/{abbr}_light.svg", raw=True).decode()
    except Exception:
        logo = ""
    team = {"t": abbr, "name": t["teamName"]["default"], "conf": t["conferenceName"],
            "div": t["divisionName"], "rows": rows}
    print(abbr, len(players), "players", file=sys.stderr)
    return team, players, logo


def main():
    os.makedirs(os.path.join(ROOT, "img"), exist_ok=True)
    os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)
    teams = get(f"{API}/standings/now")["standings"]
    with ThreadPoolExecutor(4) as ex:
        res = list(ex.map(team_data, teams))
    res.sort(key=lambda r: r[0]["t"])
    players = [p for _, ps, _ in res for p in ps]
    by_name = {norm(r[0]["name"]): r[0]["t"] for r in res}
    by_name.update({norm(k): v for k, v in ALIASES.items()})

    def code(name):
        n = norm(name)
        return by_name.get(n) or "".join(w[0] for w in n.split()).upper() + "_"

    def past(p):
        try:
            d = get(f"{API}/player/{p['id']}/landing")
        except Exception:
            return [], []
        rows = [x for x in d.get("seasonTotals", [])
                if x.get("leagueAbbrev") == "NHL" and x.get("gameTypeId") == 2]
        ts = {by_name.get(norm(x["teamName"]["default"])) for x in rows}
        # "2425TOR": played for that team in the 2024-25 regular season, for teammate puzzles
        st = sorted({str(x["season"])[2:4] + str(x["season"])[6:8] + code(x["teamName"]["default"]) for x in rows})
        return sorted(t for t in ts if t and t != p["t"]), st

    with ThreadPoolExecutor(12) as ex:
        for p, (pt, st) in zip(players, ex.map(past, players)):
            p["pt"], p["st"] = pt, st
    # Top 100: best skaters by points plus busiest goalies, both over the last two seasons
    sk = sorted([p for p in players if p["p"] != "G"], key=lambda p: -p["sc"])[:TOP_SKATERS]
    gk = sorted([p for p in players if p["p"] == "G"], key=lambda p: -p["sc"])[:TOP_GOALIES]
    top = {p["id"] for p in sk + gk}
    for p in players:
        p["top"] = 1 if p["id"] in top else 0
        del p["sc"]
    with open(os.path.join(ROOT, "data", "players.json"), "w") as f:
        f.write('{"teams":' + json.dumps([r[0] for r in res]) + ',\n"players":[\n')
        f.write(",\n".join(json.dumps(p, ensure_ascii=False) for p in players))
        f.write("\n]}\n")
    with open(os.path.join(ROOT, "data", "logos.json"), "w") as f:
        json.dump({r[0]["t"]: r[2] for r in res}, f)
    print(len(players), "players,", sum(p["star"] for p in players), "stars", file=sys.stderr)


if __name__ == "__main__":
    main()
