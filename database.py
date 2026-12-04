"""MySQL connection for the whole app (PyMySQL).
- reads the MySQL details from the environment or from a .env file
- q()  runs a SELECT and returns a list of dictionaries
- ex() runs INSERT / UPDATE / DELETE and returns the new id
- init() creates the database and the 12 tables (schema.sql) and fills the sample data"""
import os
import re
import ssl
import threading
from datetime import date, datetime
from decimal import Decimal

import pymysql
from pymysql.cursors import DictCursor

HERE = os.path.dirname(os.path.abspath(__file__))


def _load_env_file():
    """Tiny .env reader (KEY=value per line) so no extra library is needed."""
    path = os.path.join(HERE, ".env")
    if not os.path.exists(path):
        return
    for line in open(path, encoding="utf-8-sig"):
        m = re.match(r"\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$", line)
        if m and m.group(1) not in os.environ:
            os.environ[m.group(1)] = m.group(2)


def env(name, default=""):
    """Value without quotes, spaces or hidden characters (they break host names)."""
    v = os.environ.get(name)
    if v is None:
        return default
    v = re.sub(r"[​-‍ ﻿\r\n]", "", v).strip()
    return v.strip("'\"") or default


_load_env_file()
HOST = env("DB_HOST", "127.0.0.1")
PORT = int(env("DB_PORT", "3306"))
USER = env("DB_USER", "root")
PASSWORD = os.environ.get("DB_PASSWORD", "").replace("\r", "").replace("\n", "")
DB_NAME = env("DB_NAME", "roadsafety")

_conn = None
_lock = threading.Lock()          # one shared connection, so only one query at a time


def _ssl_context():
    """Online MySQL hosts (TiDB Cloud) need an encrypted connection."""
    if env("DB_SSL").lower() in ("true", "1", "yes") or HOST.endswith("tidbcloud.com"):
        try:
            import certifi
            return ssl.create_default_context(cafile=certifi.where())
        except ImportError:
            return ssl.create_default_context()
    return None


def _connect(with_db=True):
    return pymysql.connect(host=HOST, port=PORT, user=USER, password=PASSWORD,
                           database=DB_NAME if with_db else None, charset="utf8mb4",
                           cursorclass=DictCursor, autocommit=True, ssl=_ssl_context())


def _clean(row):
    """MySQL types -> plain JSON values (dates as text, DECIMAL as float)."""
    for k, v in row.items():
        if isinstance(v, (datetime, date)):
            row[k] = str(v)
        elif isinstance(v, Decimal):
            row[k] = float(v)
    return row


def q(sql, params=()):
    """SELECT -> list of dictionaries."""
    global _conn
    with _lock:
        _conn.ping(reconnect=True)
        with _conn.cursor() as cur:
            cur.execute(sql, params)
            return [_clean(r) for r in cur.fetchall()]


def ex(sql, params=()):
    """INSERT / UPDATE / DELETE -> id of the new row (INSERT)."""
    global _conn
    with _lock:
        _conn.ping(reconnect=True)
        with _conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.lastrowid


def ex_many(sql, rows):
    """Many rows in one INSERT call (used for the sample traffic data)."""
    global _conn
    with _lock:
        _conn.ping(reconnect=True)
        with _conn.cursor() as cur:
            cur.executemany(sql, rows)


def init():
    """Create the database (if allowed), the 12 tables, and the sample data."""
    global _conn
    try:                                   # an online host usually has the database already
        first = _connect(with_db=False)
        with first.cursor() as cur:
            cur.execute(f"CREATE DATABASE IF NOT EXISTS `{DB_NAME}` CHARACTER SET utf8mb4")
        first.close()
    except pymysql.err.OperationalError as e:
        if e.args[0] in (1045, 2003):      # wrong password / MySQL not running: stop with a clear message
            raise
    _conn = _connect()
    sql = open(os.path.join(HERE, "schema.sql"), encoding="utf-8").read()
    sql = "\n".join(l for l in sql.splitlines() if not l.strip().startswith("--"))
    for stmt in [s.strip() for s in sql.split(";") if s.strip()]:
        ex(stmt)
    import seed
    seed.run()
