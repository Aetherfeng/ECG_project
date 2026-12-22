"""Run from a private data directory. Never publish individual rows."""
import duckdb,sys
from pathlib import Path
c=duckdb.connect()
q=c.execute
def show(label,s):print(label,q(s).fetchall(),flush=True)
for t in ['b','ecg','labs','chartevents','outputevents','procedureevents']:
    q(f"create view {t} as from '{t}.parquet'")
c.read_csv(str(Path(sys.argv[1])/'hosp/diagnoses_icd.csv.gz'),all_varchar=True).create_view('dx')
c.read_csv(str(Path(sys.argv[1])/'hosp/admissions.csv.gz'),all_varchar=True).create_view('adm')
q("""create table hx as select b.stay_id,
bool_or(a.dischtime::timestamp<b.intime and regexp_matches(icd_code,'^(N186|5856|Z992|V451)')) esrd,
bool_or(a.hadm_id=b.hadm_id and regexp_matches(icd_code,'^(N186|5856|Z992|V451)')) retrospective,
bool_or(a.dischtime::timestamp<b.intime and regexp_matches(icd_code,'^(N18|585)')) ckd,
bool_or(a.dischtime::timestamp<b.intime and regexp_matches(icd_code,'^(E1[01]|250)')) dm
from b join adm a on a.subject_id=b.subject_id join dx using(hadm_id,subject_id) group by 1""".replace("join dx using(hadm_id,subject_id)","join dx on dx.hadm_id=a.hadm_id and dx.subject_id=a.subject_id"))
q("""create table ch as select stay_id::bigint stay_id,itemid::int i,charttime::timestamp t,storetime::timestamp av,try_cast(valuenum as double) v from chartevents""")
q("""create table k as select stay_id,min(t) kt from (select stay_id,starttime t from procedureevents where coalesce(statusdescription,'') not in ('Rewritten','Cancelled') union all select stay_id,t from ch where i in (224144,224153,224154) and v>0) group by 1""")
q("""create table cr as with a as (select stay_id,t,max(v) v from labs where i in (50912,52546) and lower(u)='mg/dl' and v between 0.05 and 30 group by 1,2),
x as (select *,min(v) over(partition by stay_id order by t range between interval 48 hour preceding and interval 1 microsecond preceding) r2,min(v) over(partition by stay_id order by t range between interval 7 day preceding and interval 1 microsecond preceding) r7 from a)
select *,v-r2>=0.29999999 or v>=1.5*r7 rise from x""")
q("""create table renal as select stay_id,
countif(t between lm-interval 7 day and lm) np,countif(t>lm and t<=lm+interval 24 hour) nf,
max(t) filter(t<=lm) lastpre,min(t) filter(t>lm and rise) onset,
bool_or(rise and t between lm-interval 7 day and lm) early,
bool_or(rise and t>lm) late,max(t) lasttest
from cr join b using(stay_id) where t<=least(dischtime,lm+interval 24 hour,coalesce(deathtime,dischtime)) group by 1""")
q("""create table urine as with w as (select stay_id,arg_min(v,t) kg from ch join b using(stay_id) where i in (226512,224639) and v between 25 and 300 and t<=lm and av<=lm group by 1),
h as (select b.stay_id,kg,ceil(epoch(o.charttime::timestamp-intime)/3600) hr,sum(case when o.itemid='227488' then -1 else 1 end*try_cast(o.value as double)) ml from outputevents o join b on o.stay_id=b.stay_id join w on b.stay_id=w.stay_id where o.charttime::timestamp>intime and o.charttime::timestamp<=least(outtime,lm+interval 24 hour) group by 1,2,3),
s as (select *,count(ml) over win n,sum(ml) over win vol from h where ml between 0 and 3000 window win as (partition by stay_id order by hr range between 5 preceding and current row))
select stay_id,bool_or(hr<=12 and n=6) observed,bool_or(hr<=12 and n=6 and vol<3*kg) oliguria,bool_or(hr>12 and n=6 and vol<3*kg) later_u from s group by 1""")
q("""create table picked as select b.stay_id,e.* from b join ecg e on e.subject_id=b.subject_id and t between least(edregtime,admittime) and lm and t=mt qualify row_number() over(partition by stay_id order by t desc,study_id)=1""")
q("""create table audit as select b.*,hx.* exclude(stay_id),renal.* exclude(stay_id),urine.* exclude(stay_id),kt,picked.* exclude(subject_id,stay_id) from b left join hx using(stay_id) left join renal using(stay_id) left join urine using(stay_id) left join k using(stay_id) left join picked using(stay_id)""")
cond='prior_hf'
for rule in ['true','study_id is not null','not coalesce(esrd,false)','kt is null or kt>lm','np>=2 and lastpre>=lm-interval 24 hour','not coalesce(early,false)','not coalesce(oliguria,false)','nf>=1','late or (lasttest>=lm+interval 12 hour and dischtime>=lm+interval 24 hour and (deathtime is null or deathtime>lm+interval 24 hour) and (kt is null or kt>lm+interval 24 hour))']:
 cond+=' and ('+rule+')'
 show(rule,'select count(*),countif(late) from audit where '+cond)
cond += ''' and (select count(distinct l.t) from labs l where l.stay_id=audit.stay_id and l.i in (50912,52546) and lower(l.u)='mg/dl' and l.v between .05 and 30 and l.t between audit.lm-interval 7 day and audit.lm and l.av<=audit.lm)>=2 and exists(select 1 from labs l where l.stay_id=audit.stay_id and l.i in (50912,52546) and lower(l.u)='mg/dl' and l.v between .05 and 30 and l.t between audit.lm-interval 24 hour and audit.lm and l.av<=audit.lm)'''
q('create table eligible as select * from audit where '+cond)
show('urine observed, later oliguria, retrospective ESRD, KRT, current HF, unique',"""select countif(observed),countif(later_u),countif(retrospective),countif(kt<=lm+interval 24 hour),countif(curr),count(distinct subject_id) from eligible""")
show('UO exclusions',"""select countif(observed),countif(oliguria),countif(early),countif(esrd),countif(kt<=lm) from audit where prior_hf and study_id is not null""")
q("copy eligible to 'eligible.parquet'")
q("copy (select study_id,path from eligible) to 'request.csv' (header)")

