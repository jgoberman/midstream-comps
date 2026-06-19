"""Per-ticker parquet cache wrapper.

Wraps any DataProvider. On read, returns the cached snapshot if its
`_fetched_at` is within the TTL; otherwise falls through to the inner
provider and writes the fresh result back.
"""
import logging
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd

from .base import DataProvider, Fundamentals

logger = logging.getLogger(__name__)


class CachedProvider(DataProvider):
    def __init__(self, inner: DataProvider, cache_dir: Path, ttl_hours: float = 24):
        self.inner = inner
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.ttl = timedelta(hours=ttl_hours)

    def _path(self, ticker: str) -> Path:
        return self.cache_dir / f"{ticker.upper()}.parquet"

    def _is_fresh(self, path: Path) -> bool:
        if not path.exists():
            return False
        try:
            ts = pd.to_datetime(pd.read_parquet(path)["_fetched_at"].iloc[0])
            return (datetime.utcnow() - ts.to_pydatetime()) < self.ttl
        except Exception as e:
            logger.warning("cache read failed for %s: %s", path, e)
            return False

    def _write(self, path: Path, f: Fundamentals) -> None:
        row = f.to_dict()
        row["_fetched_at"] = datetime.utcnow()
        pd.DataFrame([row]).to_parquet(path, index=False)

    def _read(self, path: Path) -> Fundamentals:
        row = pd.read_parquet(path).iloc[0].to_dict()
        kwargs = {}
        for name in Fundamentals.__dataclass_fields__:
            v = row.get(name)
            if isinstance(v, str):
                kwargs[name] = v
            elif v is None or pd.isna(v):
                kwargs[name] = None
            else:
                kwargs[name] = float(v)
        return Fundamentals(**kwargs)

    def get_fundamentals(self, ticker: str) -> Fundamentals:
        path = self._path(ticker)
        if self._is_fresh(path):
            logger.info("cache hit %s", ticker)
            return self._read(path)
        logger.info("cache miss %s — fetching", ticker)
        f = self.inner.get_fundamentals(ticker)
        self._write(path, f)
        return f
