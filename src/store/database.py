"""数据库连接管理"""

from pathlib import Path
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from src.models.base import Base

DEFAULT_DB_PATH = Path.home() / ".inferecon" / "inferecon.db"


def get_database_url(db_path: str | None = None) -> str:
    path = db_path or str(DEFAULT_DB_PATH)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    return f"sqlite+aiosqlite:///{path}"


_engine = None
SessionLocal = None


async def init_db(db_path: str | None = None):
    """初始化数据库连接并创建所有表。"""
    global _engine, SessionLocal

    url = get_database_url(db_path)
    _engine = create_async_engine(url, echo=False)

    async with _engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    SessionLocal = async_sessionmaker(_engine, class_=AsyncSession, expire_on_commit=False)


async def get_session() -> AsyncSession:
    """获取一个新的数据库会话。"""
    if SessionLocal is None:
        await init_db()
    return SessionLocal()


async def close_db():
    """关闭数据库连接。"""
    global _engine
    if _engine:
        await _engine.dispose()
        _engine = None
