# Pick6 board

A phone page for looking up NBA player stats against DraftKings Pick6 lines. Players stay on the left, one stat at a time swipes on the right. Tap a player to move the line and see the chance of More or Less.

## How it updates

GitHub Actions runs `scripts/update.py` four times a day (8:37 am, 12:07, 2:17 and 3:43 pm Pacific in winter; GitHub sometimes starts them late), saves `public/data.json` and publishes `public/` to GitHub Pages. To run it by hand: Actions, Update board, Run workflow. If the injury feed is empty or something fails, the last good board stays up, and the page warns when its numbers are from an earlier day.

## Run it yourself

    pip install -r requirements.txt pytest
    python scripts/update.py
    python -m http.server -d public

## Files

- `public/index.html`: the whole page
- `scripts/update.py`: fetches box scores, rosters, schedule and injuries
- `scripts/model.py`, `scripts/build.py`: the projection and chance math

## What the numbers are

Projection = recent form, adjusted for recent minutes, the opponent, missing teammates, home court and rest. Each player shows how far that is from his season average and why. On 9,105 player games in 2026-27 it beat a last-10 average on all 10 stats, and picks given 55 to 60% hit 56 to 58%. Height was tested and did not help. Against real Pick6 lines it did not win: on three nights in fall 2026 (23 games), picks it gave 55% or more hit 49%, and harder lines it called worth it paid back less than they needed to. Less picks on star scorers ran below their stated chance.

Data: [SportsDataverse](https://github.com/sportsdataverse) and ESPN. Not affiliated with DraftKings or the NBA. No guarantee of results.
