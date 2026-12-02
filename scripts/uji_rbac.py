"""Uji hak akses role dashboard_ro (login asli). Setiap perintah selalu di-ROLLBACK.

Jalankan (PowerShell): Get-Content scripts/uji_rbac.py | docker exec -i fitzone_dashboard python -
"""
import os
from datetime import datetime, timedelta, timezone

import psycopg2

UJI = [
    ("SELECT COUNT(*) FROM dw.mart_retensi_pemula", "BOLEH"),
    ("SELECT COUNT(*) FROM dw.mart_ml_prediksi_lemak", "BOLEH"),
    ("SELECT COUNT(*) FROM dw.dim_member", "DITOLAK"),
    ("DELETE FROM dw.fact_workout_session", "DITOLAK"),
    ("UPDATE dw.dim_member SET age = 0", "DITOLAK"),
    ("INSERT INTO dw.dim_gender VALUES (99, 'x', 'x')", "DITOLAK"),
    ("DROP TABLE dw.dim_member", "DITOLAK"),
]
conn = psycopg2.connect(host=os.getenv("DW_HOST"), port=os.getenv("DW_PORT", "5432"), dbname=os.getenv("DW_NAME"),
                        user=os.getenv("DASHBOARD_USER", "dashboard_ro"), password=os.environ["DASHBOARD_PASSWORD"])
cur = conn.cursor()
cur.execute("SELECT current_user")
print("# Uji hak akses role dashboard_ro (RBAC)")
print(f"# Diambil: {datetime.now(timezone(timedelta(hours=7))):%Y-%m-%d %H:%M:%S} WIB\n")
print(f"Login sebagai: {cur.fetchone()[0]}\n")
conn.rollback()
lulus = 0
for sql, harap in UJI:
    try:
        cur.execute(sql)
        hasil, ket = "BOLEH", (f"{cur.fetchone()[0]} baris terbaca" if sql.startswith("SELECT") else "TEREKSEKUSI")
    except psycopg2.errors.InsufficientPrivilege as e:
        hasil, ket = "DITOLAK", str(e).splitlines()[0]
    except psycopg2.Error as e:
        hasil, ket = "ERROR LAIN", str(e).splitlines()[0]
    conn.rollback()
    lulus += hasil == harap
    print(f"{sql}\n   {hasil}: {ket}\n")
print(f"Sesuai rancangan: {lulus} dari {len(UJI)}")
