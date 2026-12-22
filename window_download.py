import duckdb,sys,csv
from pathlib import Path
sys.path.insert(0,sys.argv[1])
from download_ecg import fetch
c=duckdb.connect()
c.sql("copy (select distinct study_id,path from read_parquet('eligible*.parquet') anti join '../eligible.parquet' using(study_id) order by study_id) to 'extra.csv' (header)")
rows=list(csv.DictReader(open('extra.csv')))
print('additional',len(rows),flush=True)
for i,r in enumerate(rows):
 root=Path('D:/research/database/mimic-iv-ecg').resolve()
 p=r['path']
 assert p.startswith('files/') and p.endswith(r['study_id'])
 n=fetch(root,p+'.hea')
 fetch(root,p+'.dat',n)
 if i%10==0: print(i+1,flush=True)
