"""
Utilitas Autentikasi Kriptografis (scrypt), Kontrol Akses RBAC 4 Peran, & Helper API.
Selaras penuh dengan 6 Fitur SRS (24 kebutuhan) dan Matriks Otorisasi DPPL.
"""

from __future__ import annotations

import hashlib
import hmac
import re
import sqlite3
from typing import Any

from fastapi import HTTPException, Request

DEMO_SSO_PASSWORD = "Swabina@2026"
_PW_SALT = b"swabina-gatra-sig-hrm-2026-argon-scrypt"
_DEMO_PASSWORD_HASH = hashlib.scrypt(
    DEMO_SSO_PASSWORD.encode("utf-8"),
    salt=_PW_SALT,
    n=16384,
    r=8,
    p=1,
)


def verify_sso_password(plain_password: str) -> bool:
    """Verifikasi kata sandi menggunakan hashing scrypt ber-salt & pembandingan constant-time."""
    candidate = hashlib.scrypt(
        plain_password.encode("utf-8"),
        salt=_PW_SALT,
        n=16384,
        r=8,
        p=1,
    )
    return hmac.compare_digest(candidate, _DEMO_PASSWORD_HASH)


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
    """Bangun matriks hak akses konsisten untuk seluruh 6 Modul SRS & 14 Use Case."""
    if role == "ROLE_EXECUTIVE":
        return {
            "views": [
                "home", "rekrutmen", "karyawan", "cuti", "persetujuan",
                "presensi", "kpi", "payroll", "analitik", "keamanan",
            ],
            "can_view_recruitment": True,
            "can_manage_recruitment": False,
            "can_view_directory": True,
            "can_manage_employees": False,
            "can_view_all_docs": True,
            "can_view_all_cuti": True,
            "can_approve_cuti": True,
            "can_view_all_presensi": True,
            "can_view_all_kpi": True,
            "can_manage_kpi_targets": False,
            "can_evaluate_kpi_team": True,
            "can_manage_training": False,
            "can_view_all_payroll": True,
            "can_run_payroll": False,
            "can_export_bank": False,
            "can_view_analytics": True,
            "can_view_whatif": True,
            "can_view_audit_logs": True,
        }
    if role == "ROLE_HRD_PAYROLL":
        views = ["home", "rekrutmen", "karyawan", "cuti"]
        if has_subordinates:
            views.append("persetujuan")
        views.extend(["presensi", "kpi", "payroll", "keamanan"])
        return {
            "views": views,
            "can_view_recruitment": True,
            "can_manage_recruitment": True,
            "can_view_directory": True,
            "can_manage_employees": True,
            "can_view_all_docs": True,
            "can_view_all_cuti": True,
            "can_approve_cuti": has_subordinates,
            "can_view_all_presensi": True,
            "can_view_all_kpi": True,
            "can_manage_kpi_targets": True,
            "can_evaluate_kpi_team": has_subordinates,
            "can_manage_training": True,
            "can_view_all_payroll": True,
            "can_run_payroll": True,
            "can_export_bank": True,
            "can_view_analytics": False,
            "can_view_whatif": False,
            "can_view_audit_logs": True,
        }
    if role == "ROLE_APPROVER":
        return {
            "views": ["home", "cuti", "persetujuan", "presensi", "kpi", "payroll"],
            "can_view_recruitment": False,
            "can_manage_recruitment": False,
            "can_view_directory": False,
            "can_manage_employees": False,
            "can_view_all_docs": False,
            "can_view_all_cuti": False,
            "can_approve_cuti": True,
            "can_view_all_presensi": False,
            "can_view_all_kpi": False,
            "can_manage_kpi_targets": False,
            "can_evaluate_kpi_team": True,
            "can_manage_training": False,
            "can_view_all_payroll": False,
            "can_run_payroll": False,
            "can_export_bank": False,
            "can_view_analytics": False,
            "can_view_whatif": False,
            "can_view_audit_logs": False,
        }
    # ROLE_ESS: Karyawan Operasional (akses pribadi mandiri saja)
    return {
        "views": ["home", "cuti", "presensi", "kpi", "payroll"],
        "can_view_recruitment": False,
        "can_manage_recruitment": False,
        "can_view_directory": False,
        "can_manage_employees": False,
        "can_view_all_docs": False,
        "can_view_all_cuti": False,
        "can_approve_cuti": False,
        "can_view_all_presensi": False,
        "can_view_all_kpi": False,
        "can_manage_kpi_targets": False,
        "can_evaluate_kpi_team": False,
        "can_manage_training": False,
        "can_view_all_payroll": False,
        "can_run_payroll": False,
        "can_export_bank": False,
        "can_view_analytics": False,
        "can_view_whatif": False,
        "can_view_audit_logs": False,
    }


def has_subordinates_or_pending(conn: sqlite3.Connection, actor_id: str) -> bool:
    """Cek apakah aktor memiliki bawahan aktif atau antrean persetujuan cuti/lembur."""
    return bool(
        conn.execute(
            """
            SELECT 1 FROM tbl_pegawai WHERE id_atasan_langsung = ? AND is_active = 1
            UNION ALL
            SELECT 1 FROM tbl_pengajuan_cuti WHERE id_approver = ? AND status_pengajuan = 'PENDING_APPROVAL'
            UNION ALL
            SELECT 1 FROM tbl_pengajuan_lembur WHERE id_approver = ? AND status_lembur = 'PENDING_APPROVAL'
            LIMIT 1
            """,
            (actor_id, actor_id, actor_id),
        ).fetchone()
    )


def raise_api(status_code: int, code: str, message: str) -> None:
    raise HTTPException(
        status_code=status_code,
        detail={"error_code": code, "message": message},
    )


def resolve_actor(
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
        raise_api(401, "ERR-AUTH-SESSION", "Sesi aktor tidak ditemukan atau tidak valid.")
    actor = dict(row)
    has_sub = has_subordinates_or_pending(conn, actor_id)
    role = resolve_rbac_role(actor)
    actor["rbac_role"] = role
    actor["has_subordinates"] = has_sub
    actor["permissions"] = compute_permissions(role, has_sub)
    return actor


def require_perm(actor: dict[str, Any], perm_key: str, reason: str) -> None:
    if not actor["permissions"].get(perm_key, False):
        raise_api(
            403,
            "ERR-RBAC-403",
            f"Akses ditolak ({actor['rbac_role']}): {reason}",
        )


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "127.0.0.1"


def next_id(conn: sqlite3.Connection, table: str, col: str, prefix: str, width: int = 3) -> str:
    rows = conn.execute(f"SELECT {col} FROM {table}").fetchall()
    max_num = 0
    pat = re.compile(rf"^{re.escape(prefix)}(\d+)$")
    for r in rows:
        m = pat.match(str(r[0]))
        if m:
            max_num = max(max_num, int(m.group(1)))
    return f"{prefix}{max_num + 1:0{width}d}"
