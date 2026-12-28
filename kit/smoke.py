from continuity import *
from app_bridge import preview
import tempfile
with tempfile.TemporaryDirectory() as tmp:
    p=Path(tmp); d=p/'run'; rows=[]
    for i in range(10):
        m={}
        for k,r,s,parent in [('u','user','架空相談'+str(i),None),('a','assistant','回答'+str(i),'u'),('b','assistant','別枝','u')]:
            m[k]=dict(parent=parent,message=dict(author=dict(role=r),content=dict(content_type='text',parts=[s]),create_time=i))
        rows.append(dict(id=str(i),mapping=m,current_node='a'))
    write(p/'sample.json',rows);build([p/'sample.json'],d)
    assert len(read(d/'bank.json'))==7 and '別枝' not in str(read(d/'bank.json'))
    prepare(d,'demo'); jobs=read(d/'jobs.json')
    assert len(jobs)==9 and '回答' not in str(jobs)
    write(d/'answers.json',{x['token']:'dummy' for x in jobs});blind(d)
    z=read(d/'ratings.json')
    for row in z:
        for x in row['choices']:
            for k in x:
                if x[k] is None:x[k]=3
    (d/'ratings.json').write_text(json.dumps(z),encoding='utf8');score(d)
    body,ids=preview('架空相談','demo',[],[['架空相談','例']],[],['資料'])
    assert ids==[0] and '資料' in body['input'] and not body['store']
    print('PASS')
