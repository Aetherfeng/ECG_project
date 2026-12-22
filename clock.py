import duckdb,sys
from pathlib import Path
root=Path(sys.argv[1])
c=duckdb.connect()
q=c.execute
for t,n in [('r','record_list'),('m','machine_measurements'),('a','mimic3.1/hosp/admissions.csv.gz')]:
    c.read_csv(str(root/(n+'.csv' if t!='a' else n)),all_varchar=True).create_view(t)
q("""copy (select r.subject_id::bigint subject_id,r.study_id,r.path,r.ecg_time::timestamp t,m.ecg_time::timestamp mt,m.cart_id,rr_interval,p_onset,p_end,qrs_onset,qrs_end,t_end,p_axis,qrs_axis,t_axis from r join m using(subject_id,study_id)) to 'ecg.parquet'""")
q("create view e as from 'ecg.parquet'")
def show(s):print(q(s).fetchall(),flush=True)
show("select count(*),count(distinct subject_id),count(distinct cart_id),min(t),max(t),min(mt),max(mt),countif(epoch(t-mt)%86400=0),countif(epoch(t-mt)%3600=0) from e where t<>mt")
show("select count(*),countif(n=1),countif(n=d),countif(delta=1) from (select subject_id,count(*) n,countif(t<>mt) d,count(distinct epoch(t-mt)) delta from e group by 1 having d>0)")
show("select countif(x),countif(y),countif(x and y),count(*) from (select study_id,bool_or(t between coalesce(edregtime::timestamp,admittime::timestamp) and dischtime::timestamp) x,bool_or(mt between coalesce(edregtime::timestamp,admittime::timestamp) and dischtime::timestamp) y from e left join a on e.subject_id=a.subject_id::bigint where t<>mt group by 1)")
show("select countif(other.t is not null),countif(other.subject_id=e.subject_id) from e asof left join e other on e.subject_id=other.subject_id and e.mt>=other.t where e.t<>e.mt and e.mt=other.t")
show("select countif(t<>mt),countif(year(t)<2100),countif(year(mt)<2100),countif(t::time=mt::time) from e where t<>mt")
q("create table z as select b.*,e.* exclude(subject_id) from 'b.parquet' b join e using(subject_id) where t=mt and t<=lm")
for win in ['intime', "intime-interval 24 hour",'admittime','least(edregtime,admittime)',"timestamp '1900-01-01'"]:
 print(win);show(f"select prior_hf,count(distinct stay_id),count(*) from z where t>={win} group by 1")
