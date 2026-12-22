import duckdb
q=duckdb.connect().execute
def out(s):print(q(s).fetchall())
q("create view e as from 'ecg.parquet'")
out("""with x as (select *,lag(t) over(partition by subject_id order by t) prev,lead(t) over(partition by subject_id order by t) nxt from e) select countif(mt<prev or mt>nxt),countif(prev is not null or nxt is not null),countif(abs(epoch(t-mt))>31557600) from x where t<>mt""")
out("""select count(*),countif(t=mt),countif(t<=lm and t>=least(admittime,edregtime)),countif(prior_hf),countif(np<2 or early or oliguria),countif(kt<=lm),countif(esrd),countif(late and onset<=lm),countif(not late and lasttest<lm+interval 12 hour),countif(observed and late),countif(retrospective and late) from 'eligible.parquet'""")
out("""with l as (select stay_id,t, min(v) v from 'labs.parquet' where i in(50912,52546) and lower(u)='mg/dl' and v between .05 and 30 group by 1,2),p as (select distinct x.stay_id from l x join l y on x.stay_id=y.stay_id and y.t<x.t and y.t>=x.t-interval 7 day join 'eligible.parquet' a on a.stay_id=x.stay_id where x.t>lm and x.t<=least(dischtime,lm+interval 24 hour,coalesce(deathtime,dischtime)) and (x.v>=1.5*y.v or (x.v-y.v>=0.29999999 and y.t>=x.t-interval 48 hour))) select count(p.stay_id),countif(late<>(p.stay_id is not null)) from 'eligible.parquet' a left join p using(stay_id)""")
out("""select countif(avail<2),countif(avail=0) from (select a.stay_id,countif(av<=lm) avail from 'eligible.parquet' a join 'labs.parquet' l on a.stay_id=l.stay_id where i in (50912,52546) and l.t between lm-interval 7 day and lm group by 1)""")
out("""select count(*),countif(late),countif(onset>outtime),countif(onset>kt) from 'eligible.parquet'""")
