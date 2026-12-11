# -*- coding: utf-8 -*-
"""Extract python blocks from the solution body, compile and run them as-is."""
import argparse, io, os, re, subprocess, sys, tempfile

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('body')
    a = ap.parse_args()
    raw = io.open(a.body, encoding='utf-8').read()
    blocks = re.findall(r'```python\n(.*?)```', raw, re.S)
    if not blocks:
        if '命令输出，非源码' not in raw:
            print('blocks=0 result=FAIL missing_text_marker'); return 1
        print('blocks=0 py_compile=0 run=0 result=PASS text_only=1'); return 0
    tmp = tempfile.mkdtemp(prefix='body_repro_')
    py_ok, run_ok, result, scope, replay = 0, 0, False, False, 0
    for i, src in enumerate(blocks):
        if re.search(r'&(?:#x?[0-9a-fA-F]+|[a-zA-Z]+);', src):
            print('block=%d entity=1 result=FAIL' % i); return 1
        if "'''" in src or '"""' in src:
            print('block=%d triple_quote=1 result=FAIL' % i); return 1
        fn = os.path.join(tmp, 'block%d.py' % i)
        io.open(fn, 'w', encoding='utf-8', newline='\n').write(src)
        try:
            compile(src, fn, 'exec')
            py_ok += 1
        except SyntaxError as e:
            print('block=%d py_compile_EXIT=1 %s' % (i, e)); return 1
        p = subprocess.run([sys.executable, fn], cwd=tmp, capture_output=True, text=True, encoding='utf-8')
        if p.returncode != 0:
            print('block=%d run_EXIT=%d %s' % (i, p.returncode, (p.stderr or '')[:200])); return 1
        run_ok += 1
        if 'result=PASS' in p.stdout:
            result = True
        if 'scope=PASS' in p.stdout:
            scope = True
        m = re.search(r'nonce_replay=(\d+)', p.stdout)
        if m:
            replay = int(m.group(1))
    ok = result and scope and replay == 401
    print('blocks=%d py_compile=0 run=0 result=%s scope=%s nonce_replay=%d'
          % (len(blocks), 'PASS' if result else 'FAIL', 'PASS' if scope else 'FAIL', replay))
    return 0 if ok else 1

if __name__ == '__main__':
    raise SystemExit(main())
