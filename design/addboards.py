import json,sys
p=sys.argv[1]; c=json.load(open(p,encoding='utf8'))
spec=json.loads(sys.argv[2])
for k,v in spec.items():
    c['boards'][k]=v
    if k not in c['order']: c['order'].append(k)
json.dump(c,open(p,'w',encoding='utf8'),ensure_ascii=False)
print(len(c['boards']))
