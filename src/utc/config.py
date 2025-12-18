from typing import Optional
from .db import Database


class Config:
    def __init__(self, db: Database):
        self.db = db

    def get_default_rate(self) -> Optional[float]:
        value = self.db.get_config("default_rate")
        return float(value) if value else None

    def set_default_rate(self, rate: float):
        self.db.set_config("default_rate", str(rate))

    def get_default_currency(self) -> Optional[str]:
        return self.db.get_config("default_currency")

    def set_default_currency(self, currency: str):
        self.db.set_config("default_currency", currency.upper())

    def get_timezone(self) -> str:
        tz = self.db.get_config("timezone")
        if tz:
            return tz

        import time
        return time.tzname[0]

    def set_timezone(self, timezone: str):
        self.db.set_config("timezone", timezone)

    def get(self, key: str) -> Optional[str]:
        return self.db.get_config(key)

    def set(self, key: str, value: str):
        self.db.set_config(key, value)

    def list_all(self) -> dict[str, str]:
        rows = self.db.list_config()
        return {row["key"]: row["value"] for row in rows}
