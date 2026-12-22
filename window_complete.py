"""Run in windows/. Fixed, common patient folds across landmarks. No tuning."""
from pathlib import Path
import hashlib,sys,numpy as np,pandas as pd,duckdb
from xgboost import XGBClassifier
from sklearn.metrics import roc_auc_score,average_precision_score,brier_score_loss
source_code=Path(__file__).with_name('repeated.py').read_text().split("if '--sensitivity'")[0]
prep=Path(__file__).with_name('repeated.py').read_text().split('ec=list(df.columns[-9:])')[1].split('Z=pd.DataFrame')[0]
z=np.load('../founder.npz')
zz=pd.DataFrame(z['embedding'],index=z['study_id'].astype(str))
extra=np.load('founder.npz')
zz=pd.concat([zz,pd.DataFrame(extra['embedding'],index=extra['study_id'].astype(str))])
assert zz.index.is_unique and np.isfinite(zz.values).all()
metrics=[];counts=[];miss=[]
def vals(y,p):return [roc_auc_score(y,p),average_precision_score(y,p),brier_score_loss(y,p)]
for h in (2,6,12,24):
 exec(source_code.replace('eligible.parquet',f'eligible{h}.parquet'))
 ec=list(df.columns[-9:])
 exec(prep)
 T=df[ec].to_numpy(dtype=float,na_value=np.nan)
 assert C.shape[1]==32 and df.subject_id.is_unique and df.study_id.is_unique
 low=df[['x51006','x50983','x50971','x50882','x51222','x51301','x51265','x50931','x50813','x50885']].isna().sum(axis=1).values>=3
 ids=df.study_id.astype(str)
 found=ids.isin(zz.index).values
 miss.append(q("select study_id,path from a").df().loc[lambda v:~v.study_id.astype(str).isin(zz.index)])
 Z=zz.reindex(ids).values
 splits=np.array([[int.from_bytes(hashlib.sha256(f'hfecg-{s}-{i}'.encode()).digest()[:4],'big')%5 for i in df.subject_id] for s in range(5)])
 for tag,keep in [('complete',found)]:
    n=keep.sum()
    counts.append([h,tag,n,y[keep].sum(),low[keep].sum(),y[keep & low].sum()])
    if n<100 or y[keep].sum()<20:continue
    models={'clinical':C,'traditional':np.c_[C,T]}
    if tag=='complete':models['founder']=np.c_[C,Z]
    for r,f in enumerate(splits):
        preds={}
        for name,x in models.items():
            pred=np.full(len(y),np.nan)
            for k in range(5):
                tr=keep&(f!=k);te=keep&(f==k)
                m=XGBClassifier(n_estimators=100,max_depth=3,learning_rate=.04,min_child_weight=8,random_state=10,n_jobs=4)
                pred[te]=m.fit(x[tr],y[tr]).predict_proba(x[te])[:,1]
            assert np.isfinite(pred[keep]).all()
            preds[name]=pred
            for group,mask in [('overall',keep),('sparse',keep & low),('dense',keep & ~low)]:
                if len(np.unique(y[mask]))==2:metrics.append([h,tag,r,name,group,mask.sum(),y[mask].sum(),*vals(y[mask],pred[mask])])
        pd.DataFrame(dict(subject=df.subject_id,study=ids,y=y,low=low,fold=f,**preds))[keep].to_csv(f'private_{tag}_{h}_{r}.csv',index=False)
    print(h,tag,counts[-1],flush=True)
 c.close()
pd.concat(miss).drop_duplicates().to_csv('excluded.csv',index=False)
pd.DataFrame(counts,columns=['hour','set','n','events','sparse','sparse_events']).to_csv('complete_sizes.csv',index=False)
a=pd.DataFrame(metrics,columns=['hour','set','rep','model','group','n','events','auc','ap','brier'])
a.to_csv('complete_repeats.csv',index=False)
a.groupby(['hour','set','group','model'])[['n','events','auc','ap','brier']].mean().to_csv('complete_means.csv')

