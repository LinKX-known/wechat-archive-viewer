"""
实时同步服务

监控微信加密数据库文件变化 → 自动重新解密 → 热重载后端内存数据 → SSE通知前端

工作流程:
1. FileWatcher 监控 db_storage/ 下所有 .db 文件的 mtime
2. 检测到变化后，调用 wcdb-key-tool 重新解密
3. 解密完成后，通知 DataService 重新加载内存数据
4. 通过 SSE 推送 sync 事件给前端
"""
import os
import subprocess
import threading
import time
from pathlib import Path
from typing import Callable, Optional

from app.core.config import settings


class SyncService:
    def __init__(self):
        self.wx_data_dir = Path(os.getenv(
            "WX_DATA_DIR",
            r"C:\Users\c1135\Documents\xwechat_files\wxid_61tq2ot2i6q622_8fe5"
        ))
        self.db_storage = self.wx_data_dir / "db_storage"
        self.decrypted_dir = settings.decrypted_db_path
        self.wcdb_tool = Path(r"C:\Users\c1135\Desktop\新建文件夹\wcdb-key-tool\wcdb_key_tool_windows.py")

        # File snapshots for change detection
        self._file_snapshots: dict[str, tuple[float, int]] = {}  # path -> (mtime, size)
        self._last_decrypt_time: float = 0
        self._decrypt_cooldown: float = 300  # 5 minutes between decrypts (was 60) - stability first
        self._last_db_hash: str = ""  # hash of decrypted DB files to detect real changes
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._auto_mode = False

        # Callbacks
        self._on_sync_complete: Optional[Callable] = None

        # SSE subscribers
        self._sse_queues: list = []
        self._sse_lock = threading.Lock()

        # Sync status
        self.status = "idle"  # idle | watching | decrypting | reloading | error
        self.last_sync_time: Optional[float] = None
        self.sync_count = 0
        self.last_error: Optional[str] = None

    def set_on_sync_complete(self, callback: Callable):
        self._on_sync_complete = callback

    def start(self, auto: bool = False):
        """Start the file watcher.
        auto=False (default): manual triggers only — max stability.
        auto=True: background polling (every 5s check, 5min decrypt cooldown).
        Calling again with auto=True upgrades an already-running manual instance."""
        if self._running and (self._auto_mode or not auto):
            return
        if self._running and auto and not self._auto_mode:
            # upgrade manual -> auto
            self._auto_mode = True
            self.status = "watching"
            self._thread = threading.Thread(target=self._watch_loop, daemon=True)
            self._thread.start()
            print("[sync] Upgraded to AUTO watch mode")
            return

        self._running = True
        self._auto_mode = auto
        self.status = "watching" if auto else "ready"
        if auto:
            self._thread = threading.Thread(target=self._watch_loop, daemon=True)
            self._thread.start()
            print("[sync] Auto-watch started (poll 5s, decrypt cooldown 5min)")
        else:
            self._file_snapshots = self._take_snapshot()
            print(f"[sync] Manual mode - {len(self._file_snapshots)} files tracked")

    def stop(self):
        self._running = False
        self.status = "idle"

    def _take_snapshot(self) -> dict[str, tuple[float, int]]:
        """Take snapshot of all .db files in db_storage"""
        snapshot = {}
        if not self.db_storage.exists():
            return snapshot
        for db_file in self.db_storage.rglob("*.db"):
            try:
                stat = db_file.stat()
                snapshot[str(db_file)] = (stat.st_mtime, stat.st_size)
            except OSError:
                continue
        return snapshot

    def _detect_changes(self) -> list[str]:
        """Compare current state with snapshot, return changed files"""
        current = self._take_snapshot()
        changed = []

        for path, (mtime, size) in current.items():
            old = self._file_snapshots.get(path)
            if old is None or old != (mtime, size):
                changed.append(path)

        self._file_snapshots = current
        return changed

    def _run_decrypt(self) -> bool:
        """Run wcdb-key-tool to re-decrypt databases"""
        if not self.wcdb_tool.exists():
            self.last_error = f"wcdb-key-tool not found: {self.wcdb_tool}"
            return False

        self.status = "decrypting"
        self._broadcast_sse({"event": "sync_status", "status": "decrypting"})

        try:
            # Run at LOW (idle) priority so decryption doesn't starve API requests
            creationflags = subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
            result = subprocess.run(
                [
                    "python", str(self.wcdb_tool),
                    "extract",
                    "--db-dir", str(self.db_storage),
                    "--decrypt",
                ],
                capture_output=True,
                timeout=180,
                cwd=str(self.wcdb_tool.parent),
                creationflags=creationflags,
            )
            # Best-effort: lower the process priority isn't possible post-run; instead we
            # rely on the long cooldown + manual trigger to keep things stable.
            if result.returncode == 0:
                print(f"[sync] Decrypt successful")
                return True
            else:
                stderr = result.stderr.decode('utf-8', errors='replace')[-500:]
                self.last_error = f"Decrypt failed (exit {result.returncode}): {stderr}"
                print(f"[sync] Decrypt failed: {self.last_error}")
                return False
        except subprocess.TimeoutExpired:
            self.last_error = "Decrypt timed out (180s)"
            print(f"[sync] {self.last_error}")
            return False
        except Exception as e:
            self.last_error = str(e)
            print(f"[sync] Decrypt error: {e}")
            return False

    def _watch_loop(self):
        """Main watch loop - runs in background thread"""
        # Take initial snapshot
        self._file_snapshots = self._take_snapshot()
        print(f"[sync] Initial snapshot: {len(self._file_snapshots)} db files")

        while self._running:
            try:
                time.sleep(5)  # Check every 5 seconds

                changed = self._detect_changes()
                if not changed:
                    continue

                # Cooldown: don't decrypt too frequently
                now = time.time()
                if now - self._last_decrypt_time < self._decrypt_cooldown:
                    continue

                print(f"[sync] Detected {len(changed)} changed files, starting decrypt...")
                self._broadcast_sse({
                    "event": "sync_status",
                    "status": "decrypting",
                    "changed_files": len(changed),
                })

                success = self._run_decrypt()
                self._last_decrypt_time = time.time()

                if success:
                    # Check if decrypted data actually changed
                    import hashlib
                    db_hash = self._compute_decrypted_hash()
                    if db_hash == self._last_db_hash:
                        print(f"[sync] Decrypt done but data unchanged, skipping reload")
                        self.status = "watching"
                        self._broadcast_sse({"event": "sync_status", "status": "watching"})
                        continue

                    self._last_db_hash = db_hash

                    # Notify data service to reload
                    self.status = "reloading"
                    self._broadcast_sse({"event": "sync_status", "status": "reloading"})

                    if self._on_sync_complete:
                        self._on_sync_complete()

                    self.sync_count += 1
                    self.last_sync_time = time.time()
                    self.status = "watching"
                    self.last_error = None

                    self._broadcast_sse({
                        "event": "sync_complete",
                        "sync_count": self.sync_count,
                        "timestamp": self.last_sync_time,
                    })
                    print(f"[sync] Sync #{self.sync_count} complete")
                else:
                    self.status = "error"
                    self._broadcast_sse({
                        "event": "sync_error",
                        "error": self.last_error,
                    })

            except Exception as e:
                print(f"[sync] Watch loop error: {e}")
                time.sleep(10)

    def _compute_decrypted_hash(self) -> str:
        """Compute a quick hash of decrypted DB files to detect real changes"""
        import hashlib
        h = hashlib.md5()
        if not self.decrypted_dir.exists():
            return ""
        for db_file in sorted(self.decrypted_dir.rglob("*.db")):
            try:
                stat = db_file.stat()
                h.update(f"{db_file.name}:{stat.st_size}:{stat.st_mtime_ns}".encode())
            except OSError:
                continue
        return h.hexdigest()

    def manual_sync(self) -> dict:
        """Trigger a manual sync (for API endpoint)"""
        if self.status == "decrypting":
            return {"status": "busy", "message": "Sync already in progress"}

        changed = self._detect_changes()
        success = self._run_decrypt()
        self._last_decrypt_time = time.time()

        if success and self._on_sync_complete:
            self._on_sync_complete()
            self.sync_count += 1
            self.last_sync_time = time.time()
            self.status = "watching"
            self._broadcast_sse({
                "event": "sync_complete",
                "sync_count": self.sync_count,
                "timestamp": self.last_sync_time,
            })

        return {
            "status": "ok" if success else "error",
            "changed_files": len(changed),
            "sync_count": self.sync_count,
            "error": self.last_error,
        }

    def get_status(self) -> dict:
        from datetime import datetime
        return {
            "status": self.status,
            "sync_count": self.sync_count,
            "last_sync_time": datetime.fromtimestamp(self.last_sync_time).isoformat() if self.last_sync_time else None,
            "last_error": self.last_error,
            "watched_files": len(self._file_snapshots),
            "db_storage": str(self.db_storage),
            "decrypted_dir": str(self.decrypted_dir),
        }

    # ─── SSE ──────────────────────────────────────────

    def subscribe_sse(self):
        """Create a new SSE subscriber queue"""
        import queue
        q = queue.Queue(maxsize=100)
        with self._sse_lock:
            self._sse_queues.append(q)
        return q

    def unsubscribe_sse(self, q):
        with self._sse_lock:
            if q in self._sse_queues:
                self._sse_queues.remove(q)

    def _broadcast_sse(self, data: dict):
        import json
        msg = f"data: {json.dumps(data, ensure_ascii=False)}\n\n"
        with self._sse_lock:
            dead = []
            for q in self._sse_queues:
                try:
                    q.put_nowait(msg)
                except Exception:
                    dead.append(q)
            for q in dead:
                self._sse_queues.remove(q)


sync_service = SyncService()
