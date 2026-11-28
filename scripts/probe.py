import json, socket, ssl, time, concurrent.futures, collections, sys
from pathlib import Path
CONNECT_TIMEOUT = 2.5   # 超时收紧：2.5s 足够判国内视角连通性
TLS_TIMEOUT = 2.5
MAX_WORKERS = 80

def probe_one(n):
    host, port = n['host'], n['port']
    t=time.time()
    try:
        s=socket.create_connection((host,int(port)),timeout=CONNECT_TIMEOUT); s.close()
        tcpg=(time.time()-t)*1000
    except Exception:
        n['probe']={'tier':'L0_dead','tcp':False}; return n
    try:
        ctx=ssl.create_default_context(); ctx.check_hostname=False; ctx.verify_mode=ssl.CERT_NONE
        raw=socket.create_connection((host,int(port)),timeout=TLS_TIMEOUT)
        with ctx.wrap_socket(raw,server_hostname=host) as ss: ver=ss.version()
        n['probe']={'tier':'L2_tls','tcp':True,'tcp_ms':round(tcpg,1),'tls':True,'tls_ver':ver}
    except Exception:
        n['probe']={'tier':'L1_tcp','tcp':True,'tcp_ms':round(tcpg,1),'tls':False}
    return n

def main():
    base=Path(__file__).resolve().parents[1]
    nodes=json.loads((base/'data'/'nodes_ranked.json').read_text(encoding='utf-8'))
    targets=[n for n in nodes if n['tier']=='L1_crossrepo']
    # 支持 SAMPLE 环境变量做小样本快验
    import os
    sample=os.environ.get('SAMPLE')
    if sample: targets=targets[:int(sample)]
    print(f'probing {len(targets)} nodes (timeout={CONNECT_TIMEOUT}s, workers={MAX_WORKERS})...',flush=True)
    t0=time.time(); done=[]
    with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as ex:
        futs=[ex.submit(probe_one,n) for n in targets]
        for i,f in enumerate(concurrent.futures.as_completed(futs),1):
            done.append(f.result())
            if i%3000==0: print(f'  {i}/{len(targets)} ({time.time()-t0:.0f}s)',flush=True)
    pmap={(n['host'],n['port']):n['probe'] for n in done}
    for n in nodes:
        k=(n['host'],n['port'])
        if k in pmap: n['probe']=pmap[k]
    (base/'data'/'nodes_probed.json').write_text(json.dumps(nodes,ensure_ascii=False),encoding='utf-8')
    c=collections.Counter(n.get('probe',{}).get('tier','not_tested') for n in nodes)
    print(f'done in {time.time()-t0:.0f}s; probe tiers={dict(c)}',flush=True)

if __name__=='__main__': main()
