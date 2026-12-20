"""
Inisialisasi & utilitas basis data SQLite untuk Swabina HR.
Mendukung eksekusi lokal Windows maupun Vercel Serverless (/tmp writeable runtime).
"""

from __future__ import annotations

import os
import re
import sqlite3
import tempfile
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

APP_DIR = Path(__file__).resolve().parent

_BUNDLED_SQL = APP_DIR / "data" / "SI_HRM_Database_Implementation.sql"
_EXT_SQL = APP_DIR / "data" / "SI_HRM_SRS_Extension.sql"
_LEGACY_SQL = (
    APP_DIR.parent
    / "Tugas"
    / "Tugas_RSI_Minggu 9_Database"
    / "SI_HRM_Database_Implementation.sql"
)
SQL_SOURCE_PATH = _BUNDLED_SQL if _BUNDLED_SQL.exists() else _LEGACY_SQL

_IS_SERVERLESS = bool(
    os.environ.get("VERCEL")
    or os.environ.get("VERCEL_ENV")
    or os.environ.get("AWS_LAMBDA_FUNCTION_NAME")
    or not os.access(APP_DIR, os.W_OK)
)

RUNTIME_DIR = (
    Path(tempfile.gettempdir()) / "swabina_hr"
    if _IS_SERVERLESS
    else APP_DIR
)
DB_PATH = RUNTIME_DIR / "si_hrm_swabina.db"
UPLOADS_DIR = RUNTIME_DIR / "uploads"

_DB_INIT_LOCK = threading.Lock()

TABLE_ORDER = [
    "tbl_departemen",
    "tbl_jabatan",
    "tbl_pegawai",
    "tbl_kuota_cuti",
    "tbl_pengajuan_cuti",
    "tbl_approval_history",
    "tbl_dokumen_lampiran",
    "tbl_presensi",
    "tbl_slip_gaji",
    "tbl_komponen_gaji",
    "tbl_audit_log",
]

EXT_TABLE_ORDER = [
    "tbl_lowongan",
    "tbl_pelamar",
    "tbl_dokumen_pegawai",
    "tbl_pengajuan_lembur",
    "tbl_penilaian_kpi",
    "tbl_rekomendasi_pelatihan",
]

ALL_TABLES = TABLE_ORDER + EXT_TABLE_ORDER


def _extract_ddl_and_dml(sql_text: str) -> str:
    """Ambil Bagian 2 (DDL) dan Bagian 3 (DML) lalu sesuaikan sintaks SQLite."""
    marker_q4 = "-- BAGIAN 4:"
    prefix = sql_text.split(marker_q4)[0] if marker_q4 in sql_text else sql_text
    prefix = re.sub(
        r"CREATE\s+DATABASE\s+db_sihrm_swabina\s*;",
        "-- SQLite uses file database directly",
        prefix,
        flags=re.IGNORECASE,
    )
    return prefix


def _open_raw_connection() -> sqlite3.Connection:
    RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, check_same_thread=False, timeout=15.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def ensure_db_ready() -> None:
    """Inisialisasi lazy aman untuk lingkungan serverless cold-start."""
    if DB_PATH.exists():
        conn = _open_raw_connection()
        try:
            existing = {
                row["name"]
                for row in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).fetchall()
            }
            if set(ALL_TABLES).issubset(existing):
                return
        finally:
            conn.close()
    init_db(force=True)


@contextmanager
def get_connection() -> Iterator[sqlite3.Connection]:
    """Buat koneksi SQLite dengan jaminan skema siap & selalu ditutup."""
    ensure_db_ready()
    conn = _open_raw_connection()
    try:
        yield conn
    finally:
        conn.close()


def init_db(force: bool = False) -> dict[str, Any]:
    """Inisialisasi atau reset SQLite DB (11 Tabel Inti + 6 Tabel Ekstensi SRS)."""
    with _DB_INIT_LOCK:
        RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
        UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
        sql_path = _BUNDLED_SQL if _BUNDLED_SQL.exists() else _LEGACY_SQL
        if not sql_path.exists():
            raise FileNotFoundError(f"File SQL sumber tidak ditemukan: {sql_path}")

        if DB_PATH.exists() and not force:
            conn = _open_raw_connection()
            try:
                existing = {
                    row["name"]
                    for row in conn.execute(
                        "SELECT name FROM sqlite_master WHERE type='table'"
                    ).fetchall()
                }
                if set(ALL_TABLES).issubset(existing):
                    return get_table_counts(conn)
            finally:
                conn.close()

        raw_sql = sql_path.read_text(encoding="utf-8")
        init_script = _extract_ddl_and_dml(raw_sql)
        ext_script = _EXT_SQL.read_text(encoding="utf-8") if _EXT_SQL.exists() else ""

        conn = sqlite3.connect(DB_PATH, timeout=15.0)
        try:
            conn.execute("PRAGMA foreign_keys = OFF;")
            conn.executescript(init_script)
            if ext_script:
                conn.executescript(ext_script)
            conn.execute("PRAGMA foreign_keys = ON;")
            conn.commit()
        finally:
            conn.close()

        conn = _open_raw_connection()
        try:
            return get_table_counts(conn)
        finally:
            conn.close()


def get_table_counts(conn: sqlite3.Connection) -> dict[str, Any]:
    """Hitung jumlah baris aktif di 11 tabel inti & 6 tabel ekstensi SRS."""
    core_counts: dict[str, int] = {}
    for tbl in TABLE_ORDER:
        core_counts[tbl] = int(conn.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0])

    ext_counts: dict[str, int] = {}
    for tbl in EXT_TABLE_ORDER:
        try:
            ext_counts[tbl] = int(conn.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0])
        except sqlite3.Error:
            ext_counts[tbl] = 0

    all_counts = {**core_counts, **ext_counts}
    core_rows = sum(core_counts.values())
    ext_rows = sum(ext_counts.values())
    return {
        "tables": all_counts,
        "core_tables": len(core_counts),
        "core_rows": core_rows,
        "ext_tables": len(ext_counts),
        "ext_rows": ext_rows,
        "total_tables": len(all_counts),
        "total_rows": core_rows + ext_rows,
    }


def rows_to_dicts(rows: list[sqlite3.Row]) -> list[dict[str, Any]]:
    """Konversi hasil sqlite3.Row ke list of dict JSON-serializable."""
    return [dict(r) for r in rows]


def log_audit(
    conn: sqlite3.Connection,
    id_pegawai: str,
    modul_sistem: str,
    aksi_aktivitas: str,
    ip_address: str,
    keterangan_audit: str,
) -> int:
    """Catat jejak audit immutable ke tbl_audit_log."""
    next_id = int(
        conn.execute("SELECT COALESCE(MAX(id_log), 0) + 1 FROM tbl_audit_log").fetchone()[0]
    )
    conn.execute(
        """
        INSERT INTO tbl_audit_log (
            id_log, id_pegawai, modul_sistem, aksi_aktivitas, ip_address, keterangan_audit, waktu_log
        ) VALUES (?, ?, ?, ?, ?, ?, datetime('now', 'localtime'))
        """,
        (
            next_id,
            id_pegawai,
            modul_sistem[:30],
            aksi_aktivitas[:50],
            ip_address[:45],
            keterangan_audit[:255],
        ),
    )
    return next_id
