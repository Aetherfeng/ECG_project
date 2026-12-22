import pandas as pd,numpy as np
x=pd.read_csv('repeats.csv')
p=pd.read_csv('repeated_private.csv')
t=pd.read_csv('tuning.csv')
assert len(t)==25 and p.groupby(['repeat','fold']).size().between(220,221).all()
assert p.groupby('subject_id').y.nunique().max()==1 and p.groupby('repeat').y.sum().eq(244).all()
assert np.allclose(p.late,p.clinical+(p.pc_ecg-p.clinical)*p.merge(t,on=['repeat','fold'],how='left').weight)
rows=[]
for name,g in x.groupby('model'):
 ref=name.split('_')[0]+'_clinical' if name.endswith('_fusion') else 'clinical'
 h=x[x.model==ref].set_index('repeat')
 row=dict(model=name,reference=ref)
 for k in ['auc','ap','brier']:
    v=g.set_index('repeat')[k]
    d=v-h[k]
    row.update({k:v.mean(),k+'_sd':v.std(),k+'_delta':d.mean(),k+'_min_delta':d.min(),k+'_max_delta':d.max(),k+'_wins':(d<0 if k=='brier' else d>0).sum()})
 rows.append(row)
s=pd.DataFrame(rows).round(6)
s.to_csv('summary.csv',index=False)
print(s[['model','auc','ap','brier','auc_delta','auc_wins','ap_wins','brier_wins']].to_string(index=False))
print(t.weight.describe(),(t.weight==0).sum(),t.dim.value_counts(),t.filter(like='var').mean())
print(s[s.model=='late'].to_string(index=False))

