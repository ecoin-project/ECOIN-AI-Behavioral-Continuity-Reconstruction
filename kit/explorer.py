"""Offline descriptive comparison. No network or persistence."""
import argparse,collections,json,statistics,re
from continuity import turns,read
p=argparse.ArgumentParser()
p.add_argument('--export',nargs='+',default=[])
p.add_argument('--app',nargs='+',default=[])
p.add_argument('--external',nargs='+',default=[])
p.add_argument('--match',default='')
p.add_argument('--model',default='')
p.add_argument('--examples',type=int,default=0)
args=p.parse_args()
groups=collections.defaultdict(list)
seen=set(); skipped=collections.Counter()
def add(source,q,a,m):
    if not isinstance(q,str) or not isinstance(a,str) or not q.strip() or not a.strip():
        skipped['invalid pair']+=1;return
    m=m if isinstance(m,str) and m.strip() else 'UNKNOWN'
    if args.model and args.model!=m or args.match.casefold() not in q.casefold():return
    groups[source,m].append((q,a))
for path in args.export:
    for c in read(path):
        key=c.get('conversation_id') or c.get('id')
        if key and key in seen:skipped['duplicate thread']+=1;continue
        seen.add(key)
        try: items=list(turns(c))
        except (ValueError,KeyError,TypeError,AttributeError):
            skipped['broken']+=1;continue
        if not items:skipped['no text pair']+=1
        for q,a,t,m in items:add('export',q,a,m)
for kind,files in [('app',args.app),('external',args.external)]:
    for path in files:
        with open(path,encoding='utf-8-sig') as f:
            for line in f:
                if not line.strip():continue
                row=json.loads(line)
                add(kind,row.get('question'),row.get('answer'),row.get('model'))
def safe(s):
    return ''.join(c if c.isprintable() else ' ' for c in s)
print('出所 / 表示ラベル / 件数 / 文字数中央値 / 疑問符あり% / 見出しあり% / 箇条書きあり%')
for (src,m),pairs in sorted(groups.items()):
    def rate(pattern):
        return round(100*sum(bool(re.search(pattern,a)) for _,a in pairs)/len(pairs),1)
    print(src,safe(m),len(pairs),statistics.median(len(a) for _,a in pairs),rate('[?？]'),rate(r'(?m)^#{1,6} '),rate(r'(?m)^\s*[-*•] '),sep=' / ')
    for q,a in pairs[:max(0,args.examples)]:print('  Q',safe(q[:100]),'\n  A',safe(a[:180]))
print('除外（履歴は会話単位、JSONLは行単位。フィルター適用前）',dict(skipped))
