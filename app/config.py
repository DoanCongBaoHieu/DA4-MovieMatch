"""Cấu hình cục bộ, không đưa thông tin xác thực ra trình duyệt."""
import os
from functools import cache
from pathlib import Path

ENV_FILE = Path(__file__).resolve().parent.parent / ".env"
TOKEN_KEY = "TMDB_READ_ACCESS_TOKEN"


def setting(name, default=""):
    if name in os.environ:
        return os.environ[name].strip()
    try:
        lines = ENV_FILE.read_text(encoding="utf-8-sig").splitlines()
    except (OSError, UnicodeError):
        return default
    for line in lines:
        key, sep, value = line.partition("=")
        if sep and key.strip() == name:
            value = value.strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
                value = value[1:-1]
            return value
    return default


@cache
def tmdb_token():
    return setting(TOKEN_KEY)


@cache
def data_source():
    return setting("DATA_SOURCE", "local")
