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
select s.*,a.deathtime,a.dischtime,h.hadm_id is not null as curr,
exists(select 1 from hf p where p.subject_id=s.subject_id and p.dischtime<s.intime and p.hadm_id<>s.hadm_id) as prior_hf,
intime+interval 12 hour as lm from s join admissions a using(subject_id,hadm_id) left join hf h using(subject_id,hadm_id)
where anchor_age+year(intime)-anchor_year>=18""")
for cond in ['true','curr or prior_hf','rn=1','rn=1 and curr','rn=1 and prior_hf','rn=1 and (curr or prior_hf)']:
    print(cond,q('select count(distinct subject_id),count(distinct hadm_id),count(*) from base where '+cond).fetchone())
q("""create temp table b as select * from base where rn=1 and (curr or prior_hf) and outtime>lm and dischtime>lm and (deathtime is null or deathtime>lm)""")
print('12h alive ICU, prior HF, hospital deaths',q('select count(*),sum(prior_hf),count(deathtime) from b').fetchone())
print(q("select itemid,label from d_items where linksto='procedureevents' and regexp_matches(lower(label),'dialysis|cvvh|crrt|scuf|sled')").fetchall(),flush=True)
q("""create temp table k as select stay_id,min(starttime) kt from procedureevents where itemid in (225441,225802,225803,225805,225809,225955) group by stay_id""")
print('KRT by 12h, first recorded 12-36h',q("select countif(kt<=lm),countif(kt>lm and kt<=least(outtime,lm+interval 24 hour)) from b left join k using(stay_id)").fetchone(),flush=True)
path=root/'hosp/labevents.csv/labevents.csv'
if not path.is_file(): path=root/'hosp/labevents.csv.gz'
c.fetchall();c.read_csv(str(path),all_varchar=True).create_view('labs')
q("""create temp table scr as select b.stay_id,lm,t,v from (select subject_id::bigint id,charttime::timestamp t,try_cast(valuenum as double) v from labs where itemid in ('50912','52546') and lower(valueuom)='mg/dl') l join b on id=b.subject_id where v between 0.05 and 30 and t between lm-interval 48 hour and least(outtime,lm+interval 24 hour)""")
q("""
create temp table flags as with s as (select *,min(v) over(partition by stay_id order by t range between interval 48 hour preceding and interval 1 microsecond preceding) ref from scr),
a as (select stay_id, bool_or(t<=lm) pre,bool_or(t>lm) post, bool_or(t<=lm and (v>=ref+0.29999999 or v>=ref*1.5)) early, bool_or(t>lm and (v>=ref+0.29999999 or v>=ref*1.5)) late from s group by stay_id)
select stay_id,pre and post and not coalesce(early,false) and (kt is null or kt>lm) eligible,late from a join b using(stay_id) left join k using(stay_id)""")
print('eligible, rises',q('select count(*),sum(late) from flags where eligible').fetchall(),flush=True)



# Optional ECG index. Patient and timestamp overlap only, not waveform QC.
if len(sys.argv)>2:
    c.read_csv(sys.argv[2],delimiter=',',header=True,all_varchar=True).create_view('ecg')
    q("""create temp table e as select subject_id::bigint subject_id,study_id,cast(ecg_time as timestamp) et from ecg""")
    assert not q("select count(*)-count(distinct study_id) from e").fetchone()[0], 'Check duplicate or null study IDs'
    for hours in (2,6,12,24):
        print('hours,prior_hf,risk_set,matched,multiple',hours,q("""
        with x as (select *,intime+? * interval 1 hour cutoff from base where rn=1 and (prior_hf or curr)),
        n as (select x.subject_id,prior_hf,count(study_id) k from x left join e on e.subject_id=x.subject_id and et between intime and cutoff
        where outtime>cutoff and dischtime>cutoff and (deathtime is null or deathtime>cutoff) group by 1,2)
        select prior_hf,count(*),countif(k>0),countif(k>1) from n group by 1 order by 1""",[hours]).fetchall())


    print('index',q('select count(*),count(distinct subject_id),countif(et is null) from e').fetchall(),flush=True)
    if len(sys.argv)>3:
        c.read_csv(sys.argv[3],all_varchar=True).create_view('mm')
        q("""create temp table m as select study_id,subject_id::bigint subject_id,ecg_time::timestamp et,try_cast(rr_interval as double)>0 and try_cast(qrs_end as double)>try_cast(qrs_onset as double) and try_cast(qrs_onset as double)>=0 ok from mm""")
        print('measurements',q('select count(*),count(distinct study_id) from m').fetchall())
        print('ID joins, patient conflicts, clock conflicts',q('select count(*),countif(e.subject_id<>m.subject_id),countif(e.et<>m.et) from e join m using(study_id)').fetchall())
        print('index only, measurement only',q('select countif(m.study_id is null),countif(e.study_id is null) from e full join m using(subject_id,study_id,et)').fetchall())
        print('prior,patients,matched,multi,records,has_measure,eligible,rises,eligible_measure,rises_measure,aligned,eligible_aligned,rises_aligned',q("""
        with n as (select b.stay_id,prior_hf,count(e.study_id) num,bool_or(ok) meas,count(m.study_id)>0 aligned from b left join e on b.subject_id=e.subject_id and e.et between intime and lm left join m on e.study_id=m.study_id and e.subject_id=m.subject_id and e.et=m.et group by 1,2)
        select prior_hf,count(*),countif(num>0),countif(num>1),sum(num),countif(meas),countif(num>0 and eligible),countif(num>0 and eligible and late),countif(meas and eligible),countif(meas and eligible and late),countif(aligned),countif(aligned and eligible),countif(aligned and eligible and late) from n left join flags using(stay_id) group by 1""").fetchall())
