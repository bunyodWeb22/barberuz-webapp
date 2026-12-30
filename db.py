import sqlite3
from datetime import datetime

from config import DB_PATH, TZ

con = sqlite3.connect(DB_PATH)
con.row_factory = sqlite3.Row


def now() -> datetime:
    return datetime.now(TZ).replace(tzinfo=None)


def q(sql, *args):
    return con.execute(sql, args).fetchall()


def one(sql, *args):
    return con.execute(sql, args).fetchone()


def run(sql, *args):
    with con:
        return con.execute(sql, args).lastrowid


def init():
    con.executescript("""
    CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT, phone TEXT);
    CREATE TABLE IF NOT EXISTS services(id INTEGER PRIMARY KEY, name TEXT, price INTEGER,
        minutes INTEGER, active INTEGER DEFAULT 1);
    CREATE TABLE IF NOT EXISTS barbers(id INTEGER PRIMARY KEY, name TEXT, active INTEGER DEFAULT 1);
    CREATE TABLE IF NOT EXISTS bookings(id INTEGER PRIMARY KEY, user_id INTEGER, barber_id INTEGER,
        service_id INTEGER, service TEXT, price INTEGER, minutes INTEGER, start TEXT,
        status TEXT DEFAULT 'active', reminded INTEGER DEFAULT 0, rating INTEGER, review TEXT);
    CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT);
    CREATE TABLE IF NOT EXISTS days_off(day TEXT PRIMARY KEY);
    CREATE TABLE IF NOT EXISTS gallery(id INTEGER PRIMARY KEY, file_id TEXT, caption TEXT);
    CREATE TABLE IF NOT EXISTS results(id INTEGER PRIMARY KEY, user_id INTEGER, name TEXT,
        file_id TEXT, caption TEXT, day TEXT, status TEXT DEFAULT 'pending', published INTEGER DEFAULT 0);
    """)
    if "about" not in [c["name"] for c in q("PRAGMA table_info(barbers)")]:
        run("ALTER TABLE barbers ADD COLUMN about TEXT DEFAULT ''")
    if not one("SELECT 1 FROM services"):
        for row in [("Soch olish", 50000, 30), ("Soqol olish", 30000, 30),
                    ("Soch + soqol", 70000, 60), ("Bolalar soch turmagi", 40000, 30),
                    ("Soch bo'yash", 80000, 60)]:
            run("INSERT INTO services(name,price,minutes) VALUES(?,?,?)", *row)
    if not one("SELECT 1 FROM barbers"):
        run("INSERT INTO barbers(name) VALUES(?)", "Usta Aziz")
        run("INSERT INTO barbers(name) VALUES(?)", "Usta Bekzod")
    for k, v in [("open", "09:00"), ("close", "20:00"), ("lunch", "13:00-14:00"),
                 ("address", "Toshkent sh., manzilni admin paneldan o'zgartiring"),
                 ("phone", "+998 90 000 00 00"), ("shop", "Sartaroshxona")]:
        run("INSERT OR IGNORE INTO settings VALUES(?,?)", k, v)


def get(key):
    return one("SELECT value FROM settings WHERE key=?", key)["value"]


def put(key, value):
    run("INSERT OR REPLACE INTO settings VALUES(?,?)", key, value)
