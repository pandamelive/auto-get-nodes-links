# -*- coding: utf-8 -*-
"""export.py — 产出订阅: 统一 Clash(全协议一个文件)/v2ray base64/singbox + 证据报告。
只用标准库，不依赖 PyYAML。"""
import json, base64, collections, re
from pathlib import Path
import uri2clash

def yaml_scalar(v):
    if v is None: return "null"
    if v is True: return "true"
    if v is False: return "false"
    if isinstance(v,(int,float)): return str(v)
    s=str(v)
    # 清洗 C0 控制字符：订阅里有 base64 解出的乱码密码含 0x00-0x1F，YAML 规范禁止，
    # Go yaml.v3 / pyyaml strict 都会拒绝整文件 → subs-check 掉进 v2ray fallback 报 format invalid
    s=''.join(ch for ch in s if ord(ch)>=0x20 and ord(ch)!=0x7f or ch=='\t')
    # 需要引号的场景
    if s=="" or s.strip()!=s or any(c in s for c in ":#[]{}&*!|>'\"%@`") or s.lower() in ("yes","no","on","off","null","true","false"):
        return '"'+s.replace("\\","\\\\").replace('"','\\"')+'"'
    return s

def emit(obj, indent=0):
    """把 dict/list 序列化成 YAML 文本行"""
    lines=[]
    pad=" "*indent
    if isinstance(obj,dict):
        for k,v in obj.items():
            if isinstance(v,(dict,list)) and v:
                lines.append(f"{pad}{k}:")
                lines.extend(emit(v,indent+2))
            elif isinstance(v,(dict,list)):
                lines.append(f"{pad}{k}: {'{}' if isinstance(v,dict) else '[]'}")
            else:
                lines.append(f"{pad}{k}: {yaml_scalar(v)}")
    elif isinstance(obj,list):
        for item in obj:
            if isinstance(item,dict):
                sub=emit(item,indent+2)
                if sub:
                    lines.append(f"{pad}- {sub[0].strip()}")
                    lines.extend(sub[1:])
            else:
                lines.append(f"{pad}- {yaml_scalar(item)}")
    return lines

def main():
    base=Path(__file__).resolve().parents[1]
    nodes=json.loads((base/'data'/'nodes_probed.json').read_text(encoding='utf-8'))
    out=base/'out'; out.mkdir(exist_ok=True)
    usable=[n for n in nodes if n.get('tier')=='L1_crossrepo' and n.get('uri')]
    by_tier=collections.defaultdict(list)
    for n in usable: by_tier[n.get('probe',{}).get('tier','untested')].append(n)
    print(f'usable with uri: {len(usable)}; probe={ {k:len(v) for k,v in by_tier.items()} }',flush=True)

    # 1) v2ray 分享链接（base64，多协议混装）— 每档一个文件
    def v2ray_file(name,subset):
        lines='\n'.join(n['uri'] for n in subset if n['uri'])
        (out/name).write_text(base64.b64encode(lines.encode()).decode('ascii'),encoding='ascii')
    v2ray_file('v2ray_verified.txt',by_tier['L2_tls'])
    v2ray_file('v2ray_connected.txt',by_tier['L1_tcp']+by_tier['L2_tls'])
    v2ray_file('v2ray_all.txt',usable)

    # 2) 统一 Clash 订阅：把全部协议解析成结构化 proxy，一个文件装下
    def clash_unified(name,subset,proxy_group=True):
        proxies=[]; used=set(); parsed=collections.Counter(); failed=0
        for n in subset:
            r=uri2clash.parse(n['uri'])
            if not r: failed+=1; continue
            p,nm=r; parsed[p['type']]+=1
            # name 唯一化
            base_nm=re.sub(r'[^\w\u4e00-\u9fff\- ]','_',str(nm))[:40] or p['type']
            cand=base_nm; i=2
            while cand in used: cand=f"{base_nm}-{i}"; i+=1
            used.add(cand); p['name']=cand
            proxies.append(p)
        names=[p['name'] for p in proxies]
        doc={
            'port':7890,'mode':'rule',
            'proxies':[{k:v for k,v in p.items() if v is not None and v!=''} for p in proxies],
            'proxy-groups':[
                {'name':'PROXY','type':'select','proxies':['DIRECT']+names},
            ],
            'rules':['MATCH,PROXY'],
        }
        txt='\n'.join(emit(doc))+'\n'
        (out/name).write_text(txt,encoding='utf-8')
        print(f'  {name}: proxies={len(proxies)} parsed={dict(parsed)} failed={failed}',flush=True)
    clash_unified('clash_unified.yaml',by_tier['L1_tcp']+by_tier['L2_tls'])  # 连通档全协议
    clash_unified('clash_verified.yaml',by_tier['L2_tls'])                  # TLS验证档全协议
    clash_unified('clash_all.yaml',usable)

    # 3) 证据报告
    report={'total_nodes':len(nodes),'crossrepo':sum(1 for n in nodes if n.get('tier')=='L1_crossrepo'),
        'usable_with_uri':len(usable),'probe_breakdown':{k:len(v) for k,v in by_tier.items()},
        'tier_def':{'L2_tls':'TCP+TLS 握手成功（部分证据，非完整代理往返）','L1_tcp':'仅 TCP 连通',
                    'L0_dead':'TCP 不通','untested':'非跨仓库佐证，未测'},
        'unified_note':'clash_unified.yaml 用结构化解析把 ss/vmess/vless/trojan/hy2/ssr 全部装进一个订阅；v2ray_*.txt 为原 uri base64。',
        'caveat':'测活视角=GitHub Actions 境外 runner（非用户国内网络），仅 TCP/TLS 握手证据；完整可用性需客户端导入实测。sevcator 灌水源已从佐证排除。'}
    (out/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    ev=[{'host':n['host'],'port':n['port'],'proto':n['proto'],'tier':n['tier'],
         'probe':n.get('probe',{}).get('tier'),'repos':n['repos']} for n in usable]
    (out/'evidence.json').write_text(json.dumps(ev,ensure_ascii=False),encoding='utf-8')
    print(f'exported {len(list(out.glob("*")))} files',flush=True)
    for f in sorted(out.iterdir()): print(f'  {f.name}: {f.stat().st_size}B',flush=True)

if __name__=='__main__': main()
