# ═══════════════════════════════════════════════════════════════
# main.py — 编排：collect -> parse -> rank -> probe -> export
# 环境变量：
#   START_AT=probe|export|rank|collect  — 从某阶段开始（复用已缓存的 data 文件）
#   SKIP_COLLECT=1  — 跳过 collect（复用 data/raw_subs.json）
# ═══════════════════════════════════════════════════════════════
"""长期节点流水线入口。每天定时跑一次，产出订阅到 out/。"""
import subprocess, sys, time, os
from pathlib import Path

HERE = Path(__file__).resolve().parent
PIPELINE = ['collect.py','parse.py','rank.py','probe.py','export.py']

def run(script):
    print(f'\n===== {script} =====', flush=True)
    t = time.time()
    r = subprocess.run([sys.executable, str(HERE/script)], cwd=str(HERE.parent))
    if r.returncode != 0:
        print(f'FAILED {script} rc={r.returncode}', flush=True)
        sys.exit(r.returncode)
    print(f'done {script} in {time.time()-t:.1f}s', flush=True)

def main():
    t0 = time.time()
    start = os.environ.get('START_AT','').strip().lower().lstrip('.')
    order = list(PIPELINE)
    if start:
        target = start if start.endswith('.py') else start + '.py'
        if target in PIPELINE:
            order = PIPELINE[PIPELINE.index(target):]
            print(f'START_AT={start} -> {order}', flush=True)
        else:
            print(f'WARN unknown START_AT={start}, run all', flush=True)
    elif os.environ.get('SKIP_COLLECT') == '1':
        cache = HERE.parent / 'data' / 'raw_subs.json'
        if cache.exists():
            print(f'SKIP_COLLECT=1, using cache {cache.stat().st_size}B', flush=True)
            order = [s for s in order if s != 'collect.py']
    for script in order:
        run(script)
    print(f'\nALL DONE in {time.time()-t0:.1f}s', flush=True)

if __name__=='__main__':
    main()
