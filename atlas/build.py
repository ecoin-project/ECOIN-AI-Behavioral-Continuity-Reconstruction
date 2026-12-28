"""Rebuild the empty coordinate index. Run with a fresh output directory."""
from pathlib import Path
import itertools,json,sqlite3,csv,sys
axes=json.loads(Path(__file__).with_name('axes.json').read_text(encoding='utf8'))
dims=[axes[k] for k in ('stage','concept','trait','metric','condition')]
assert list(map(len,dims))==[10,20,5,10,10]
out=Path(sys.argv[1]);out.mkdir(mode=0o700)
db=sqlite3.connect(out/'atlas.sqlite')
db.execute('create table atlas(id text primary key, stage, concept, trait, metric, condition, status)')
with (out/'coordinates.csv').open('x',encoding='utf8',newline='') as f:
    w=csv.writer(f);w.writerow(['id','stage','concept','trait','metric','condition','status'])
    for i,items in enumerate(itertools.product(*dims),1):
        row=(f'{i:06}',*(x[0] for x in items),'reserved' if items[1][0] in ('C17','C18','C19','C20') else 'unscored')
        db.execute('insert into atlas values(?,?,?,?,?,?,?)',row);w.writerow(row)
db.commit()
with (out/'coordinates.csv').open(encoding='utf8') as f:
    r=csv.reader(f);next(r)
    if not all(tuple(x)==y for x,y in itertools.zip_longest(r,db.execute('select * from atlas order by id'))): raise ValueError('mismatch')
print(db.execute('select status,count(*) from atlas group by status').fetchall())
db.close()
