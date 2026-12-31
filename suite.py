import inspect,itertools as it, json, random,re
from pathlib import Path as P
from fixtures import functions as f

def read(path):return json.loads(P(path).read_text())
def dump(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)
def same(a,b):return dump(a)==dump(b)
def spec(i,x,*rest):
    if i==1:return not x>rest[0]
    if i==2:return sorted([x,*rest])[1]
    if i==3:return max(k for k in range(-16,17) if k*rest[0]<=x)
    if i==4:return next(k for k in range(rest[0]) if (x-k)%rest[0]==0)
    if i==5:return sum(v for v in x if not v&1)
    if i==6:return x.index(max(x)) if x else -1
    if i==7:return max((len(list(g)) for _,g in it.groupby(x)),default=0)
    if i==8:return sum(1 for a,b in it.pairwise(x) if a<b)
    if i==9:return list(dict.fromkeys(x))
    if i==10:return [x[(k+rest[0])%len(x)] for k in range(len(x))]
    if i==11:
        while '()' in x:x=x.replace('()','')
        return not x
    return int(x[:-1])*(60 if x[-1]=='m' else 1) if re.fullmatch('[0-9]+[sm]',x) else -1

def cases(i,r):
    nums=[0,-1,1,-2,2,-16,16]
    if i==1:return list(map(list,it.product(nums,repeat=2)))
    if i==2:return [[x,l,h] for x,l,h in it.product(nums,repeat=3) if l<=h]
    if i<=4:return [[x,w] for x in nums for w in range(1,9)]
    if i<=10:
        seq=[list(a) for k in range(4) for a in it.product([-2,0,1],repeat=k)]
        seq+=[[1,1,1,1,1,1,1,1],[-16,16],[-1,-1,2,2,2]]
        return [[x,k] for x in seq for k in (-1,0,16)] if i==10 else [[x] for x in seq]
    if i==11:return [[''.join(a)] for k in range(6) for a in it.product('()',repeat=k)]
    return [[s] for s in ('','0M','01m','1S','m',' s','1 s','1s ','-2m','9999999m','0000000s','1.2m','0s','1m','1sm','+1s','12',' 1m','00M')]
def generate(i,r):
    n=lambda:r.randint(-16,16)
    if i==1:return [n(),n()]
    if i==2:return [n(),*sorted([n(),n()])]
    if i<=4:return [n(),r.randint(1,8)]
    if i<=10:return [[n() for _ in range(r.randint(1,8))]]+([n()] if i==10 else [])
    if i==11:return [''.join(r.choices('()',k=r.randint(6,8)))]
    return [str(r.randrange(1000000))+r.choice(['m','s','M','x',' '])]
def suite(seed):
    r=random.Random(seed)
    fixtures={}
    funcs=[v for v in vars(f).values() if inspect.isfunction(v)]
    for i,(fn,(trap,public,literals),port) in enumerate(zip(funcs,read('fixtures/contracts.json'),read('fixtures/ports.json'),strict=True),1):
        inputs=list(public)
        pool=cases(i,r)
        anchors=[[[0,0],[-16,-16],[16,16]], [[-2,-1,0],[0,0,0],[1,0,1],[0,0,1],[-16,-1,-1]], [[-1,2],[-16,8]], [[-1,2],[-16,8]], [[[-2]],[[0,-16,16]]], [[[0,0]]], [[[0]],[[1,2,2]]], [[[0,0]],[[1]]], [[[0,1,0]]], [[[0,1],-1],[[0,1,2],16],[[],-1]], [[")("],["(("],["(((())))"]], pool if i==12 else []][i-1]
        r.shuffle(pool)
        for a in anchors+pool:
            if len(inputs)>=35:break
            if a not in inputs:inputs.append(a)
        while len(inputs)<51:
            a=generate(i,r)
            if a not in inputs:inputs.append(a)
        assert len(inputs)==51
        expected=[spec(i,*a) for a in inputs]
        assert same(expected[:3],literals)
        for a,y in zip(inputs,expected):
            assert same(fn(*a),y)
            if i==9:assert fn(y)==y
            if i==10:assert fn(y,-a[1])==a[0]
        types={int:'i64',bool:'bool',list[int]:'Vec<i64>',str:'str'}
        params={k:types[t] for k,t in inspect.get_annotations(fn).items()}
        ret=params.pop('return')
        sig='('+', '.join(k+': '+v for k,v in params.items())+') -> '+ret
        head='namespace bloodport\npub struct PortError { message: str }\npub fn port'+sig+' fails { PortError } {\n'
        bodies=[port[0],port[0].replace(port[1],port[2]),*port[3:]]
        ports={k:head+b.replace('; ','\n')+'\n}\n' for k,b in zip(['good','hard','easy'],bodies)}
        fixtures[f'P{i:02}']=dict(name=fn.__name__,source=inspect.getsource(fn),trap=trap,inputs=inputs,expected=expected,ports=ports,params=params,sig=sig)
    return fixtures

def wrap(q,src,name='port'):
    if not re.search(r'^namespace ',src,re.M):src='namespace bout\n'+src
    src+='\npub fn main() -> u8 needs { std.sys.Env, std.sys.Stdio } fails { std.sys.IoError } {\nlet args = std.os.args()\n'
    args=[]
    for i,t in enumerate(q['params'].values()):
        args.append(f'v{i}')
        src+=f'let v{i}: {t} = std.json.decode(args[{i}]) catch {{ std.json.Bad {{ .. }} => return 2 }}\n'
    call=name+'('+', '.join(args)+')'
    if 'fails { PortError }' in src:call+=' catch { PortError { .. } => return 3 }'
    return src+'let result = '+call+'\nstd.sys.Stdio.write_out(std.json.encode(result))?\n0\n}\n'
