"""严格审查: 15:08~17:30 之间我们的所有操作, 是否可能导致 SnsTimeLine 行数减少"""
import sys, os, sqlite3, json, shutil
from pathlib import Path
from datetime import datetime
sys.stdout.reconfigure(encoding='utf-8')

print("=" * 80)
print("审查: 我们的操作是否导致 SnsTimeLine 数据减少")
print("=" * 80)

# ============================================================
# 1. 列出 15:08~17:30 之间的所有 git commit 及其改动文件
# ============================================================
print("\n【1】15:08~17:30 之间的 git commits:")
print("-" * 80)

import subprocess
result = subprocess.run(
    ['git', 'log', '--format=%H %ai %s', '--after=2026-12-01T15:00:00+08:00', '--before=2026-12-01T17:40:00+08:00'],
    capture_output=True, cwd=r'C:\Users\c1135\Desktop\WECHAT'
)
out = result.stdout.decode('utf-8', errors='replace').strip()
commits = out.split('\n') if out else []
for c in commits:
    print(f"  {c}")

# 每个 commit 改了哪些文件
print("\n  各 commit 改动的文件:")
for line in commits:
    if not line.strip():
        continue
    sha = line.split()[0]
    msg = ' '.join(line.split()[3:])
    r2 = subprocess.run(
        ['git', 'show', '--stat', '--format=', sha],
        capture_output=True, cwd=r'C:\Users\c1135\Desktop\WECHAT'
    )
    stat_out = r2.stdout.decode('utf-8', errors='replace').strip()
    files = [l.strip() for l in stat_out.split('\n') if l.strip() and '|' in l]
    print(f"\n  [{sha[:7]}] {msg}")
    for f in files:
        print(f"    {f}")

# ============================================================
# 2. 检查这些 commit 里是否有任何代码写入了微信目录或 decrypted 目录的 sns.db
# ============================================================
print("\n\n【2】检查是否有代码写入微信原始库或 decrypted/sns.db:")
print("-" * 80)

# 搜索所有 backend Python 文件中的写操作
import re
backend_dir = Path(r'C:\Users\c1135\Desktop\WECHAT\backend')
write_patterns = [
    r'INSERT\s+INTO',
    r'UPDATE\s+\w+\s+SET',
    r'DELETE\s+FROM',
    r'\.execute\s*\(\s*["\'].*(?:INSERT|UPDATE|DELETE)',
    r'shutil\.(copy|move)\s*\(.*(?:sns|xwechat)',
    r'open\s*\(.*(?:sns|xwechat).*["\']w',
    r'\.write_bytes',
]

found_writes = []
for py_file in backend_dir.rglob('*.py'):
    try:
        content = py_file.read_text(encoding='utf-8', errors='replace')
    except Exception:
        continue
    for i, line in enumerate(content.split('\n'), 1):
        for pat in write_patterns:
            if re.search(pat, line, re.IGNORECASE):
                # 排除注释和字符串
                stripped = line.strip()
                if stripped.startswith('#'):
                    continue
                found_writes.append((str(py_file.relative_to(backend_dir)), i, line.strip()))

if found_writes:
    print(f"  找到 {len(found_writes)} 处潜在写操作:")
    for f, ln, code in found_writes:
        print(f"    {f}:{ln}  {code[:100]}")
else:
    print("  未找到任何写操作 ✅")

# ============================================================
# 3. 检查 wcdb-key-tool 的解密脚本是否会修改原库
# ============================================================
print("\n\n【3】检查 wcdb-key-tool 解密脚本:")
print("-" * 80)

tool_path = Path(r'C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\wcdb_key_tool_windows.py')
if tool_path.exists():
    content = tool_path.read_text(encoding='utf-8', errors='replace')
    # 查找所有写操作
    for i, line in enumerate(content.split('\n'), 1):
        stripped = line.strip()
        if any(kw in stripped.lower() for kw in ['insert', 'update ', 'delete ', 'checkpoint', 'wal_checkpoint', 'pragma journal']):
            if not stripped.startswith('#'):
                print(f"  ⚠️  {tool_path.name}:{i}  {stripped[:100]}")
    
    # 查找输出路径
    for i, line in enumerate(content.split('\n'), 1):
        if 'decrypt' in line.lower() and ('out' in line.lower() or 'save' in line.lower() or 'write' in line.lower()):
            print(f"  📝 {tool_path.name}:{i}  {line.strip()[:100]}")
else:
    print("  文件不存在")

# ============================================================
# 4. 检查 wechatauto 库是否在 15:08~17:30 之间修改了微信库
# ============================================================
print("\n\n【4】检查 wechatauto 缓存目录的文件时间:")
print("-" * 80)

wa_dir = Path(r'C:\Users\c1135\AppData\Local\Temp\wechatauto_db\wxid_61tq2ot2i6q622_8fe5')
if wa_dir.exists():
    for f in sorted(wa_dir.iterdir()):
        st = f.stat()
        t = datetime.fromtimestamp(st.st_mtime)
        marker = ""
        if 15*60 <= t.hour*60+t.minute <= 17*60+30:
            marker = " ← 15:00~17:30 之间修改!"
        print(f"  {t:%H:%M:%S}  {st.st_size/1024/1024:>8.1f}MB  {f.name}{marker}")
else:
    print("  目录不存在")

# ============================================================
# 5. 检查微信原始库 sns.db 的修改时间历史
# ============================================================
print("\n\n【5】微信原始 sns.db 当前状态:")
print("-" * 80)

sns_dir = Path(r'C:\Users\c1135\Documents\xwechat_files\wxid_61tq2ot2i6q622_8fe5\db_storage\sns')
for f in sorted(sns_dir.iterdir()):
    st = f.stat()
    print(f"  {f.name:<14} {st.st_size/1024/1024:>8.1f}MB  修改 {datetime.fromtimestamp(st.st_mtime):%m-%d %H:%M:%S}")

# ============================================================
# 6. 关键问题: 15:08 时总量 11991, 17:30 时 11973, 差了 18 条
#    这 18 条是在哪个操作之间消失的?
# ============================================================
print("\n\n【6】15:08→17:30 之间的操作时间线 vs 数据量变化:")
print("-" * 80)
print("""
  时间        操作                                    数据量(推测)
  ─────────────────────────────────────────────────────────────
  15:08       git commit "加载全部11991条"              11,991
  15:08~16:00 修复SQL变量超限/XML转义/视频token等bug     ?
  16:00       git commit "CDN下载+ISAAC-64 WASM解密"    ?
  16:16       git commit "ISAAC key字符串传递"           ?
  16:24       git commit "修复无限滚动重复"              ?
  16:45       git commit "修复SQL变量超限/分批查询"      ?
  16:56       git commit "实时同步-文件监控自动重新解密"  ?  ← 可疑!
  17:04       git commit "WASM进程复用+预缓存"           ?
  17:15       git commit "同步不再强制刷新"              ?
  17:30       decrypted/sns.db 修改时间                 11,973
  17:36       git commit "确认晚夜玉衡50条+80条互动"     11,973
  
  关键嫌疑: 16:56 的 "实时同步-文件监控自动重新解密"
  这个功能会调用 wcdb-key-tool 重新解密微信库
""")

# ============================================================
# 7. 检查 16:56 那个 commit 的具体代码
# ============================================================
print("\n【7】16:56 commit (实时同步) 的具体改动:")
print("-" * 80)

r3 = subprocess.run(
    ['git', 'show', '16:56'.join(['']), '--stat', '--format='],
    capture_output=True, text=True, cwd=r'C:\Users\c1135\Desktop\WECHAT'
)
# 用 commit message 搜索
r4 = subprocess.run(
    ['git', 'log', '--all', '--oneline', '--grep=实时同步'],
    capture_output=True, cwd=r'C:\Users\c1135\Desktop\WECHAT'
)
r4_out = r4.stdout.decode('utf-8', errors='replace').strip()
sync_commit = r4_out.split()[0] if r4_out else None
if sync_commit:
    print(f"  commit: {sync_commit}")
    r5 = subprocess.run(
        ['git', 'show', sync_commit, '--format=', '--', '*.py'],
        capture_output=True, cwd=r'C:\Users\c1135\Desktop\WECHAT'
    )
    diff = r5.stdout.decode('utf-8', errors='replace')
    # 只显示关键行
    for line in diff.split('\n'):
        if any(kw in line.lower() for kw in ['decrypt', 'sync', 'wal', 'checkpoint', 'write', 'copy', 'shutil', 'subprocess', 'wcdb']):
            print(f"  {line.rstrip()}")
else:
    print("  未找到该 commit")

# ============================================================
# 8. 检查 sync_service.py 中的解密逻辑
# ============================================================
print("\n\n【8】sync_service.py 中的解密调用链:")
print("-" * 80)

sync_file = backend_dir / 'app' / 'services' / 'sync_service.py'
if sync_file.exists():
    content = sync_file.read_text(encoding='utf-8', errors='replace')
    for i, line in enumerate(content.split('\n'), 1):
        if any(kw in line.lower() for kw in ['decrypt', 'wcdb', 'subprocess', 'shutil', 'copy', 'wal', 'checkpoint']):
            print(f"  {i:>4}: {line.rstrip()}")

print("\n" + "=" * 80)
print("结论待分析")
print("=" * 80)
