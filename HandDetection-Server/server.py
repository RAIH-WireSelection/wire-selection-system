#!/usr/bin/env python3
"""
server.py  -  Dashboard Wire Selection (MySQL + .env)

Cara jalan:
    python server.py
    python server.py --port 9000 --db-host 192.168.1.10      (override konfigurasi lewat argumen)

File yang harus berada di folder yang sama:  dashboard.html, .env
Library tambahan (sekali pasang):  pip install pymysql openpyxl
"""

import argparse
import csv
import hmac
import io
import json
import os
import re
import socket
import sys
import threading
import traceback
import webbrowser
from datetime import date, datetime, time, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

BASE_DIR = Path(__file__).resolve().parent
HTML_FILE = BASE_DIR / "dashboard.html"
ENV_FILE = BASE_DIR / ".env"
ERR = "kondisi = 'salah'"


def load_env(path: Path):
    """Membaca file .env ke os.environ tanpa membutuhkan library eksternal."""
    if not path.exists():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip()
        if (val.startswith('"') and val.endswith('"')) or (val.startswith("'") and val.endswith("'")):
            val = val[1:-1]
        os.environ.setdefault(key, val)


def env_bool(key: str, default: bool) -> bool:
    val = os.getenv(key)
    if val is None:
        return default
    return val.strip().lower() in ("1", "true", "yes", "on")


def env_int(key: str, default: int) -> int:
    val = os.getenv(key)
    if val is None or not val.strip():
        return default
    try:
        return int(val.strip())
    except ValueError:
        return default


# Muat .env sebelum menyusun CONFIG
load_env(ENV_FILE)

# =============================================================================
#  KONFIGURASI  -  otomatis membaca dari .env (bisa di-override lewat CLI)
# =============================================================================
CONFIG = {
    # --- Server web ---------------------------------------------------------
    "host": os.getenv("HOST", "0.0.0.0"),
    "port": env_int("PORT", 8000),
    "open_browser": env_bool("OPEN_BROWSER", False),

    # --- Database MySQL -----------------------------------------------------
    "db_host": os.getenv("DB_HOST", "localhost"),
    "db_port": env_int("DB_PORT", 3306),
    "db_user": os.getenv("DB_USER", "root"),
    "db_password": os.getenv("DB_PASSWORD", ""),
    "db_name": os.getenv("DB_NAME", "wireselection"),

    # --- Fitur --------------------------------------------------------------
    "admin_pin": os.getenv("ADMIN_PIN", ""),
    "live_cam_url": os.getenv("LIVE_CAM_URL", ""),
    "ai_agent_url": os.getenv("AI_AGENT_URL", ""),

    # --- Batas --------------------------------------------------------------
    "max_rows": env_int("MAX_ROWS", 5000),
    "zero_fill_max_days": env_int("ZERO_FILL_MAX_DAYS", 62),
    "verbose": env_bool("VERBOSE", False),
}
# =============================================================================


# ------------------------------------------------------------------ database ---
class DB:
    """Satu koneksi MySQL/MariaDB per request."""

    def __init__(self):
        try:
            import pymysql
        except ImportError:
            raise RuntimeError("PyMySQL belum terpasang. Jalankan: pip install pymysql")
        self.conn = pymysql.connect(
            host=CONFIG["db_host"],
            port=int(CONFIG["db_port"]),
            user=CONFIG["db_user"],
            password=CONFIG["db_password"],
            database=CONFIG["db_name"],
            charset="utf8mb4",
            cursorclass=pymysql.cursors.DictCursor,
            connect_timeout=5,
        )

    def rows(self, sql, params=()):
        cur = self.conn.cursor()
        try:
            cur.execute(sql, tuple(params))
            return [dict(r) for r in cur.fetchall()]
        finally:
            cur.close()

    def execute(self, sql, params=()):
        cur = self.conn.cursor()
        try:
            cur.execute(sql, tuple(params))
            return cur.rowcount
        finally:
            cur.close()

    def commit(self):
        self.conn.commit()

    def rollback(self):
        self.conn.rollback()

    def close(self):
        try:
            self.conn.close()
        except Exception:
            pass


# -------------------------------------------------------------------- helper ---
def parse_date(value, default):
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return default


def get_range(query):
    today = date.today()
    end = parse_date((query.get("end") or [None])[0], today)
    start = parse_date((query.get("start") or [None])[0], end - timedelta(days=29))
    if start > end:
        start, end = end, start
    return start, end


def bounds(start, end):
    fmt = "%Y-%m-%d %H:%M:%S"
    return (
        datetime.combine(start, time.min).strftime(fmt),
        datetime.combine(end + timedelta(days=1), time.min).strftime(fmt),
    )


def secs(durasi, timer):
    if durasi is not None:
        return int(durasi)
    try:
        h, m, s = (int(x) for x in str(timer).split(":"))
        return h * 3600 + m * 60 + s
    except (TypeError, ValueError):
        return None


def hms(sec):
    if sec is None:
        return ""
    sec = int(sec)
    return f"{sec // 3600:02d}:{sec % 3600 // 60:02d}:{sec % 60:02d}"


def fmt_dt(value):
    if not value:
        return None
    if isinstance(value, str):
        return value[:19]
    return value.strftime("%Y-%m-%d %H:%M:%S")


def day_key(value):
    return str(value)[:10]


# ----------------------------------------------------------------- pengumpulan ---
def collect(db, start, end):
    lo, hi = bounds(start, end)
    procs = db.rows(
        f"""
        SELECT p.id, p.`user` AS user_name, p.id_barcode, p.data_current, p.remaining,
               p.waktu_mulai, p.waktu_selesai, p.timer, p.durasi_detik,
               p.total_work_order, p.sisa_bundle, p.work_order,
               (SELECT COUNT(*) FROM logdeteksi d
                 WHERE d.id_proses = p.id AND d.{ERR}) AS jml_salah
          FROM logproses p
         WHERE p.waktu_mulai >= %s AND p.waktu_mulai < %s
         ORDER BY p.waktu_mulai DESC, p.id DESC
         LIMIT %s
        """,
        [lo, hi, int(CONFIG["max_rows"])],
    )
    err_total = db.rows(
        f"SELECT COUNT(*) AS n FROM logdeteksi WHERE {ERR} AND time_actual >= %s AND time_actual < %s",
        [lo, hi],
    )[0]["n"]
    err_day = db.rows(
        f"""SELECT DATE(time_actual) AS d, COUNT(*) AS n FROM logdeteksi
             WHERE {ERR} AND time_actual >= %s AND time_actual < %s
             GROUP BY DATE(time_actual)""",
        [lo, hi],
    )
    err_pos = db.rows(
        f"""SELECT COALESCE(posisi_terdeteksi, '?') AS pos, COUNT(*) AS n FROM logdeteksi
             WHERE {ERR} AND time_actual >= %s AND time_actual < %s
             GROUP BY pos ORDER BY n DESC, pos LIMIT 8""",
        [lo, hi],
    )
    err_user = db.rows(
        f"""SELECT COALESCE(username, '-') AS u, COUNT(*) AS n FROM logdeteksi
             WHERE {ERR} AND time_actual >= %s AND time_actual < %s
             GROUP BY u""",
        [lo, hi],
    )

    rows, days, ops = [], {}, {}

    def day(k):
        return days.setdefault(k, {"d": k, "proses": 0, "durasi": 0.0, "salah": 0})

    def op(name):
        return ops.setdefault(
            name, {"user": name, "selesai": 0, "belum": 0, "salah": 0, "dur": 0, "dur_n": 0}
        )

    selesai = belum = dur_sum = dur_n = 0
    for p in procs:
        done = p["waktu_selesai"] is not None
        sec = secs(p["durasi_detik"], p["timer"]) if done else None
        o = op(p["user_name"] or "-")
        if done:
            selesai += 1
            o["selesai"] += 1
            d = day(day_key(p["waktu_mulai"]))
            d["proses"] += 1
            if sec:
                d["durasi"] += sec / 60
                dur_sum += sec
                dur_n += 1
                o["dur"] += sec
                o["dur_n"] += 1
        else:
            belum += 1
            o["belum"] += 1
        rows.append(
            {
                "id": p["id"],
                "user": p["user_name"] or "-",
                "barcode": p["id_barcode"] or "-",
                "current": p["data_current"] or "-",
                "total_wo": p["total_work_order"],
                "siklus": p["remaining"],
                "sisa": p["sisa_bundle"],
                "wo": p["work_order"],
                "mulai": fmt_dt(p["waktu_mulai"]),
                "selesai": fmt_dt(p["waktu_selesai"]),
                "timer": hms(sec),
                "dur": sec,
                "salah": p["jml_salah"],
            }
        )

    for r in err_day:
        day(day_key(r["d"]))["salah"] = r["n"]
    for r in err_user:
        op(r["u"])["salah"] = r["n"]

    if (end - start).days + 1 <= int(CONFIG["zero_fill_max_days"]):
        cur = start
        while cur <= end:
            day(cur.isoformat())
            cur += timedelta(days=1)
    daily = [days[k] for k in sorted(days)]
    for d in daily:
        d["durasi"] = round(d["durasi"], 1)

    operators = sorted(ops.values(), key=lambda o: (-o["selesai"], -o["salah"], o["user"]))
    for o in operators:
        o["avg"] = round(o["dur"] / o["dur_n"]) if o["dur_n"] else None
        del o["dur"], o["dur_n"]

    return {
        "range": {"start": start.isoformat(), "end": end.isoformat()},
        "kpi": {
            "selesai": selesai,
            "belum": belum,
            "salah": err_total,
            "avg_dur": round(dur_sum / dur_n) if dur_n else None,
            "rate": round(err_total / selesai, 1) if selesai else 0,
        },
        "daily": daily,
        "positions": [{"pos": r["pos"], "n": r["n"]} for r in err_pos],
        "operators": operators,
        "rows": rows,
        "truncated": len(procs) >= int(CONFIG["max_rows"]),
        "generated": datetime.now().strftime("%H:%M:%S"),
    }


def proses_errors(db, pk):
    proc = db.rows("SELECT id FROM logproses WHERE id = %s", [pk])
    if not proc:
        return None
    items = db.rows(
        f"""SELECT COALESCE(posisi_terdeteksi, '?') AS pos, time_actual, timer
              FROM logdeteksi WHERE id_proses = %s AND {ERR}
             ORDER BY time_actual, id LIMIT 1000""",
        [pk],
    )
    by_pos = {}
    for it in items:
        by_pos[it["pos"]] = by_pos.get(it["pos"], 0) + 1
    return {
        "ok": True,
        "total": len(items),
        "by_pos": [{"pos": k, "n": v} for k, v in sorted(by_pos.items(), key=lambda kv: (-kv[1], kv[0]))],
        "items": [{"pos": it["pos"], "time": fmt_dt(it["time_actual"]), "timer": it["timer"] or ""} for it in items],
    }


def delete_proses(db, pk):
    """Hapus proses beserta catatan kesalahannya. Return jumlah catatan kesalahan, atau None jika proses tidak ada."""
    try:
        n_err = db.execute("DELETE FROM logdeteksi WHERE id_proses = %s", [pk])
        n_proc = db.execute("DELETE FROM logproses WHERE id = %s", [pk])
        if n_proc == 0:
            db.rollback()
            return None
        db.commit()
        return n_err
    except Exception:
        db.rollback()
        raise


def build_export(db, start, end):
    """Return (bytes, content_type, filename). Excel jika openpyxl ada, jika tidak CSV."""
    data = collect(db, start, end)
    lo, hi = bounds(start, end)
    errors = db.rows(
        f"""SELECT id, id_proses, username, id_barcode, data_current,
                   posisi_terdeteksi, kondisi, time_actual, timer
              FROM logdeteksi WHERE {ERR} AND time_actual >= %s AND time_actual < %s
             ORDER BY time_actual, id LIMIT 100000""",
        [lo, hi],
    )
    head_proses = ["ID", "Operator", "ID Barcode", "Data Current", "Total Work Order", "Siklus Awal",
                   "Sisa Bundle", "Work Order", "Waktu Mulai", "Waktu Selesai", "Durasi", "Jumlah Kesalahan", "Status"]
    body_proses = [
        [r["id"], r["user"], r["barcode"], r["current"], r["total_wo"], r["siklus"], r["sisa"], r["wo"],
         r["mulai"], r["selesai"], r["timer"], r["salah"], "Selesai" if r["selesai"] else "Belum selesai"]
        for r in data["rows"]
    ]
    head_err = ["ID", "ID Proses", "Operator", "ID Barcode", "Data Current", "Posisi", "Kondisi", "Waktu", "Timer"]
    body_err = [
        [e["id"], e["id_proses"], e["username"], e["id_barcode"], e["data_current"],
         e["posisi_terdeteksi"], e["kondisi"], fmt_dt(e["time_actual"]), e["timer"]]
        for e in errors
    ]

    try:
        from openpyxl import Workbook
        from openpyxl.styles import Alignment, Font, PatternFill
        from openpyxl.utils import get_column_letter
    except ImportError:
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(head_proses)
        w.writerows(body_proses)
        return ("\ufeff" + buf.getvalue()).encode("utf-8"), "text/csv; charset=utf-8", f"riwayat_proses_{start}_{end}.csv"

    def to_dt(s):
        try:
            return datetime.strptime(s, "%Y-%m-%d %H:%M:%S") if s else None
        except (TypeError, ValueError):
            return s

    head_font = Font(bold=True, color="FFFFFF")
    head_fill = PatternFill("solid", fgColor="101C2B")

    def fill_sheet(ws, headers, body, widths, dt_cols):
        ws.append(headers)
        for c in ws[1]:
            c.font, c.fill = head_font, head_fill
            c.alignment = Alignment(vertical="center")
        for r in body:
            r = list(r)
            for i in dt_cols:
                r[i] = to_dt(r[i])
            ws.append(r)
        for i, w in enumerate(widths, 1):
            ws.column_dimensions[get_column_letter(i)].width = w
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions
        for row in ws.iter_rows(min_row=2):
            for c in row:
                if isinstance(c.value, datetime):
                    c.number_format = "yyyy-mm-dd hh:mm:ss"

    wb = Workbook()
    ws = wb.active
    ws.title = "Ringkasan"
    k = data["kpi"]
    for r in [
        ("Rentang tanggal", f"{start.isoformat()} s/d {end.isoformat()}"),
        ("Proses selesai", k["selesai"]),
        ("Proses belum selesai", k["belum"]),
        ("Total kesalahan", k["salah"]),
        ("Kesalahan per proses selesai", k["rate"]),
        ("Rata-rata durasi (hh:mm:ss)", hms(k["avg_dur"]) or "-"),
    ]:
        ws.append(r)
    for c in ws["A"]:
        c.font = Font(bold=True)
    ws.column_dimensions["A"].width = 32
    ws.column_dimensions["B"].width = 28
    fill_sheet(wb.create_sheet("Riwayat Proses"), head_proses, body_proses,
               [8, 16, 14, 13, 17, 12, 12, 12, 20, 20, 11, 17, 14], (8, 9))
    fill_sheet(wb.create_sheet("Log Kesalahan"), head_err, body_err,
               [8, 11, 16, 14, 13, 10, 10, 20, 11], (7,))
    buf = io.BytesIO()
    wb.save(buf)
    return (buf.getvalue(),
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            f"riwayat_proses_{start}_{end}.xlsx")


# ------------------------------------------------------------------ HTTP handler ---
class Handler(BaseHTTPRequestHandler):
    server_version = "WireSelection/1.0"

    def log_message(self, fmt, *args):
        if CONFIG["verbose"]:
            sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

    def _send(self, code, body, ctype, headers=None):
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, obj, code=200):
        self._send(code, json.dumps(obj, ensure_ascii=False, default=str), "application/json; charset=utf-8")

    def _dispatch(self, method):
        url = urlparse(self.path)
        path, query = url.path.rstrip("/") or "/", parse_qs(url.query)
        try:
            if method in ("GET", "HEAD"):
                if path in ("/", "/index.html", "/dashboard.html"):
                    if not HTML_FILE.exists():
                        return self._send(500, f"File dashboard.html tidak ditemukan di {BASE_DIR}", "text/plain; charset=utf-8")
                    return self._send(200, HTML_FILE.read_bytes(), "text/html; charset=utf-8")
                if path == "/favicon.ico":
                    return self._send(204, b"", "image/x-icon")
                if path == "/api/config":
                    return self._json({
                        "live_cam_url": CONFIG["live_cam_url"],
                        "ai_agent_url": CONFIG["ai_agent_url"],
                        "delete_enabled": bool(CONFIG["admin_pin"]),
                    })
                if path == "/api/data":
                    start, end = get_range(query)
                    db = DB()
                    try:
                        return self._json(collect(db, start, end))
                    finally:
                        db.close()
                if path == "/api/export":
                    start, end = get_range(query)
                    db = DB()
                    try:
                        body, ctype, name = build_export(db, start, end)
                    finally:
                        db.close()
                    return self._send(200, body, ctype, {"Content-Disposition": f'attachment; filename="{name}"'})
                m = re.fullmatch(r"/api/proses/(\d+)/errors", path)
                if m:
                    db = DB()
                    try:
                        res = proses_errors(db, int(m.group(1)))
                    finally:
                        db.close()
                    if res is None:
                        return self._json({"ok": False, "error": "Proses tidak ditemukan."}, 404)
                    return self._json(res)
            elif method == "POST":
                m = re.fullmatch(r"/api/proses/(\d+)/delete", path)
                if m:
                    pin = CONFIG["admin_pin"]
                    if not pin:
                        return self._json({"ok": False, "error": "Fitur hapus dinonaktifkan (ADMIN_PIN belum diisi di .env)."}, 403)
                    given = unquote(self.headers.get("X-Admin-Pin", ""))
                    if not hmac.compare_digest(given.encode(), str(pin).encode()):
                        return self._json({"ok": False, "error": "PIN salah."}, 403)
                    db = DB()
                    try:
                        n = delete_proses(db, int(m.group(1)))
                    finally:
                        db.close()
                    if n is None:
                        return self._json({"ok": False, "error": "Proses tidak ditemukan."}, 404)
                    return self._json({"ok": True, "deleted_errors": n})
            return self._json({"ok": False, "error": "Halaman tidak ditemukan."}, 404)
        except Exception as e:
            traceback.print_exc()
            return self._json({"ok": False, "error": f"{type(e).__name__}: {e}"}, 500)

    def do_GET(self):
        self._dispatch("GET")

    def do_HEAD(self):
        self._dispatch("HEAD")

    def do_POST(self):
        self._dispatch("POST")


# ------------------------------------------------------------------------- main ---
def lan_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        return None
    finally:
        s.close()


def apply_args():
    p = argparse.ArgumentParser(description="Dashboard Wire Selection (MySQL)")
    p.add_argument("--host")
    p.add_argument("--port", type=int)
    p.add_argument("--db-host")
    p.add_argument("--db-port", type=int)
    p.add_argument("--db-user")
    p.add_argument("--db-password")
    p.add_argument("--db-name")
    p.add_argument("--admin-pin")
    p.add_argument("--live-cam-url")
    p.add_argument("--ai-agent-url")
    p.add_argument("--open-browser", action="store_true", default=None)
    p.add_argument("--verbose", action="store_true", default=None)
    for k, v in vars(p.parse_args()).items():
        if v is not None:
            CONFIG[k] = v


def main():
    apply_args()
    print("=" * 62)
    print(" Dashboard Wire Selection")
    print("=" * 62)
    print(f" Env File : {'Ditemukan (.env)' if ENV_FILE.exists() else 'Tidak ditemukan (pakai default)'}")
    print(f" Database : MariaDB/MySQL  {CONFIG['db_user']}@{CONFIG['db_host']}:{CONFIG['db_port']}/{CONFIG['db_name']}")
    try:
        db = DB()
        db.rows("SELECT COUNT(*) AS n FROM logproses")
        db.close()
        print(" Koneksi  : OK")
    except Exception as e:
        print(f" Koneksi  : GAGAL  ({type(e).__name__}: {e})")
        print("            Server tetap jalan. Periksa pengaturan database di .env, lalu muat ulang halaman.")
    print(f" Hapus    : {'aktif (pakai PIN)' if CONFIG['admin_pin'] else 'nonaktif (ADMIN_PIN kosong)'}")

    try:
        httpd = ThreadingHTTPServer((CONFIG["host"], int(CONFIG["port"])), Handler)
    except OSError as e:
        print(f"\n Tidak bisa memakai port {CONFIG['port']}: {e}")
        print(" Ubah PORT di .env atau jalankan: python server.py --port 8001")
        sys.exit(1)

    port = CONFIG["port"]
    print("-" * 62)
    print(f" Buka di komputer ini : http://localhost:{port}")
    if CONFIG["host"] not in ("127.0.0.1", "localhost"):
        ip = lan_ip()
        if ip:
            print(f" Buka dari PC lain    : http://{ip}:{port}")
    print(" Hentikan server      : tekan Ctrl+C")
    print("=" * 62)
    if CONFIG["open_browser"]:
        threading.Timer(0.8, lambda: webbrowser.open(f"http://localhost:{port}")).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n Server dihentikan.")
    finally:
        httpd.server_close()


if __name__ == "__main__":
    main()