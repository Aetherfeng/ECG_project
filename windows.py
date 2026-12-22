from pathlib import Path
import sys
src=Path(__file__).with_name('labels.py').read_text()
src=src.replace("for t in ['b','ecg','labs',","for t in ['labs',").replace("c.read_csv(str(Path(sys.argv[1])/'hosp/diagnoses",'''q("create view ecg as from '../ecg.parquet'")
q(f"""create view b as select * from (select * replace(intime+interval {h} hour as lm) from 'b.parquet') where outtime>lm and dischtime>lm and (deathtime is null or deathtime>lm)""")
c.read_csv(str(Path(sys.argv[1])/'hosp/diagnoses''')
src=src.replace('where coalesce(statusdescription','where itemid<>225792 and coalesce(statusdescription').replace('hr<=12','hr<=HH').replace('hr>12','hr>HH')
src=src.split('q("copy eligible')[0]
for h in [2,6,12,24]:
 exec(src.replace('HH',str(h)))
 q(f"copy eligible to 'eligible{h}.parquet'")
 show('window,base,ecg,death,earlyKRT,newKRT,earlyMV,newMV',f"""with mv as (select stay_id,min(starttime) vt from procedureevents where itemid=225792 and coalesce(statusdescription,'') not in ('Rewritten','Cancelled') group by 1)
 select {h},count(*),count(study_id),countif(deathtime>lm and deathtime<=dischtime),countif(kt<=lm),countif(kt>lm and kt<=least(outtime,lm+interval 24 hour)),countif(vt<=lm),countif(vt>lm and vt<=least(outtime,lm+interval 24 hour)) from audit left join mv using(stay_id)""")
 show('eligible/positive/cached',"""select count(*),sum(a.late),countif(e.study_id is not null) from eligible a left join '../eligible.parquet' e using(study_id)""")
 c.close()
