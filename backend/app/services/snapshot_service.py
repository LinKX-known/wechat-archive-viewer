"""快照服务: 定期保存朋友圈数据, 防止微信本地清理造成永久丢失

原理: 微信会清理 SnsTimeLine 里的历史行(本地缓存回收), 但 SnsTopItem_1 仍保留索引。
我们把每次解密后的 SnsTimeLine 内容压缩存档, 之后即使微信删了, 也能从存档补回。
"""
import gzip
import hashlib
import json
import os
import sqlite3
import threading
from pathlib import Path
from typing import Optional

_this = Path(__file__).resolve()
PROJECT_ROOT = _this.parent.parent.parent
SNAP_DIR = PROJECT_ROOT / "snapshots"
SNAP_DIR.mkdir(parents=True, exist_ok=True)

MAX_SNAPSHOTS = 10          # 最多保留的存档份数
_lock = threading.Lock()
_last_hash: Optional[str] = None


def _db_path() -> Path:
    from app.core.config import settings
    return settings.decrypted_db_path / "sns" / "sns.db"


def _file_hash(p: Path) -> str:
    h = hashlib.md5()
    try:
        with open(p, 'rb') as f:
            # 只抽样头部/中部/尾部，避免每次读 90MB
            size = p.stat().st_size
            for off in (0, size // 2, max(0, size - 65536)):
                f.seek(off)
                h.update(f.read(65536))
            h.update(str(size).encode())
    except Exception:
        return ''
    return h.hexdigest()


def take_snapshot(force: bool = False) -> Optional[Path]:
    """把当前 SnsTimeLine 的 (tid, user_name, content) 压缩存一份。
    内容与上一份相同则跳过。返回新存档路径或 None。"""
    global _last_hash
    db = _db_path()
    if not db.exists():
        return None

    with _lock:
        cur_hash = _file_hash(db)
        if not force and cur_hash and cur_hash == _last_hash:
            return None

        rows = []
        try:
            conn = sqlite3.connect(str(db))
            conn.text_factory = bytes
            for tid, uname, content in conn.execute(
                "SELECT tid, user_name, content FROM SnsTimeLine"
            ):
                if isinstance(uname, bytes):
                    uname = uname.decode('utf-8', errors='replace')
                if isinstance(content, bytes):
                    content = content.decode('utf-8', errors='replace')
                rows.append({"tid": tid, "u": uname, "c": content})
            conn.close()
        except Exception as e:
            print(f"[snapshot] read failed: {e}")
            return None

        if not rows:
            return None

        from datetime import datetime
        ts = datetime.now().strftime('%Y%m%d_%H%M%S')
        out = SNAP_DIR / f"sns_rows_{ts}.jsonl.gz"
        try:
            with gzip.open(out, 'wt', encoding='utf-8', compresslevel=6) as f:
                for r in rows:
                    f.write(json.dumps(r, ensure_ascii=False) + "\n")
        except Exception as e:
            print(f"[snapshot] write failed: {e}")
            return None

        _last_hash = cur_hash
        size_mb = out.stat().st_size / 1024 / 1024
        print(f"[snapshot] saved {len(rows)} rows -> {out.name} ({size_mb:.1f}MB)")
        _prune()
        _append_history(len(rows))
        return out


HISTORY_FILE = SNAP_DIR / "count_history.jsonl"


def _append_history(row_count: int):
    """记录每次观察到的行数，用于发现'数量下降'（数据被清理）的时刻"""
    try:
        from datetime import datetime
        rec = {"ts": datetime.now().isoformat(timespec='seconds'), "rows": row_count}
        # 与上一次对比
        prev = None
        if HISTORY_FILE.exists():
            try:
                with open(HISTORY_FILE, 'r', encoding='utf-8') as f:
                    lines = [l for l in f if l.strip()]
                if lines:
                    prev = json.loads(lines[-1]).get("rows")
            except Exception:
                pass
        if prev is not None and row_count < prev:
            rec["delta"] = row_count - prev
            rec["warning"] = "count_decreased"
            print(f"[snapshot] ⚠️ 朋友圈总数下降: {prev} -> {row_count} ({row_count-prev})")
        with open(HISTORY_FILE, 'a', encoding='utf-8') as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except Exception as e:
        print(f"[snapshot] history write failed: {e}")


def get_history(limit: int = 200) -> list:
    out = []
    if HISTORY_FILE.exists():
        try:
            with open(HISTORY_FILE, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        out.append(json.loads(line))
                    except Exception:
                        continue
        except Exception:
            pass
    return out[-limit:]


def _prune():
    files = sorted(SNAP_DIR.glob("sns_rows_*.jsonl.gz"))
    for f in files[:-MAX_SNAPSHOTS]:
        try:
            f.unlink()
            print(f"[snapshot] pruned {f.name}")
        except Exception:
            pass


def load_extra_rows(existing_tids: set, max_files: int = MAX_SNAPSHOTS) -> list:
    """从历史存档中挑出当前库里没有的帖子（按 tid 去重，保留最新一份）"""
    files = sorted(SNAP_DIR.glob("sns_rows_*.jsonl.gz"))
    if not files:
        return []

    # 从旧到新读取，后来者覆盖同 tid 的旧记录
    merged = {}
    for f in files[-max_files:]:
        try:
            with gzip.open(f, 'rt', encoding='utf-8') as fh:
                for line in fh:
                    try:
                        r = json.loads(line)
                    except Exception:
                        continue
                    tid = r.get("tid")
                    if tid is None:
                        continue
                    if tid in existing_tids:
                        continue
                    merged[tid] = r
        except Exception as e:
            print(f"[snapshot] load failed {f.name}: {e}")

    out = [{"tid": t, "u": r.get("u", ""), "c": r.get("c", "")} for t, r in merged.items()]
    if out:
        print(f"[snapshot] recovered {len(out)} posts from {len(files)} snapshot(s)")
    return out


def get_stats() -> dict:
    files = sorted(SNAP_DIR.glob("sns_rows_*.jsonl.gz"))
    total = sum(f.stat().st_size for f in files)
    return {
        "snapshot_count": len(files),
        "total_mb": round(total / 1024 / 1024, 1),
        "files": [f.name for f in files[-5:]],
        "dir": str(SNAP_DIR),
    }
