# ═══════════════════════════════════════════════════════════════
# collect.py — 采集订阅原文（API 遇 403 全局熔断 / raw 短超时 / gh-proxy 兜底）
# v2: 匿名 GitHub API 60/h，一次 403 后全线程停试 API，避免 903×3 次无效请求
# ═══════════════════════════════════════════════════════════════
"""采集订阅原文。种子来自 mermeroo SUB LINKS + 已知聚合仓库。
通道：GitHub API contents(base64,带全局 403 熔断) -> raw 直连 -> gh-proxy 镜像。
"""
import json, re, base64, threading, urllib.request, urllib.error, concurrent.futures, os
from pathlib import Path

GITHUB_API = 'https://api.github.com'
RAW = 'https://raw.githubusercontent.com'
GHPROXY = 'https://gh-proxy.com/https://raw.githubusercontent.com'
GHPROXIES = [
    'https://gh-proxy.com/https://raw.githubusercontent.com',
    'https://ghproxy.net/https://raw.githubusercontent.com',
    'https://ghfast.top/https://raw.githubusercontent.com',
]
UA = {'User-Agent': 'node-harvest/2.0', 'Accept': 'application/vnd.github+json'}
GITHUB_TOKEN = __import__('os').environ.get('GITHUB_TOKEN', '').strip()
AUTH = {'Authorization': 'Bearer ' + GITHUB_TOKEN} if GITHUB_TOKEN else {}
API_SLEEP = 0.15  # 带 token 也轻量节流，避免 903 并发猛冲被风控
API_OFF = threading.Event()   # 全局：一旦 403/429 即置位，所有线程跳过 API

def http_get(url, timeout=10, headers=None):
    h = dict(UA)
    if headers: h.update(headers)
    req = urllib.request.Request(url, headers=h)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()

class RateLimited(Exception):
    pass

def api_get(url, timeout=10):
    h = dict(UA); h.update(AUTH)
    req = urllib.request.Request(url, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        if e.code == 401:
            print('[collect] GITHUB_TOKEN invalid (401), API channel off', flush=True)
            API_OFF.set()
            raise RateLimited('401 bad token')
        if e.code in (403, 429):
            raise RateLimited(str(e.code))
        raise

def raw_to_api(url):
    m = re.match(r'https?://raw\.githubusercontent\.com/([^/]+)/([^/]+)/([^/]+)/(.*)', url)
    if not m: return None
    return m.groups()  # owner, repo, ref, path

def fetch_one(url):
    """Proxy-first for raw.githubusercontent; direct for others; API fallback."""
    m = re.match(r'https?://raw\.githubusercontent\.com/(.+)', url)
    if m:
        tail = m.group(1)
        if os.environ.get('DIRECT_FIRST') == '1':
            try:
                txt = http_get(RAW + '/' + tail, timeout=8).decode('utf-8', 'ignore')
                if txt.strip():
                    return url, txt, 'direct', None
            except Exception:
                pass
        for i, gp in enumerate(GHPROXIES):
            try:
                txt = http_get(gp + '/' + tail, timeout=8).decode('utf-8', 'ignore')
                if txt.strip():
                    return url, txt, 'proxy%d' % i, None
            except Exception:
                continue
        if not API_OFF.is_set():
            api = raw_to_api(url)
            if api:
                owner, repo, ref, path = api
                for branch in list(dict.fromkeys([ref, 'main', 'master'])):
                    au = f'{GITHUB_API}/repos/{owner}/{repo}/contents/{path}?ref={branch}'
                    try:
                        data = json.loads(api_get(au, timeout=8).decode('utf-8'))
                        if isinstance(data, dict) and data.get('content'):
                            txt = base64.b64decode(data['content']).decode('utf-8', 'ignore')
                            return url, txt, 'api:' + branch, None
                    except RateLimited:
                        API_OFF.set()
                        break
                    except Exception:
                        pass
        return url, '', 'fail', 'proxy+api failed'
    try:
        txt = http_get(url, timeout=8).decode('utf-8', 'ignore')
        if txt.strip():
            return url, txt, 'direct', None
    except Exception as e:
        return url, '', 'fail', str(e)[:80]
    return url, '', 'fail', 'no channel'

def load_seeds(seed_file):
    return [l.strip() for l in Path(seed_file).read_text(encoding='utf-8').splitlines()
            if l.strip().startswith('http')]

def main():
    base = Path(__file__).resolve().parents[1]
    seeds = load_seeds(base / 'data' / 'sub_urls.txt')
    print(f'seeds: {len(seeds)} token={"yes" if GITHUB_TOKEN else "no"} api_off={API_OFF.is_set()}', flush=True)
    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:
        futs = {ex.submit(fetch_one, u): u for u in seeds}
        for i, f in enumerate(concurrent.futures.as_completed(futs), 1):
            results.append(f.result())
            if i % 100 == 0:
                print(f'  fetched {i}/{len(seeds)} api_off={API_OFF.is_set()}', flush=True)
    ok = [r for r in results if r[2] != 'fail']
    chans = {}
    for r in results: chans[r[2]] = chans.get(r[2], 0) + 1
    out = base / 'data' / 'raw_subs.json'
    out.write_text(json.dumps([{'url':u,'text':t,'channel':c} for u,t,c,e in ok], ensure_ascii=False), encoding='utf-8')
    print(f'saved {len(ok)} subs to {out.name}; channels={chans}', flush=True)

if __name__ == '__main__':
    main()
