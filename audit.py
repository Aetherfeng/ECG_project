"""Read-only P0 screen. Counts only. Current-stay ICD is retrospective."""
import duckdb,sys
from pathlib import Path
root=Path(sys.argv[1])
c=duckdb.connect(config={'threads':6,'memory_limit':'4GB'})
q=c.execute
for t in ('patients','admissions','diagnoses_icd','icustays','procedureevents','d_items'):
    path=root/('icu' if t in ('icustays','procedureevents','d_items') else 'hosp')/(t+'.csv.gz')
    c.read_csv(str(path),sample_size=30000, dtype={'icd_code':'VARCHAR'} if t=='diagnoses_icd' else None).create_view(t)
q("""create temp table hf as select distinct subject_id,hadm_id,dischtime from diagnoses_icd join admissions using(subject_id,hadm_id)
where (icd_version=9 and icd_code like '428%') or (icd_version=10 and icd_code like 'I50%')""")
q("""create temp table base as with s as (select *,row_number() over(partition by subject_id order by intime,stay_id) rn from icustays join patients using(subject_id))
select s.*,a.admittime,a.edregtime,a.deathtime,a.dischtime,h.hadm_id is not null as curr,
exists(select 1 from hf p where p.subject_id=s.subject_id and p.dischtime<s.intime and p.hadm_id<>s.hadm_id) as prior_hf,
intime+interval 12 hour as lm from s join admissions a using(subject_id,hadm_id) left join hf h using(subject_id,hadm_id)
where anchor_age+year(intime)-anchor_year>=18""")
for cond in ['true','curr or prior_hf','rn=1','rn=1 and curr','rn=1 and prior_hf','rn=1 and (curr or prior_hf)']:
    print(cond,q('select count(distinct subject_id),count(distinct hadm_id),count(*) from base where '+cond).fetchone())
q("""create temp table b as select * from base where rn=1 and (curr or prior_hf) and outtime>lm and dischtime>lm and (deathtime is null or deathtime>lm)""")
print('12h alive ICU, prior HF, hospital deaths',q('select count(*),sum(prior_hf),count(deathtime) from b').fetchone())
q("copy b to 'b.parquet'")
for t in ['d_items','procedureevents','outputevents','chartevents']:
    if t in ['outputevents','chartevents']:
        c.read_csv(str(root/'icu'/(t+'.csv.gz')),all_varchar=True).create_view(t)
    if t=='d_items':
        print(q("select itemid,label from d_items where itemid in (226512,224639,225441,225802,225803,225805,225809,225955,226627,227488,227489,226559) or (linksto='outputevents' and regexp_matches(lower(label),'urine|foley|nephrost|void|condom|irrigant'))").fetchall(),flush=True)
        continue
    cond={'procedureevents':'225441,225802,225803,225805,225809,225955','outputevents':'226559,226560,226561,226584,226563,226564,226565,226567,226557,226558,227488,227489','chartevents':'226512,224639,220045,220052,220210,220277,220181,225126,224144,224145,224146,224149,224150,224151,224152,224153,224154'}[t]
    q(f"copy (select x.* from {t} x semi join b on x.stay_id=b.stay_id where x.itemid in ({cond})) to '{t}.parquet'")
    print(t,flush=True)
