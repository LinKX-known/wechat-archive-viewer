"""应用配置"""
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()


class Settings:
    # 微信数据
    WECHAT_DATA_DIR: str = os.getenv("WECHAT_DATA_DIR", "")
    WECHAT_WXID: str = os.getenv("WECHAT_WXID", "")
    DECRYPTED_DB_DIR: str = os.getenv("DECRYPTED_DB_DIR", "")

    # DeepSeek
    DEEPSEEK_API_KEY: str = os.getenv("DEEPSEEK_API_KEY", "")
    DEEPSEEK_BASE_URL: str = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
    DEEPSEEK_MODEL: str = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")

    # Embedding
    EMBEDDING_PROVIDER: str = os.getenv("EMBEDDING_PROVIDER", "api")
    EMBEDDING_API_KEY: str = os.getenv("EMBEDDING_API_KEY", "")
    EMBEDDING_MODEL: str = os.getenv("EMBEDDING_MODEL", "text-embedding-v3")

    # 服务
    HOST: str = os.getenv("HOST", "127.0.0.1")
    PORT: int = int(os.getenv("PORT", "8000"))

    @property
    def decrypted_db_path(self) -> Path:
        return Path(self.DECRYPTED_DB_DIR)

    @property
    def session_db(self) -> Path:
        return self.decrypted_db_path / "session" / "session.db"

    @property
    def contact_db(self) -> Path:
        return self.decrypted_db_path / "contact" / "contact.db"

    @property
    def message_dir(self) -> Path:
        return self.decrypted_db_path / "message"


settings = Settings()
