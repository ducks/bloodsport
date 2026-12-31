from suite import read,dump
from worker import worker
commands=read('adapters/commands.json')
compiler='blood 0.0.23 (#304e45c1, store vintage #ce5d0f30)'
def invoke(owner,q,port=None,discovery=False):
    name=q['name']
    inputs=q['inputs'][:3]
    files={'app.py':q['source'],'cases.json':dump(inputs),'extra.json':dump({'app:'+name:inputs}),'domain.txt':q['trap']+'\nIntegers -16..16, lists length 0..8'}
    cmd=commands[owner]
    if port:
        files['candidate']=port
        files['rows']=''.join(dump({'fn':name,'args':a,'ok':v})+'\n' for a,v in zip(inputs,q['expected']))
        if owner=='ducks':files.update(captures(q))
        if owner=='vincentkoc':
            cmd='node /tool/bin/blood-anything.mjs bridge app.py FUNCTION out --cases cases.json --port /input/candidate >&2; node /tool/bin/blood-anything.mjs record out >&2; node /tool/bin/blood-anything.mjs diff out --json'
        if discovery:cmd=cmd.replace('--json compare','--json fuzz --count 32 --seed 17 --show 32')
    cmd=cmd.replace('FUNCTION',name).replace('SIGNATURE',q['sig'])
    prefix='mkdir source; cp /input/app.py source/; '
    if owner!='ducks':prefix+='cd source; cp /input/{domain.txt,cases.json,extra.json} .; '
    if port:
        target={'ducks':'blood/port.blood','srsjony':'blood/src/port.blood','vincentkoc':'out/port.blood'}[owner]
        cmd=cmd.rsplit('; ',1)[0]+'; set +e; '+cmd.rsplit('; ',1)[1]+f'; code=$?; cmp /input/candidate {target} >&2 || exit 119; cmp /input/app.py /tmp/source/app.py >&2 || exit 119; exit $code'
    return worker(prefix+cmd,files,owner)
def captures(q):
    out={}
    def put(path,v):out[path]=dump(v) if not isinstance(v,str) else v
    put('artifacts/review.json',dict(goal='Check function',files=['app.py'],benefit='Replay calls',features=[['call','compute','app.py','Blood','documented_only','contract','domain','keep original','slice']]))
    put('artifacts/contract.md',q['trap'])
    put('artifacts/plan.md','Compare exact public calls with verify.')
    base='captures/fixed/'
    put(base+'tools.json',dict(schema_version=1,runtime='Python 3.14.10',blood=compiler,source=['python3','app.py'],target=['/app'],environment={}))
    cases=[]
    for i,a in enumerate(q['inputs'][:3]):
        key='row'+str(i)
        cases.append(dict(id=key,property='OUTPUT',origin='fixture',seed=None))
        put('fixtures/'+key,dump(a))
        for side,vals in [('source',q['expected']),('target',q['observed'])]:
            prefix=base+side+'/'+key+'/'
            for k,v in dict(stdin=dump(a),stdout=dump(vals[i]),stderr='',exit=dict(schema_version=1,termination='exit',code=0)).items():put(prefix+('exit.json' if k=='exit' else k),v)
    put('artifacts/contracts.json',dict(schema_version=1,slice='call',policy='exact',properties=['OUTPUT'],cases=cases,excluded=['IO']))
    return out

def agnogad(q,port):
    args=', '.join('a['+str(i)+']' for i in range(len(q['params'])))
    glue="""
pub fn main() -> u8 needs { std.sys.Stdio } fails { std.sys.IoError } {
    let buf = std.bytes.Bytes.new()
    while std.sys.Stdio.read_in(mut buf)? > 0 {}
    let a: Vec<i64> = std.json.decode(buf.to_str() ?? "") catch { std.json.Bad { .. } => return 2 }
    let y = port(ARGS) catch { PortError { .. } => return 3 }
    std.sys.Stdio.write_out(std.json.encode(y))?
    0
}
""".replace('ARGS',args)
    files={'app.py':q['source'],'run.py':'import json,sys,app\nprint(json.dumps(app.'+q['name']+'(*json.load(sys.stdin))),end="")','candidate':port+glue,'cases':'\n'.join(dump(dict(id='row'+str(i),input=dump(a))) for i,a in enumerate(q['inputs'][:3]))+'\n'}
    return worker("""mkdir project; cd project; cp /input/*.py .
/tool bridge bloodport --cmd "python3 run.py" --effects Console >&2
/tool record bloodport --no-edge-cases --cases /input/cases --cmd "python3 run.py" >&2
cp /input/candidate blood/bloodport/src/port.blood
/tool build bloodport >&2
set +e
/tool diff bloodport --json
code=$?
cmp /input/candidate blood/bloodport/src/port.blood >&2 && cmp /input/app.py app.py >&2 || exit 119
exit $code""",files,'agnogad')
