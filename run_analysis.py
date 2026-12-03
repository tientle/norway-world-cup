"""Chronological international football backtest; run from repository root."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from scipy.stats import skellam

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'international_results_2024_2026-07-11.csv'
OUT = ROOT / 'outputs'
OUT.mkdir(exist_ok=True)
df = pd.read_csv(DATA, parse_dates=['date']).sort_values('date').reset_index(drop=True)
assert not df[['date','home_team','away_team','home_score','away_score']].isna().any().any()
assert not df.duplicated(['date','home_team','away_team']).any()
assert (df[['home_score','away_score']] >= 0).all().all()
# Team indexing is only a lookup; no future scores enter estimation.
teams = sorted(set(df.home_team) | set(df.away_team))
ids = {t:i for i,t in enumerate(teams)}
h = df.home_team.map(ids).to_numpy(); a = df.away_team.map(ids).to_numpy()
gh = df.home_score.to_numpy(); ga = df.away_score.to_numpy()
neutral = df.neutral.astype(str).str.lower().eq('true').to_numpy()
friendly = df.tournament.eq('Friendly').to_numpy()
dates = df.date.to_numpy(dtype='datetime64[D]')
y = np.where(gh>ga,0,np.where(gh==ga,1,2))
N = len(teams)

def probabilities(lh,la):
    # Skellam is the exact difference of independent Poisson counts.
    p = np.array([skellam.sf(0,lh,la),skellam.pmf(0,lh,la),skellam.cdf(-1,lh,la)])
    return p / p.sum(axis=0)

def forecast(train, test, config, cutoff, return_rates=False):
    H,A = h[train],a[train]; G,F = gh[train],ga[train]
    kind = config['kind']
    if kind == 'frequency':
        p = (np.bincount(y[train],minlength=3)+1)/(len(train)+3)
        return np.tile(p,(len(test),1))
    w = np.ones(len(train))
    if kind == 'weighted':
        w = 0.5**((cutoff-dates[train]).astype(int)/config['half_life'])
        w *= np.where(friendly[train],config['friendly_weight'],1)
    mu = np.average((G+F)/2,weights=w)
    def counts(x,z): return np.bincount(np.r_[H,A],weights=np.r_[x,z],minlength=N)
    prior = config.get('prior',6)*mu
    # Defense > 1 means more goals conceded, not stronger defense.
    scored = counts(w*G,w*F); allowed = counts(w*F,w*G)
    attack = np.ones(N); defense = np.ones(N)
    # Optional venue adjustment estimated from prior non-neutral matches.
    venue = ~neutral[train]
    ratio = (np.sum(w[venue]*G[venue])+10*mu)/(np.sum(w[venue]*F[venue])+10*mu)
    factor = np.sqrt(ratio) if config.get('venue') else 1.0
    vh = np.where(venue,factor,1); va = 1/vh
    for _ in range(1 if kind=='basic' else 30):
        attack = (scored+prior)/(counts(w*mu*defense[A]*vh,w*mu*defense[H]*va)+prior)
        defense = (allowed+prior)/(counts(w*mu*attack[A]*va,w*mu*attack[H]*vh)+prior)
    if kind=='basic':
        defense = (allowed+prior)/(counts(w*mu,w*mu)+prior)
    f = np.where(neutral[test],1,factor)
    lh = mu*attack[h[test]]*defense[a[test]]*f
    la = mu*attack[a[test]]*defense[h[test]]/f
    if return_rates: return probabilities(lh,la).T, lh, la
    return probabilities(lh,la).T

def backtest(indices,config,fixed_cutoff=None):
    p = np.empty((len(indices),3))
    for day in np.unique(dates[indices]):
        mask = dates[indices]==day
        cutoff = day if fixed_cutoff is None else fixed_cutoff
        train = np.flatnonzero(dates<cutoff)
        p[mask] = forecast(train,indices[mask],config,cutoff)
    assert np.isfinite(p).all() and np.allclose(p.sum(axis=1),1)
    return p

def metrics(indices,p):
    actual = y[indices]; onehot = np.eye(3)[actual]
    return dict(n=len(indices),accuracy=float(np.mean(p.argmax(axis=1)==actual)),
                brier=float(np.mean(np.sum((p-onehot)**2,axis=1))),
                log_loss=float(-np.log(np.clip(p[np.arange(len(actual)),actual],1e-15,1)).mean()))

val = np.flatnonzero(df.date.dt.year.eq(2025)); test = np.flatnonzero(df.date.dt.year.eq(2026))
configs = [dict(name='Historical frequency',kind='frequency'),dict(name='Basic Poisson',kind='basic'),dict(name='Opponent-adjusted Poisson',kind='adjusted')]
for half in [180,365,730]:
    for fw in [.25,.5,1.0]:
        for venue in [False,True]:
            configs.append(dict(name=f'Weighted {half}d / {fw:g} / venue {venue}',kind='weighted',half_life=half,friendly_weight=fw,venue=venue,prior=6))
validation = []
for c in configs:
    validation.append(dict(config=c,**metrics(val,backtest(val,c))))
validation.sort(key=lambda r:r['log_loss'])
selected = min((r for r in validation if r['config']['kind']!='frequency'),key=lambda r:r['log_loss'])['config']
# Only predeclared baselines and the validation-selected model are reported on test.
comparison=[]
for c in configs[:3]+[selected]:
    if any(r['name']==c['name'] for r in comparison): continue
    comparison.append(dict(name=c['name'],**metrics(test,backtest(test,c))))
p = backtest(test,selected)
rows = df.iloc[test].copy(); rows[['p_home','p_draw','p_away']] = p
rows['actual'] = np.array(['Home win','Draw','Away win'])[y[test]]
rows.to_csv(OUT/'test_predictions.csv',index=False)
pd.DataFrame([{**r['config'],**{k:v for k,v in r.items() if k!='config'}} for r in validation]).to_csv(OUT/'validation.csv',index=False)
pd.DataFrame(comparison).to_csv(OUT/'test_metrics.csv',index=False)
calibration=[]
for k,label in enumerate(['Home win','Draw','Away win']):
    for lo in np.arange(0,1,.1):
        mask=(p[:,k]>=lo)&(p[:,k]<(lo+.1) if lo<.89 else p[:,k]<=1)
        if mask.any(): calibration.append(dict(outcome=label,predicted=float(p[mask,k].mean()),observed=float((y[test][mask]==k).mean()),n=int(mask.sum())))
# Separate frozen pre-tournament case study: no World Cup scores used to fit.
cutoff=np.datetime64('2026-06-10')
norway=np.flatnonzero((dates>=cutoff)&((df.home_team=='Norway')|(df.away_team=='Norway'))&df.tournament.eq('FIFA World Cup'))
case=[]
if len(norway):
    npred=backtest(norway,selected,cutoff)
    for i,pr in zip(norway,npred):
        home=df.home_team.iloc[i]=='Norway'; win,draw,loss=pr if home else pr[::-1]
        case.append(dict(date=str(df.date.iloc[i].date()),opponent=df.away_team.iloc[i] if home else df.home_team.iloc[i],win=float(win),draw=float(draw),loss=float(loss),score=f'{gh[i] if home else ga[i]}–{ga[i] if home else gh[i]}'))
summary=dict(counts={str(k):int(v) for k,v in df.date.dt.year.value_counts().items()},teams=N,selected=selected,validation=validation,comparison=comparison,test=metrics(test,p),calibration=calibration,norway=case)
# Rebuild the original interactive lab with the revised model, frozen before kickoff.
context = json.loads((ROOT/'story_context.json').read_text())
scenarios = []
for half in [180,365,730]:
    for fw in [.25,.5,1.0]:
        c = dict(kind='weighted',half_life=half,friendly_weight=fw,venue=True,prior=6)
        probs, lh, la = forecast(np.flatnonzero(dates<cutoff),norway,c,cutoff,return_rates=True)
        games = {}
        for i, pr, xh, xa in zip(norway,probs,lh,la):
            home = df.home_team.iloc[i]=='Norway'
            opponent = df.away_team.iloc[i] if home else df.home_team.iloc[i]
            win, draw, loss = pr if home else pr[::-1]
            games[opponent] = {'Norway win':float(win),'Draw':float(draw),'Opponent win':float(loss),'Norway xGoals*':float(xh if home else xa),'Opponent xGoals*':float(xa if home else xh)}
        scenarios.append(dict(halfLife=half,friendlyWeight=fw,games=games))
summary.update(context,scenarios=scenarios)
(ROOT/'data.json').write_text(json.dumps(summary,indent=2,allow_nan=False))
print(pd.DataFrame(comparison).to_string(index=False)); print('Selected:',selected); print('Norway fixtures:',len(case))
