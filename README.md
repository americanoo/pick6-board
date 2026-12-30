# Pick6 board

A phone page for looking up NBA player stats against DraftKings Pick6 lines. Players stay on the left, one stat at a time swipes on the right. Tap a player to move the line and see the chance of More or Less.

## How it updates

GitHub Actions runs `scripts/update.py` twice a day (morning and before tip-off, Pacific), saves `public/data.json` and publishes `public/` to GitHub Pages. To run it by hand: Actions, Update board, Run workflow. If the injury feed is empty or something fails, the last good board stays up, and the page warns when its numbers are from an earlier day.

## Run it yourself

    pip install -r requirements.txt pytest
    python scripts/update.py
    python -m http.server -d public

## Files

- `public/index.html`: the whole page
- `scripts/update.py`: fetches box scores, rosters, schedule and injuries
- `scripts/model.py`, `scripts/build.py`: the projection and chance math

## What the numbers are

Projection = recent form, adjusted for the opponent, missing teammates, home court and rest. On 9,105 player games in 2026-27 it beat a last-10 average on all 10 stats, and picks given 55 to 60% hit 56 to 58%. Height was tested and did not help. It has not been tested against DraftKings' own lines, and Less picks on star scorers ran below their stated chance.

Data: [SportsDataverse](https://github.com/sportsdataverse) and ESPN. Not affiliated with DraftKings or the NBA. No guarantee of results.
