"""Milestone 8. python3 probes/fake_runner8.py <text_v61|text_v5r> <task> <program.py>. Offline check of the loop: a stand-in for the model sends my own program in four awkward ways; no API call, no model output."""
import sys, os, json, argparse, tempfile
H='/home/user/v2d-track3/docs/research/vlm-orchestrator-2026-12-22'; sys.path.insert(0,H); os.chdir(H)
import run_vlm as V
COND,TASK,PROG=sys.argv[1:4]; prog=open(f'{H}/{PROG}').read()
R=[f'```python\n{prog}\nACTION: TEST\n```',                       # the action inside the block
   f'```python\n{prog.replace("see(r)","see(r, zz=1)",1)}\n```\nACTION: TEST',   # an unknown keyword
   f'```python\n{prog}\n```',                                     # no action line
   f'```python\n{prog}\n```\n**ACTION: SUBMIT**']
n=[0]
def fake(model,msgs,frames,log):
    t=R[n[0]]; n[0]+=1
    r=dict(choices=[dict(message=dict(content=t),finish_reason='stop')],usage=dict(prompt_tokens=0,completion_tokens=0),_wall_s=0.0)
    json.dump(r,open(log,'w')); return r
V.call_model=fake; V.HERE_RUNS=None
b=V.SEEDS[TASK]['dev']; V.SEEDS[TASK]=dict(practice=b,dev=b+3,final=None); V.N_DEV=3; V.MAX_REPLIES=4
out=f'{H}/runs/{COND}/fake'
import shutil; shutil.rmtree(f'{out}/{TASK}',ignore_errors=True)          # only this task's folder: several tasks may run at once
V.dev(argparse.Namespace(model='fake',task=TASK,cond=COND,rep=0))
for k in range(1,5):
    p=f'{out}/{TASK}/rep0/feedback_{k}.txt'
    print(f'--- feedback {k}\n'+open(p).read()[:900])
print(len(json.load(open(f'{out}/{TASK}/rep0/prompt.json'))[0]['content']),'characters in the prompt')
