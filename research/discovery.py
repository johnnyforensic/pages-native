# SPDX-License-Identifier: MPL-2.0
"""Verify installation using a fresh local Codex app-server session.

Send only initialize, initialized and skills/list over stdio. Never start a
model turn or include any document, document path or prompt in this RPC.
"""
from __future__ import annotations

import json,os,selectors,subprocess,sys,time
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path

from pages_lab.archive import write_new
from pages_lab.util import dump,require

NAME='pages-native'
HOME=Path.home()
PROJECT=Path(__file__).resolve().parents[1]
SKILL=HOME/'.codex'/'skills'/NAME


def verify():
    script=SKILL.parent/'.system/skill-creator/scripts/quick_validate.py'
    result=subprocess.run([sys.executable,str(script),str(SKILL)],capture_output=True,timeout=15)
    require(result.returncode==0 and b'Skill is valid!' in result.stdout,'skill validation failed')
    version=subprocess.check_output(['codex','--version'],timeout=10,text=True).strip()
    dirs={'home':HOME,'project':PROJECT}
    proc=subprocess.Popen(['codex','app-server','--listen','stdio://'],cwd=HOME,bufsize=0,
                          stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
    selector=selectors.DefaultSelector()
    selector.register(proc.stdout,selectors.EVENT_READ)
    pending=bytearray()
    def send(message):
        proc.stdin.write(json.dumps(message).encode()+b'\n')
        proc.stdin.flush()
    def rpc(i,method,params):
        send(dict(id=i,method=method,params=params))
        until=time.monotonic()+45
        while True:
            while 10 not in pending:
                timeout=until-time.monotonic()
                require(timeout>0 and selector.select(timeout),'Codex skill lookup timed out')
                data=os.read(proc.stdout.fileno(),65536)
                require(data and len(pending)<32*1024**2,'missing or excessive local RPC response')
                pending.extend(data)
            idx=pending.index(10)
            value=json.loads(pending[:idx])
            del pending[:idx+1]
            if value.get('id')!=i:continue
            require('result' in value,'Codex did not complete '+method)
            return value['result']
    try:
        rpc(1,'initialize',{'clientInfo':{'name':'pages_local_check','version':'1.0'}})
        send({'method':'initialized','params':{}})
        result=rpc(2,'skills/list',dict(cwds=list(map(str,dirs.values())),forceReload=True))
        discovery={}
        for alias,folder in dirs.items():
            data,=[v for v in result['data'] if Path(v['cwd']).resolve()==folder.resolve()]
            rows=[r for r in data['skills'] if r['name']==NAME]
            require(len(rows)==1,'expected exactly one local Pages skill in '+alias)
            row=rows[0]
            correct=Path(row['path']).resolve()==(SKILL/'SKILL.md').resolve()
            require(correct and row['enabled'] and row['scope']=='user','incorrect local skill resolution')
            discovery[alias]=dict(definitions=len(rows),enabled=row['enabled'],scope=row['scope'],
                                  same_local_skill=correct)
        return dict(ok=True,name=NAME,local_runtime=version,quick_validate=True,
                    method='fresh app-server via stdio, skills/list with forceReload, no model turn',
                    discovery=discovery,sha256={n:sha256((SKILL/n).read_bytes()).hexdigest()
                    for n in ('SKILL.md','agents/openai.yaml')})
    finally:
        selector.close()
        proc.stdin.close()
        try:proc.wait(timeout=4)
        except subprocess.TimeoutExpired:
            proc.terminate()
            proc.wait(timeout=5)
        proc.stdout.close()


if __name__=='__main__':
    os.umask(0o077)
    cli=ArgumentParser(description=__doc__)
    cli.add_argument('-o','--output',type=Path)
    args=cli.parse_args()
    data=dump(verify())
    if args.output:write_new(args.output,data)
    sys.stdout.buffer.write(data)

