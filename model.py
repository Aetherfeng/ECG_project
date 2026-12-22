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
assert df.subject_id.is_unique and df.y.notna().all()
ec=list(df.columns[-9:])
for k in ec:
 x=pd.to_numeric(df[k],errors='coerce')
 df[k]=x.where(x.between(*((-180,360) if 'axis' in k else (0,3000))))
for name,u,v in [('qrs','qrs_end','qrs_onset'),('qt','t_end','qrs_onset'),('pr','qrs_onset','p_onset')]:
 df[name]=(df[u]-df[v]).where((df[u]-df[v]).between(1,1000))
 ec.append(name)
clinical=[k for k in df.columns[3:] if k not in ec and df[k].notna().any()]
y=df.y.to_numpy()
res=df[['subject_id','study_id','y']].copy()
folds=list(StratifiedKFold(5,shuffle=True,random_state=20261222).split(df,y))
print('n events features',len(df),sum(y),len(clinical),len(ec),'all ECG missing',df[ec].isna().all(axis=1).sum())
groups=[('clinical',clinical),('ecg',ec),('both',clinical+ec)]
if '--founder' in sys.argv:
    z=np.load('founder.npz',allow_pickle=False)
    zz=pd.DataFrame(z['embedding'],index=z['study_id'].astype(str)).add_prefix('emb_')
    assert zz.index.is_unique and set(df.study_id.astype(str))<=set(zz.index)
    df=df.join(zz,on='study_id',validate='one_to_one')
    groups.extend([('foundation',list(zz)),('fusion',clinical+list(zz)),('full',clinical+ec+list(zz))])
for name,cols in groups:
 p=np.zeros(len(df))
 for j,(tr,va) in enumerate(folds):
    res.loc[va,'fold']=j
    m=XGBClassifier(n_estimators=100,max_depth=3,learning_rate=.04,min_child_weight=8,random_state=10,n_jobs=4)
    m.fit(df[cols].iloc[tr],y[tr])
    p[va]=m.predict_proba(df[cols].iloc[va])[:,1]
 res[name]=p
 print(name,roc_auc_score(y,p),average_precision_score(y,p),brier_score_loss(y,p),flush=True)
res.to_csv('founder_oof.csv' if '--founder' in sys.argv else 'sensitivity.csv' if '--sensitivity' in sys.argv else 'oof.csv',index=False)
rng=np.random.default_rng(17)
diff=[]
for _ in range(1000):
 ix=rng.integers(len(y),size=len(y))
 diff.append([fn(y[ix],res.both.values[ix])-fn(y[ix],res.clinical.values[ix]) for fn in (roc_auc_score,average_precision_score)])
print('paired fixed OOF intervals',np.percentile(diff,[2.5,97.5],axis=0))


