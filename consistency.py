import pandas as pd,numpy as np,duckdb,hashlib
from sklearn.metrics import roc_auc_score,average_precision_score,brier_score_loss
from sklearn.model_selection import StratifiedKFold
from pathlib import Path
o=pd.read_csv('founder_oof.csv',float_precision='round_trip').sort_values('subject_id')
p=pd.read_csv('repeated_private.csv',float_precision='round_trip').sort_values(['repeat','subject_id'])
s=pd.read_csv('repeats.csv',float_precision='round_trip').set_index(['repeat','model'])
z=np.load('founder.npz')
el=duckdb.sql("select subject_id, study_id,late from 'eligible.parquet' order by 1").df()
el=el[el.study_id.astype(str).isin(z['study_id'])]
assert np.array_equal(el.astype(int).values,o[['subject_id','study_id','y']].values)
assert o.subject_id.is_unique and len(o)==1103 and len(p)==5515
y=o.y.to_numpy()
def score(y,x):return np.array([roc_auc_score(y,x),average_precision_score(y,x),brier_score_loss(y,x)])
for i,g in p.groupby('repeat'):
 assert np.array_equal(g[['subject_id','y']],o[['subject_id','y']])
 for k,(_,v) in enumerate(StratifiedKFold(5,shuffle=True,random_state=20261222+i).split(g,y)):assert (g.iloc[v].fold==k).all()
 for m in g.columns[4:]:
    if not np.allclose(score(y,g[m]),s.loc[i,m].values.astype(float),atol=1e-7,rtol=0): print(i,m,score(y,g[m]),s.loc[i,m].values)
    assert np.allclose(score(y,g[m]),s.loc[i,m][['auc','ap','brier']].values.astype(float),atol=1e-7,rtol=0)
 if i==0:
    print('fold changes',sum(g.fold.values!=o.fold.values))
    for a,b in [('clinical','clinical'),('both','traditional'),('fusion','raw'),('foundation','ecg_raw')]:
        print(a,score(y,o[a]),score(y,g[b]),abs(o[a].values-g[b].values).max())
 print(i,score(y,g.clinical)[0],score(y,g.traditional)[0])
print('audit passed',flush=True)
paths=['founder.npz','eligible.parquet','founder_oof.csv','repeated_private.csv','matched.py','../ECG_project/repeated.py','tuning.csv','labs.parquet','chartevents.parquet']
Path('versions.txt').write_text('\n'.join(f'{Path(x).name} {hashlib.sha256(Path(x).read_bytes()).hexdigest()}' for x in paths))
def boot(y,arr,n=2000):
 rng=np.random.default_rng(41)
 out=np.zeros((n,3))
 for x in arr:
    rng=np.random.default_rng(41)
    idx=np.argsort(-x);ends=np.r_[np.flatnonzero(np.diff(x[idx])),len(x)-1]
    for i in range(0,n,100):
        w=rng.integers(0,len(y),size=(100,len(y)))
        w=np.stack([np.bincount(a,minlength=len(y)) for a in w])[:,idx]
        a=np.cumsum(w*y[idx],axis=1)[:,ends];b=np.cumsum(w,axis=1)[:,ends]-a
        da=np.diff(a,axis=1,prepend=0)
        out[i:i+100]+=np.c_[1-(da*(b+np.roll(b,1,axis=1)* (np.arange(len(ends))>0))).sum(1)/(2*a[:,-1]*b[:,-1]),(da*a/np.maximum(a+b,1)).sum(1)/a[:,-1],(w*(x[idx]-y[idx])**2).mean(1)]/len(arr)
 return out
cache={};rows=[]
for m in ['traditional','raw','late','pca128','pca64','pca32','pca16','L1_fusion','L2_fusion','EN_fusion']:
 ref=m.split('_')[0]+'_clinical' if '_' in m else 'clinical'
 for j in [ref,m]:
    if j not in cache:cache[j]=boot(y,p[j].values.reshape(5,-1))
 for k,metric in enumerate(['auc','ap','brier']):
    d=s.xs(m,level=1)[metric]-s.xs(ref,level=1)[metric]
    rows.append([m,ref,metric,d.mean(),*np.percentile((cache[m]-cache[ref])[:,k],[2.5,97.5]),*d])
pd.DataFrame(rows,columns=['model','ref','metric','delta','lo','hi','r1','r2','r3','r4','r5']).to_csv('paired.csv',index=False)




