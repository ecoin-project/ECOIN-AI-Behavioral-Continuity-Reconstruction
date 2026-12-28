from continuity import *
groups={}
for p in sys.argv[1:]:
    for c in read(p):
        try: groups[c['id']]=list(turns(c))
        except (KeyError,ValueError,TypeError): pass
a=sorted([x for x in groups.values() if len(x)>=2],key=lambda x:x[0][2])
k=int(.7*len(a));t=a[k][0][2]
train=[features(x[1]) for g in a[:k] for x in g if x[2]<t]
baseline=[st.median(v) if not i else int(st.mean(v)>.5) for i,v in enumerate(zip(*train))]
print('eligible,training,test',len(a),k,len(a)-k)
print('labels',Counter(x[1][3] for x in a[k:]))
for mode in ['global','previous']:
    losses=[]
    for g in a[k:]:
        pred=baseline if mode=='global' else features(g[0][1])
        losses.append([abs(x-y) for x,y in zip(pred,features(g[1][1]))])
    print(mode,[round(st.mean(v),4) for v in zip(*losses)])
