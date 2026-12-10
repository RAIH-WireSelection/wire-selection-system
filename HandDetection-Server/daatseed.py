#!/usr/bin/env python3
"""
seed_dashboard.py
Mengisi data realistis ke database `wireselection` (tabel `logproses` dan `logdeteksi`)
mengikuti skema dan pola data pada `wireselection.sql`.

Contoh pakai:
    python3 seed_dashboard.py --db-host localhost --db-user root --db-password "" --db-name wireselection --reset
    python3 seed_dashboard.py --db-type sqlite --sqlite-path wireselection.sqlite3 --reset --days 30
"""

import argparse
import random
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

DEFAULT_CFG = {
    "db_type": "mysql",          # "mysql" atau "sqlite"
    "db_host": "localhost",
    "db_port": 3306,
    "db_user": "root",
    "db_password": "",
    "db_name": "wireselection",
    "sqlite_path": "wireselection.sqlite3",
    "days": 30,
    "reset": False,
    "seed": 20261124,
}

# Pola operator & barcode dari wireselection.sql
OPERATORS = [
    "OP0001",
    "OP0002",
    "OP0003",
]

# (id_barcode, data_current, remaining, total_work_order)
BARCODE_PROFILES = [
    ("BC000001", "3", 50, 126),
    ("BC000002", "10", 50, 68),
    ("BC000003", "10", 50, 68),
    ("BC000004", "10", 50, 68),
    ("BC000005", "10", 40, 68),
]

# Kode posisi slot pada logdeteksi di wireselection.sql
POSISI_SLOTS = [
    "6A", "4B", "7B", "8B", "12B", "5A",
    "1A", "2A", "3A", "7A", "8A", "9A",
    "10A", "11A", "12A", "4A", "10B", "11B",
]

POSISI_WEIGHTS = [
    14, 7, 6, 8, 9, 13,
    10, 6, 5, 8, 4, 5,
    5, 6, 4, 7, 2, 3,
]


def fmt_dt(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def fmt_hms(seconds: int) -> str:
    seconds = max(0, int(seconds))
    h = seconds // 3600
    m = (seconds % 3600) // 60
    s = seconds % 60
    return f"{h:02d}:{m:02d}:{s:02d}"


def connect_db(cfg):
    db_type = cfg["db_type"].lower()
    if db_type == "sqlite":
        path = Path(cfg["sqlite_path"])
        if not path.is_absolute():
            path = BASE_DIR / path
        path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(path))
        conn.row_factory = sqlite3.Row
        return "sqlite", conn

    try:
        import pymysql
    except ImportError as exc:
        raise RuntimeError("PyMySQL belum terpasang. Jalankan: pip install pymysql") from exc

    conn = pymysql.connect(
        host=cfg["db_host"],
        port=int(cfg["db_port"]),
        user=cfg["db_user"],
        password=cfg["db_password"],
        database=cfg["db_name"],
        charset="utf8mb4",
        autocommit=False,
    )
    return "mysql", conn


def ensure_tables(kind: str, conn):
    cur = conn.cursor()
    try:
        if kind == "sqlite":
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS logproses (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user VARCHAR(255),
                    id_barcode VARCHAR(255),
                    data_current VARCHAR(10),
                    remaining INTEGER,
                    counter INTEGER,
                    siklus_selesai INTEGER,
                    waktu_mulai DATETIME,
                    waktu_selesai DATETIME,
                    timer VARCHAR(20),
                    durasi_detik INTEGER,
                    total_work_order INTEGER,
                    sisa_bundle INTEGER,
                    work_order INTEGER
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS logdeteksi (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    id_proses INTEGER,
                    username VARCHAR(255),
                    id_barcode VARCHAR(255),
                    data_current VARCHAR(20),
                    posisi_terdeteksi VARCHAR(10),
                    kondisi VARCHAR(10),
                    time_actual DATETIME,
                    timer VARCHAR(20)
                )
                """
            )
        else:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS logproses (
                    id INT(11) NOT NULL AUTO_INCREMENT PRIMARY KEY,
                    `user` VARCHAR(255) DEFAULT NULL,
                    id_barcode VARCHAR(255) DEFAULT NULL,
                    data_current VARCHAR(10) DEFAULT NULL,
                    remaining INT(11) DEFAULT NULL,
                    counter INT(11) DEFAULT NULL,
                    siklus_selesai INT(11) DEFAULT NULL,
                    waktu_mulai DATETIME DEFAULT NULL,
                    waktu_selesai DATETIME DEFAULT NULL,
                    timer VARCHAR(20) DEFAULT NULL,
                    durasi_detik INT(11) DEFAULT NULL,
                    total_work_order INT(11) DEFAULT NULL,
                    sisa_bundle INT(11) DEFAULT NULL,
                    work_order INT(11) DEFAULT NULL,
                    INDEX idx_waktu_mulai (waktu_mulai)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS logdeteksi (
                    id INT(11) NOT NULL AUTO_INCREMENT PRIMARY KEY,
                    id_proses INT(11) DEFAULT NULL,
                    username VARCHAR(255) DEFAULT NULL,
                    id_barcode VARCHAR(255) DEFAULT NULL,
                    data_current VARCHAR(20) DEFAULT NULL,
                    posisi_terdeteksi VARCHAR(10) DEFAULT NULL,
                    kondisi VARCHAR(10) DEFAULT NULL,
                    time_actual DATETIME DEFAULT NULL,
                    timer VARCHAR(20) DEFAULT NULL,
                    INDEX idx_id_proses (id_proses),
                    INDEX idx_time_actual (time_actual)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci
                """
            )
        conn.commit()
    finally:
        cur.close()


def reset_data(kind: str, conn):
    cur = conn.cursor()
    try:
        cur.execute("DELETE FROM logdeteksi")
        cur.execute("DELETE FROM logproses")
        if kind == "sqlite":
            cur.execute("DELETE FROM sqlite_sequence WHERE name IN ('logproses', 'logdeteksi')")
        else:
            cur.execute("ALTER TABLE logdeteksi AUTO_INCREMENT = 1")
            cur.execute("ALTER TABLE logproses AUTO_INCREMENT = 1")
        conn.commit()
    finally:
        cur.close()


def generate_dataset(days: int, seed: int):
    rng = random.Random(seed)
    now = datetime.now().replace(microsecond=0)
    today_midnight = now.replace(hour=0, minute=0, second=0)

    proses_rows = []
    proses_meta = []

    for day_offset in range(days - 1, -1, -1):
        day_date = (today_midnight - timedelta(days=day_offset)).date()
        is_today = day_offset == 0

        if day_date.weekday() == 6 and rng.random() < 0.75:
            continue

        n_proses = rng.randint(5, 12) if not is_today else rng.randint(3, 7)
        max_hour = min(21, now.hour) if is_today else 21
        min_hour = 8
        if max_hour <= min_hour:
            max_hour = min_hour + 1

        start_times = []
        for _ in range(n_proses):
            h = rng.randint(min_hour, max_hour)
            m = rng.randint(0, 59)
            s = rng.randint(0, 59)
            dt_start = datetime(day_date.year, day_date.month, day_date.day, h, m, s)
            if is_today and dt_start > now - timedelta(minutes=10):
                dt_start = now - timedelta(minutes=rng.randint(12, 90))
            start_times.append(dt_start)

        start_times.sort()

        for idx, dt_start in enumerate(start_times):
            op = rng.choices(OPERATORS, weights=[0.72, 0.16, 0.12], k=1)[0]
            barcode, data_cur, remaining, total_wo = rng.choice(BARCODE_PROFILES)

            # Mirip pola wireselection.sql: sekitar 25% proses belum selesai (waktu_selesai = NULL)
            is_unfinished = rng.random() < (0.35 if is_today and idx == len(start_times) - 1 else 0.24)

            err_roll = rng.random()
            if err_roll < 0.55:
                n_err = 0
            elif err_roll < 0.82:
                n_err = rng.randint(1, 3)
            else:
                n_err = rng.randint(4, 12)

            if is_unfinished:
                dur_sec = None
                dt_end = None
                timer_str = None
                counter = None
                siklus_selesai = None
                sisa_bundle = None
                work_order = None
            else:
                dur_sec = rng.randint(12, 320) + n_err * rng.randint(5, 15)
                dt_end = dt_start + timedelta(seconds=dur_sec)
                if is_today and dt_end > now:
                    dt_end = now - timedelta(seconds=rng.randint(5, 30))
                    dur_sec = max(5, int((dt_end - dt_start).total_seconds()))
                timer_str = fmt_hms(dur_sec)

                # Mengikuti nilai work_order & sisa_bundle di wireselection.sql
                work_order = rng.choice([0, 0, 0, 1, 3, 5, 6, 126])
                sisa_bundle = max(0, remaining - work_order) if work_order > 0 else remaining
                siklus_selesai = rng.choice([0, 0, 2, 6, 13, 53, 54, 126])
                counter = max(0, remaining - siklus_selesai)

            proses_rows.append(
                (
                    op,
                    barcode,
                    data_cur,
                    remaining,
                    counter,
                    siklus_selesai,
                    fmt_dt(dt_start),
                    fmt_dt(dt_end) if dt_end else None,
                    timer_str,
                    dur_sec,
                    total_wo,
                    sisa_bundle,
                    work_order,
                )
            )
            proses_meta.append(
                {
                    "op": op,
                    "barcode": barcode,
                    "data_cur": data_cur,
                    "dt_start": dt_start,
                    "max_offset_sec": dur_sec if dur_sec else 180,
                    "n_err": n_err,
                }
            )

    return proses_rows, proses_meta


def insert_data(kind: str, conn, proses_rows, proses_meta):
    sql_proc = (
        """
        INSERT INTO logproses (
            `user`, id_barcode, data_current, remaining, counter, siklus_selesai,
            waktu_mulai, waktu_selesai, timer, durasi_detik,
            total_work_order, sisa_bundle, work_order
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
    )
    sql_err = (
        """
        INSERT INTO logdeteksi (
            id_proses, username, id_barcode, data_current,
            posisi_terdeteksi, kondisi, time_actual, timer
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """
    )
    if kind == "sqlite":
        sql_proc = sql_proc.replace("%s", "?")
        sql_err = sql_err.replace("%s", "?")

    rng = random.Random(99)
    err_rows = []

    cur = conn.cursor()
    try:
        for row, meta in zip(proses_rows, proses_meta):
            cur.execute(sql_proc, row)
            if kind == "sqlite":
                proc_id = cur.lastrowid
            else:
                cur.execute("SELECT LAST_INSERT_ID()")
                proc_id = cur.fetchone()[0]

            for _ in range(meta["n_err"]):
                slot = rng.choices(POSISI_SLOTS, weights=POSISI_WEIGHTS, k=1)[0]
                offset = rng.randint(2, max(5, meta["max_offset_sec"] - 1))
                dt_err = meta["dt_start"] + timedelta(seconds=offset)
                err_rows.append(
                    (
                        proc_id,
                        meta["op"],
                        meta["barcode"],
                        meta["data_cur"],
                        slot,
                        "salah",
                        fmt_dt(dt_err),
                        fmt_hms(offset),
                    )
                )

        if err_rows:
            cur.executemany(sql_err, err_rows)

        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()

    return len(proses_rows), len(err_rows)


def parse_args():
    p = argparse.ArgumentParser(description="Seed data realistis sesuai wireselection.sql")
    p.add_argument("--db-type", choices=["mysql", "sqlite"], default=DEFAULT_CFG["db_type"])
    p.add_argument("--db-host", default=DEFAULT_CFG["db_host"])
    p.add_argument("--db-port", type=int, default=DEFAULT_CFG["db_port"])
    p.add_argument("--db-user", default=DEFAULT_CFG["db_user"])
    p.add_argument("--db-password", default=DEFAULT_CFG["db_password"])
    p.add_argument("--db-name", default=DEFAULT_CFG["db_name"])
    p.add_argument("--sqlite-path", default=DEFAULT_CFG["sqlite_path"])
    p.add_argument("--days", type=int, default=DEFAULT_CFG["days"])
    p.add_argument("--reset", action="store_true")
    p.add_argument("--seed", type=int, default=DEFAULT_CFG["seed"])
    return vars(p.parse_args())


def main():
    cfg = parse_args()
    kind, conn = connect_db(cfg)
    try:
        ensure_tables(kind, conn)
        if cfg["reset"]:
            reset_data(kind, conn)
        proses_rows, proses_meta = generate_dataset(days=max(1, cfg["days"]), seed=cfg["seed"])
        n_proc, n_err = insert_data(kind, conn, proses_rows, proses_meta)
        print(f"Berhasil memasukkan {n_proc} data logproses dan {n_err} data logdeteksi.")
    finally:
        conn.close()


if __name__ == "__main__":
    main()