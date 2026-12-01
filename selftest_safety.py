"""数据安全自检: 验证只读保证 + 各保护机制是否生效"""
import sys, os, re, json, urllib.request
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

BASE = 'http://127.0.0.1:8000'
BACKEND = Path(r"C:\Users\c1135\Desktop\WECHAT\backend")
WX_DIR = r"C:\Users\c1135\Documents\xwechat_files"

print("=" * 72)
print("数据安全自检")
print("=" * 72)

# ---------- 1. 静态扫描: 是否有代码以写模式打开微信目录 ----------
print("\n[1] 静态扫描: 代码里是否存在写微信目录的操作")
bad = []
pat_write = re.compile(
    r'''(open\s*\([^)]*xwechat_files[^)]*['"](?:w|wb|r\+|a)['"]'''
    r'''|sqlite3\.connect\s*\(\s*[^)]*xwechat_files'''
    r'''|sqlcipher3\.connect\s*\(\s*[^)]*xwechat_files'''
    r'''|shutil\.(?:copy|copy2|move)\s*\([^)]*,\s*[^)]*xwechat_files'''
    r'''|\.unlink\(\)[^\n]*xwechat_files'''
    r'''|rmtree\([^)]*xwechat_files)''', re.I)

for py in BACKEND.rglob('*.py'):
    try:
        text = py.read_text(encoding='utf-8', errors='replace')
    except Exception:
        continue
    for i, line in enumerate(text.split('\n'), 1):
        s = line.strip()
        if s.startswith('#'):
            continue
        if pat_write.search(line):
            bad.append(f"{py.relative_to(BACKEND)}:{i}  {s[:110]}")

if bad:
    print(f"  ✗ 发现 {len(bad)} 处疑似写操作:")
    for b in bad:
        print(f"    {b}")
else:
    print("  ✓ 未发现任何以写模式打开微信目录的代码")

# ---------- 2. 写操作目标白名单 ----------
print("\n[2] 写操作目标检查 (应全部落在项目内部或临时目录)")
allowed = ('image_cache', 'decrypted', 'snapshots', 'raw_archive', 'tmp_', 'Temp', 'temp')
targets = set()
for py in BACKEND.rglob('*.py'):
    try:
        text = py.read_text(encoding='utf-8', errors='replace')
    except Exception:
        continue
    for line in text.split('\n'):
        m = re.search(r'write_bytes|\.write\(|open\s*\([^,]+,\s*[\'"](?:w|wb)', line)
        if m:
            targets.add(line.strip()[:100])
print(f"  写操作语句 {len(targets)} 处, 抽查前 8 条:")
for t in list(targets)[:8]:
    print(f"    {t}")

# ---------- 3. 运行时保护状态 ----------
print("\n[3] 运行时保护状态 (/api/protection/status)")
try:
    r = urllib.request.urlopen(f'{BASE}/api/protection/status', timeout=30)
    st = json.loads(r.read().decode('utf-8'))
    for k, v in st.items():
        print(f"    {k}: {v}")
    ok = st.get('raw_archives', 0) >= 1 and st.get('snapshots', 0) >= 1
    print(f"  {'✓' if ok else '✗'} 原始库存档与内容快照{'均已建立' if ok else '未建立'}")
except Exception as e:
    print(f"  ✗ 查询失败: {e}")

# ---------- 4. 硬编码上限检查 ----------
print("\n[4] 检查是否还有硬编码的 limit 上限")
findings = []
for py in BACKEND.rglob('*.py'):
    try:
        text = py.read_text(encoding='utf-8', errors='replace')
    except Exception:
        continue
    for i, line in enumerate(text.split('\n'), 1):
        if re.search(r'get_moments\(\s*limit\s*=\s*\d+', line) or re.search(r'limit\s*=\s*10000', line):
            findings.append(f"{py.relative_to(BACKEND)}:{i}  {line.strip()[:90]}")
if findings:
    print(f"  ✗ 发现 {len(findings)} 处:")
    for f in findings:
        print(f"    {f}")
else:
    print("  ✓ 未发现会截断统计的硬编码 limit")

# ---------- 5. 下降告警记录 ----------
print("\n[5] 历史下降告警")
try:
    r = urllib.request.urlopen(f'{BASE}/api/protection/regressions', timeout=30)
    reg = json.loads(r.read().decode('utf-8'))
    print(f"  下降事件: {len(reg)} 次")
    for e in reg[-3:]:
        print(f"    {e.get('ts')}: {len(e.get('drops', []))} 个用户下降")
except Exception as e:
    print(f"  查询失败: {e}")

print("\n" + "=" * 72)
