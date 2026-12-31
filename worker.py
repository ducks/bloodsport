"""Linux workers. Only stdout crosses the artifact boundary."""
import os, subprocess as sp, tempfile, time, uuid, resource, json, shutil
from pathlib import Path as P

BLOOD=P(os.getenv('BLOOD_HOME','../bloodwork/.tools')).resolve()
IMAGE="sha256:6226d003cc97b3276d3822186efd8a17356b0c186e7210dd1fd8fc71d2ec1969"
def launch(cmd,timeout,limit,container=None):
    def limits():
        resource.setrlimit(resource.RLIMIT_FSIZE,(limit,limit))
    with tempfile.TemporaryFile() as out,tempfile.TemporaryFile() as err:
        start=time.monotonic_ns()
        try:
            code=sp.run(cmd,stdout=out,stderr=err,timeout=timeout,stdin=sp.DEVNULL,preexec_fn=limits).returncode
        except sp.TimeoutExpired:
            code=124
            if container: sp.run(['docker','kill',container],capture_output=True)
        except FileNotFoundError: code=125
        elapsed=(time.monotonic_ns()-start)/1e6
        if max(out.tell(),err.tell())>=limit: code=122
        out.seek(0);err.seek(0)
        return dict(exit=code,ms=elapsed,stderr=err.read().decode(errors='replace')),out.read()

def worker(script,files=None,owner=None,build=False,timeout=60):
    name='bout-'+uuid.uuid4().hex
    with tempfile.TemporaryDirectory() as d:
        root=P(d)
        for key,value in (files or {}).items():
            path=root/key
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_text(value);path.chmod(0o444)
        for p in [root,*root.rglob('*')]:
            if p.is_dir():p.chmod(0o755)
        cmd=f'docker run --name {name} --pull never --rm --network none --read-only --cap-drop ALL --security-opt=no-new-privileges --user 65534:65534 --hostname worker --cpus 2 --memory 3g --memory-swap 3g --pids-limit 96 --ulimit cpu=50:50 --ulimit fsize=134217728:134217728 --tmpfs /tmp:exec,size=1024m -w /tmp -e HOME=/tmp -e PATH=/blood:/usr/bin -e BLOOD_TOOLCHAIN=local -e BLOOD_OFFLINE=1 -e PYTHONDONTWRITEBYTECODE=1'.split()
        def mount(src,dst):cmd.extend(['--mount',f'type=bind,src={P(src).resolve()},dst={dst},readonly'])
        for lib in ['/lib','/lib64','/usr/lib']:mount('/usr/lib',lib)
        if build:
            for exe in 'bash cat clang gcc as ld'.split():mount('/usr/bin/'+exe,'/usr/bin/'+exe)
        else: mount('/usr/bin','/usr/bin')
        mount(root,'/input');mount(BLOOD,'/blood')
        if owner:
            base=P('.work')/owner
            if owner in ('ducks','srsjony','agnogad'): mount(base/'tool','/tool')
            else:mount(base/'src','/tool')
        cmd+=['--entrypoint','/usr/bin/bash',IMAGE,'-euc',script]
        return launch(cmd,timeout,32<<20 if build else 1<<20,name)

def compile_port(src,path):
    record,data=worker('cd /input; blood build -o /tmp/app >&2; cat /tmp/app',{'src/app.blood':src,'package.blood':'Package { name: "bout", version: "0.1.0", entry: "'+src.split('namespace ')[1].split()[0]+'.main" }'},build=True)
    if not record['exit']:
        if not data.startswith(b'\x7fELF'): raise ValueError('missing ELF')
        path.write_bytes(data);path.chmod(0o700)
    return record

def execute(path,args):
    cmd='prlimit --as=268435456 --cpu=2  -- bwrap --unshare-all --die-with-parent --new-session --clearenv --cap-drop ALL'.split()
    for lib in 'ld-linux-x86-64.so.2 libc.so.6 libm.so.6 libgcc_s.so.1 libsmartcols.so.1'.split():
        cmd+=['--ro-bind','/usr/lib/'+lib,'/lib64/'+lib]
    cmd+=['--symlink','lib64','/lib','--symlink','/lib64','/usr/lib','--ro-bind',str(path.resolve()),'/app','--ro-bind','/usr/bin/prlimit','/limit','--remount-ro','/','--','/limit','--nproc=1','/app',*map(json.dumps,args)]
    return launch(cmd,3,8192)
