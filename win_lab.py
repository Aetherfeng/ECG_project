import duckdb,sys
from pathlib import Path
root=Path(sys.argv[1])
c=duckdb.connect(config={'threads':5,'memory_limit':'3GB'})
q=c.execute
q("create view b as from 'b.parquet'")
c.read_csv(str(root/'hosp/labevents.csv/labevents.csv'),all_varchar=True).create_view('labs')
q("""copy (select stay_id,itemid::int i,charttime::timestamp t,storetime::timestamp av,try_cast(valuenum as double) v,valueuom u from labs x join b on x.subject_id=b.subject_id where itemid in ('50912','52546','51006','50983','50971','50882','51222','51301','51265','50931','50813','50885','50976','50963','50908','51237','50970','50960','50893','50820','50862') and charttime::timestamp between intime-interval 14 day and intime+interval 48 hour) to 'labs.parquet'""")

