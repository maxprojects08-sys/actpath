import re,sys,json
key={}
for l in open(__import__('os').path.join(__import__('os').path.dirname(__file__),'llm_comparison_key_157.md')):
    m=re.match(r'\| (\d+) \| (\w+) \| ([^|]+) \| ([^|]*) \| ([^|]*) \|',l)
    if m:
        n=int(m[1]); key[n]=dict(id=m[2],verdicts={v.strip() for v in m[3].split(' or ')},use=[] if m[4].strip() in('-','') else [u.strip() for u in m[4].split(',')],amb=m[5].strip()=='yes')
def parse(f):
    out={};cur=None
    for l in open(__import__('os').path.join(__import__('os').path.dirname(__file__),f)):
        m=re.match(r'#(\d+)\s*$',l.strip())
        if m: cur=int(m[1]);out[cur]={};continue
        m=re.match(r'(VERDICT|ARTICLES|APPLIES FROM|ROLE):\s*(.*)',l.strip())
        if m and cur: out[cur][m[1]]=m[2]
    return out
def points(art):
    pts=set()
    for seg in re.findall(r'Annex III\s*([^;+]*)',art):
        for a,b in re.findall(r'(?<![\d(])(\d)(?:\(([a-z])\))?',seg.split('(')[0] if False else seg):
            pts.add(f"{a}({b})" if b else a)
    return pts
res={}
for name in sys.argv[1:]:
    a=parse(name+'.txt'); v=u=both=0; un=0; vn=0; wrong=[]
    for n,k in key.items():
        x=a.get(n,{}); ok=x.get('VERDICT','').strip() in k['verdicts']; v+=ok
        if not ok: wrong.append(n)
        if k['use']:
            un+=1; got=points(x.get('ARTICLES','')); uok=all(p in got for p in k['use']); u+=uok
    res[name]=dict(n=len(a),verdict=v,use=u,use_cases=un,wrong=wrong)
    print(name,len(a),'verdict %d/157'%v,'use %d/%d'%(u,un),'wrong',wrong)
json.dump(res,open(__import__('os').path.join(__import__('os').path.dirname(__file__),'scores157.json'),'w'),indent=1)
