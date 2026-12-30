import datetime as dt, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / 'scripts'))
import pytest
from update import read_injuries
def p(n, s, c='', t='Knee'): return {'athlete': {'displayName': n}, 'status': s, 'shortComment': c, 'details': {'type': t}}
NOW = dt.datetime(2026, 12, 30, 12)
def test_split():
    r = read_injuries({'injuries': [{'injuries': [p('A', 'Out', 'ruled out Tuesday'), p('B', 'Out', 'Questionable for Wednesday'), p('C', 'Day-To-Day', 'listed as probable', 'Calf'), p('D', 'Day-To-Day', 'D is available Wednesday'), {'athlete': {'displayName': 'E'}, 'status': 'Out'}, p('F', 'Out')]}, {'displayName': 'no list'}]}, NOW)
    assert r['out'] == ['A', 'E', 'F']
    assert r['question'] == {'B': 'knee', 'C': 'calf, listed probable'}
def test_empty_feed_stops():
    with pytest.raises(SystemExit): read_injuries({'injuries': []}, NOW)
