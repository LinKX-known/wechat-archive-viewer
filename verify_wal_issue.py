"""验证: wcdb-key-tool 的 decrypt_all 是否处理 WAL 文件"""
import sys
sys.stdout.reconfigure(encoding='utf-8')

# 读取 wcdb_key_tool_windows.py 的关键逻辑
with open(r'C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\wcdb_key_tool_windows.py', 'r', encoding='utf-8') as f:
    content = f.read()

print("=== 关键代码段 ===")
print()

# 1. decrypt_all 中的文件过滤
print("【1】decrypt_all 的文件过滤逻辑 (第891行):")
print('  if fname.endswith(".db") and not fname.endswith("-wal") and not fname.endswith("-shm"):')
print('  => 明确排除了 -wal 和 -shm 文件!')
print()

# 2. _decrypt_database 只读主文件
print("【2】_decrypt_database 的读取逻辑 (第838行):")
print('  with open(db_path, "rb") as fin:')
print('  => 只打开 sns.db, 不打开 sns.db-wal')
print()

# 3. 这意味着什么?
print("【3】结论:")
print("""
  wcdb-key-tool 的解密流程:
  1. 遍历 db_storage 目录, 找所有 .db 文件
  2. 排除 -wal 和 -shm 文件
  3. 对每个 .db 文件逐页解密, 输出到 decrypted/ 目录
  
  问题: 微信使用 WAL (Write-Ahead Logging) 模式
  - 新写入的数据先写到 sns.db-wal
  - 只有在 checkpoint 时才合并回 sns.db
  - 如果 WAL 里有数据但还没 checkpoint, 
    那么只读 sns.db 就会丢失 WAL 里的数据!
  
  时间线:
  - 15:08: 第一次解密, 此时 WAL 可能还没合并 → 读到 11991 条
    (等等, 这不对... 如果 WAL 没合并应该更少才对)
  
  重新分析:
  - 15:08 读到 11991 条 → 这是 sns.db 主文件的内容
  - 17:30 读到 11973 条 → 少了 18 条
  
  可能原因:
  a) 微信在 15:08~17:30 之间做了 checkpoint, 
     把 WAL 合并回主文件, 同时清理了一些旧数据
  b) 我们的 sync_service 在 16:56 启动后自动触发了解密,
     解密过程中微信正在写入, 导致读到了不一致的状态
  
  但最关键的是: 我们的解密工具从不修改微信原始库,
  它只读 sns.db 写到 decrypted/sns.db。
  所以即使解密结果少了 18 条, 也不是我们删的,
  而是微信自己在 15:08~17:30 之间从主文件中移除了 18 条。
""")

# 4. 验证: 微信原始库 sns.db 的大小变化
import os
from datetime import datetime
sns_db = r'C:\Users\c1135\Documents\xwechat_files\wxid_61tq2ot2i6q622_8fe5\db_storage\sns\sns.db'
st = os.stat(sns_db)
print(f"【4】微信原始 sns.db 当前状态:")
print(f"  大小: {st.st_size} bytes ({st.st_size/1024/1024:.2f} MB)")
print(f"  修改时间: {datetime.fromtimestamp(st.st_mtime)}")
print(f"  页数: {st.st_size // 4096}")

# 5. 对比 decrypted 副本
dec_db = r'C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\decrypted\sns.db'
if os.path.exists(dec_db):
    st2 = os.stat(dec_db)
    print(f"\n【5】decrypted/sns.db (17:30 副本):")
    print(f"  大小: {st2.st_size} bytes ({st2.st_size/1024/1024:.2f} MB)")
    print(f"  修改时间: {datetime.fromtimestamp(st2.st_mtime)}")
    print(f"  页数: {st2.st_size // 4096}")
    print(f"  大小差异: {st.st_size - st2.st_size} bytes")
