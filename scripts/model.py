"""Shared logic for the Pick6 board: features, projection model, chance."""
import pandas as pd, numpy as np, re, warnings
warnings.filterwarnings('ignore')
from scipy.stats import nbinom
STATS={'PTS':['points'],'REB':['rebounds'],'AST':['assists'],'PRA':['points','rebounds','assists'],'3PM':['three_point_field_goals_made'],
 'PR':['points','rebounds'],'PA':['points','assists'],'RA':['rebounds','assists'],'STL':['steals'],'BLK':['blocks']}
def inches(h):
    if isinstance(h,str):
        m=re.match(r"\D*(\d+)\D+(\d+)",h)
        return int(m[1])*12+int(m[2]) if m else np.nan
    return float(h) if h==h else np.nan
def load(years):
    p=pd.concat([pd.read_csv(f'p{y}.csv',low_memory=False) for y in years])
    # keep real NBA teams only (drops All-Star squads)
    n=p.groupby(['season','team_id']).game_id.nunique(); ok=set(n[n>10].reset_index().team_id); p=p[p.team_id.isin(ok)&p.opponent_team_id.isin(ok)]
    p['game_date']=pd.to_datetime(p.game_date); p=p[p.minutes>0].copy()
    for k,c in STATS.items(): p[k]=p[c].sum(axis=1)
    p['pos']=p.athlete_position_abbreviation.str[-1].replace({'F':'F'}).where(lambda s:s.isin(['G','F','C']),'F')
    h=pd.concat([pd.read_csv(f'r{y}.csv',low_memory=False) for y in years]).drop_duplicates('athlete_id',keep='last')
    p['ht']=p.athlete_id.map(dict(zip(h.athlete_id,h.height.map(inches))))
    return p.sort_values(['game_date','game_id','athlete_id']).reset_index(drop=True)
FAST,SLOW=6,35
def features(p):
    """Everything here uses only games before the one being predicted."""
    g=p.groupby('athlete_id',sort=False)
    ew=lambda c,h:g[c].transform(lambda s:s.shift().ewm(halflife=h).mean())
    p['n']=g.cumcount(); p['mf']=ew('minutes',5); p['ms']=ew('minutes',25); p['emin']=.65*p.mf+.35*p.ms
    td=p[['team_id','game_id','game_date']].drop_duplicates().sort_values('game_date'); td['prev']=td.groupby('team_id').game_date.shift()
    p=p.merge(td[['team_id','game_id','prev']],on=['team_id','game_id'],how='left')
    p['b2b']=((p.game_date-p.prev).dt.days==1).astype(int); p['home']=(p.home_away=='home').astype(int)
    for k in STATS:
        p[k+'_rf']=(ew2(p,k,FAST)+.02)/(ew2(p,'minutes',FAST)+.02); p[k+'_rs']=(ew2(p,k,SLOW)+.02)/(ew2(p,'minutes',SLOW)+.02)
        p[k+'_base']=p.emin*(.35*p[k+'_rf']+.65*p[k+'_rs'])
    return p
def ew2(p,c,h): return p.groupby('athlete_id',sort=False)[c].transform(lambda s:s.shift().ewm(halflife=h).mean())
def opp_factor(p,k,K=40.0):
    """What the opponent has allowed to this position this season vs what those players normally do, pulled toward 1."""
    q=p[p.n>=5].assign(exp=lambda d:d.minutes*(.35*d[k+'_rf']+.65*d[k+'_rs']))
    t=q.groupby(['season','opponent_team_id','pos','game_id','game_date'])[[k,'exp']].sum().reset_index().sort_values('game_date')
    gp=t.groupby(['season','opponent_team_id','pos']); a=gp[k].cumsum()-t[k]; e=gp.exp.cumsum()-t.exp
    lg=t[k].sum()/t.exp.sum(); prior=t.exp.mean()*12
    t['opp']=np.log((a+prior*lg)/(e+prior)/lg)
    return p.merge(t[['season','opponent_team_id','pos','game_id','opp']],on=['season','opponent_team_id','pos','game_id'],how='left').opp.fillna(0).values
def absent(p,lag=False):
    """Usual minutes of rotation teammates who are not playing (15+ min players, last seen within 12 team games)."""
    out={}
    for (s,t),d in p.groupby(['season','team_id']):
        seen={}
        for i,(gid,x) in enumerate(d.groupby('game_id',sort=False)):
            now=set(x.athlete_id) if 'doubt' not in x else set(x.athlete_id[x.doubt!=1]); act=now
            if lag and i: now=prev
            prev=act; out[(t,gid)]=sum(m for a,(m,j) in seen.items() if a not in now and i-j<=12 and m>=15)
            for a,m,em in zip(x.athlete_id,x.minutes,x.emin): seen[a]=(em if em==em else m,i)
    return np.array([out[(t,g)] for t,g in zip(p.team_id,p.game_id)])
def absent_change(p):
    """missing teammate minutes tonight minus what was typically missing in his recent games"""
    p['absd']=(p.absent-ew2(p,'absent',8)).fillna(0).clip(-100,100); return p
def height_gap(p):
    q=p[p.n>=5]; q=q.assign(w=q.ht*q.emin).dropna(subset=['w'])
    t=q.groupby(['game_id','team_id','pos'])[['w','emin']].sum(); t['oh']=t.w/t.emin
    m=p.merge(t.oh.reset_index().rename(columns={'team_id':'opponent_team_id'}),on=['game_id','opponent_team_id','pos'],how='left')
    return (m.ht-m.oh).fillna(0).values
def add_form(p):
    """L10/season averages known before the game."""
    g=p.groupby('athlete_id',sort=False)
    p['mtrend']=np.log((ew2(p,'minutes',2)+3)/(p.emin+3)).fillna(0)   # minutes in his last few games vs his usual
    for k in STATS:
        p[k+'_L10']=g[k].transform(lambda s:s.shift().rolling(10,1).mean()); p[k+'_L20']=g[k].transform(lambda s:s.shift().rolling(20,1).mean()); p[k+'_rm']=(ew2(p,k,14)+.01)/(ew2(p,'minutes',14)+.01); p[k+'_sz']=p.groupby(['athlete_id','season'],sort=False)[k].transform(lambda s:s.shift().expanding().mean()).fillna(p[k+'_L10'])
    return p
def bases(p,k): return np.maximum(np.column_stack([p.mf*p[k+'_rf'],p.ms*p[k+'_rs'],p[k+'_L20'],p.emin*p[k+'_rm']]),.02)
def adj_cols(p,k,extra=()): return np.column_stack([np.ones(len(p)),p[k+'_opp'],p.absd/48,p.home,p.b2b,p.mtrend]+[p[e] for e in extra]).astype(float)
def dev(y,mu): mu=np.maximum(mu,1e-6); return 2*np.mean(np.where(y>0,y*np.log(np.maximum(y,1e-9)/mu),0)-(y-mu))
def fit(p,k,extra=(),it=25):
    """projection = weighted average of his form (weights >=0, sum to 1) x level, matchup, teammates-out, home, rest"""
    y=p[k].values.astype(float); B=bases(p,k); A=adj_cols(p,k,extra); w=np.full(4,.25); c=np.zeros(A.shape[1])
    for _ in range(it):
        b=B@w
        for _ in range(4):
            mu=b*np.exp(A@c); H=A.T@(A*mu[:,None])+np.diag([1e-6]+[1.]*(A.shape[1]-1)); c=c+np.linalg.solve(H,A.T@(y-mu))
        r=(B*np.exp(A@c)[:,None]*(y/mu)[:,None]).sum(0)/(mu.sum()); w=w*np.sqrt(np.maximum(r*0+((B/b[:,None])*y[:,None]).sum(0)/y.sum(),1e-9))**2; w/=w.sum()
    return w,c
def proj(p,k,ac,extra=()): return (bases(p,k)@ac[0])*np.exp(adj_cols(p,k,extra)@ac[1])
def disp(y,mu): return max(1e-3,float(((y-mu)**2-mu).sum()/(mu**2).sum()))
def p_more(line,mu,a): r=1/a; return nbinom.sf(np.floor(line),r,r/(r+mu))
