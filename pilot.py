import platform,datetime,secrets,sys,os,random,time,subprocess as sp
from pathlib import Path as P
from suite import suite,wrap,dump,read
from worker import worker,compile_port,execute,BLOOD,IMAGE
from adapters import invoke,agnogad,compiler
from judge import digest,score,artifact,measure

def now():return datetime.datetime.now(datetime.UTC).isoformat()
def save(p,data):
    tmp=p.with_suffix('.tmp')
    tmp.write_text(dump(data)+'\n');tmp.replace(p)
def capture(pair):
    r,b=pair
    r['stdout']=b.decode(errors='replace')
    return r

def fingerprint(root):
    return digest([(str(p.relative_to(root)),digest(p.read_bytes())) for p in sorted(root.rglob('*')) if p.is_file() and '__pycache__' not in str(p)])
def identities():
    paths=['campaign.json','inventory.json','docs/protocol-v1.md','worker.py','pilot.py','judge.py','suite.py']
    return {**{p:digest(P(p).read_bytes()) for p in paths},**{p:fingerprint(P(p)) for p in ['fixtures','adapters']}}

def probe():
    script="""test "$(id -u)" = 65534
test ! -e /var/run/docker.sock && ! compgen -G "/home/*" >/dev/null && test ! -e /input/oracle
test ! -w /input/probe && test ! -w /usr && test -w /tmp
test "$(ls /sys/class/net)" = lo
grep -q 'CapEff:.*0000000000000000' /proc/self/status
cat /sys/fs/cgroup/{cpu.max,memory.max,pids.max}
df -k /tmp
ulimit -a
blood --version; node -v; python3 -V; clang --version"""
    r=capture(worker(script,{'probe':'read only'}))
    assert r['exit']==0 and compiler in r['stdout'],r
    check=capture(worker('[[ ! -e /usr/bin/python3 && ! -e /tool && ! -e /input/app.py ]]',build=True))
    assert not check['exit'],check
    versions={}
    for o,cmd in dict(vincentkoc='node /tool/bin/blood-anything.mjs --version',**{'lw-xiong':'python3 /tool/blood_anything.py --version'},srsjony='/tool --version',agnogad='/tool --version',ducks='/tool --version').items():
        v=capture(worker('command -v '+cmd.split()[0]+'; '+cmd,owner=o))
        versions[o]=dict(cmd=cmd,**v)
    return dict(worker=r,versions=versions,build=check,arch=platform.machine(),os=platform.system(),kernel=platform.release(),python=platform.python_version(),cpu=next(x.split(':')[1].strip() for x in P('/proc/cpuinfo').read_text().splitlines() if 'model name' in x),available=P('/proc/meminfo').read_text().splitlines()[2],clock='monotonic_ns')

def freeze(root):
    os.umask(0o077)
    root.mkdir(parents=True,exist_ok=True)
    for d in ['artifacts','logs','evaluation']:(root/d).mkdir(exist_ok=True)
    plan=read('campaign.json')
    seedpath=root/'evaluation/seed.json'
    if not seedpath.exists():save(seedpath,secrets.randbits(63))
    seed=read(seedpath)
    qs=suite(seed)
    order=[(fid,k) for fid in plan['fixed'] for k in qs[fid]['ports']]
    random.Random(plan['shuffle']).shuffle(order)
    tools={}
    for o in plan['A']+plan['B']:
        base=P('.work')/o
        tools[o]=fingerprint(base/'src') if o in plan['A'] else digest((base/'tool').read_bytes())
    plan.update(id=root.name,files=identities(),image=IMAGE,tools=tools,blood=compiler,compiler=digest((BLOOD/'blood').read_bytes()),fixtures=list(qs),seed=digest(seed),inputs=digest([q['inputs'] for q in qs.values()]),answers=digest([q['expected'] for q in qs.values()]),order=digest(order),runtime=platform.python_version())
    plan['cache']=read('.work/cache.json') if P('.work/cache.json').exists() else {}
    if (root/'freeze.json').exists():
        if read(root/'freeze.json')['sha256']!=digest(plan) or read(root/'plan.json')!=plan:raise ValueError('changed campaign identity')
    else:
        env=probe()
        save(root/'environment.json',env)
        save(root/'evaluation/suite.json',qs)
        save(root/'plan.json',plan)
        save(root/'freeze.json',dict(utc=now(),sha256=digest(plan)))
    return plan,qs,order

def run(root):
    plan,qs,order=freeze(root)
    def attempt(key,fn):
        path=root/'logs'/(key+'.json')
        if path.exists():return read(path)
        print(now(),key,flush=True)
        with (root/'attempts.jsonl').open('a') as f:
            f.write(dump(dict(id=key,start=now()))+'\n');f.flush()
            raw=fn()
            save(path,raw)
            f.write(dump(dict(id=key,end=now(),sha256=digest(raw)))+'\n')
        return raw
    def evaluate(key,q,src,name):
        path=root/'artifacts'/key
        path.with_suffix('.blood').write_text(src)
        raw=dict(artifact=artifact(src,name),sha256=digest(src.encode()))
        if raw['artifact']=='generated':
            unit=wrap(q,src,name)
            if key in plan['cache']:
                binary=(P('.work')/key[8:].replace('-','')).read_bytes()
                assert [digest(unit.encode()),digest(binary)]==plan['cache'][key]
                path.write_bytes(binary);path.chmod(0o700)
                raw['build']=dict(exit=0,cached=True,ms=None)
            else:raw['build']=compile_port(unit,path)
            if not raw['build']['exit']:
                raw['calls']=[capture(execute(path,a)) for a in q['inputs']]
        return raw
    for fid,q in qs.items():
        for k,src in q['ports'].items():
            key='control-'+fid+'-'+k
            raw=attempt(key,lambda:evaluate(key,q,src,'port'))
            s=score(q,raw)
            assert (s['reason']=='pass' if k=='good' else s['reason']=='mismatch' and s['public']==(k=='hard')),(key,s,raw.get('build'))
    for n,(fid,q) in enumerate(qs.items()):
        passed=[]
        for o in plan['A'][::(-1)**n]:
            key='A-'+fid+'-'+o
            def translate():
                gen=capture(invoke(o,q))
                src=gen['stdout'] if not gen['exit'] else ''
                raw=evaluate(key,q,src,'port' if o=='vincentkoc' else 'app_'+q['name'])
                return dict(generation=gen,**raw)
            raw=attempt(key,translate)
            if score(q,raw)['reason']=='pass':passed.append(key)
        if len(passed)==2:
            for key in passed:
                attempt('time-'+key,lambda:[capture(execute(root/'artifacts'/key,q['inputs'][0])) for _ in range(sum(plan['timing']))])
    for n,(fid,k) in enumerate(order):
        q=qs[fid];port=q['ports'][k]
        for o in plan['B'][::(-1)**n]:
            key='B-'+fid+'-'+k+'-'+o
            attempt(key,lambda:dict(port=digest(port.encode()),**capture(agnogad(q,port) if o=='agnogad' else invoke(o,q,port))))
        if fid in plan['discovery']:
            attempt('discovery-'+fid+'-'+k+'-srsjony',lambda:dict(port=digest(port.encode()),**capture(invoke('srsjony',q,port,True))))
    save(root/'complete.json',dict(utc=now(),logs=fingerprint(root/'logs')))
if __name__=='__main__':
    if not __debug__:raise SystemExit('require assertions')
    if sys.argv[1]=='doctor':print(dump(probe()))
    else:run(P('runs')/sys.argv[1])
