import numpy as np,pandas as pd
from pathlib import Path
ids=[];z=[]
for sid in pd.read_csv('extra.csv',dtype=str).study_id:
 f=Path('cache')/(sid+'.npz')
 if f.exists():
    ids.append(sid);z.append(np.load(f)['z'])
assert len(ids)==len(set(ids)) and np.isfinite(z).all()
np.savez('interim.npz',study_id=ids,embedding=z)
print(len(ids))
