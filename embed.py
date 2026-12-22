"""Local authorized WFDB tree only. Usage: embed.py upstream checkpoint device root."""
import sys,csv,hashlib
from pathlib import Path
root=Path(sys.argv[4]).resolve()
rows=list(csv.DictReader(open('request.csv')))
paths=[(root/r['path']).resolve() for r in rows]
assert all(root in p.parents for p in paths)
missing=sum(not all(p.with_suffix(s).is_file() for s in ['.hea','.dat']) for p in paths)
if missing: sys.exit(f'Missing {missing} waveform pairs. No imputation.')
import wfdb, torch, numpy as np
from smoke import m,device
from util import filter_bandpass
leads='I II III aVR aVL aVF V1 V2 V3 V4 V5 V6'.split()
Z=[];Y=[]
with torch.inference_mode():
    for p in paths:
        r=wfdb.rdrecord(str(p))
        assert r.fs==500 and r.sig_len==5000 and all(u=='mV' for u in r.units)
        x=r.p_signal[:,[r.sig_name.index(l) for l in leads]].T
        assert np.isfinite(x).all() and x.std()>0
        x=filter_bandpass(x,500)
        a=torch.tensor((x-x.mean())/(x.std()+1e-8),dtype=torch.float32,device=device)
        y,z=m(a.unsqueeze(0))
        assert torch.isfinite(z).all() and torch.isfinite(y).all()
        Z.append(z.cpu().numpy()[0]);Y.append(y.cpu().numpy()[0])
np.savez('founder.npz',study_id=[r['study_id'] for r in rows],embedding=Z,logits=Y,sha256=hashlib.sha256(Path(sys.argv[2]).read_bytes()).hexdigest())
