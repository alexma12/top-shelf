# Top Shelf

An NHL player guessing game built on current league rosters. One HTML file, no framework, no backend.

**Play it:** https://alexma12.github.io/top-shelf/

The site is rebuilt from the NHL's data every Monday by a GitHub Actions workflow (`.github/workflows/pages.yml`), on every push to `main`, and on demand from the Actions tab.

## Modes

- **Classic**: eight guesses to name a mystery player. Each guess shows whether team, conference, division, position, height, age, jersey number and country match, with ↑/↓ arrows for numbers. Team turns yellow if the answer used to play there.
- **Daily**: the same player for everyone each day, picked from the league's Top 100, with a copyable 🟩🟨⬛ result grid.
- **Rush**: name as many players as you can in three minutes.
- **Lineup**: name a team's six leading scorers over the last two seasons.
- **Teammates**: name a current player who has been teammates with both of two given players.

Picture clues: a silhouette, or a face or jersey crop that widens with each wrong guess. Filters narrow the answer pool by Stars / Top 100 / All, conference, division, team, position, age and birth country.

## Run it

The headshots and team logos belong to the NHL, so they aren't in this repo. Generate them (and refresh the rosters) with the build script, then serve the folder:

```bash
python3 -m pip install pillow certifi
python3 build.py
python3 -m http.server 8765
```

Open http://localhost:8765. The page loads its data with `fetch`, so opening `index.html` straight from disk won't work.

## Files

| Path | What it is |
|---|---|
| `index.html` | The whole game: markup, styles and logic |
| `build.py` | Pulls rosters, careers, headshots and logos from the NHL's public stats API (`api-web.nhle.com`) |
| `data/players.json` | Every rostered player (generated; committed so the data is easy to browse) |
| `data/logos.json` | Team logo SVGs (generated, not committed) |
| `img/<TEAM>.webp` | One headshot sprite sheet per team (generated, not committed) |

Re-run `build.py` after trades to refresh everything. Note that a rebuild can change which player a given day's Daily picks.

## Definitions

- **Stars**: each team's top 7 scorers plus its busiest goalie, over the current and previous regular seasons.
- **Top 100**: the league's top 90 scorers plus the 10 busiest goalies over the same span.
- **Teammates**: played for the same team in the same regular season. Only current franchise names are matched, so Arizona Coyotes seasons don't count as Utah.

Fan project, not affiliated with or endorsed by the NHL.
