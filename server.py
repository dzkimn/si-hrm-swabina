"""
Backend FastAPI SI-HRM PT. Swabina Gatra (Semen Indonesia Group).
Menyajikan API RESTful untuk 6 modul antarmuka (UI-01 s.d. UI-06) + SPA Statis.
"""

from __future__ import annotations

import datetime as dt
import re
import sqlite3
import time
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from db import (
    APP_DIR,
    TABLE_ORDER,
    UPLOADS_DIR,
    get_connection,
    get_table_counts,
    init_db,
    log_audit,
    rows_to_dicts,
)
from payroll_engine import calculate_slip_figures, get_itemized_components, haversine_meters
from ml_engine import (
    answer_hr_copilot,
    build_ml_insights_bundle,
    evaluate_leave_request_ai,
    forecast_payroll_overtime,
)
from queries import STATIC_QUERIES, run_all_analytics, run_named_query

STATIC_DIR = APP_DIR / "static"
if not STATIC_DIR.exists():
    STATIC_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(
    title="SI-HRM PT. Swabina Gatra",
    description="Prototype Aplikasi Enterprise Basis Data 3NF & Analytics SQL (Tubes RSI)",
    version="1.0.0",
)

# Pelacakan gagal login sementara di memori untuk simulasi lockout 15 menit (UI-01)
FAILED_LOGIN_TRACKER: dict[str, dict[str, Any]] = {}
DEMO_SSO_PASSWORD = "Swabina@2026"

SITE_COORDS = {
    "DEPT-01": {"nama": "Kantor Pusat Gresik", "lat": -7.165410, "lon": 112.651200},
    "DEPT-02": {"nama": "Pabrik SIG Tuban", "lat": -6.897510, "lon": 111.982340},
    "DEPT-03": {"nama": "Pabrik AMDK Gresik", "lat": -7.168120, "lon": 112.648910},
    "DEPT-04": {"nama": "Kantor Pusat Gresik", "lat": -7.165410, "lon": 112.651200},
    "DEPT-05": {"nama": "Kantor Pusat Gresik", "lat": -7.165410, "lon": 112.651200},
}


def resolve_rbac_role(pegawai: dict[str, Any]) -> str:
    """Petakan jabatan/atribut pegawai ke salah satu dari 4 RBAC Role DPPL."""
    pid = pegawai["id_pegawai"]
    kode_jab = pegawai.get("kode_jabatan", "")
    eselon = int(pegawai.get("level_eselon", 5))
    if pid in ("PEG-001", "PEG-003") and eselon <= 2:
        return "ROLE_EXECUTIVE"
    if kode_jab in ("SPV-HRD", "STF-FIN") or pid in ("PEG-004", "PEG-006", "PEG-013"):
        return "ROLE_HRD_PAYROLL"
    if eselon <= 3:
        return "ROLE_APPROVER"
    return "ROLE_ESS"


def compute_permissions(role: str, has_subordinates: bool) -> dict[str, Any]:
    """Bangun matriks hak akses konsisten berdasarkan Use Case, DPPL, & Dialogue Chart."""
    if role == "ROLE_EXECUTIVE":
        return {
            "views": ["home", "karyawan", "cuti", "persetujuan", "presensi", "payroll", "analitik", "keamanan"],
            "can_view_directory": True,
            "can_manage_employees": False,  # Pemisahan tugas: CRUD master dikelola HRD
            "can_view_all_cuti": True,
            "can_approve_cuti": True,
            "can_view_all_presensi": True,
            "can_view_all_payroll": True,
            "can_run_payroll": False,  # Pemisahan tugas: eksekusi batch dikelola HRD & Payroll
            "can_view_analytics": True,
            "can_view_audit_logs": True,
        }
    if role == "ROLE_HRD_PAYROLL":
        views = ["home", "karyawan", "cuti"]
        if has_subordinates:
            views.append("persetujuan")
        views.extend(["presensi", "payroll", "keamanan"])
        return {
            "views": views,
            "can_view_directory": True,
            "can_manage_employees": True,
            "can_view_all_cuti": True,
            "can_approve_cuti": has_subordinates,
            "can_view_all_presensi": True,
            "can_view_all_payroll": True,
            "can_run_payroll": True,
            "can_view_analytics": False,
            "can_view_audit_logs": True,
        }
    if role == "ROLE_APPROVER":
        return {
            "views": ["home", "cuti", "persetujuan", "presensi", "payroll"],
            "can_view_directory": False,
            "can_manage_employees": False,
            "can_view_all_cuti": False,
            "can_approve_cuti": True,
            "can_view_all_presensi": False,
            "can_view_all_payroll": False,
            "can_run_payroll": False,
            "can_view_analytics": False,
            "can_view_audit_logs": False,
        }
    # ROLE_ESS: Karyawan Operasional (akses pribadi mandiri saja)
    return {
        "views": ["home", "cuti", "presensi", "payroll"],
        "can_view_directory": False,
        "can_manage_employees": False,
        "can_view_all_cuti": False,
        "can_approve_cuti": False,
        "can_view_all_presensi": False,
        "can_view_all_payroll": False,
        "can_run_payroll": False,
        "can_view_analytics": False,
        "can_view_audit_logs": False,
    }


def _resolve_actor(
    conn: sqlite3.Connection, request: Request, explicit_actor_id: str | None = None
) -> dict[str, Any]:
    """Ambil profil aktor aktif & hak akses RBAC dari header X-Actor-Id."""
    actor_id = (
        request.headers.get("X-Actor-Id")
        or explicit_actor_id
        or "PEG-003"
    ).strip()
    row = conn.execute(
        """
        SELECT p.*, j.kode_jabatan, j.nama_jabatan, j.level_eselon,
               d.id_departemen, d.kode_departemen, d.nama_departemen
        FROM tbl_pegawai p
        JOIN tbl_jabatan j ON p.id_jabatan = j.id_jabatan
        JOIN tbl_departemen d ON j.id_departemen = d.id_departemen
        WHERE p.id_pegawai = ?
        """,
        (actor_id,),
    ).fetchone()
    if not row:
        _raise_api(401, "ERR-AUTH-SESSION", "Sesi aktor tidak ditemukan atau tidak valid.")
    actor = dict(row)
    has_sub = bool(
        conn.execute(
            """
            SELECT 1 FROM tbl_pegawai WHERE id_atasan_langsung = ? AND is_active = 1
            UNION ALL
            SELECT 1 FROM tbl_pengajuan_cuti WHERE id_approver = ? AND status_pengajuan = 'PENDING_APPROVAL'
            LIMIT 1
            """,
            (actor_id, actor_id),
        ).fetchone()
    )
    role = resolve_rbac_role(actor)
    actor["rbac_role"] = role
    actor["has_subordinates"] = has_sub
    actor["permissions"] = compute_permissions(role, has_sub)
    return actor


def _require_perm(actor: dict[str, Any], perm_key: str, reason: str) -> None:
    if not actor["permissions"].get(perm_key, False):
        _raise_api(
            403,
            "ERR-RBAC-403",
            f"Akses ditolak ({actor['rbac_role']}): {reason}",
        )


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "127.0.0.1"


def _raise_api(status_code: int, code: str, message: str) -> None:
    raise HTTPException(
        status_code=status_code,
        detail={"error_code": code, "message": message},
    )


def _next_id(conn: sqlite3.Connection, table: str, col: str, prefix: str, width: int = 3) -> str:
    rows = conn.execute(f"SELECT {col} FROM {table}").fetchall()
    max_num = 0
    pat = re.compile(rf"^{re.escape(prefix)}(\d+)$")
    for r in rows:
        m = pat.match(str(r[0]))
        if m:
            max_num = max(max_num, int(m.group(1)))
    return f"{prefix}{max_num + 1:0{width}d}"


# ----------------------------
# Pydantic Schemas
# ----------------------------
class LoginPayload(BaseModel):
    identifier: str = Field(..., min_length=2)
    password: str = Field(..., min_length=1)
    requested_role: str | None = None


class PegawaiPayload(BaseModel):
    nip: str = Field(..., pattern=r"^\d{9,18}$")
    nama_lengkap: str = Field(..., min_length=3, max_length=150)
    email_perusahaan: str = Field(..., min_length=5, max_length=100)
    no_telepon: str = Field(..., min_length=8, max_length=20)
    id_jabatan: str
    id_atasan_langsung: str | None = None
    tgl_mulai_kerja: str
    status_karyawan: str
    status_ptkp: str = "TK/0"
    gaji_pokok: float = Field(..., gt=0)


class ApprovalPayload(BaseModel):
    decision: str
    catatan_approver: str = Field(..., min_length=3, max_length=255)
    actor_id: str = "PEG-001"


class LeaveSimulatePayload(BaseModel):
    id_pegawai: str
    jenis_cuti: str
    tgl_mulai: str
    tgl_selesai: str
    total_hari_kerja: int = Field(..., ge=1, le=90)
    has_attachment: bool = False


class CopilotAskPayload(BaseModel):
    question: str = Field(..., min_length=1, max_length=400)


class PresensiPayload(BaseModel):
    id_pegawai: str
    tgl_presensi: str
    jam_masuk: str
    jam_pulang: str
    metode_presensi: str
    latitude: float
    longitude: float
    jam_lembur: float = 0.0


class PayrollGeneratePayload(BaseModel):
    periode_bulan: str = Field(..., pattern=r"^\d{4}-\d{2}$")
    tgl_pencairan: str
    actor_id: str = "PEG-004"


@app.on_event("startup")
def _startup() -> None:
    init_db(force=False)


# ----------------------------
# Overview & Auth (UI-01)
# ----------------------------
@app.get("/api/overview")
def api_overview(request: Request, actor_id: str | None = Query(None)) -> dict[str, Any]:
    with get_connection() as conn:
        active_actor = _resolve_actor(conn, request, actor_id)
        perms = active_actor["permissions"]
        counts = get_table_counts(conn)

        if perms["can_approve_cuti"]:
            pending_cuti = int(
                conn.execute(
                    "SELECT COUNT(*) FROM tbl_pengajuan_cuti WHERE status_pengajuan = 'PENDING_APPROVAL' AND id_approver = ?",
                    (active_actor["id_pegawai"],),
                ).fetchone()[0]
            )
        else:
            pending_cuti = 0

        my_pending_cuti = int(
            conn.execute(
                "SELECT COUNT(*) FROM tbl_pengajuan_cuti WHERE status_pengajuan = 'PENDING_APPROVAL' AND id_pegawai = ?",
                (active_actor["id_pegawai"],),
            ).fetchone()[0]
        )

        if perms["can_view_all_presensi"]:
            gps_anomalies = int(
                conn.execute(
                    "SELECT COUNT(*) FROM tbl_presensi WHERE status_kehadiran = 'TERLAMBAT' OR jarak_radius_meter > 50.00"
                ).fetchone()[0]
            )
        else:
            gps_anomalies = int(
                conn.execute(
                    """
                    SELECT COUNT(*) FROM tbl_presensi pr
                    JOIN tbl_pegawai p ON pr.id_pegawai = p.id_pegawai
                    WHERE (pr.status_kehadiran = 'TERLAMBAT' OR pr.jarak_radius_meter > 50.00)
                      AND (p.id_pegawai = ? OR p.id_atasan_langsung = ?)
                    """,
                    (active_actor["id_pegawai"], active_actor["id_pegawai"]),
                ).fetchone()[0]
            )

        kuota_kritis = int(
            conn.execute(
                "SELECT COUNT(*) FROM tbl_kuota_cuti WHERE tahun_periode = 2026 AND sisa_kuota <= 7"
            ).fetchone()[0]
        )
        pending_bank = int(
            conn.execute(
                "SELECT COUNT(*) FROM tbl_slip_gaji WHERE status_transfer IN ('PENDING_BANK', 'HOLD')"
            ).fetchone()[0]
        )
        actors = rows_to_dicts(
            conn.execute(
                """
                SELECT p.id_pegawai, p.nip, p.nama_lengkap, p.email_perusahaan,
                       j.id_jabatan, j.kode_jabatan, j.nama_jabatan, j.level_eselon,
                       d.kode_departemen, d.nama_departemen,
                       COALESCE(kc.sisa_kuota, 12) AS sisa_kuota,
                       COALESCE(kc.total_hak_tahunan, 12) AS total_hak_tahunan
                FROM tbl_pegawai p
                JOIN tbl_jabatan j ON p.id_jabatan = j.id_jabatan
                JOIN tbl_departemen d ON j.id_departemen = d.id_departemen
                LEFT JOIN tbl_kuota_cuti kc ON p.id_pegawai = kc.id_pegawai AND kc.tahun_periode = 2026
                WHERE p.is_active = 1
                ORDER BY j.level_eselon ASC, p.id_pegawai ASC
                """
            ).fetchall()
        )
        for a in actors:
            has_sub = bool(
                conn.execute(
                    """
                    SELECT 1 FROM tbl_pegawai WHERE id_atasan_langsung = ? AND is_active = 1
                    UNION ALL
                    SELECT 1 FROM tbl_pengajuan_cuti WHERE id_approver = ? AND status_pengajuan = 'PENDING_APPROVAL'
                    LIMIT 1
                    """,
                    (a["id_pegawai"], a["id_pegawai"]),
                ).fetchone()
            )
            a["rbac_role"] = resolve_rbac_role(a)
            a["permissions"] = compute_permissions(a["rbac_role"], has_sub)

        if perms["can_view_all_payroll"]:
            latest_period_row = conn.execute(
                "SELECT periode_bulan, COALESCE(SUM(gaji_bersih), 0) AS total_bersih, COUNT(*) AS jml_slip FROM tbl_slip_gaji GROUP BY periode_bulan ORDER BY periode_bulan DESC LIMIT 1"
            ).fetchone()
        else:
            latest_period_row = conn.execute(
                "SELECT periode_bulan, COALESCE(SUM(gaji_bersih), 0) AS total_bersih, COUNT(*) AS jml_slip FROM tbl_slip_gaji WHERE id_pegawai = ? GROUP BY periode_bulan ORDER BY periode_bulan DESC LIMIT 1",
                (active_actor["id_pegawai"],),
            ).fetchone()

        cuti_disetujui = int(
            conn.execute(
                "SELECT COUNT(*) FROM tbl_pengajuan_cuti WHERE status_pengajuan = 'APPROVED'"
            ).fetchone()[0]
        )

        return {
            "db_stats": counts,
            "active_permissions": perms,
            "badges": {
                "pending_cuti": pending_cuti,
                "my_pending_cuti": my_pending_cuti,
                "gps_anomalies": gps_anomalies,
                "kuota_kritis": kuota_kritis,
                "pending_bank": pending_bank,
            },
            "home_kpis": {
                "pegawai_aktif": len(actors),
                "cuti_disetujui": cuti_disetujui,
                "latest_periode": latest_period_row["periode_bulan"] if latest_period_row else "2026-10",
                "latest_payroll_bersih": float(latest_period_row["total_bersih"]) if latest_period_row else 0.0,
            },
            "actors": actors,
            "demo_password": DEMO_SSO_PASSWORD,
            "site_coords": SITE_COORDS,
        }


@app.post("/api/auth/login")
def api_login(payload: LoginPayload, request: Request) -> dict[str, Any]:
    ident = payload.identifier.strip().lower()
    now = time.time()
    tracker = FAILED_LOGIN_TRACKER.get(ident, {"attempts": 0, "locked_until": 0.0})

    if tracker["locked_until"] > now:
        sisa_menit = max(1, int((tracker["locked_until"] - now) // 60) + 1)
        _raise_api(
            423,
            "ERR-AUTH-LOCKED",
            f"Akun terkunci sementara akibat 3x kesalahan kata sandi. Silakan coba lagi dalam {sisa_menit} menit atau gunakan tombol Reset Kunci Demo.",
        )

    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT p.*, j.kode_jabatan, j.nama_jabatan, j.level_eselon,
                   d.id_departemen, d.kode_departemen, d.nama_departemen
            FROM tbl_pegawai p
            JOIN tbl_jabatan j ON p.id_jabatan = j.id_jabatan
            JOIN tbl_departemen d ON j.id_departemen = d.id_departemen
            WHERE LOWER(p.email_perusahaan) = ? OR p.nip = ?
            """,
            (ident, payload.identifier.strip()),
        ).fetchone()

        if row is None:
            _raise_api(
                401,
                "ERR-AUTH-01",
                "Email perusahaan atau NIP tidak terdaftar di Master Pegawai PT. Swabina Gatra.",
            )

        user = dict(row)
        if not bool(user["is_active"]):
            _raise_api(
                403,
                "ERR-AUTH-INACTIVE",
                "Status kepegawaian nonaktif (is_active = FALSE). Hubungi Divisi SDM & Umum.",
            )

        if payload.password != DEMO_SSO_PASSWORD:
            tracker["attempts"] += 1
            sisa = 3 - tracker["attempts"]
            if tracker["attempts"] >= 3:
                tracker["locked_until"] = now + 15 * 60
                FAILED_LOGIN_TRACKER[ident] = tracker
                log_audit(
                    conn,
                    user["id_pegawai"],
                    "MOD-01-AUTH",
                    "ACCOUNT_LOCKOUT_15M",
                    _client_ip(request),
                    f"Akun {user['nip']} terkunci 15 menit setelah 3x gagal kata sandi",
                )
                conn.commit()
                _raise_api(
                    423,
                    "ERR-AUTH-LOCKED",
                    "Keamanan Internal (ERR-AUTH-02): Batas 3x percobaan terlampaui. Akun dikunci 15 menit & tercatat di Audit Log.",
                )
            FAILED_LOGIN_TRACKER[ident] = tracker
            log_audit(
                conn,
                user["id_pegawai"],
                "MOD-01-AUTH",
                "LOGIN_FAILED",
                _client_ip(request),
                f"Percobaan masuk gagal ke-{tracker['attempts']} untuk {user['email_perusahaan']}",
            )
            conn.commit()
            _raise_api(
                401,
                "ERR-AUTH-02",
                f"Kata sandi korporat tidak sesuai. Sisa kuota percobaan sebelum penguncian 15 menit: {sisa} kali.",
            )

        # Login berhasil: reset tracker & catat audit log
        FAILED_LOGIN_TRACKER.pop(ident, None)
        has_sub = bool(
            conn.execute(
                """
                SELECT 1 FROM tbl_pegawai WHERE id_atasan_langsung = ? AND is_active = 1
                UNION ALL
                SELECT 1 FROM tbl_pengajuan_cuti WHERE id_approver = ? AND status_pengajuan = 'PENDING_APPROVAL'
                LIMIT 1
                """,
                (user["id_pegawai"], user["id_pegawai"]),
            ).fetchone()
        )
        assigned_role = payload.requested_role or resolve_rbac_role(user)
        user["rbac_role"] = assigned_role
        user["has_subordinates"] = has_sub
        user["permissions"] = compute_permissions(assigned_role, has_sub)
        log_audit(
            conn,
            user["id_pegawai"],
            "MOD-01-AUTH",
            "LOGIN_SUCCESS",
            _client_ip(request),
            f"Autentikasi SSO berhasil sebagai {assigned_role} ({user['nama_jabatan']})",
        )
        conn.commit()
        return {"user": user, "session_token": f"JWT-SWABINA-{user['id_pegawai']}-{int(now)}"}


@app.post("/api/auth/unlock-demo")
def api_unlock_demo() -> dict[str, str]:
    FAILED_LOGIN_TRACKER.clear()
    return {"message": "Simulasi penguncian sesi (lockout) telah direset."}


@app.get("/api/audit-logs")
def api_audit_logs(
    request: Request,
    limit: int = Query(25, ge=1, le=200),
    scope: str = Query("auto"),
) -> dict[str, Any]:
    with get_connection() as conn:
        actor = _resolve_actor(conn, request)
        if scope != "self" and not actor["permissions"]["can_view_audit_logs"]:
            _require_perm(actor, "can_view_audit_logs", "Log keamanan sistem hanya dapat diakses HRD atau Direksi.")
        if scope == "self" and not actor["permissions"]["can_view_audit_logs"]:
            rows = rows_to_dicts(
                conn.execute(
                    """
                    SELECT al.*, p.nip, p.nama_lengkap
                    FROM tbl_audit_log al
                    JOIN tbl_pegawai p ON al.id_pegawai = p.id_pegawai
                    WHERE al.id_pegawai = ?
                    ORDER BY al.id_log DESC
                    LIMIT ?
                    """,
                    (actor["id_pegawai"], limit),
                ).fetchall()
            )
            return {"logs": rows}

        rows = rows_to_dicts(
            conn.execute(
                """
                SELECT al.*, p.nip, p.nama_lengkap
                FROM tbl_audit_log al
                JOIN tbl_pegawai p ON al.id_pegawai = p.id_pegawai
                ORDER BY al.id_log DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        )
        return {"logs": rows}


# ----------------------------
# Master Data (UI-02)
# ----------------------------
@app.get("/api/master/bootstrap")
def api_master_bootstrap(request: Request) -> dict[str, Any]:
    with get_connection() as conn:
        actor = _resolve_actor(conn, request)
        _require_perm(actor, "can_view_directory", "Direktori lengkap kepegawaian hanya dapat diakses oleh HRD dan Direksi.")
        departemen = rows_to_dicts(
            conn.execute("SELECT * FROM tbl_departemen ORDER BY id_departemen ASC").fetchall()
        )
        jabatan = rows_to_dicts(
            conn.execute(
                """
                SELECT j.*, d.kode_departemen, d.nama_departemen
                FROM tbl_jabatan j
                JOIN tbl_departemen d ON j.id_departemen = d.id_departemen
                ORDER BY j.level_eselon ASC, j.id_jabatan ASC
                """
            ).fetchall()
        )
        pegawai = rows_to_dicts(
            conn.execute(
                """
                SELECT p.*, j.kode_jabatan, j.nama_jabatan, j.level_eselon, j.tunjangan_jabatan,
                       d.id_departemen, d.kode_departemen, d.nama_departemen,
                       COALESCE(a.nama_lengkap, 'Direksi Utama') AS nama_atasan,
                       kc.sisa_kuota, kc.kuota_terpakai, kc.total_hak_tahunan
                FROM tbl_pegawai p
                JOIN tbl_jabatan j ON p.id_jabatan = j.id_jabatan
                JOIN tbl_departemen d ON j.id_departemen = d.id_departemen
                LEFT JOIN tbl_pegawai a ON p.id_atasan_langsung = a.id_pegawai
                LEFT JOIN tbl_kuota_cuti kc ON p.id_pegawai = kc.id_pegawai AND kc.tahun_periode = 2026
                ORDER BY p.id_pegawai ASC
                """
            ).fetchall()
        )
        next_peg = _next_id(conn, "tbl_pegawai", "id_pegawai", "PEG-", 3)
        return {
            "departemen": departemen,
            "jabatan": jabatan,
            "pegawai": pegawai,
            "next_id_pegawai": next_peg,
        }


@app.post("/api/pegawai")
def api_create_pegawai(payload: PegawaiPayload, request: Request) -> dict[str, Any]:
    if payload.status_karyawan not in ("TETAP", "KONTRAK"):
        _raise_api(400, "ERR-MASTER-STATUS", "Status karyawan wajib bernilai 'TETAP' atau 'KONTRAK'.")

    with get_connection() as conn:
        actor = _resolve_actor(conn, request)
        _require_perm(actor, "can_manage_employees", "Penambahan data induk karyawan hanya diotorisasi untuk Spesialis HRD.")
        new_id = _next_id(conn, "tbl_pegawai", "id_pegawai", "PEG-", 3)
        new_kuota_id = _next_id(conn, "tbl_kuota_cuti", "id_kuota", "KC-2026-", 3)
        try:
            conn.execute(
                """
                INSERT INTO tbl_pegawai (
                    id_pegawai, nip, nama_lengkap, email_perusahaan, no_telepon,
                    id_jabatan, id_atasan_langsung, tgl_mulai_kerja,
                    status_karyawan, status_ptkp, gaji_pokok, is_active
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
                """,
                (
                    new_id,
                    payload.nip.strip(),
                    payload.nama_lengkap.strip(),
                    payload.email_perusahaan.strip().lower(),
                    payload.no_telepon.strip(),
                    payload.id_jabatan,
                    payload.id_atasan_langsung or None,
                    payload.tgl_mulai_kerja,
                    payload.status_karyawan,
                    payload.status_ptkp,
                    payload.gaji_pokok,
                ),
            )
            conn.execute(
                """
                INSERT INTO tbl_kuota_cuti (
                    id_kuota, id_pegawai, tahun_periode, total_hak_tahunan, kuota_terpakai, sisa_kuota
                ) VALUES (?, ?, 2026, 12, 0, 12)
                """,
                (new_kuota_id, new_id),
            )
            log_audit(
                conn,
                actor["id_pegawai"],
                "MOD-02-MASTER",
                "CREATE_PEGAWAI",
                _client_ip(request),
                f"Menambahkan karyawan baru {new_id} ({payload.nama_lengkap}) dengan kuota awal 12 hari",
            )
            conn.commit()
        except sqlite3.IntegrityError as exc:
            conn.rollback()
            _raise_api(
                409,
                "ERR-MASTER-DUP",
                f"Gagal menyimpan karena NIP atau Email sudah terdaftar: {exc}",
            )
        return {"id_pegawai": new_id, "id_kuota": new_kuota_id, "message": f"Pegawai {new_id} berhasil disimpan."}


@app.put("/api/pegawai/{id_pegawai}")
def api_update_pegawai(id_pegawai: str, payload: PegawaiPayload, request: Request) -> dict[str, Any]:
    with get_connection() as conn:
        actor = _resolve_actor(conn, request)
        _require_perm(actor, "can_manage_employees", "Perubahan profil kepegawaian hanya diotorisasi untuk Spesialis HRD.")
        exists = conn.execute(
            "SELECT id_pegawai FROM tbl_pegawai WHERE id_pegawai = ?", (id_pegawai,)
        ).fetchone()
        if not exists:
            _raise_api(404, "ERR-NOT-FOUND", f"Pegawai {id_pegawai} tidak ditemukan.")
        try:
            conn.execute(
                """
                UPDATE tbl_pegawai SET
                    nip = ?, nama_lengkap = ?, email_perusahaan = ?, no_telepon = ?,
                    id_jabatan = ?, id_atasan_langsung = ?, tgl_mulai_kerja = ?,
                    status_karyawan = ?, status_ptkp = ?, gaji_pokok = ?
                WHERE id_pegawai = ?
                """,
                (
                    payload.nip.strip(),
                    payload.nama_lengkap.strip(),
                    payload.email_perusahaan.strip().lower(),
                    payload.no_telepon.strip(),
                    payload.id_jabatan,
                    payload.id_atasan_langsung or None,
                    payload.tgl_mulai_kerja,
                    payload.status_karyawan,
                    payload.status_ptkp,
                    payload.gaji_pokok,
                    id_pegawai,
                ),
            )
            log_audit(
                conn,
                actor["id_pegawai"],
                "MOD-02-MASTER",
                "UPDATE_PEGAWAI",
                _client_ip(request),
                f"Memperbarui profil & kompensasi master {id_pegawai} ({payload.nama_lengkap})",
            )
            conn.commit()
        except sqlite3.IntegrityError as exc:
            conn.rollback()
            _raise_api(409, "ERR-MASTER-DUP", f"Gagal memperbarui data pegawai: {exc}")
        return {"message": f"Profil pegawai {id_pegawai} berhasil diperbarui."}


@app.patch("/api/pegawai/{id_pegawai}/toggle-active")
def api_toggle_pegawai(id_pegawai: str, request: Request) -> dict[str, Any]:
    with get_connection() as conn:
        actor = _resolve_actor(conn, request)
        _require_perm(actor, "can_manage_employees", "Pengubahan status aktif karyawan hanya diotorisasi untuk Spesialis HRD.")
        row = conn.execute(
            "SELECT id_pegawai, nama_lengkap, is_active FROM tbl_pegawai WHERE id_pegawai = ?",
            (id_pegawai,),
        ).fetchone()
        if not row:
            _raise_api(404, "ERR-NOT-FOUND", f"Pegawai {id_pegawai} tidak ditemukan.")
        new_state = 0 if int(row["is_active"]) == 1 else 1
        conn.execute(
            "UPDATE tbl_pegawai SET is_active = ? WHERE id_pegawai = ?", (new_state, id_pegawai)
        )
        status_label = "DIAKTIFKAN" if new_state == 1 else "DINONAKTIFKAN"
        log_audit(
            conn,
            actor["id_pegawai"],
            "MOD-02-MASTER",
            "TOGGLE_ACTIVE_PEGAWAI",
            _client_ip(request),
            f"Karyawan {row['nama_lengkap']} ({id_pegawai}) {status_label}",
        )
        conn.commit()
        return {"id_pegawai": id_pegawai, "is_active": bool(new_state)}


# ----------------------------
# Portal ESS Cuti & Lampiran S3 (UI-03)
# ----------------------------
@app.get("/api/cuti/dashboard")
def api_cuti_dashboard(request: Request, id_pegawai: str | None = Query(None)) -> dict[str, Any]:
    with get_connection() as conn:
        actor = _resolve_actor(conn, request)
        perms = actor["permissions"]
        if perms["can_view_all_cuti"]:
            target_id = id_pegawai or actor["id_pegawai"]
        elif actor["rbac_role"] == "ROLE_APPROVER":
            req_id = id_pegawai or actor["id_pegawai"]
            is_sub = conn.execute(
                "SELECT 1 FROM tbl_pegawai WHERE id_pegawai = ? AND (id_pegawai = ? OR id_atasan_langsung = ?)",
                (req_id, actor["id_pegawai"], actor["id_pegawai"]),
            ).fetchone()
            target_id = req_id if is_sub else actor["id_pegawai"]
        else:
            target_id = actor["id_pegawai"]

        quota = conn.execute(
            """
            SELECT kc.*, p.nama_lengkap, p.nip, p.id_atasan_langsung,
                   j.nama_jabatan, d.nama_departemen,
                   COALESCE(atasan.nama_lengkap, 'Ir. Hendra Wijaya, M.M.') AS nama_atasan
            FROM tbl_kuota_cuti kc
            JOIN tbl_pegawai p ON kc.id_pegawai = p.id_pegawai
            JOIN tbl_jabatan j ON p.id_jabatan = j.id_jabatan
            JOIN tbl_departemen d ON j.id_departemen = d.id_departemen
            LEFT JOIN tbl_pegawai atasan ON p.id_atasan_langsung = atasan.id_pegawai
            WHERE kc.id_pegawai = ? AND kc.tahun_periode = 2026
            """,
            (target_id,),
        ).fetchone()

        if perms["can_view_all_cuti"]:
            where_tx = ""
            params_tx: tuple[Any, ...] = ()
        elif actor["rbac_role"] == "ROLE_APPROVER":
            where_tx = "WHERE c.id_pegawai = ? OR c.id_approver = ?"
            params_tx = (actor["id_pegawai"], actor["id_pegawai"])
        else:
            where_tx = "WHERE c.id_pegawai = ?"
            params_tx = (actor["id_pegawai"],)

        transactions = rows_to_dicts(
            conn.execute(
                f"""
                SELECT c.*, p.nip, p.nama_lengkap AS nama_pemohon,
                       d.kode_departemen, ap.nama_lengkap AS nama_approver,
                       l.nama_file, l.ukuran_kb, l.storage_url
                FROM tbl_pengajuan_cuti c
                JOIN tbl_pegawai p ON c.id_pegawai = p.id_pegawai
                JOIN tbl_jabatan j ON p.id_jabatan = j.id_jabatan
                JOIN tbl_departemen d ON j.id_departemen = d.id_departemen
                JOIN tbl_pegawai ap ON c.id_approver = ap.id_pegawai
                LEFT JOIN tbl_dokumen_lampiran l ON c.id_pengajuan = l.id_pengajuan
                {where_tx}
                ORDER BY c.tgl_pengajuan DESC, c.id_pengajuan DESC
                """,
                params_tx,
            ).fetchall()
        )
        q41 = run_named_query(conn, "4.1") if perms["can_view_all_cuti"] else {"columns": [], "rows": [], "count": 0}
        q43 = run_named_query(conn, "4.3") if perms["can_view_all_cuti"] else {"columns": [], "rows": [], "count": 0}
        q47 = run_named_query(conn, "4.7") if perms["can_view_all_cuti"] else {"columns": [], "rows": [], "count": 0}
        return {
            "target_id_pegawai": target_id,
            "quota": dict(quota) if quota else None,
            "transactions": transactions,
            "queries": {"q41": q41, "q43": q43, "q47": q47},
        }


@app.post("/api/cuti")
async def api_submit_cuti(
    request: Request,
    id_pegawai: str = Form(...),
    jenis_cuti: str = Form(...),
    tgl_mulai: str = Form(...),
    tgl_selesai: str = Form(...),
    total_hari_kerja: int = Form(...),
    alasan_cuti: str = Form(...),
    lampiran_simulasi_nama: str = Form(""),
    lampiran_simulasi_kb: int = Form(0),
    file: UploadFile | None = File(None),
) -> dict[str, Any]:
    if jenis_cuti not in ("TAHUNAN", "SAKIT", "KHUSUS", "MELAHIRKAN"):
        _raise_api(400, "ERR-CUTI-TYPE", "Kategori jenis cuti tidak valid.")
    if total_hari_kerja <= 0:
        _raise_api(400, "ERR-CUTI-DAYS", "Durasi cuti minimal 1 hari kerja (total_hari_kerja > 0).")
    if tgl_selesai < tgl_mulai:
        _raise_api(400, "ERR-DATE-01", "Tanggal selesai tidak boleh lebih awal dari tanggal mulai cuti.")

    # Validasi file S3 <= 5120 KB
    saved_doc: tuple[str, str, int] | None = None
    if file is not None and file.filename:
        raw = await file.read()
        size_kb = max(1, (len(raw) + 1023) // 1024)
        if size_kb > 5120:
            _raise_api(
                400,
                "ERR-FILE-5MB",
                f"Ukuran berkas ({size_kb} KB) melebihi batas maksimal 5 MB (5.120 KB). Mohon kompres berkas Anda.",
            )
        safe_name = re.sub(r"[^a-zA-Z0-9._-]", "_", file.filename)
        (UPLOADS_DIR / safe_name).write_bytes(raw)
        saved_doc = (safe_name, file.content_type or "application/pdf", size_kb)
    elif lampiran_simulasi_nama.strip():
        if lampiran_simulasi_kb <= 0 or lampiran_simulasi_kb > 5120:
            _raise_api(
                400,
                "ERR-FILE-5MB",
                f"Ukuran berkas lampiran ({lampiran_simulasi_kb} KB) harus antara 1 KB s.d. 5.120 KB.",
            )
        safe_name = re.sub(r"[^a-zA-Z0-9._-]", "_", lampiran_simulasi_nama.strip())
        mime = "image/jpeg" if safe_name.lower().endswith((".jpg", ".jpeg", ".png")) else "application/pdf"
        saved_doc = (safe_name, mime, lampiran_simulasi_kb)

    if jenis_cuti == "SAKIT" and saved_doc is None:
        _raise_api(
            400,
            "ERR-DOC-REQUIRED",
            "Pengajuan cuti SAKIT wajib melampirkan berkas Surat Keterangan Dokter ke S3 (<= 5.120 KB).",
        )

    with get_connection() as conn:
        actor = _resolve_actor(conn, request)
        if id_pegawai != actor["id_pegawai"] and not actor["permissions"]["can_manage_employees"]:
            _raise_api(403, "ERR-RBAC-403", "Anda hanya dapat mengajukan permohonan cuti atas nama akun Anda sendiri.")
        peg = conn.execute(
            "SELECT id_pegawai, nama_lengkap, id_atasan_langsung FROM tbl_pegawai WHERE id_pegawai = ?",
            (id_pegawai,),
        ).fetchone()
        if not peg:
            _raise_api(404, "ERR-NOT-FOUND", "Data pemohon tidak ditemukan.")

        kuota = conn.execute(
            "SELECT sisa_kuota FROM tbl_kuota_cuti WHERE id_pegawai = ? AND tahun_periode = 2026",
            (id_pegawai,),
        ).fetchone()
        sisa_kuota = int(kuota["sisa_kuota"]) if kuota else 0
        if jenis_cuti == "TAHUNAN" and total_hari_kerja > sisa_kuota:
            _raise_api(
                400,
                "ERR-QUOTA-01",
                f"Sisa saldo cuti tahunan Anda tidak mencukupi (tersisa {sisa_kuota} hari, diajukan {total_hari_kerja} hari).",
            )

        id_pengajuan = _next_id(conn, "tbl_pengajuan_cuti", "id_pengajuan", "CUTI-2026-", 3)
        id_approval = _next_id(conn, "tbl_approval_history", "id_approval", "APPR-2026-", 3)
        today_str = dt.date.today().strftime("%Y-%m-%d")
        reg_seq = int(id_pengajuan.split("-")[-1])
        nomor_reg = f"REG/CUTI/2026/11/{reg_seq:03d}"
        id_approver = peg["id_atasan_langsung"] or "PEG-001"

        conn.execute(
            """
            INSERT INTO tbl_pengajuan_cuti (
                id_pengajuan, nomor_registrasi, id_pegawai, jenis_cuti, tgl_pengajuan,
                tgl_mulai, tgl_selesai, total_hari_kerja, alasan_cuti, status_pengajuan, id_approver
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'PENDING_APPROVAL', ?)
            """,
            (
                id_pengajuan,
                nomor_reg,
                id_pegawai,
                jenis_cuti,
                today_str,
                tgl_mulai,
                tgl_selesai,
                total_hari_kerja,
                alasan_cuti.strip(),
                id_approver,
            ),
        )
        conn.execute(
            """
            INSERT INTO tbl_approval_history (
                id_approval, id_pengajuan, id_approver, level_hierarki,
                status_keputusan, catatan_approver, waktu_keputusan
            ) VALUES (?, ?, ?, 1, 'PENDING', 'Menunggu tinjauan pejabat penyetuju di portal UI-04', datetime('now', 'localtime'))
            """,
            (id_approval, id_pengajuan, id_approver),
        )
        if saved_doc is not None:
            id_lampiran = _next_id(conn, "tbl_dokumen_lampiran", "id_lampiran", "DOC-2026-", 3)
            storage_url = f"s3://swabina-hrm-docs/2026/11/{saved_doc[0]}"
            conn.execute(
                """
                INSERT INTO tbl_dokumen_lampiran (
                    id_lampiran, id_pengajuan, nama_file, tipe_mime, ukuran_kb, storage_url
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (id_lampiran, id_pengajuan, saved_doc[0], saved_doc[1], saved_doc[2], storage_url),
            )

        log_audit(
            conn,
            id_pegawai,
            "MOD-05-CUTI",
            "SUBMIT_CUTI",
            _client_ip(request),
            f"Mengajukan {jenis_cuti} {id_pengajuan} ({total_hari_kerja} hari kerja)",
        )
        conn.commit()
        return {
            "id_pengajuan": id_pengajuan,
            "nomor_registrasi": nomor_reg,
            "message": f"Permohonan {nomor_reg} berhasil dikirim ke antrean persetujuan.",
        }


@app.post("/api/cuti/{id_pengajuan}/cancel")
def api_cancel_cuti(id_pengajuan: str, request: Request) -> dict[str, Any]:
    with get_connection() as conn:
        actor = _resolve_actor(conn, request)
        row = conn.execute(
            "SELECT id_pegawai, status_pengajuan FROM tbl_pengajuan_cuti WHERE id_pengajuan = ?",
            (id_pengajuan,),
        ).fetchone()
        if not row:
            _raise_api(404, "ERR-NOT-FOUND", "Permohonan cuti tidak ditemukan.")
        if row["id_pegawai"] != actor["id_pegawai"] and not actor["permissions"]["can_manage_employees"]:
            _raise_api(403, "ERR-RBAC-403", "Anda tidak berhak membatalkan pengajuan cuti milik karyawan lain.")
        if row["status_pengajuan"] != "PENDING_APPROVAL":
            _raise_api(400, "ERR-STATE", "Hanya permohonan berstatus PENDING_APPROVAL yang dapat dibatalkan mandiri.")
        conn.execute(
            "UPDATE tbl_pengajuan_cuti SET status_pengajuan = 'CANCELLED' WHERE id_pengajuan = ?",
            (id_pengajuan,),
        )
        conn.execute(
            """
            UPDATE tbl_approval_history
            SET status_keputusan = 'REJECTED',
                catatan_approver = 'Dibatalkan mandiri oleh pemohon via portal ESS UI-03',
                waktu_keputusan = datetime('now', 'localtime')
            WHERE id_pengajuan = ?
            """,
            (id_pengajuan,),
        )
        log_audit(
            conn,
            row["id_pegawai"],
            "MOD-05-CUTI",
            "CANCEL_CUTI",
            _client_ip(request),
            f"Membatalkan mandiri pengajuan {id_pengajuan}",
        )
        conn.commit()
        return {"message": f"Permohonan {id_pengajuan} telah dibatalkan (CANCELLED)."}


# ----------------------------
# Approval & GPS Presensi (UI-04)
# ----------------------------
@app.get("/api/approval/queue")
def api_approval_queue(request: Request) -> dict[str, Any]:
    with get_connection() as conn:
        actor = _resolve_actor(conn, request)
        _require_perm(actor, "can_approve_cuti", "Karyawan non-manajerial tidak memiliki akses persetujuan cuti tim.")
        pending = rows_to_dicts(
            conn.execute(
                """
                SELECT c.id_pengajuan, c.nomor_registrasi, c.id_pegawai,
                       p.nama_lengkap AS pemohon, p.nip, j.nama_jabatan, d.nama_departemen,
                       c.jenis_cuti, c.tgl_pengajuan, c.tgl_mulai, c.tgl_selesai,
                       c.total_hari_kerja, c.alasan_cuti,
                       kc.sisa_kuota AS sisa_saldo_cuti_saat_ini,
                       c.id_approver, ap.nama_lengkap AS menunggu_persetujuan_dari,
                       l.nama_file, l.ukuran_kb, l.storage_url
                FROM tbl_pengajuan_cuti c
                JOIN tbl_pegawai p ON c.id_pegawai = p.id_pegawai
                JOIN tbl_jabatan j ON p.id_jabatan = j.id_jabatan
                JOIN tbl_departemen d ON j.id_departemen = d.id_departemen
                JOIN tbl_kuota_cuti kc ON p.id_pegawai = kc.id_pegawai AND kc.tahun_periode = 2026
                JOIN tbl_pegawai ap ON c.id_approver = ap.id_pegawai
                LEFT JOIN tbl_dokumen_lampiran l ON c.id_pengajuan = l.id_pengajuan
                WHERE c.status_pengajuan = 'PENDING_APPROVAL'
                  AND c.id_approver = ?
                ORDER BY c.tgl_pengajuan ASC
                """,
                (actor["id_pegawai"],),
            ).fetchall()
        )
        rejected_rows = rows_to_dicts(
            conn.execute(
                """
                SELECT
                    c.nomor_registrasi,
                    pemohon.nama_lengkap AS nama_pemohon,
                    c.jenis_cuti,
                    c.tgl_mulai,
                    c.total_hari_kerja,
                    c.status_pengajuan,
                    atasan.nama_lengkap AS pejabat_peninjau,
                    ah.catatan_approver,
                    ah.waktu_keputusan
                FROM tbl_pengajuan_cuti c
                JOIN tbl_pegawai pemohon ON c.id_pegawai = pemohon.id_pegawai
                JOIN tbl_pegawai atasan ON c.id_approver = atasan.id_pegawai
                JOIN tbl_approval_history ah ON c.id_pengajuan = ah.id_pengajuan
                WHERE c.status_pengajuan IN ('REJECTED', 'CANCELLED')
                  AND (? = 'ROLE_EXECUTIVE' OR c.id_approver = ?)
                ORDER BY ah.waktu_keputusan DESC
                """,
                (actor["rbac_role"], actor["id_pegawai"]),
            ).fetchall()
        )
        for item in pending:
            item["ai_advice"] = evaluate_leave_request_ai(
                conn,
                item["id_pegawai"],
                item["jenis_cuti"],
                item["tgl_pengajuan"],
                item["tgl_mulai"],
                item["tgl_selesai"],
                int(item["total_hari_kerja"]),
                bool(item.get("nama_file")),
                exclude_pengajuan_id=item["id_pengajuan"],
            )
        return {
            "pending": pending,
            "rejected_history": {"rows": rejected_rows, "count": len(rejected_rows)},
        }


@app.post("/api/approval/{id_pengajuan}/decision")
def api_decide_cuti(
    id_pengajuan: str, payload: ApprovalPayload, request: Request
) -> dict[str, Any]:
    decision = payload.decision.upper()
    if decision not in ("APPROVED", "REJECTED"):
        _raise_api(400, "ERR-DECISION", "Keputusan harus 'APPROVED' atau 'REJECTED'.")

    with get_connection() as conn:
        actor = _resolve_actor(conn, request, payload.actor_id)
        _require_perm(actor, "can_approve_cuti", "Karyawan biasa tidak memiliki wewenang menyetujui atau menolak cuti.")
        cuti = conn.execute(
            "SELECT * FROM tbl_pengajuan_cuti WHERE id_pengajuan = ?", (id_pengajuan,)
        ).fetchone()
        if not cuti:
            _raise_api(404, "ERR-NOT-FOUND", "Pengajuan cuti tidak ditemukan.")
        if cuti["id_approver"] != actor["id_pegawai"]:
            _raise_api(
                403,
                "ERR-RBAC-HIERARCHY",
                "Wewenang ditolak: Pengajuan ini ditujukan kepada atasan langsung lain sesuai struktur organisasi.",
            )
        if cuti["status_pengajuan"] != "PENDING_APPROVAL":
            _raise_api(400, "ERR-STATE", f"Pengajuan sudah diproses ({cuti['status_pengajuan']}).")

        try:
            if decision == "APPROVED" and cuti["jenis_cuti"] in ("TAHUNAN",):
                kuota = conn.execute(
                    "SELECT * FROM tbl_kuota_cuti WHERE id_pegawai = ? AND tahun_periode = 2026",
                    (cuti["id_pegawai"],),
                ).fetchone()
                if not kuota or int(kuota["sisa_kuota"]) < int(cuti["total_hari_kerja"]):
                    sisa = int(kuota["sisa_kuota"]) if kuota else 0
                    _raise_api(
                        400,
                        "ERR-QUOTA-ATOMIC",
                        f"Sisa cuti tahunan karyawan ({sisa} hari) tidak mencukupi untuk menyetujui pengajuan {cuti['total_hari_kerja']} hari kerja.",
                    )
                conn.execute(
                    """
                    UPDATE tbl_kuota_cuti
                    SET kuota_terpakai = kuota_terpakai + ?,
                        sisa_kuota = sisa_kuota - ?,
                        updated_at = datetime('now', 'localtime')
                    WHERE id_pegawai = ? AND tahun_periode = 2026
                    """,
                    (cuti["total_hari_kerja"], cuti["total_hari_kerja"], cuti["id_pegawai"]),
                )

            conn.execute(
                "UPDATE tbl_pengajuan_cuti SET status_pengajuan = ? WHERE id_pengajuan = ?",
                (decision, id_pengajuan),
            )
            existing_appr = conn.execute(
                "SELECT id_approval FROM tbl_approval_history WHERE id_pengajuan = ?",
                (id_pengajuan,),
            ).fetchone()
            if existing_appr:
                conn.execute(
                    """
                    UPDATE tbl_approval_history
                    SET id_approver = ?, status_keputusan = ?, catatan_approver = ?,
                        waktu_keputusan = datetime('now', 'localtime')
                    WHERE id_approval = ?
                    """,
                    (payload.actor_id, decision, payload.catatan_approver.strip(), existing_appr["id_approval"]),
                )
            else:
                new_appr = _next_id(conn, "tbl_approval_history", "id_approval", "APPR-2026-", 3)
                conn.execute(
                    """
                    INSERT INTO tbl_approval_history (
                        id_approval, id_pengajuan, id_approver, level_hierarki,
                        status_keputusan, catatan_approver, waktu_keputusan
                    ) VALUES (?, ?, ?, 1, ?, ?, datetime('now', 'localtime'))
                    """,
                    (new_appr, id_pengajuan, payload.actor_id, decision, payload.catatan_approver.strip()),
                )

            aksi = "APPROVE_CUTI" if decision == "APPROVED" else "REJECT_CUTI"
            log_audit(
                conn,
                actor["id_pegawai"],
                "MOD-05-CUTI",
                aksi,
                _client_ip(request),
                f"{decision} {id_pengajuan}: {payload.catatan_approver[:120]}",
            )
            conn.commit()
        except sqlite3.IntegrityError as exc:
            conn.rollback()
            _raise_api(400, "ERR-CONSTRAINT", f"Pelanggaran constraint transaksi DB: {exc}")

        return {
            "id_pengajuan": id_pengajuan,
            "decision": decision,
            "message": f"Pengajuan {id_pengajuan} resmi berstatus {decision}.",
        }


@app.get("/api/presensi")
def api_presensi(request: Request) -> dict[str, Any]:
    with get_connection() as conn:
        actor = _resolve_actor(conn, request)
        perms = actor["permissions"]
        if perms["can_view_all_presensi"]:
            where_pr = ""
            params_pr: tuple[Any, ...] = ()
        elif actor["rbac_role"] == "ROLE_APPROVER":
            where_pr = "WHERE p.id_pegawai = ? OR p.id_atasan_langsung = ?"
            params_pr = (actor["id_pegawai"], actor["id_pegawai"])
        else:
            where_pr = "WHERE p.id_pegawai = ?"
            params_pr = (actor["id_pegawai"],)

        logs = rows_to_dicts(
            conn.execute(
                f"""
                SELECT pr.*, p.nip, p.nama_lengkap, d.id_departemen, d.kode_departemen, d.nama_departemen
                FROM tbl_presensi pr
                JOIN tbl_pegawai p ON pr.id_pegawai = p.id_pegawai
                JOIN tbl_jabatan j ON p.id_jabatan = j.id_jabatan
                JOIN tbl_departemen d ON j.id_departemen = d.id_departemen
                {where_pr}
                ORDER BY pr.tgl_presensi DESC, pr.id_presensi DESC
                """,
                params_pr,
            ).fetchall()
        )
        anomalies = [
            r for r in logs if r["status_kehadiran"] == "TERLAMBAT" or float(r["jarak_radius_meter"]) > 50.0
        ]
        return {"presensi": logs, "anomalies_q45": {"rows": anomalies, "count": len(anomalies)}}


@app.post("/api/presensi")
def api_create_presensi(payload: PresensiPayload, request: Request) -> dict[str, Any]:
    if payload.metode_presensi not in ("MOBILE_GPS", "BIOMETRIK_FINGER", "BIOMETRIK_FACE"):
        _raise_api(400, "ERR-METHOD", "Metode presensi tidak valid.")

    with get_connection() as conn:
        actor = _resolve_actor(conn, request)
        if payload.id_pegawai != actor["id_pegawai"] and not actor["permissions"]["can_view_all_presensi"]:
            _raise_api(403, "ERR-RBAC-403", "Anda hanya dapat mencatat kehadiran GPS untuk akun Anda sendiri.")
        peg = conn.execute(
            """
            SELECT p.id_pegawai, p.nama_lengkap, d.id_departemen
            FROM tbl_pegawai p
            JOIN tbl_jabatan j ON p.id_jabatan = j.id_jabatan
            JOIN tbl_departemen d ON j.id_departemen = d.id_departemen
            WHERE p.id_pegawai = ?
            """,
            (payload.id_pegawai,),
        ).fetchone()
        if not peg:
            _raise_api(404, "ERR-NOT-FOUND", "Pegawai tidak ditemukan.")

        site = SITE_COORDS.get(peg["id_departemen"], SITE_COORDS["DEPT-01"])
        radius = haversine_meters(payload.latitude, payload.longitude, site["lat"], site["lon"])
        if payload.jam_masuk > "08:00:00" or radius > 50.0:
            status_hdr = "TERLAMBAT"
        elif payload.jam_lembur > 0:
            status_hdr = "LEMBUR_SAH"
        else:
            status_hdr = "TEPAT_WAKTU"

        new_id = _next_id(conn, "tbl_presensi", "id_presensi", "PRES-2026-", 3)
        try:
            conn.execute(
                """
                INSERT INTO tbl_presensi (
                    id_presensi, id_pegawai, tgl_presensi, jam_masuk, jam_pulang,
                    metode_presensi, latitude, longitude, jarak_radius_meter,
                    jam_lembur, status_kehadiran
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    new_id,
                    payload.id_pegawai,
                    payload.tgl_presensi,
                    payload.jam_masuk,
                    payload.jam_pulang,
                    payload.metode_presensi,
                    payload.latitude,
                    payload.longitude,
                    radius,
                    payload.jam_lembur,
                    status_hdr,
                ),
            )
            log_audit(
                conn,
                payload.id_pegawai,
                "MOD-06-PRESENSI",
                "CHECKIN_PRESENSI",
                _client_ip(request),
                f"Catat presensi {new_id} ({payload.metode_presensi}, radius {radius}m, status {status_hdr})",
            )
            conn.commit()
        except sqlite3.IntegrityError:
            conn.rollback()
            _raise_api(
                409,
                "ERR-PRESENSI-DUP",
                f"{peg['nama_lengkap']} sudah mencatat kehadiran pada tanggal {payload.tgl_presensi}.",
            )

        return {
            "id_presensi": new_id,
            "jarak_radius_meter": radius,
            "status_kehadiran": status_hdr,
            "geofencing_alert": radius > 50.0,
            "message": f"Presensi {new_id} dicatat (Radius {radius:.2f} m dari {site['nama']}, status: {status_hdr}).",
        }


# ----------------------------
# Payroll & Itemized Slip Gaji (UI-05)
# ----------------------------
@app.get("/api/payroll")
def api_payroll(request: Request, periode: str = Query("2026-10")) -> dict[str, Any]:
    with get_connection() as conn:
        actor = _resolve_actor(conn, request)
        perms = actor["permissions"]
        periods = [
            r[0]
            for r in conn.execute(
                "SELECT DISTINCT periode_bulan FROM tbl_slip_gaji ORDER BY periode_bulan DESC"
            ).fetchall()
        ]
        if perms["can_view_all_payroll"]:
            where_pay = "WHERE s.periode_bulan = ?"
            params_pay: tuple[Any, ...] = (periode,)
        else:
            where_pay = "WHERE s.periode_bulan = ? AND s.id_pegawai = ?"
            params_pay = (periode, actor["id_pegawai"])

        slips = rows_to_dicts(
            conn.execute(
                f"""
                SELECT s.*, p.nip, p.nama_lengkap, p.status_karyawan, p.status_ptkp,
                       p.email_perusahaan, j.nama_jabatan, d.kode_departemen, d.nama_departemen
                FROM tbl_slip_gaji s
                JOIN tbl_pegawai p ON s.id_pegawai = p.id_pegawai
                JOIN tbl_jabatan j ON p.id_jabatan = j.id_jabatan
                JOIN tbl_departemen d ON j.id_departemen = d.id_departemen
                {where_pay}
                ORDER BY s.id_slip ASC
                """,
                params_pay,
            ).fetchall()
        )
        kpi = conn.execute(
            f"""
            SELECT
                COALESCE(SUM(s.gaji_bruto), 0) AS total_bruto,
                COALESCE(SUM(s.upah_lembur), 0) AS total_lembur_rp,
                COALESCE(SUM(s.potongan_pph21_ter + s.potongan_bpjs), 0) AS total_potongan,
                COALESCE(SUM(s.gaji_bersih), 0) AS total_bersih,
                COALESCE(SUM(s.total_jam_lembur), 0) AS total_jam_lembur,
                COUNT(*) AS jumlah_slip
            FROM tbl_slip_gaji s
            {where_pay}
            """,
            params_pay,
        ).fetchone()
        q46 = run_named_query(conn, "4.6") if perms["can_view_all_payroll"] else {"columns": [], "rows": [], "count": 0}
        forecast_next = None
        if perms["can_view_all_payroll"]:
            fc_bundle = forecast_payroll_overtime(conn, horizon=1)
            if fc_bundle.get("forecast"):
                forecast_next = {
                    **fc_bundle["forecast"][0],
                    "r2_bersih": fc_bundle["models"].get("total_bersih", {}).get("r2", 0.0),
                    "growth_pct": fc_bundle["models"].get("total_bersih", {}).get("next_growth_pct", 0.0),
                }
        return {
            "periods": periods,
            "active_periode": periode,
            "kpi": dict(kpi) if kpi else {},
            "slips": slips,
            "q46_kontrak_lembur": q46,
            "forecast_next": forecast_next,
            "scope": "ALL" if perms["can_view_all_payroll"] else "SELF",
        }


@app.get("/api/payroll/slip/{id_slip}")
def api_slip_detail(id_slip: str, request: Request) -> dict[str, Any]:
    with get_connection() as conn:
        actor = _resolve_actor(conn, request)
        slip_row = conn.execute(
            """
            SELECT s.*, p.nip, p.nama_lengkap, p.status_karyawan, p.status_ptkp,
                   p.email_perusahaan, j.nama_jabatan, d.kode_departemen, d.nama_departemen
            FROM tbl_slip_gaji s
            JOIN tbl_pegawai p ON s.id_pegawai = p.id_pegawai
            JOIN tbl_jabatan j ON p.id_jabatan = j.id_jabatan
            JOIN tbl_departemen d ON j.id_departemen = d.id_departemen
            WHERE s.id_slip = ?
            """,
            (id_slip,),
        ).fetchone()
        if not slip_row:
            _raise_api(404, "ERR-NOT-FOUND", "Slip gaji tidak ditemukan.")
        slip = dict(slip_row)
        if not actor["permissions"]["can_view_all_payroll"] and slip["id_pegawai"] != actor["id_pegawai"]:
            _raise_api(403, "ERR-RBAC-PRIVACY", "Akses ditolak: Anda hanya dapat membuka slip gaji milik Anda sendiri.")
        komponen = get_itemized_components(conn, slip)
        return {"slip": slip, "komponen": komponen}


@app.post("/api/payroll/generate")
def api_generate_payroll(payload: PayrollGeneratePayload, request: Request) -> dict[str, Any]:
    ym_compact = payload.periode_bulan.replace("-", "")
    year_s, mon_s = payload.periode_bulan.split("-")

    with get_connection() as conn:
        actor = _resolve_actor(conn, request, payload.actor_id)
        _require_perm(actor, "can_run_payroll", "Pemrosesan batch payroll bulanan hanya diotorisasi untuk Spesialis HRD & Payroll.")
        exists = int(
            conn.execute(
                "SELECT COUNT(*) FROM tbl_slip_gaji WHERE periode_bulan = ?",
                (payload.periode_bulan,),
            ).fetchone()[0]
        )
        if exists > 0:
            _raise_api(
                409,
                "ERR-PAYROLL-DUP",
                f"Payroll periode {payload.periode_bulan} sudah pernah diproses ({exists} slip aktif). Pencairan ganda tidak diizinkan.",
            )

        employees = rows_to_dicts(
            conn.execute(
                """
                SELECT p.*, j.tunjangan_jabatan
                FROM tbl_pegawai p
                JOIN tbl_jabatan j ON p.id_jabatan = j.id_jabatan
                WHERE p.is_active = 1
                ORDER BY p.id_pegawai ASC
                """
            ).fetchall()
        )
        if not employees:
            _raise_api(400, "ERR-NO-EMP", "Tidak ada pegawai aktif untuk diproses.")

        created = 0
        for idx, emp in enumerate(employees, start=1):
            # Hitung lembur dari tbl_presensi bulan terkait (fallback estimasi realistis 0-10 jam jika belum ada log)
            ot_row = conn.execute(
                """
                SELECT COALESCE(SUM(jam_lembur), 0) AS ot_hours
                FROM tbl_presensi
                WHERE id_pegawai = ? AND substr(tgl_presensi, 1, 7) = ?
                """,
                (emp["id_pegawai"], payload.periode_bulan),
            ).fetchone()
            jam_lembur = float(ot_row["ot_hours"] or 0.0)
            if jam_lembur == 0.0 and emp["id_pegawai"] != "PEG-001":
                jam_lembur = float((idx % 6) * 2 + 2)

            fig = calculate_slip_figures(
                float(emp["gaji_pokok"]),
                float(emp["tunjangan_jabatan"]),
                jam_lembur,
                emp["status_ptkp"],
            )
            seq = emp["id_pegawai"].split("-")[-1]
            id_slip = f"SLIP-{ym_compact}-{seq}"
            nomor_slip = f"PAY/{year_s}/{mon_s}/{seq}"
            status_tf = "PENDING_BANK"

            conn.execute(
                """
                INSERT INTO tbl_slip_gaji (
                    id_slip, nomor_slip, id_pegawai, periode_bulan, tgl_pencairan,
                    total_hadir, total_jam_lembur, gaji_pokok, tunjangan_tetap,
                    upah_lembur, gaji_bruto, potongan_bpjs, potongan_pph21_ter,
                    gaji_bersih, status_transfer
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    id_slip,
                    nomor_slip,
                    emp["id_pegawai"],
                    payload.periode_bulan,
                    payload.tgl_pencairan,
                    21,
                    jam_lembur,
                    float(emp["gaji_pokok"]),
                    float(emp["tunjangan_jabatan"]),
                    fig["upah_lembur"],
                    fig["gaji_bruto"],
                    fig["potongan_bpjs"],
                    fig["potongan_pph21_ter"],
                    fig["gaji_bersih"],
                    status_tf,
                ),
            )
            # Simpan komponen rincian ke tbl_komponen_gaji
            komp_rows = [
                ("GAPOK", "Gaji Pokok Bulanan", "PENERIMAAN", float(emp["gaji_pokok"])),
                ("TUNJ-JAB", "Tunjangan Jabatan & Tetap", "PENERIMAAN", float(emp["tunjangan_jabatan"])),
                ("LEMBUR", f"Upah Lembur 1/173 ({jam_lembur:.1f} Jam)", "PENERIMAAN", fig["upah_lembur"]),
                ("BPJS-TK", "Potongan BPJS Ketenagakerjaan JHT 2%", "POTONGAN", fig["bpjs_tk"]),
                ("BPJS-KES", "Potongan BPJS Kesehatan 1%", "POTONGAN", fig["bpjs_kes"]),
                ("PPH21-TER", "Potongan Pajak PPh 21 Skema TER PP 58", "POTONGAN", fig["potongan_pph21_ter"]),
            ]
            for kode, nama, jenis, nom in komp_rows:
                if nom <= 0:
                    continue
                id_k = _next_id(conn, "tbl_komponen_gaji", "id_komponen", "KOMP-", 3)
                conn.execute(
                    """
                    INSERT INTO tbl_komponen_gaji (
                        id_komponen, id_slip, kode_komponen, nama_komponen, jenis_komponen, nominal
                    ) VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (id_k, id_slip, kode, nama, jenis, nom),
                )
            created += 1

        log_audit(
            conn,
            actor["id_pegawai"],
            "MOD-07-PAYROLL",
            "GENERATE_PAYROLL",
            _client_ip(request),
            f"Mengeksekusi batch payroll {payload.periode_bulan} untuk {created} pegawai aktif",
        )
        conn.commit()
        return {
            "periode_bulan": payload.periode_bulan,
            "created": created,
            "message": f"Batch payroll {payload.periode_bulan} berhasil digenerate ({created} slip gaji).",
        }


@app.patch("/api/payroll/slip/{id_slip}/release")
def api_release_slip(id_slip: str, request: Request, actor_id: str = Query("PEG-004")) -> dict[str, Any]:
    with get_connection() as conn:
        actor = _resolve_actor(conn, request, actor_id)
        _require_perm(actor, "can_run_payroll", "Pencairan transfer bank payroll hanya diotorisasi untuk Spesialis HRD & Payroll.")
        row = conn.execute(
            "SELECT id_slip, nomor_slip, status_transfer FROM tbl_slip_gaji WHERE id_slip = ?",
            (id_slip,),
        ).fetchone()
        if not row:
            _raise_api(404, "ERR-NOT-FOUND", "Slip gaji tidak ditemukan.")
        conn.execute(
            "UPDATE tbl_slip_gaji SET status_transfer = 'PAID' WHERE id_slip = ?", (id_slip,)
        )
        log_audit(
            conn,
            actor["id_pegawai"],
            "MOD-07-PAYROLL",
            "DISBURSE_PAYROLL",
            _client_ip(request),
            f"Mencairkan transfer bank {row['nomor_slip']} menjadi PAID",
        )
        conn.commit()
        return {"id_slip": id_slip, "status_transfer": "PAID"}


# ----------------------------
# Executive Analytics & SQL Explorer (UI-06)
# ----------------------------
@app.get("/api/analytics")
def api_analytics(
    request: Request,
    min_hari_dept: int = Query(8, ge=0, le=100),
    min_freq_cuti: int = Query(3, ge=1, le=20),
    min_payroll_dept: float = Query(50_000_000.0, ge=0.0),
    min_lembur_bulan: float = Query(100.0, ge=0.0),
    min_review_approver: int = Query(5, ge=1, le=100),
    min_avg_cuti: float = Query(2.0, ge=0.0, le=10.0),
    min_lembur_metode: float = Query(10.0, ge=0.0),
    periode_filter: str = Query("ALL"),
    dept_filter: str = Query("ALL"),
    status_filter: str = Query("ALL"),
) -> dict[str, Any]:
    with get_connection() as conn:
        actor = _resolve_actor(conn, request)
        _require_perm(actor, "can_view_analytics", "Laporan Eksekutif & Analitik BI hanya tersedia untuk Direksi dan Manajer Eksekutif.")
        results = run_all_analytics(
            conn,
            min_hari_dept=min_hari_dept,
            min_freq_cuti=min_freq_cuti,
            min_payroll_dept=min_payroll_dept,
            min_lembur_bulan=min_lembur_bulan,
            min_review_approver=min_review_approver,
            min_avg_cuti=min_avg_cuti,
            min_lembur_metode=min_lembur_metode,
            periode_filter=periode_filter,
            dept_filter=dept_filter,
            status_filter=status_filter,
        )
        periods = [
            r[0]
            for r in conn.execute(
                "SELECT DISTINCT periode_bulan FROM tbl_slip_gaji ORDER BY periode_bulan ASC"
            ).fetchall()
        ]
        return {"analytics": results, "available_periods": periods}


@app.get("/api/queries/catalog")
def api_queries_catalog() -> dict[str, Any]:
    items = [
        {"id": qid, "kode": m["kode"], "kategori": m["kategori"], "layar": m["layar"], "judul": m["judul"]}
        for qid, m in STATIC_QUERIES.items()
    ] + [
        {"id": "5.1", "kode": "Q-5.1", "kategori": "ANALITIK", "layar": "UI-06", "judul": "Beban Cuti Departemen (GROUP BY - HAVING)"},
        {"id": "5.2", "kode": "Q-5.2", "kategori": "ANALITIK", "layar": "UI-06", "judul": "Early Warning Pegawai Sering Cuti >= 3x"},
        {"id": "5.3", "kode": "Q-5.3", "kategori": "ANALITIK", "layar": "UI-06", "judul": "Realisasi Payroll, Lembur & PPh 21 per Departemen"},
        {"id": "5.4", "kode": "Q-5.4", "kategori": "ANALITIK", "layar": "UI-06", "judul": "Tren Pengeluaran Payroll & Lembur Bulanan"},
        {"id": "5.5", "kode": "Q-5.5", "kategori": "ANALITIK", "layar": "UI-06", "judul": "Evaluasi Beban Kerja Approver (Bottleneck)"},
        {"id": "5.6", "kode": "Q-5.6", "kategori": "ANALITIK", "layar": "UI-06", "judul": "Komparasi Cuti Pegawai TETAP vs KONTRAK"},
        {"id": "5.7", "kode": "Q-5.7", "kategori": "ANALITIK", "layar": "UI-06", "judul": "Audit Produktivitas Lembur per Metode Presensi"},
    ]
    return {"catalog": items, "tables": TABLE_ORDER}


@app.get("/api/queries/{query_id}")
def api_run_query(query_id: str) -> dict[str, Any]:
    with get_connection() as conn:
        try:
            return run_named_query(conn, query_id)
        except KeyError as exc:
            _raise_api(404, "ERR-QUERY-404", str(exc))


@app.post("/api/system/reset-db")
def api_reset_db() -> dict[str, Any]:
    FAILED_LOGIN_TRACKER.clear()
    stats = init_db(force=True)
    return {"message": "Basis data SQLite berhasil direset ke 228 baris transaksi awal Minggu 9.", "db_stats": stats}


@app.get("/api/ml/insights")
def api_ml_insights(
    request: Request,
    dept_filter: str = Query("ALL"),
    status_filter: str = Query("ALL"),
) -> dict[str, Any]:
    with get_connection() as conn:
        actor = _resolve_actor(conn, request)
        _require_perm(actor, "can_view_analytics", "Modul Prediksi & Machine Learning Eksekutif hanya diotorisasi untuk Direksi.")
        return build_ml_insights_bundle(conn, dept_filter=dept_filter, status_filter=status_filter)


@app.post("/api/ml/leave-simulate")
def api_ml_leave_simulate(payload: LeaveSimulatePayload, request: Request) -> dict[str, Any]:
    with get_connection() as conn:
        actor = _resolve_actor(conn, request)
        if not actor["permissions"]["can_view_all_cuti"] and payload.id_pegawai != actor["id_pegawai"]:
            _raise_api(403, "ERR-RBAC-403", "Anda hanya dapat menyimulasikan kesiapan cuti untuk akun Anda sendiri.")
        return evaluate_leave_request_ai(
            conn,
            payload.id_pegawai,
            payload.jenis_cuti,
            dt.date.today().isoformat(),
            payload.tgl_mulai,
            payload.tgl_selesai,
            payload.total_hari_kerja,
            payload.has_attachment,
        )


@app.post("/api/ai/ask")
def api_ai_ask(payload: CopilotAskPayload, request: Request) -> dict[str, Any]:
    with get_connection() as conn:
        actor = _resolve_actor(conn, request)
        return answer_hr_copilot(conn, actor, payload.question)


# Serve Frontend SPA & static assets (literal "static" agar terpromosi ke Vercel CDN saat build)
app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/")
def serve_index() -> FileResponse:
    index_file = STATIC_DIR / "index.html"
    if not index_file.exists():
        raise HTTPException(status_code=404, detail="Frontend static/index.html belum dibuat.")
    return FileResponse(index_file)
