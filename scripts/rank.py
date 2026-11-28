# ═══════════════════════════════════════════════════════════════
# rank.py — 源信誉 + 跨仓库佐证 + 灌水源降权（保留完整 uri）
# ═══════════════════════════════════════════════════════════════
"""去重 + 源信誉 + 分层。保留 uri，供 probe/export 使用。"""
import json, re, collections
from pathlib import Path

SEVECATOR = 'sevcator/5ubscrpt10n'

def repo_of(url):
    if 'raw.githubusercontent.com/' in url:
        p = url.split('raw.githubusercontent.com/', 1)[1].split('/')
        if len(p) >= 2: return p[0] + '/' + p[1]
    m = re.search(r'https?://([^/]+)', url)
    return m.group(1) if m else url[:40]

def main():
    base = Path(__file__).resolve().parents[1]
    nodes = json.loads((base/'data'/'nodes_full.json').read_text(encoding='utf-8'))
    bykey = {}
    for n in nodes:
        k = (n['host'], n['port'])
        repos = {repo_of(n.get('source_url',''))}
        if k not in bykey:
            bykey[k] = {'host':n['host'],'port':n['port'],'proto':n['proto'],
                        'uri':n['uri'],'name':n['name'],'sources':set(repos)}
        else:
            bykey[k]['sources'] |= repos
            if n['uri'] and not bykey[k]['uri']:
                bykey[k]['uri'] = n['uri']; bykey[k]['proto'] = n['proto']
    out = []
    for k, n in bykey.items():
        nonspam = n['sources'] - {SEVECATOR}
        n['repos'] = sorted(n['sources'])
        n['repo_count'] = len(nonspam)
        n['spam_only'] = (len(nonspam)==0 and SEVECATOR in n['sources'])
        if n['repo_count'] >= 2: n['tier']='L1_crossrepo'
        elif n['repo_count']==1: n['tier']='L0_single'
        else: n['tier']='L0_spam' if n['spam_only'] else 'L0_single'
        n['sources'] = sorted(n['sources'])
        out.append(n)
    (base/'data'/'nodes_ranked.json').write_text(json.dumps(out,ensure_ascii=False),encoding='utf-8')
    c = collections.Counter(n['tier'] for n in out)
    print(f'total {len(out)}; tiers={dict(c)}; with_uri={sum(1 for n in out if n["uri"])}', flush=True)

if __name__=='__main__':
    main()
