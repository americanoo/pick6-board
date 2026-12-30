"""Fetch fresh stats and injuries, then rebuild public/data.json.
   python3 scripts/update.py [YYYY-MM-DD]     (default: today, US Eastern)"""
import datetime as dt, json, pathlib, re, shutil, subprocess, sys, urllib.request
from zoneinfo import ZoneInfo
ROOT = pathlib.Path(__file__).resolve().parent.parent
WORK = ROOT / 'work'
REL = 'https://github.com/sportsdataverse/sportsdataverse-data/releases/download'
INJURIES = 'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries'

def get(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (pick6-board)'})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()

def read_injuries(feed, now):
    """Split ESPN's list into players who are out and players in doubt."""
    out, question = [], {}
    for team in feed['injuries']:
        for x in team.get('injuries', []):
            name = x['athlete']['displayName']
            note = (x.get('shortComment') or '').lower()
            what = ((x.get('details') or {}).get('type') or 'see news').lower()
            if x['status'].lower() == 'out' and 'questionable' not in note:
                out.append(name)
            elif re.search(r'\b(is available|will play|cleared to play)\b', note):
                continue
            else:
                question[name] = what + (', listed probable' if 'probable' in note else '')
    if len(out) + len(question) < 5:
        raise SystemExit('Injury feed looks empty. Stopping so the board is not published without injuries.')
    return {'source': 'ESPN, read ' + now.strftime('%b %-d, %-I:%M %p ET'), 'out': out, 'question': question}

def main():
    now = dt.datetime.now(ZoneInfo('America/New_York'))
    day = sys.argv[1] if len(sys.argv) > 1 else now.strftime('%Y-%m-%d')
    d = dt.date.fromisoformat(day)
    season = d.year + (d.month >= 8)
    WORK.mkdir(exist_ok=True)
    files = {f's{season}.csv': f'espn_nba_schedules/nba_schedule_{season}.csv'}
    for y in (season - 1, season):
        files[f'p{y}.csv'] = f'espn_nba_player_boxscores/player_box_{y}.csv'
        files[f'r{y}.csv'] = f'espn_nba_rosters/rosters_{y}.csv'
    for name, path in files.items():
        (WORK / name).write_bytes(get(f'{REL}/{path}'))
    (WORK / 'injuries.json').write_text(json.dumps(read_injuries(json.loads(get(INJURIES)), now)))
    (WORK / 'data.json').unlink(missing_ok=True)
    run = subprocess.run([sys.executable, str(ROOT / 'scripts/build.py'), day], cwd=WORK, capture_output=True, text=True)
    print(run.stdout[:3000], run.stderr[-3000:])
    if 'no games on' in run.stderr:
        return
    run.check_returncode()
    data = json.loads((WORK / 'data.json').read_text())
    if not data['players']:
        raise SystemExit('No players came out. Keeping the last good board.')
    shutil.copy(WORK / 'data.json', ROOT / 'public/data.json')
    print('updated', data['meta']['day'], len(data['players']), 'players, box scores through', data['meta']['through'])

if __name__ == '__main__':
    main()
