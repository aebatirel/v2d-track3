import json,os,sys
B=dict(mug=93000,lid=91000,slot=92000,pour=90000,rack=94000,drawer=96000,sorter=97000,tower=95000,bridge=99000,toybox=98000,stove=86000,corner=87000,slidebox=89000,chest=84000,bottle=85000)
lib,name,kind,off,n,step=sys.argv[1],sys.argv[2],sys.argv[3],int(sys.argv[4]),int(sys.argv[5]),int(sys.argv[6])
os.chdir('/home/user/v2d-track3/docs/research/vlm-orchestrator-2026-12-22'); S='../../../sealed/'
J=[]
if kind=='mine':
    for t in B:
        task=next((f'{S}{m}_tasks/{t}.py' for m in ('m8','m5','m4') if os.path.exists(f'{S}{m}_tasks/{t}.py')),'kit:'+t); p=f'programs9/{t}.py' if os.path.exists(f'programs9/{t}.py') else f'programs7/{t}.py'
        J+=[(lib,name,task,p,B[t]+off+i,step,0,'-') for i in range(0,n,step)]
else:
    for t in ('slidebox','chest'):
        for k in (1,2,3):
            d=f'runs/text_v7/gemini__gemma-4-31b-it/{t}/rep{k}'; b=json.load(open(d+'/state.json'))['best_reply']
            J+=[(lib,name,f'{S}m8_tasks/{t}.py',f'{d}/program_{b}.py',B[t]+off+i,step,3,f'checks/{t}.py') for i in range(0,n,step)]
J.sort(key=lambda j:j[4]%step or j[4]//step%7)
for j in J: print(*j)
