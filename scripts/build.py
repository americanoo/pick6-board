"""python3 build.py YYYY-MM-DD writes data.json. Run it through update.py, which fetches the files it reads."""
import sys,json,unicodedata
from model import *
day=sys.argv[1]; D=pd.Timestamp(day); Y=D.year+(D.month>=8)
norm=lambda s:''.join(c for c in unicodedata.normalize('NFKD',str(s)) if c.isalpha()).lower()
inj=json.load(open('injuries.json')); out={norm(x) for x in inj['out']}; ques={norm(k):v for k,v in inj['question'].items()}
hist=load((Y-1,Y)); hist=hist[hist.game_date<D]
s=pd.read_csv(f's{Y}.csv',low_memory=False); s=s[s.game_date.astype(str).str[:10]==day]
ros=pd.read_csv(f'r{Y}.csv',low_memory=False); names={norm(x) for x in ros.display_name}
miss=[x for x in inj['out']+list(inj['question']) if norm(x) not in names]
last=hist.groupby('athlete_id').tail(1).set_index('athlete_id'); rows=[]; games=[]; lastg=hist.groupby('team_id').game_date.max()
for _,g in s.sort_values('game_date_time').iterrows():
    games.append({'id':f'{g.away_abbreviation}@{g.home_abbreviation}','tip':g.game_date_time})
    for me,op,ha in((g.home_id,g.away_id,'home'),(g.away_id,g.home_id,'away')):
        for _,r in ros[ros.team_id==me].iterrows():
            if r.athlete_id not in last.index or norm(r.display_name) in out: continue
            rows.append(dict(game_id=g.game_id,season=Y,game_date=D,athlete_id=r.athlete_id,athlete_display_name=r.display_name,team_id=me,opponent_team_id=op,home_away=ha,
              minutes=1.0,pos=last.pos[r.athlete_id],team_abbreviation=r.team_abbreviation,opponent_team_abbreviation=g.away_abbreviation if ha=='home' else g.home_abbreviation,ht=inches(r.height),fut=1,doubt=int(last.team_id[r.athlete_id]==me and last.game_date[r.athlete_id]<lastg[me]),**{k:0 for k in STATS}))
if not rows: sys.exit('no games on '+day+': board left as it was')
p=pd.concat([hist.assign(fut=0),pd.DataFrame(rows)],ignore_index=True).sort_values(['game_date','game_id','athlete_id']).reset_index(drop=True)
p=add_form(features(p)); p['absent']=absent(p); p=absent_change(p); p['ok']=(p.n>=10)&(p.emin>=12)
fu=p.fut==1; now=hist[hist.season==Y]
tg=now.groupby('team_id').game_date.unique()
avgmin=now.groupby('athlete_id').minutes.mean()
def why(f,k,ac):
    """Steps from his season average to the projection: minutes, production per minute, opponent, teammates out, home/rest. They add up to the gap."""
    w,c=ac; avg=f[k+'_sz'].values; mins=avg*(f.emin/f.athlete_id.map(avgmin)).values; form=bases(f,k)@w
    t1=form*np.exp(c[0]+c[3]*f.home.values+c[4]*f.b2b.values); t2=t1*np.exp(c[1]*f[k+'_opp'].values); t3=t2*np.exp(c[2]*f.absd.values/48); t4=t3*np.exp(c[5]*f.mtrend.values)
    return [[round(float(v),2) for v in row] for row in np.column_stack([mins-avg+t4-t3,form-mins,t2-t1,t3-t2,t1-form])]
res={}
for k in STATS:
    p[k+'_opp']=opp_factor(p,k); tr=p[p.ok&~fu]; y=tr[k].values.astype(float); ac=fit(tr,k,it=200); c=ac[1]; mu=proj(tr,k,ac); a=disp(y,mu)
    z=pd.DataFrame({'id':tr.athlete_id,'z':(y-mu)**2/(mu+a*mu**2)}).groupby('id').z.agg(['sum','count'])
    f=p[fu]; m=proj(f,k,ac); q=((f.athlete_id.map(z['sum']).fillna(0)+25)/(f.athlete_id.map(z['count']).fillna(0)+25)).clip(.5,2).values
    res[k]={i:(round(float(mm),2),round(float(max(1e-3,(qq*(mm+a*mm*mm)-mm)/mm**2)),4),round(float((np.exp(c[1]*o)-1)*100),1),round(float((np.exp(c[2]*ab/48)-1)*100),1),round(float((np.exp(c[5]*mt)-1)*100),1),y_) for i,mm,qq,o,ab,mt,y_ in zip(f.athlete_id,m,q,f[k+'_opp'],f.absd,f.mtrend,why(f,k,ac))}
B=['points','rebounds','assists','three_point_field_goals_made','steals','blocks']; P=[]; drop=[]
for _,r in p[fu].iterrows():
    h=now[now.athlete_id==r.athlete_id]; nm=norm(r.athlete_display_name); q=ques.get(nm,'')
    lastd=last.game_date[r.athlete_id]; old=last.team_id[r.athlete_id]!=r.team_id
    recent=sum(d>lastd for d in tg.get(last.team_id[r.athlete_id],[]))
    if len(h)<3 or r.n<10 or r.emin<12 or (recent>4 and not q): drop.append((r.athlete_display_name,len(h),int(recent),round(r.emin,1) if r.emin==r.emin else None)); continue
    note=q or (('missed his team\'s last game' if recent==1 else 'missed his team\'s last %d games'%recent) if recent>=1 else '')
    if old and 'traded' not in note: note='new team'+(', '+note if note else '')
    P.append({'id':int(r.athlete_id),'n':r.athlete_display_name,'t':r.team_abbreviation,'o':r.opponent_team_abbreviation,'h':int(r.home),'p':r.pos,'ht':None if r.ht!=r.ht else int(r.ht),'m':round(r.emin,1),
      'note':note,'q':int(bool(q)),'s':{k:res[k][r.athlete_id] for k in STATS},'g':[[d.strftime('%-m/%-d'),o,int(mi)]+[int(v) for v in vals] for d,o,mi,*vals in zip(h.game_date,h.opponent_team_abbreviation,h.minutes,*[h[c] for c in B])]})
P.sort(key=lambda x:-x['s']['PRA'][0])
outs={t:[x for x in inj['out'] if norm(x) in {norm(n) for n in ros[ros.team_abbreviation==t].display_name}] for t in {x['t'] for x in P}}
meta={'day':day,'through':hist.game_date.max().strftime('%Y-%m-%d'),'injuries':inj['source'],'games':games,'outs':outs}
open('data.json','w').write('{"meta":'+json.dumps(meta)+',\n"players":[\n'+',\n'.join(json.dumps(x,separators=(',',':')) for x in P)+'\n]}')
print('players',len(P),'unmatched injury names',miss); print('left out',drop)
for x in P[:12]: print(x['n'],x['t'],x['m'],x['note'],{k:x['s'][k] for k in('PTS','REB','AST')})
print(outs)
