# ═══════════════════════════════════════════════════════════════
# parse.py — 从订阅原文提取完整 uri（vmess/ss/ssr/trojan/vless/hy2/tuic）
# 自动识别 base64 整包订阅并解码；保留完整 uri 原文
# ═══════════════════════════════════════════════════════════════
"""解析订阅原文为结构化节点，保留完整分享链接。"""
import json, re, base64, urllib.parse
from pathlib import Path

def b64url(s):
    s = s.replace('-','+').replace('_','/')
    s += '=' * (-len(s) % 4)
    return base64.b64decode(s)

def maybe_decode(text):
    """订阅常是整包 base64。若看不到 '://' 但像 base64，解一次。"""
    t = text.strip()
    if '://' in t: return text            # 已是明文
    if t.startswith('<!DOCTYPE') or t.startswith('<html'): return ''  # HTML 页非订阅
    # 试 base64 解码
    s = t.replace('\n','').replace('\r','').replace(' ','')
    if not re.match(r'^[A-Za-z0-9+/=_-]+$', s): return ''
    try:
        dec = base64.b64decode(s + '='*(-len(s)%4)).decode('utf-8','ignore')
        return dec if '://' in dec else ''
    except Exception:
        return ''

def parse_uri(line):
    line = line.strip()
    if not line: return None
    proto = line.split('://', 1)[0].lower() if '://' in line else ''
    try:
        if proto == 'vmess':
            d = json.loads(b64url(line.split('://',1)[1]))
            return {'uri':line,'proto':'vmess','host':d.get('add',''),'port':int(d.get('port',0)),'name':d.get('ps','')}
        if proto == 'ss':
            body = line.split('://',1)[1]
            if '#' in body: body = body.split('#',1)[0]
            if '@' in body:
                hostinfo = body.rsplit('@',1)[1]
            else:
                dec = b64url(body).decode('utf-8','ignore')
                hostinfo = dec.rsplit('@',1)[1]
            hp = hostinfo.rsplit(':',1)
            return {'uri':line,'proto':'ss','host':hp[0],'port':int(hp[1]) if len(hp)>1 else 0,'name':''}
        if proto == 'ssr':
            dec = b64url(line.split('://',1)[1]).decode('utf-8','ignore')
            parts = dec.split(':')
            return {'uri':line,'proto':'ssr','host':parts[0],'port':int(parts[1]) if len(parts)>1 else 0,'name':''}
        if proto in ('trojan','vless','hysteria','hysteria2','hy2','tuic'):
            body = line.split('://',1)[1]
            name = ''
            if '#' in body:
                body, name = body.split('#',1)
                name = urllib.parse.unquote(name)
            hostport = body.split('@',1)[1].split('/',1)[0] if '@' in body else body.split('/',1)[0]
            if hostport.startswith('['):
                host = hostport.split(']')[0]+']'
                port = int(hostport.split(']:',1)[1]) if ']:' in hostport else 0
            else:
                hp = hostport.rsplit(':',1)
                host = hp[0]; port = int(hp[1]) if len(hp)>1 else 0
            pmap = {'hysteria2':'hy2','hysteria':'hy2'}
            return {'uri':line,'proto':pmap.get(proto,proto),'host':host,'port':port,'name':name}
    except Exception:
        return None
    return None

def parse_text(text):
    text = maybe_decode(text)
    if not text: return []
    out = []
    for ln in text.splitlines():
        if '://' in ln:
            n = parse_uri(ln)
            if n and n['host']: out.append(n)
    if 'server:' in text and 'port:' in text:
        for b in re.split(r'\n\s*-\s*', text):
            if 'server:' not in b or 'port:' not in b: continue
            host = re.search(r'server:\s*["\']?([^"\'\s,]+)', b)
            port = re.search(r'port:\s*["\']?(\d+)', b)
            typ = re.search(r'type:\s*["\']?(\w+)', b)
            if host and port:
                out.append({'uri':'','proto':(typ.group(1) if typ else 'clash'),
                            'host':host.group(1),'port':int(port.group(1)),'name':''})
    seen = {}
    for n in out:
        k = (n['host'], n['port'])
        if k not in seen or (n['uri'] and not seen[k]['uri']):
            seen[k] = n
    return list(seen.values())

def main():
    base = Path(__file__).resolve().parents[1]
    subs = json.loads((base/'data'/'raw_subs.json').read_text(encoding='utf-8'))
    allnodes = []
    for s in subs:
        for n in parse_text(s['text']):
            n['source_url'] = s['url']; n['channel'] = s['channel']
            allnodes.append(n)
    (base/'data'/'nodes_full.json').write_text(json.dumps(allnodes,ensure_ascii=False),encoding='utf-8')
    from collections import Counter
    c = Counter(n['proto'] for n in allnodes)
    withuri = sum(1 for n in allnodes if n['uri'])
    print(f'total {len(allnodes)} nodes, {withuri} with uri; proto={dict(c)}', flush=True)

if __name__ == '__main__':
    main()
