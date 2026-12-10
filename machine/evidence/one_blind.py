"""Blind test of Admin's One rule (10 Dec 2026, R19): on the same unseen days, the call furthest above an ordinary match vs the call most likely to win, both at 1.50+."""
import pickle, numpy as np, sys
sys.path.insert(0,'/home/claude/pick-engine')
from machine.evidence import winscale_blind as W
from machine import labels as LB
from machine.blackbox.live import MARGIN_FAIR
parts=[pickle.load(open(x,'rb')) for x in ('/tmp/socratic.pkl','/tmp/socratic_b.pkl')]
ids=parts[0]['ids']; cat=W.catalog(ids)
allowed=np.array([LB.allowed(e['market'],e['selection']) for e in cat])
D=pickle.load(open('/tmp/bb_feed_ctx.pkl','rb')); fr=D['frame']; when=fr['date'].to_numpy('datetime64[D]')
lg=fr['league'].to_numpy()
won,push,known=W.outcomes(fr,cat)
TOP={'E0','SP1','I1','D1','F1','N1','P1','B1','T1','E1','SC0'}
res={}
for f in [f for r in parts for f in r['folds']]:
    start=np.datetime64(f['from']); before=np.where(D['scored']&(when<start))[0]; kb=known[before]
    pb=(push[before]&kb).sum(0)/np.maximum(kb.sum(0),1)
    t=f['test']; Pc,G=f['full'][0].astype(np.float32),f['full'][1]
    pp=W.grid_push(cat,G); pp=np.where(np.isnan(pp),pb[None,:],pp)
    Pw=Pc*(1-pp); nw=f['normal']*(1-pb); price=MARGIN_FAIR/np.maximum(Pc,1e-6)
    ok=known[t]&allowed[None,:]&(price>=1.50)&(Pw>=0.5)
    days={}
    for k in range(len(t)):
        j=np.where(ok[k])[0]
        if not len(j): continue
        days.setdefault(when[t[k]],[]).append(k)
    rules={'now: furthest above normal':lambda k,j:Pw[k,j]-nw[j],
           'most likely to win':lambda k,j:Pw[k,j],
           'above normal x chance':lambda k,j:(Pw[k,j]-nw[j])*Pw[k,j],
           'above normal, top leagues only':None}
    for name,key in rules.items():
        for d,ks in days.items():
            best=None
            for k in ks:
                if name.endswith('top leagues only') and lg[t[k]] not in TOP: continue
                j=np.where(ok[k])[0]
                s=(Pw[k,j]-nw[j]) if key is None else key(k,j)
                i=np.argmax(s)
                if best is None or s[i]>best[0]: best=(s[i],k,j[i])
            if best:
                _,k,j=best; i=t[k]
                res.setdefault(name,[]).append((won[i,j],push[i,j],price[k,j],Pw[k,j]))
for name,r in res.items():
    a=np.array(r,float); w=a[:,0]; n=len(a)
    print(f"{name:32s} {n} days | won {w.mean():.3f} (+/-{1.96*np.sqrt(w.mean()*(1-w.mean())/n):.3f}) said {a[:,3].mean():.3f} | price {a[:,2].mean():.2f} | return {np.mean(w*a[:,2]+a[:,1])-1:+.3f}")
