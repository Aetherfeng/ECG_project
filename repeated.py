import sys,duckdb,numpy as np,pandas as pd
from sklearn.model_selection import StratifiedKFold
from sklearn.metrics import roc_auc_score,average_precision_score,brier_score_loss
from xgboost import XGBClassifier
c=duckdb.connect()
q=c.execute
q("create view a as from 'eligible.parquet'")
features=['anchor_age+year(intime)-anchor_year age0',"(gender='M')::int male",'ckd::int ckd0','dm::int dm0','epoch(lm-admittime)/3600 hosp_hours']
for t in ['labs','chartevents']:
 if t=='labs':
    src="select stay_id,i,t,av,v from 'labs.parquet'"
    codes=[50912,51006,50983,50971,50882,51222,51301,51265,50931,50813,50885,51237,50970,50960,50893,50820,50862]
 else:
    src="select stay_id::bigint stay_id,itemid::int i,charttime::timestamp t,storetime::timestamp av,try_cast(valuenum as double) v from 'chartevents.parquet'"
    codes=[220045,220052,220210,220277,220181,226512,224639]
 expr=[f'arg_max(v,t) filter(i={i}) as x{i}' for i in codes]
 extra=['min(v) filter(i=50912) cr_min','max(v) filter(i=50912) cr_max','countif(i=50912) cr_n'] if t=='labs' else []
 q(f"""create table {t} as select stay_id,{','.join(expr+extra)} from ({src}) s join a using(stay_id) where s.t between greatest(least(admittime,edregtime),lm-interval 24 hour) and lm and s.av<=lm group by 1""".replace('arg_max(v,t)','arg_max(v,s.t)'))
df=q(f"""select subject_id,study_id,late::int y, {','.join(features)},labs.* exclude(stay_id),chartevents.* exclude(stay_id),
rr_interval,p_onset,p_end,qrs_onset,qrs_end,t_end,p_axis,qrs_axis,t_axis from a left join labs using(stay_id) left join chartevents using(stay_id) order by subject_id""").df()
if '--sensitivity' in sys.argv:
    keep=q("select subject_id from a where not coalesce(retrospective,false) and coalesce(curr,false) and dischtime>=lm+interval 24 hour and (deathtime is null or deathtime>lm+interval 24 hour) and lasttest>=lm+interval 12 hour and (kt is null or kt>lm+interval 24 hour)").df()
    df=df.merge(keep,on="subject_id",how="inner")
z=np.load('founder.npz',allow_pickle=False)
df=df[df.study_id.astype(str).isin(z['study_id'].astype(str))].reset_index(drop=True)
print('matched',len(df))
assert df.subject_id.is_unique and df.y.notna().all()
ec=list(df.columns[-9:])
for k in ec:
 x=pd.to_numeric(df[k],errors='coerce')
 df[k]=x.where(x.between(*((-180,360) if 'axis' in k else (0,3000))))
for name,u,v in [('qrs','qrs_end','qrs_onset'),('qt','t_end','qrs_onset'),('pr','qrs_onset','p_onset')]:
 df[name]=(df[u]-df[v]).where((df[u]-df[v]).between(1,1000))
 ec.append(name)
clinical=[k for k in df.columns[3:] if k not in ec]
from sklearn.preprocessing import StandardScaler
from sklearn.impute import SimpleImputer
from sklearn.decomposition import PCA
from sklearn.linear_model import LogisticRegression
from joblib import Parallel, delayed
from threadpoolctl import threadpool_limits
import warnings
from sklearn.exceptions import ConvergenceWarning
warnings.simplefilter("error",ConvergenceWarning)
y=df.y.to_numpy(dtype=int)
C=df[clinical].to_numpy(dtype=float,na_value=np.nan)
Z=pd.DataFrame(z['embedding'],index=z['study_id'].astype(str)).loc[df.study_id.astype(str)].to_numpy(dtype=float)
T=df[ec].to_numpy(dtype=float,na_value=np.nan)
assert Z.shape==(1103,1024) and C.shape==(1103,32) and np.isfinite(Z).all() and y.sum()==244
dims=[16,32,64,128]
def fit(tr,va,outer=False,chosen=None):
    assert not np.intersect1d(tr,va).size
    pred={}
    def scale(x):
        a=StandardScaler().fit(x[tr])
        return a.transform(x)
    cl=scale(SimpleImputer(strategy='median',keep_empty_features=True).fit(C[tr]).transform(C))
    zz=scale(Z)
    pca=PCA(128,svd_solver='randomized',random_state=42).fit(zz[tr])
    pc=scale(pca.transform(zz))
    def tree(key,x):
        m=XGBClassifier(n_estimators=100,max_depth=3,learning_rate=.04,min_child_weight=8,random_state=10,n_jobs=1)
        pred[key]=m.fit(x[tr],y[tr]).predict_proba(x[va])[:,1]
    tree('clinical',C)
    if outer:
        tree('traditional',np.c_[C,T])
        tree('raw',np.c_[C,Z])
        tree('ecg_raw',Z)
        for d in dims: tree('pca'+str(d),np.c_[C,pc[:,:d]])
    def logistic(group,x,ratio,dim=0):
        for reg in [.003,.03,.3]:
            key=(group,dim,reg)
            if chosen is not None and key not in chosen: continue
            m=LogisticRegression(C=reg,l1_ratio=ratio,solver='saga' if ratio==.5 else 'liblinear',tol=.001,max_iter=3000,random_state=10)
            pred[key]=m.fit(x[tr],y[tr]).predict_proba(x[va])[:,1]
    for name,ratio in [('L1',1),('L2',0),('EN',.5)]:
        logistic(name+'_clinical',cl,ratio)
        logistic(name+'_fusion',np.c_[cl,zz],ratio)
        logistic(name+'_ecg',zz,ratio)
    for d in dims: logistic('pc_ecg',pc[:,:d],0,d)
    return pred,[sum(pca.explained_variance_ratio_[:d]) for d in dims]
def fold(r,k,tr,va):
    with threadpool_limits(1):
        inner={}
        for a,b in StratifiedKFold(3,shuffle=True,random_state=300+r*5+k).split(tr,y[tr]):
            pp,_=fit(tr[a],tr[b])
            for name,v in pp.items():inner.setdefault(name,np.full(len(tr),np.nan))[b]=v
        assert all(np.isfinite(v).all() for v in inner.values())
        loss=lambda p:np.mean((p-y[tr])**2)
        groups=sorted(set(key[0] for key in inner if isinstance(key,tuple)))
        pick={g:min((key for key in inner if key[0]==g),key=lambda key:loss(inner[key])) for g in groups}
        a=inner['clinical']; delta=inner[pick['pc_ecg']]-a
        w=float(np.clip(np.dot(y[tr]-a,delta)/max(delta@delta,1e-12),0,1))
        pp,var=fit(tr,va,True,set(pick.values()))
        out={name:v for name,v in pp.items() if isinstance(name,str)}
        out.update({g:pp[key] for g,key in pick.items()})
        out['late']=(1-w)*out['clinical']+w*out['pc_ecg']
        print('done',r,k,round(w,4),flush=True)
        return r,k,va,out,dict(repeat=r,fold=k,weight=w,dim=pick['pc_ecg'][1],**{g:key[2] for g,key in pick.items()},**{'var'+str(d):v for d,v in zip(dims,var)})
jobs=[(r,k,tr,va) for r in range(5) for k,(tr,va) in enumerate(StratifiedKFold(5,shuffle=True,random_state=20261222+r).split(C,y))]
out=Parallel(n_jobs=6,prefer='threads')(delayed(fold)(*j) for j in jobs)
pred=[];params=[]
for r,k,va,pp,par in out:
    pred.append(pd.DataFrame(dict(repeat=r,fold=k,subject_id=df.subject_id.values[va],y=y[va],**pp)))
    params.append(par)
p=pd.concat(pred,ignore_index=True)
assert not p.duplicated(['repeat','subject_id']).any() and len(p)==5515 and not p.isna().any().any()
p.to_csv('repeated_private.csv',index=False)
pd.DataFrame(params).to_csv('tuning.csv',index=False)
def scores(g):
    return pd.DataFrame([(m,roc_auc_score(g.y,g[m]),average_precision_score(g.y,g[m]),brier_score_loss(g.y,g[m])) for m in p.columns[4:]],columns=['model','auc','ap','brier'])
for keys,fn in [(['repeat'],'repeats'),(['repeat','fold'],'folds')]:
    a=pd.concat([scores(g).assign(**dict(zip(keys,idx))) for idx,g in p.groupby(keys)])
    a.to_csv(fn+'.csv',index=False)
    if fn=='repeats':print(a.groupby('model')[['auc','ap','brier']].mean().round(5))

