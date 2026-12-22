import numpy as np,pandas as pd
from pathlib import Path
from sklearn.metrics import roc_auc_score,average_precision_score,brier_score_loss
exec('def boot('+Path(__file__).with_name('consistency.py').read_text().split('def boot(')[1].split('cache={}')[0])
p=pd.read_csv('../repeated_private.csv').sort_values(['repeat','subject_id'])
y=p.y.values[:1103]
a=p.traditional.values.reshape(5,-1)
ix=np.random.default_rng(41).integers(0,len(y),size=(100,len(y)))
z=boot(y,a,100)
for i in range(5):
 v=ix[i]
 t=np.mean([[fn(y[v],x[v]) for fn in (roc_auc_score,average_precision_score,brier_score_loss)] for x in a],axis=0)
 assert np.allclose(t,z[i],rtol=0,atol=1e-10)
print('paired bootstrap check passed')
