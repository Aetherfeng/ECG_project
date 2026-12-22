from pathlib import Path
import pandas as pd,numpy as np,sys,zipfile,re,ast
out=Path(sys.argv[1]);out.mkdir(exist_ok=True)
log=Path('windows.log').read_text(encoding='utf8')
rows=[ast.literal_eval(l.split('[',1)[1].split(']')[0]) for l in log.splitlines() if l.startswith('window,base')]
assert len(rows)==4
cnt=pd.DataFrame(rows,columns='hour base ecg hospital_death prior_krt new_krt24 prior_mv new_mv24'.split())
s=pd.read_csv('sizes.csv').query("set=='all'")
cnt.merge(s,on='hour').to_csv(out/'cohort.csv',index=False)
for f in ['window_means','window_repeats']:
 pd.read_csv(f+'.csv').query("set=='all'").to_csv(out/(f+'.csv'),index=False)
for f in ['paired.csv','repeats.csv','tuning.csv','versions.txt','summary.csv']:
 (out/f).write_bytes((Path('..')/f).read_bytes())
(out/'tda.csv').write_bytes(Path('tda.csv').read_bytes())
print(pd.read_csv('tda.csv').groupby('model').mean())
if Path('complete_means.csv').exists():
 for f in ['complete_sizes.csv','complete_means.csv','complete_repeats.csv']:(out/f).write_bytes(Path(f).read_bytes())
 exec('def boot('+Path(__file__).with_name('consistency.py').read_text().split('def boot(')[1].split('cache={}')[0])
 rows=[]
 for h in [2,6,12,24]:
    gs=[pd.read_csv(f'private_complete_{h}_{i}.csv').sort_values('subject') for i in range(5)]
    assert all(g.subject.is_unique and g[['subject','y']].equals(gs[0][['subject','y']]) for g in gs)
    y=gs[0].y.values
    a=pd.read_csv('complete_repeats.csv').query("hour==@h and group=='overall'")
    ref=boot(y,[g.clinical.values for g in gs])
    for name in ['traditional','founder']:
        x=boot(y,[g[name].values for g in gs])-ref
        for j,m in enumerate(['auc','ap','brier']):
            rows.append([h,name,m,a[a.model==name][m].mean()-a[a.model=='clinical'][m].mean(),*np.percentile(x[:,j],[2.5,97.5])])
 pd.DataFrame(rows,columns=['hour','model','metric','delta','lo','hi']).to_csv(out/'window_paired.csv',index=False)
with zipfile.ZipFile(out.parent/'HF-ECG-audit-windows.zip','w',zipfile.ZIP_DEFLATED) as z:
 for f in out.iterdir():z.write(f,f.name)
