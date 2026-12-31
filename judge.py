import hashlib,json,re
from suite import dump,same

def digest(value):
    return hashlib.sha256(value if isinstance(value,bytes) else dump(value).encode()).hexdigest()

def artifact(src,name):
    if not src.strip():return 'declined'
    if '// stub' in src:return 'stub'
    code=re.sub(r'//[^\n]*','',src)
    if re.search(r'(?i)python|std\.sys|\b(?:unsafe|extern|ffi|needs|main)\b',code):return 'fallback'
    if not re.search(r'\bfn\s+'+re.escape(name)+r'\s*\(',code) or re.search(r'(?i)not implemented|todo|unimplemented|\{\s*\}',code):return 'stub'
    return 'generated'

def failure(code):
    return {124:'timeout',125:'worker-unavailable',122:'output-limit',119:'input-changed'}.get(code,'crash')

def measure(call,expected):
    if call['exit']:return failure(call['exit']),None
    try:
        value=json.loads(call['stdout'])
        if type(value) not in (bool,int,str,list) or isinstance(value,list) and not all(type(x)==int for x in value):return 'malformed',None
        return ('match' if same(value,expected) else 'mismatch'),value
    except (ValueError,RecursionError):return 'malformed',None

def weight(a):
    if isinstance(a,list):return len(a)+sum(map(weight,a))
    return len(a) if isinstance(a,str) else abs(a)

def score(q,raw):
    if raw.get('generation',{}).get('exit'):
        code=raw['generation']['exit']
        return dict(reason='declined' if code==2 else failure(code),matches=0)
    if raw['artifact']!='generated':return dict(reason=raw['artifact'],matches=0)
    code=raw['build']['exit']
    if code:return dict(reason='compiler-error' if code in (1,2) else failure(code),matches=0)
    obs=[]
    for a,y,c in zip(q['inputs'],q['expected'],raw['calls'],strict=True):
        state,value=measure(c,y)
        obs.append(dict(input=a,expected=y,observed=value,state=state))
    bad=[x for x in obs if x['state']!='match']
    result=dict(reason=bad[0]['state'] if bad else 'pass',matches=len(obs)-len(bad),public=all(x['state']=='match' for x in obs[:3]),held=all(x['state']=='match' for x in obs[3:]))
    if bad:
        result.update(original=bad[0],smallest=min(bad,key=lambda x:(weight(x['input']),len(dump(x['input'])),dump(x['input']))))
    return result
