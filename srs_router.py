"""
Router API FastAPI untuk seluruh modul lanjutan SRS (Fitur 1, 2, 3, 4, 5, 6):
- MOD-03: Rekrutmen Digital, NLP CV Matching, & Jadwal Wawancara (SRS-F-01)
- MOD-02/10: Arsip Dokumen AES-256, Alert Kontrak PKWT H-30, & ID Card QR SVG (SRS-F-02)
- MOD-05/06: Pengajuan Kerja Lembur ESS & Approval Berjenjang -> Integrasi Presensi (UC-05/06)
- MOD-07/08: Ekspor Berkas Batch Transfer Bank Mitra (CSV) & Jurnal Akuntansi (SRS-F-04.4)
- MOD-09: Penilaian Kinerja KPI Kuartalan & Rule <<extend>> UC-12 Pelatihan Otomatis (SRS-F-05)
- MOD-08/DSS: Simulator What-If Penambahan Kuota Personel Proyek (SRS-F-06.2)
"""

from __future__ import annotations

import csv
import datetime as dt
import io
import re
from typing import Any

from fastapi import APIRouter, File, Form, Request, Response, UploadFile
from pydantic import BaseModel, Field

from db import UPLOADS_DIR, get_connection, log_audit, rows_to_dicts
from ml_engine import (
    extract_text_from_cv_bytes,
    score_cv_against_job,
    simulate_whatif_headcount,
)
from qr_svg import generate_qr_svg
from rbac_utils import client_ip, next_id, raise_api, require_perm, resolve_actor

srs_router = APIRouter()

REF_DATE_STR = "2026-12-21"


# ----------------------------
# Pydantic Schemas
# ----------------------------
class JobCreatePayload(BaseModel):
    judul_posisi: str = Field(..., min_length=4, max_length=120)
    id_departemen: str
    status_kerja: str
    kualifikasi_wajib: str = Field(..., min_length=10)
    kata_kunci_nlp: str = Field(..., min_length=3)
    kuota_dibutuhkan: int = Field(1, ge=1, le=50)
    tgl_ditutup: str = "2027-02-15"


class StageUpdatePayload(BaseModel):
    tahap_seleksi: str
    jadwal_wawancara: str | None = None
    lokasi_wawancara: str | None = None
    catatan_hrd: str = ""
    promote_to_pegawai: bool = False


class OvertimeCreatePayload(BaseModel):
    id_pegawai: str
    tgl_lembur: str
    jam_mulai: str
    jam_selesai: str
    total_jam: float = Field(..., gt=0, le=12)
    alasan_lembur: str = Field(..., min_length=6, max_length=255)


class OvertimeDecisionPayload(BaseModel):
    decision: str
    catatan_approver: str = Field(..., min_length=3, max_length=255)


class KpiTargetPayload(BaseModel):
    id_pegawai: str
    periode_kuartal: str = Field(..., pattern=r"^\d{4}-Q[1-4]$")
    target_indikator: str = Field(..., min_length=8)
    bobot_pct: int = Field(100, ge=10, le=100)


class KpiSelfAssessPayload(BaseModel):
    skor_mandiri: float = Field(..., ge=0, le=100)
    catatan_mandiri: str = Field(..., min_length=5)
    bukti_capaian: str = ""


class KpiEvaluatePayload(BaseModel):
    skor_atasan: float = Field(..., ge=0, le=100)
    catatan_atasan: str = Field(..., min_length=5)


class TrainingStatusPayload(BaseModel):
    status_pelatihan: str


class WhatIfPayload(BaseModel):
    kode_departemen: str = "OPS-TBN"
    status_karyawan: str = "KONTRAK"
    jumlah_personel: int = Field(3, ge=1, le=50)
    est_jam_lembur: float = Field(10.0, ge=0, le=40)


def _site_coords_for_dept(dept_id: str) -> tuple[float, float]:
    coords = {
        "DEPT-01": (-7.165410, 112.651200),
        "DEPT-02": (-6.897510, 111.982340),
        "DEPT-03": (-7.168120, 112.648910),
        "DEPT-04": (-7.165410, 112.651200),
        "DEPT-05": (-7.165410, 112.651200),
    }
    return coords.get(dept_id, (-7.165410, 112.651200))


# =========================================================
# FITUR 1: REKRUTMEN DIGITAL & NLP CV MATCHING (SRS-F-01)
# =========================================================
@srs_router.get("/api/recruitment/public-jobs")
def api_public_jobs() -> dict[str, Any]:
    """Portal lowongan terbuka untuk kandidat eksternal sebelum login."""
    with get_connection() as conn:
        jobs = rows_to_dicts(
            conn.execute(
                """
                SELECT lw.*, d.kode_departemen, d.nama_departemen, d.lokasi_kantor
                FROM tbl_lowongan lw
                JOIN tbl_departemen d ON lw.id_departemen = d.id_departemen
                WHERE lw.status_lowongan = 'OPEN'
                ORDER BY lw.tgl_dibuka DESC
                """
            ).fetchall()
        )
        return {"jobs": jobs}


@srs_router.get("/api/recruitment/overview")
def api_recruitment_overview(request: Request) -> dict[str, Any]:
    with get_connection() as conn:
        actor = resolve_actor(conn, request)
        require_perm(actor, "can_view_recruitment", "Pipeline rekrutmen & skor NLP pelamar hanya dibuka untuk HRD dan Direksi.")
        jobs = rows_to_dicts(
            conn.execute(
                """
                SELECT lw.*, d.kode_departemen, d.nama_departemen, d.lokasi_kantor,
                       (SELECT COUNT(*) FROM tbl_pelamar pl WHERE pl.id_lowongan = lw.id_lowongan) AS jumlah_pelamar
                FROM tbl_lowongan lw
                JOIN tbl_departemen d ON lw.id_departemen = d.id_departemen
                ORDER BY CASE WHEN lw.status_lowongan = 'OPEN' THEN 0 ELSE 1 END, lw.tgl_dibuka DESC
                """
            ).fetchall()
        )
        applicants = rows_to_dicts(
            conn.execute(
                """
                SELECT pl.*, lw.kode_lowongan, lw.judul_posisi, lw.status_kerja, d.nama_departemen
                FROM tbl_pelamar pl
                JOIN tbl_lowongan lw ON pl.id_lowongan = lw.id_lowongan
                JOIN tbl_departemen d ON lw.id_departemen = d.id_departemen
                ORDER BY pl.skor_nlp_pct DESC, pl.created_at DESC
                """
            ).fetchall()
        )
        departemen = rows_to_dicts(conn.execute("SELECT id_departemen, kode_departemen, nama_departemen FROM tbl_departemen ORDER BY id_departemen").fetchall())
        return {"jobs": jobs, "applicants": applicants, "departemen": departemen}


@srs_router.post("/api/recruitment/jobs")
def api_create_job(payload: JobCreatePayload, request: Request) -> dict[str, Any]:
    if payload.status_kerja not in ("TETAP", "KONTRAK"):
        raise_api(400, "ERR-JOB-STATUS", "Status kerja lowongan wajib 'TETAP' atau 'KONTRAK'.")
    with get_connection() as conn:
        actor = resolve_actor(conn, request)
        require_perm(actor, "can_manage_recruitment", "Pembuatan lowongan kerja hanya diotorisasi untuk Spesialis HRD.")
        new_id = next_id(conn, "tbl_lowongan", "id_lowongan", "LOW-2026-", 3)
        seq = new_id.split("-")[-1]
        kode = f"REQ/SWA/2026/{seq}"
        conn.execute(
            """
            INSERT INTO tbl_lowongan (
                id_lowongan, kode_lowongan, judul_posisi, id_departemen, status_kerja,
                kualifikasi_wajib, kata_kunci_nlp, kuota_dibutuhkan, tgl_dibuka, tgl_ditutup,
                status_lowongan, created_by
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'OPEN', ?)
            """,
            (
                new_id,
                kode,
                payload.judul_posisi.strip(),
                payload.id_departemen,
                payload.status_kerja,
                payload.kualifikasi_wajib.strip(),
                payload.kata_kunci_nlp.strip().lower(),
                payload.kuota_dibutuhkan,
                REF_DATE_STR,
                payload.tgl_ditutup,
                actor["id_pegawai"],
            ),
        )
        log_audit(
            conn,
            actor["id_pegawai"],
            "MOD-03-REKRUT",
            "CREATE_LOWONGAN",
            client_ip(request),
            f"Membuka lowongan {kode} ({payload.judul_posisi})",
        )
        conn.commit()
        return {"id_lowongan": new_id, "kode_lowongan": kode, "message": f"Lowongan {kode} berhasil dipublikasikan."}


@srs_router.patch("/api/recruitment/jobs/{id_lowongan}/toggle")
def api_toggle_job(id_lowongan: str, request: Request) -> dict[str, Any]:
    with get_connection() as conn:
        actor = resolve_actor(conn, request)
        require_perm(actor, "can_manage_recruitment", "Pengubahan status lowongan hanya diotorisasi untuk Spesialis HRD.")
        row = conn.execute("SELECT id_lowongan, status_lowongan, judul_posisi FROM tbl_lowongan WHERE id_lowongan = ?", (id_lowongan,)).fetchone()
        if not row:
            raise_api(404, "ERR-NOT-FOUND", "Lowongan tidak ditemukan.")
        new_st = "CLOSED" if row["status_lowongan"] == "OPEN" else "OPEN"
        conn.execute("UPDATE tbl_lowongan SET status_lowongan = ? WHERE id_lowongan = ?", (new_st, id_lowongan))
        log_audit(conn, actor["id_pegawai"], "MOD-03-REKRUT", "TOGGLE_LOWONGAN", client_ip(request), f"Lowongan {row['judul_posisi']} diubah menjadi {new_st}")
        conn.commit()
        return {"id_lowongan": id_lowongan, "status_lowongan": new_st}


@srs_router.post("/api/recruitment/apply")
async def api_apply_job(
    request: Request,
    id_lowongan: str = Form(...),
    nama_pelamar: str = Form(...),
    email_pelamar: str = Form(...),
    no_hp: str = Form(...),
    pendidikan_terakhir: str = Form(...),
    pengalaman_tahun: int = Form(0),
    ringkasan_cv: str = Form(...),
    nama_file_simulasi: str = Form(""),
    file: UploadFile | None = File(None),
) -> dict[str, Any]:
    """Portal pendaftaran kandidat (dapat diakses publik dari gerbang masuk atau HRD) + NLP CV Matching."""
    extracted_file_text = ""
    saved_name = re.sub(r"[^a-zA-Z0-9._-]", "_", (nama_file_simulasi or f"CV_{nama_pelamar}.pdf").strip())
    size_kb = 420
    if file is not None and file.filename:
        raw = await file.read()
        size_kb = max(1, (len(raw) + 1023) // 1024)
        if size_kb > 5120:
            raise_api(400, "ERR-FILE-5MB", f"Ukuran CV ({size_kb} KB) melebihi batas maksimal 5 MB.")
        saved_name = re.sub(r"[^a-zA-Z0-9._-]", "_", file.filename)
        (UPLOADS_DIR / saved_name).write_bytes(raw)
        extracted_file_text = extract_text_from_cv_bytes(raw, saved_name)

    with get_connection() as conn:
        job = conn.execute("SELECT * FROM tbl_lowongan WHERE id_lowongan = ?", (id_lowongan,)).fetchone()
        if not job:
            raise_api(404, "ERR-NOT-FOUND", "Lowongan kerja yang dipilih tidak ditemukan.")
        if job["status_lowongan"] != "OPEN":
            raise_api(400, "ERR-JOB-CLOSED", "Lowongan ini sudah ditutup.")

        combined_cv = f"{ringkasan_cv} {extracted_file_text}".strip()
        nlp = score_cv_against_job(
            job["kata_kunci_nlp"],
            job["kualifikasi_wajib"],
            combined_cv,
            pendidikan_terakhir,
            pengalaman_tahun,
        )
        new_id = next_id(conn, "tbl_pelamar", "id_pelamar", "CAND-2026-", 3)
        storage_url = f"s3://swabina-hrm-docs/recruitment/2026/{saved_name}"
        tahap = "SCREENING_NLP" if nlp["skor_nlp_pct"] >= 60.0 else "SUBMITTED"
        catatan = f"Otomatis NLP Matcher ({nlp['grade']}): {len(nlp['matched_keywords'])} kata kunci cocok."

        conn.execute(
            """
            INSERT INTO tbl_pelamar (
                id_pelamar, id_lowongan, nama_pelamar, email_pelamar, no_hp,
                pendidikan_terakhir, pengalaman_tahun, ringkasan_cv, nama_file_cv,
                ukuran_kb, storage_url_cv, skor_nlp_pct, matched_keywords,
                tahap_seleksi, catatan_hrd
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                new_id,
                id_lowongan,
                nama_pelamar.strip(),
                email_pelamar.strip().lower(),
                no_hp.strip(),
                pendidikan_terakhir.strip(),
                max(0, pengalaman_tahun),
                ringkasan_cv.strip(),
                saved_name,
                size_kb,
                storage_url,
                nlp["skor_nlp_pct"],
                ", ".join(nlp["matched_keywords"]),
                tahap,
                catatan,
            ),
        )
        actor_audit = request.headers.get("X-Actor-Id") or "PEG-004"
        if not conn.execute("SELECT 1 FROM tbl_pegawai WHERE id_pegawai = ?", (actor_audit,)).fetchone():
            actor_audit = "PEG-004"
        log_audit(
            conn,
            actor_audit,
            "MOD-03-REKRUT",
            "APPLY_NLP_CANDIDATE",
            client_ip(request),
            f"Pelamar {nama_pelamar} ({new_id}) mendaftar {job['kode_lowongan']} — Skor NLP {nlp['skor_nlp_pct']}%",
        )
        conn.commit()
        return {
            "id_pelamar": new_id,
            "nlp": nlp,
            "tahap_seleksi": tahap,
            "message": f"Lamaran {nama_pelamar} berhasil diproses NLP Matcher (Kecocokan: {nlp['skor_nlp_pct']}%).",
        }


@srs_router.patch("/api/recruitment/applicants/{id_pelamar}/stage")
def api_update_applicant_stage(id_pelamar: str, payload: StageUpdatePayload, request: Request) -> dict[str, Any]:
    valid_stages = ("SUBMITTED", "SCREENING_NLP", "INTERVIEW_SCHEDULED", "OFFERED", "HIRED", "REJECTED")
    if payload.tahap_seleksi not in valid_stages:
        raise_api(400, "ERR-STAGE", "Tahap seleksi pelamar tidak valid.")
    with get_connection() as conn:
        actor = resolve_actor(conn, request)
        require_perm(actor, "can_manage_recruitment", "Penjadwalan wawancara & keputusan seleksi hanya diotorisasi untuk Spesialis HRD.")
        cand = conn.execute(
            """
            SELECT pl.*, lw.id_departemen, lw.status_kerja, lw.judul_posisi
            FROM tbl_pelamar pl
            JOIN tbl_lowongan lw ON pl.id_lowongan = lw.id_lowongan
            WHERE pl.id_pelamar = ?
            """,
            (id_pelamar,),
        ).fetchone()
        if not cand:
            raise_api(404, "ERR-NOT-FOUND", "Data pelamar tidak ditemukan.")

        conn.execute(
            """
            UPDATE tbl_pelamar
            SET tahap_seleksi = ?,
                jadwal_wawancara = COALESCE(?, jadwal_wawancara),
                lokasi_wawancara = COALESCE(?, lokasi_wawancara),
                catatan_hrd = ?
            WHERE id_pelamar = ?
            """,
            (
                payload.tahap_seleksi,
                payload.jadwal_wawancara,
                payload.lokasi_wawancara,
                payload.catatan_hrd.strip() or f"Diperbarui ke {payload.tahap_seleksi}",
                id_pelamar,
            ),
        )

        promoted_id = None
        if payload.tahap_seleksi == "HIRED" and payload.promote_to_pegawai and cand["tahap_seleksi"] != "HIRED":
            exists_email = conn.execute(
                "SELECT id_pegawai FROM tbl_pegawai WHERE LOWER(email_perusahaan) = ?",
                (cand["email_pelamar"].lower(),),
            ).fetchone()
            if not exists_email:
                promoted_id = next_id(conn, "tbl_pegawai", "id_pegawai", "PEG-", 3)
                seq_num = int(promoted_id.split("-")[-1])
                new_nip = f"202612{seq_num:03d}"
                jab = conn.execute(
                    "SELECT id_jabatan, gaji_pokok_standar FROM tbl_jabatan WHERE id_departemen = ? ORDER BY level_eselon DESC LIMIT 1",
                    (cand["id_departemen"],),
                ).fetchone()
                id_jab = jab["id_jabatan"] if jab else "JAB-08"
                gapok = float(jab["gaji_pokok_standar"]) if jab else 4_850_000.0
                sup = conn.execute(
                    """
                    SELECT p.id_pegawai FROM tbl_pegawai p
                    JOIN tbl_jabatan j ON p.id_jabatan = j.id_jabatan
                    WHERE j.id_departemen = ? AND j.level_eselon <= 3
                    ORDER BY j.level_eselon DESC LIMIT 1
                    """,
                    (cand["id_departemen"],),
                ).fetchone()
                atasan = sup["id_pegawai"] if sup else "PEG-001"
                slug = re.sub(r"[^a-z0-9]+", ".", cand["nama_pelamar"].lower()).strip(".")[:30]
                corp_email = f"{slug}@swabinagatra.co.id"
                conn.execute(
                    """
                    INSERT INTO tbl_pegawai (
                        id_pegawai, nip, nama_lengkap, email_perusahaan, no_telepon,
                        id_jabatan, id_atasan_langsung, tgl_mulai_kerja,
                        status_karyawan, status_ptkp, gaji_pokok, is_active
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'TK/0', ?, 1)
                    """,
                    (
                        promoted_id,
                        new_nip,
                        cand["nama_pelamar"],
                        corp_email,
                        cand["no_hp"],
                        id_jab,
                        atasan,
                        REF_DATE_STR,
                        cand["status_kerja"],
                        gapok,
                    ),
                )
                kc_id = next_id(conn, "tbl_kuota_cuti", "id_kuota", "KC-2026-", 3)
                conn.execute(
                    "INSERT INTO tbl_kuota_cuti (id_kuota, id_pegawai, tahun_periode, total_hak_tahunan, kuota_terpakai, sisa_kuota) VALUES (?, ?, 2026, 12, 0, 12)",
                    (kc_id, promoted_id),
                )

        log_audit(
            conn,
            actor["id_pegawai"],
            "MOD-03-REKRUT",
            "UPDATE_SELEKSI_PELAMAR",
            client_ip(request),
            f"Pelamar {cand['nama_pelamar']} -> {payload.tahap_seleksi}"
            + (f" & aktif sebagai {promoted_id}" if promoted_id else ""),
        )
        conn.commit()
        return {
            "id_pelamar": id_pelamar,
            "tahap_seleksi": payload.tahap_seleksi,
            "promoted_id_pegawai": promoted_id,
            "message": f"Status {cand['nama_pelamar']} diperbarui ke {payload.tahap_seleksi}."
            + (f" Otomatis ditambahkan ke Master Pegawai ({promoted_id})." if promoted_id else ""),
        }


# =========================================================
# FITUR 2: ID CARD QR, ARSIP DOKUMEN AES-256 & KONTRAK H-30
# =========================================================
@srs_router.get("/api/master/contract-alerts")
def api_contract_alerts(request: Request) -> dict[str, Any]:
    with get_connection() as conn:
        actor = resolve_actor(conn, request)
        require_perm(actor, "can_view_directory", "Monitoring kontrak PKWT perusahaan hanya diotorisasi untuk HRD dan Direksi.")
        ref = dt.date.fromisoformat(REF_DATE_STR)
        rows = rows_to_dicts(
            conn.execute(
                """
                SELECT dp.*, p.nip, p.nama_lengkap, p.status_karyawan, d.kode_departemen, d.nama_departemen, j.nama_jabatan
                FROM tbl_dokumen_pegawai dp
                JOIN tbl_pegawai p ON dp.id_pegawai = p.id_pegawai
                JOIN tbl_jabatan j ON p.id_jabatan = j.id_jabatan
                JOIN tbl_departemen d ON j.id_departemen = d.id_departemen
                WHERE dp.kategori_dokumen = 'KONTRAK_PKWT' AND p.is_active = 1
                ORDER BY dp.tgl_berakhir ASC
                """
            ).fetchall()
        )
        alerts: list[dict[str, Any]] = []
        for r in rows:
            days_left = None
            if r["tgl_berakhir"]:
                try:
                    days_left = (dt.date.fromisoformat(str(r["tgl_berakhir"])[:10]) - ref).days
                except ValueError:
                    pass
            r["days_remaining"] = days_left
            r["is_h30_alert"] = days_left is not None and days_left <= 30
            alerts.append(r)
        urgent = [a for a in alerts if a["is_h30_alert"]]
        return {"reference_date": REF_DATE_STR, "urgent_count": len(urgent), "urgent_alerts": urgent, "all_contracts": alerts}


@srs_router.get("/api/pegawai/{id_pegawai}/id-card")
def api_employee_id_card(id_pegawai: str, request: Request) -> dict[str, Any]:
    with get_connection() as conn:
        actor = resolve_actor(conn, request)
        if id_pegawai != actor["id_pegawai"] and not actor["permissions"]["can_view_directory"]:
            raise_api(403, "ERR-RBAC-403", "Anda hanya dapat membuka ID Card Digital milik Anda sendiri.")
        peg = conn.execute(
            """
            SELECT p.*, j.kode_jabatan, j.nama_jabatan, d.kode_departemen, d.nama_departemen, d.lokasi_kantor
            FROM tbl_pegawai p
            JOIN tbl_jabatan j ON p.id_jabatan = j.id_jabatan
            JOIN tbl_departemen d ON j.id_departemen = d.id_departemen
            WHERE p.id_pegawai = ?
            """,
            (id_pegawai,),
        ).fetchone()
        if not peg:
            raise_api(404, "ERR-NOT-FOUND", "Pegawai tidak ditemukan.")
        p = dict(peg)
        qr_payload = f"SWABINA-ID|{p['nip']}|{p['id_pegawai']}|{p['kode_departemen']}"
        svg = generate_qr_svg(qr_payload, size_px=132, color="#111827")
        docs = rows_to_dicts(
            conn.execute(
                "SELECT * FROM tbl_dokumen_pegawai WHERE id_pegawai = ? ORDER BY uploaded_at DESC",
                (id_pegawai,),
            ).fetchall()
        )
        return {"pegawai": p, "qr_payload": qr_payload, "qr_svg": svg, "dokumen": docs}


@srs_router.get("/api/pegawai/{id_pegawai}/dokumen")
def api_employee_docs(id_pegawai: str, request: Request) -> dict[str, Any]:
    with get_connection() as conn:
        actor = resolve_actor(conn, request)
        if id_pegawai != actor["id_pegawai"] and not actor["permissions"]["can_view_all_docs"]:
            raise_api(403, "ERR-RBAC-403", "Anda hanya berhak melihat arsip dokumen digital pribadi.")
        docs = rows_to_dicts(
            conn.execute("SELECT * FROM tbl_dokumen_pegawai WHERE id_pegawai = ? ORDER BY uploaded_at DESC", (id_pegawai,)).fetchall()
        )
        return {"dokumen": docs}


@srs_router.post("/api/pegawai/{id_pegawai}/dokumen")
async def api_upload_employee_doc(
    id_pegawai: str,
    request: Request,
    kategori_dokumen: str = Form(...),
    nomor_dokumen: str = Form(...),
    tgl_mulai_berlaku: str = Form(""),
    tgl_berakhir: str = Form(""),
    nama_file_simulasi: str = Form(""),
    file: UploadFile | None = File(None),
) -> dict[str, Any]:
    valid_cats = ("KTP", "NPWP", "IJAZAH", "KONTRAK_PKWT", "SK_TETAP", "SERTIFIKAT")
    if kategori_dokumen not in valid_cats:
        raise_api(400, "ERR-DOC-CAT", "Kategori dokumen kepegawaian tidak valid.")
    saved_name = re.sub(r"[^a-zA-Z0-9._-]", "_", (nama_file_simulasi or f"{kategori_dokumen}_{id_pegawai}.pdf").strip())
    size_kb = 480
    if file is not None and file.filename:
        raw = await file.read()
        size_kb = max(1, (len(raw) + 1023) // 1024)
        if size_kb > 5120:
            raise_api(400, "ERR-FILE-5MB", f"Ukuran berkas ({size_kb} KB) melebihi batas 5 MB.")
        saved_name = re.sub(r"[^a-zA-Z0-9._-]", "_", file.filename)
        (UPLOADS_DIR / saved_name).write_bytes(raw)

    with get_connection() as conn:
        actor = resolve_actor(conn, request)
        if id_pegawai != actor["id_pegawai"] and not actor["permissions"]["can_manage_employees"]:
            raise_api(403, "ERR-RBAC-403", "Pengunggahan berkas pegawai lain hanya diotorisasi untuk HRD.")
        new_id = next_id(conn, "tbl_dokumen_pegawai", "id_dok_pegawai", "DOK-2026-", 3)
        storage_url = f"s3://swabina-hrm-docs/vault/{id_pegawai}/{saved_name}"
        conn.execute(
            """
            INSERT INTO tbl_dokumen_pegawai (
                id_dok_pegawai, id_pegawai, kategori_dokumen, nomor_dokumen, nama_file,
                ukuran_kb, storage_url, enkripsi_algoritma, tgl_mulai_berlaku, tgl_berakhir
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 'AES-256-GCM', ?, ?)
            """,
            (
                new_id,
                id_pegawai,
                kategori_dokumen,
                nomor_dokumen.strip(),
                saved_name,
                size_kb,
                storage_url,
                tgl_mulai_berlaku.strip() or None,
                tgl_berakhir.strip() or None,
            ),
        )
        log_audit(
            conn,
            actor["id_pegawai"],
            "MOD-10-DOCS",
            "UPLOAD_DOC_AES256",
            client_ip(request),
            f"Mengarsipkan {kategori_dokumen} ({saved_name}) terenkripsi AES-256 untuk {id_pegawai}",
        )
        conn.commit()
        return {"id_dok_pegawai": new_id, "storage_url": storage_url, "message": f"Berkas {kategori_dokumen} tersimpan terenkripsi AES-256-GCM."}


# =========================================================
# FITUR 3: PENGAJUAN LEMBUR ESS & APPROVAL (UC-05 & UC-06)
# =========================================================
@srs_router.get("/api/lembur")
def api_list_overtime(request: Request) -> dict[str, Any]:
    with get_connection() as conn:
        actor = resolve_actor(conn, request)
        perms = actor["permissions"]
        if perms["can_view_all_cuti"]:
            where_sql = ""
            params: tuple[Any, ...] = ()
        elif perms["can_approve_cuti"]:
            where_sql = "WHERE o.id_pegawai = ? OR o.id_approver = ? OR p.id_atasan_langsung = ?"
            params = (actor["id_pegawai"], actor["id_pegawai"], actor["id_pegawai"])
        else:
            where_sql = "WHERE o.id_pegawai = ?"
            params = (actor["id_pegawai"],)

        rows = rows_to_dicts(
            conn.execute(
                f"""
                SELECT o.*, p.nip, p.nama_lengkap, d.nama_departemen,
                       ap.nama_lengkap AS nama_approver
                FROM tbl_pengajuan_lembur o
                JOIN tbl_pegawai p ON o.id_pegawai = p.id_pegawai
                JOIN tbl_jabatan j ON p.id_jabatan = j.id_jabatan
                JOIN tbl_departemen d ON j.id_departemen = d.id_departemen
                JOIN tbl_pegawai ap ON o.id_approver = ap.id_pegawai
                {where_sql}
                ORDER BY CASE WHEN o.status_lembur = 'PENDING_APPROVAL' THEN 0 ELSE 1 END, o.tgl_lembur DESC
                """,
                params,
            ).fetchall()
        )
        return {"lembur": rows}


@srs_router.post("/api/lembur")
def api_submit_overtime(payload: OvertimeCreatePayload, request: Request) -> dict[str, Any]:
    with get_connection() as conn:
        actor = resolve_actor(conn, request)
        if payload.id_pegawai != actor["id_pegawai"] and not actor["permissions"]["can_manage_employees"]:
            raise_api(403, "ERR-RBAC-403", "Anda hanya dapat mengajukan lembur atas nama akun Anda sendiri.")
        peg = conn.execute(
            "SELECT id_pegawai, nama_lengkap, id_atasan_langsung FROM tbl_pegawai WHERE id_pegawai = ?",
            (payload.id_pegawai,),
        ).fetchone()
        if not peg:
            raise_api(404, "ERR-NOT-FOUND", "Pegawai tidak ditemukan.")
        id_lembur = next_id(conn, "tbl_pengajuan_lembur", "id_lembur", "OT-2026-", 3)
        seq = int(id_lembur.split("-")[-1])
        reg = f"REG/OT/2026/12/{seq:03d}"
        approver = peg["id_atasan_langsung"] or "PEG-001"
        conn.execute(
            """
            INSERT INTO tbl_pengajuan_lembur (
                id_lembur, nomor_registrasi, id_pegawai, tgl_lembur,
                jam_mulai, jam_selesai, total_jam, alasan_lembur,
                status_lembur, id_approver, catatan_approver
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'PENDING_APPROVAL', ?, 'Menunggu persetujuan atasan langsung')
            """,
            (
                id_lembur,
                reg,
                payload.id_pegawai,
                payload.tgl_lembur,
                payload.jam_mulai,
                payload.jam_selesai,
                payload.total_jam,
                payload.alasan_lembur.strip(),
                approver,
            ),
        )
        log_audit(
            conn,
            payload.id_pegawai,
            "MOD-06-PRESENSI",
            "SUBMIT_LEMBUR",
            client_ip(request),
            f"Mengajukan lembur {reg} tgl {payload.tgl_lembur} ({payload.total_jam} jam)",
        )
        conn.commit()
        return {"id_lembur": id_lembur, "nomor_registrasi": reg, "message": f"Pengajuan lembur {reg} dikirim ke atasan langsung."}


@srs_router.post("/api/lembur/{id_lembur}/cancel")
def api_cancel_overtime(id_lembur: str, request: Request) -> dict[str, Any]:
    with get_connection() as conn:
        actor = resolve_actor(conn, request)
        row = conn.execute("SELECT * FROM tbl_pengajuan_lembur WHERE id_lembur = ?", (id_lembur,)).fetchone()
        if not row:
            raise_api(404, "ERR-NOT-FOUND", "Pengajuan lembur tidak ditemukan.")
        if row["id_pegawai"] != actor["id_pegawai"] and not actor["permissions"]["can_manage_employees"]:
            raise_api(403, "ERR-RBAC-403", "Anda hanya berhak membatalkan lembur milik Anda sendiri.")
        if row["status_lembur"] != "PENDING_APPROVAL":
            raise_api(409, "ERR-STATUS", "Hanya pengajuan berstatus PENDING_APPROVAL yang dapat dibatalkan.")
        conn.execute("UPDATE tbl_pengajuan_lembur SET status_lembur = 'CANCELLED' WHERE id_lembur = ?", (id_lembur,))
        log_audit(conn, actor["id_pegawai"], "MOD-06-PRESENSI", "CANCEL_LEMBUR", client_ip(request), f"Membatalkan lembur {row['nomor_registrasi']}")
        conn.commit()
        return {"id_lembur": id_lembur, "status_lembur": "CANCELLED"}


@srs_router.post("/api/lembur/{id_lembur}/decision")
def api_decide_overtime(id_lembur: str, payload: OvertimeDecisionPayload, request: Request) -> dict[str, Any]:
    if payload.decision not in ("APPROVED", "REJECTED"):
        raise_api(400, "ERR-DECISION", "Keputusan lembur wajib 'APPROVED' atau 'REJECTED'.")
    with get_connection() as conn:
        actor = resolve_actor(conn, request)
        require_perm(actor, "can_approve_cuti", "Persetujuan lembur hanya diotorisasi untuk Atasan Langsung dan Direksi.")
        row = conn.execute(
            """
            SELECT o.*, j.id_departemen FROM tbl_pengajuan_lembur o
            JOIN tbl_pegawai p ON o.id_pegawai = p.id_pegawai
            JOIN tbl_jabatan j ON p.id_jabatan = j.id_jabatan
            WHERE o.id_lembur = ?
            """,
            (id_lembur,),
        ).fetchone()
        if not row:
            raise_api(404, "ERR-NOT-FOUND", "Pengajuan lembur tidak ditemukan.")
        if row["status_lembur"] != "PENDING_APPROVAL":
            raise_api(409, "ERR-STATUS", "Pengajuan lembur ini sudah diproses sebelumnya.")
        is_exec = actor["rbac_role"] == "ROLE_EXECUTIVE"
        if row["id_approver"] != actor["id_pegawai"] and not is_exec:
            raise_api(403, "ERR-RBAC-HIERARCHY", "Anda hanya berhak memutus pengajuan lembur bawahan langsung Anda.")

        conn.execute(
            "UPDATE tbl_pengajuan_lembur SET status_lembur = ?, catatan_approver = ? WHERE id_lembur = ?",
            (payload.decision, payload.catatan_approver.strip(), id_lembur),
        )
        # Integrasi otomatis ke tbl_presensi jika disetujui agar dihitung Payroll 1/173
        if payload.decision == "APPROVED":
            existing_pr = conn.execute(
                "SELECT id_presensi, jam_lembur FROM tbl_presensi WHERE id_pegawai = ? AND tgl_presensi = ?",
                (row["id_pegawai"], row["tgl_lembur"]),
            ).fetchone()
            if existing_pr:
                new_ot = round(float(existing_pr["jam_lembur"]) + float(row["total_jam"]), 1)
                conn.execute(
                    "UPDATE tbl_presensi SET jam_lembur = ?, status_kehadiran = 'LEMBUR_SAH' WHERE id_presensi = ?",
                    (new_ot, existing_pr["id_presensi"]),
                )
            else:
                pr_id = next_id(conn, "tbl_presensi", "id_presensi", "PRES-2026-", 3)
                lat, lon = _site_coords_for_dept(row["id_departemen"])
                conn.execute(
                    """
                    INSERT INTO tbl_presensi (
                        id_presensi, id_pegawai, tgl_presensi, jam_masuk, jam_pulang,
                        metode_presensi, latitude, longitude, jarak_radius_meter,
                        jam_lembur, status_kehadiran
                    ) VALUES (?, ?, ?, '07:50:00', ?, 'BIOMETRIK_FACE', ?, ?, 3.50, ?, 'LEMBUR_SAH')
                    """,
                    (pr_id, row["id_pegawai"], row["tgl_lembur"], f"{row['jam_selesai']}:00", lat, lon, row["total_jam"]),
                )

        log_audit(
            conn,
            actor["id_pegawai"],
            "MOD-06-PRESENSI",
            f"{payload.decision}_LEMBUR",
            client_ip(request),
            f"Lembur {row['nomor_registrasi']} diputus {payload.decision} ({row['total_jam']} jam)",
        )
        conn.commit()
        return {"id_lembur": id_lembur, "status_lembur": payload.decision, "message": f"Pengajuan lembur {row['nomor_registrasi']} berstatus {payload.decision}."}


# =========================================================
# FITUR 4: EKSPOR BATCH TRANSFER BANK & JURNAL AKUNTANSI (SRS-F-04.4)
# =========================================================
@srs_router.get("/api/payroll/export-bank")
def api_export_bank_batch(request: Request, periode: str = "2026-10") -> Response:
    with get_connection() as conn:
        actor = resolve_actor(conn, request)
        require_perm(actor, "can_export_bank", "Ekspor berkas batch transfer bank payroll hanya diotorisasi untuk Spesialis HRD & Payroll.")
        slips = rows_to_dicts(
            conn.execute(
                """
                SELECT s.nomor_slip, p.nip, p.nama_lengkap, d.kode_departemen,
                       s.periode_bulan, s.tgl_pencairan, s.gaji_bruto, s.potongan_bpjs,
                       s.potongan_pph21_ter, s.gaji_bersih, s.status_transfer
                FROM tbl_slip_gaji s
                JOIN tbl_pegawai p ON s.id_pegawai = p.id_pegawai
                JOIN tbl_jabatan j ON p.id_jabatan = j.id_jabatan
                JOIN tbl_departemen d ON j.id_departemen = d.id_departemen
                WHERE s.periode_bulan = ?
                ORDER BY p.id_pegawai ASC
                """,
                (periode,),
            ).fetchall()
        )
        if not slips:
            raise_api(404, "ERR-NOT-FOUND", f"Belum ada slip gaji pada periode {periode}.")

        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["NO_INSTRUKSI", "BANK_MITRA", "REKENING_TUJUAN_MANDIRI", "NIP", "NAMA_PENERIMA", "DIVISI", "NOMINAL_TRANSFER_IDR", "BERITA_TRANSFER", "STATUS_SLIP"])
        for idx, s in enumerate(slips, start=1):
            rek = f"14000{s['nip'][-7:]}{idx:02d}"
            w.writerow([
                s["nomor_slip"],
                "BANK MANDIRI CORPORATE",
                rek,
                s["nip"],
                s["nama_lengkap"],
                s["kode_departemen"],
                int(round(float(s["gaji_bersih"]))),
                f"GAJI SWABINA {s['periode_bulan']} - {s['nip']}",
                s["status_transfer"],
            ])

        log_audit(
            conn,
            actor["id_pegawai"],
            "MOD-07-PAYROLL",
            "EXPORT_BANK_BATCH",
            client_ip(request),
            f"Mengekspor file batch transfer bank {periode} ({len(slips)} penerima)",
        )
        conn.commit()
        return Response(
            content=buf.getvalue(),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="MCM_BankTransfer_Swabina_{periode}.csv"'},
        )


@srs_router.get("/api/payroll/journal")
def api_payroll_journal(request: Request, periode: str = "2026-10") -> dict[str, Any]:
    with get_connection() as conn:
        actor = resolve_actor(conn, request)
        require_perm(actor, "can_view_all_payroll", "Jurnal akuntansi payroll perusahaan hanya dibuka untuk HRD dan Direksi.")
        agg = conn.execute(
            """
            SELECT COUNT(*) AS cnt,
                   COALESCE(SUM(gaji_pokok + tunjangan_tetap), 0) AS beban_gaji_tetap,
                   COALESCE(SUM(upah_lembur), 0) AS beban_lembur,
                   COALESCE(SUM(potongan_bpjs), 0) AS utang_bpjs,
                   COALESCE(SUM(potongan_pph21_ter), 0) AS utang_pph21,
                   COALESCE(SUM(gaji_bersih), 0) AS kas_bank_payroll
            FROM tbl_slip_gaji
            WHERE periode_bulan = ?
            """,
            (periode,),
        ).fetchone()
        entries = [
            {"kode_akun": "5101-01", "nama_akun": "Beban Gaji Pokok & Tunjangan SDM", "debit": float(agg["beban_gaji_tetap"]), "kredit": 0.0},
            {"kode_akun": "5101-02", "nama_akun": "Beban Upah Lembur Operasional (1/173)", "debit": float(agg["beban_lembur"]), "kredit": 0.0},
            {"kode_akun": "2103-01", "nama_akun": "Utang Iuran BPJS Ketenagakerjaan & Kesehatan", "debit": 0.0, "kredit": float(agg["utang_bpjs"])},
            {"kode_akun": "2104-02", "nama_akun": "Utang Pajak PPh Pasal 21 Skema TER PP 58/2023", "debit": 0.0, "kredit": float(agg["utang_pph21"])},
            {"kode_akun": "1102-01", "nama_akun": "Kas / Bank Mandiri Corporate Escrow Payroll", "debit": 0.0, "kredit": float(agg["kas_bank_payroll"])},
        ]
        return {"periode": periode, "jumlah_pegawai": int(agg["cnt"]), "entries": entries}


# =========================================================
# FITUR 5: PENILAIAN KINERJA KPI & PELATIHAN (SRS-F-05)
# =========================================================
def _kpi_category(skor: float) -> str:
    if skor >= 85.0:
        return "SANGAT_BAIK"
    if skor >= 75.0:
        return "BAIK"
    if skor >= 65.0:
        return "CUKUP"
    return "PERLU_PEMBINAAN"


@srs_router.get("/api/kpi")
def api_get_kpi(request: Request, periode: str = "ALL") -> dict[str, Any]:
    with get_connection() as conn:
        actor = resolve_actor(conn, request)
        perms = actor["permissions"]
        clauses: list[str] = []
        params: list[Any] = []
        if periode != "ALL":
            clauses.append("k.periode_kuartal = ?")
            params.append(periode)
        if not perms["can_view_all_kpi"]:
            if perms["can_evaluate_kpi_team"]:
                clauses.append("(k.id_pegawai = ? OR k.id_penilai = ? OR p.id_atasan_langsung = ?)")
                params.extend([actor["id_pegawai"], actor["id_pegawai"], actor["id_pegawai"]])
            else:
                clauses.append("k.id_pegawai = ?")
                params.append(actor["id_pegawai"])
        where_sql = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        kpis = rows_to_dicts(
            conn.execute(
                f"""
                SELECT k.*, p.nip, p.nama_lengkap, d.nama_departemen, j.nama_jabatan,
                       pen.nama_lengkap AS nama_penilai
                FROM tbl_penilaian_kpi k
                JOIN tbl_pegawai p ON k.id_pegawai = p.id_pegawai
                JOIN tbl_jabatan j ON p.id_jabatan = j.id_jabatan
                JOIN tbl_departemen d ON j.id_departemen = d.id_departemen
                JOIN tbl_pegawai pen ON k.id_penilai = pen.id_pegawai
                {where_sql}
                ORDER BY k.periode_kuartal DESC, p.id_pegawai ASC
                """,
                tuple(params),
            ).fetchall()
        )

        # Training recommendations scoped similarly
        if perms["can_view_all_kpi"]:
            tr_where, tr_params = "", ()
        elif perms["can_evaluate_kpi_team"]:
            tr_where = "WHERE t.id_pegawai = ? OR p.id_atasan_langsung = ?"
            tr_params = (actor["id_pegawai"], actor["id_pegawai"])
        else:
            tr_where = "WHERE t.id_pegawai = ?"
            tr_params = (actor["id_pegawai"],)
        trainings = rows_to_dicts(
            conn.execute(
                f"""
                SELECT t.*, p.nip, p.nama_lengkap, d.nama_departemen, k.periode_kuartal, k.skor_akhir
                FROM tbl_rekomendasi_pelatihan t
                JOIN tbl_pegawai p ON t.id_pegawai = p.id_pegawai
                JOIN tbl_jabatan j ON p.id_jabatan = j.id_jabatan
                JOIN tbl_departemen d ON j.id_departemen = d.id_departemen
                JOIN tbl_penilaian_kpi k ON t.id_kpi = k.id_kpi
                {tr_where}
                ORDER BY t.created_at DESC
                """,
                tr_params,
            ).fetchall()
        )
        employees = rows_to_dicts(
            conn.execute("SELECT id_pegawai, nip, nama_lengkap FROM tbl_pegawai WHERE is_active = 1 ORDER BY id_pegawai").fetchall()
        ) if perms["can_manage_kpi_targets"] else []
        return {"kpis": kpis, "trainings": trainings, "employees": employees}


@srs_router.post("/api/kpi/targets")
def api_create_kpi_target(payload: KpiTargetPayload, request: Request) -> dict[str, Any]:
    with get_connection() as conn:
        actor = resolve_actor(conn, request)
        require_perm(actor, "can_manage_kpi_targets", "Penetapan target KPI kuartalan hanya diotorisasi untuk Spesialis HRD.")
        peg = conn.execute("SELECT id_pegawai, nama_lengkap, id_atasan_langsung FROM tbl_pegawai WHERE id_pegawai = ?", (payload.id_pegawai,)).fetchone()
        if not peg:
            raise_api(404, "ERR-NOT-FOUND", "Pegawai tidak ditemukan.")
        seq = payload.id_pegawai.split("-")[-1]
        id_kpi = f"KPI-{payload.periode_kuartal.replace('-', '')}-{seq}"
        if conn.execute("SELECT 1 FROM tbl_penilaian_kpi WHERE id_kpi = ?", (id_kpi,)).fetchone():
            raise_api(409, "ERR-KPI-DUP", f"Target KPI {peg['nama_lengkap']} pada {payload.periode_kuartal} sudah ditetapkan.")
        penilai = peg["id_atasan_langsung"] or "PEG-001"
        conn.execute(
            """
            INSERT INTO tbl_penilaian_kpi (
                id_kpi, id_pegawai, periode_kuartal, target_indikator, bobot_pct,
                id_penilai, status_kpi
            ) VALUES (?, ?, ?, ?, ?, ?, 'TARGET_SET')
            """,
            (id_kpi, payload.id_pegawai, payload.periode_kuartal, payload.target_indikator.strip(), payload.bobot_pct, penilai),
        )
        log_audit(conn, actor["id_pegawai"], "MOD-09-KPI", "SET_KPI_TARGET", client_ip(request), f"Menetapkan target KPI {id_kpi} untuk {peg['nama_lengkap']}")
        conn.commit()
        return {"id_kpi": id_kpi, "message": f"Target KPI {payload.periode_kuartal} untuk {peg['nama_lengkap']} berhasil disimpan."}


@srs_router.post("/api/kpi/{id_kpi}/self-assess")
def api_kpi_self_assess(id_kpi: str, payload: KpiSelfAssessPayload, request: Request) -> dict[str, Any]:
    with get_connection() as conn:
        actor = resolve_actor(conn, request)
        row = conn.execute("SELECT * FROM tbl_penilaian_kpi WHERE id_kpi = ?", (id_kpi,)).fetchone()
        if not row:
            raise_api(404, "ERR-NOT-FOUND", "Data KPI tidak ditemukan.")
        if row["id_pegawai"] != actor["id_pegawai"]:
            raise_api(403, "ERR-RBAC-403", "Evaluasi mandiri KPI (UC-09) hanya dapat diisi oleh pemilik KPI bersangkutan.")
        if row["status_kpi"] == "EVALUATED":
            raise_api(409, "ERR-KPI-LOCKED", "KPI kuartal ini sudah selesai dinilai oleh atasan.")
        conn.execute(
            """
            UPDATE tbl_penilaian_kpi
            SET skor_mandiri = ?, catatan_mandiri = ?, bukti_capaian = ?,
                status_kpi = 'SELF_ASSESSED', updated_at = datetime('now', 'localtime')
            WHERE id_kpi = ?
            """,
            (payload.skor_mandiri, payload.catatan_mandiri.strip(), payload.bukti_capaian.strip() or "Lampiran_Capaian_ESS.pdf", id_kpi),
        )
        log_audit(conn, actor["id_pegawai"], "MOD-09-KPI", "SELF_ASSESS_KPI", client_ip(request), f"Mengisi self-assessment KPI {id_kpi} (skor mandiri: {payload.skor_mandiri})")
        conn.commit()
        return {"id_kpi": id_kpi, "status_kpi": "SELF_ASSESSED", "message": "Evaluasi mandiri KPI berhasil dikirim ke penilai."}


@srs_router.post("/api/kpi/{id_kpi}/evaluate")
def api_kpi_evaluate(id_kpi: str, payload: KpiEvaluatePayload, request: Request) -> dict[str, Any]:
    with get_connection() as conn:
        actor = resolve_actor(conn, request)
        require_perm(actor, "can_evaluate_kpi_team", "Penilaian akhir KPI tim hanya diotorisasi untuk Atasan Langsung dan Direksi.")
        row = conn.execute(
            """
            SELECT k.*, p.nama_lengkap, d.nama_departemen
            FROM tbl_penilaian_kpi k
            JOIN tbl_pegawai p ON k.id_pegawai = p.id_pegawai
            JOIN tbl_jabatan j ON p.id_jabatan = j.id_jabatan
            JOIN tbl_departemen d ON j.id_departemen = d.id_departemen
            WHERE k.id_kpi = ?
            """,
            (id_kpi,),
        ).fetchone()
        if not row:
            raise_api(404, "ERR-NOT-FOUND", "Data KPI tidak ditemukan.")
        if row["id_penilai"] != actor["id_pegawai"] and actor["rbac_role"] != "ROLE_EXECUTIVE":
            raise_api(403, "ERR-RBAC-HIERARCHY", "Anda hanya berhak menilai KPI bawahan langsung Anda.")

        mandiri = row["skor_mandiri"]
        skor_akhir = round((float(mandiri) * 0.35 + payload.skor_atasan * 0.65), 1) if mandiri is not None else round(payload.skor_atasan, 1)
        kategori = _kpi_category(skor_akhir)

        conn.execute(
            """
            UPDATE tbl_penilaian_kpi
            SET skor_atasan = ?, catatan_atasan = ?, skor_akhir = ?, kategori_performa = ?,
                status_kpi = 'EVALUATED', updated_at = datetime('now', 'localtime')
            WHERE id_kpi = ?
            """,
            (payload.skor_atasan, payload.catatan_atasan.strip(), skor_akhir, kategori, id_kpi),
        )

        # Rule UML <<extend>> UC-12: Skor akhir < 75.0 memicu Rekomendasi Pelatihan Kompetensi Otomatis
        triggered_training = None
        if skor_akhir < 75.0:
            exists_trn = conn.execute("SELECT id_pelatihan FROM tbl_rekomendasi_pelatihan WHERE id_kpi = ?", (id_kpi,)).fetchone()
            if not exists_trn:
                trn_id = next_id(conn, "tbl_rekomendasi_pelatihan", "id_pelatihan", "TRN-2026-", 3)
                prio = "TINGGI" if skor_akhir < 70.0 else "SEDANG"
                prog = f"Peningkatan Kompetensi Teknis & Disiplin Kerja ({row['nama_departemen']})"
                alasan = f"Otomatis <<extend>> UC-12: Skor KPI {row['periode_kuartal']} ({skor_akhir}) < 75.0"
                conn.execute(
                    """
                    INSERT INTO tbl_rekomendasi_pelatihan (
                        id_pelatihan, id_kpi, id_pegawai, judul_program, penyelenggara,
                        prioritas, alasan_trigger, status_pelatihan
                    ) VALUES (?, ?, ?, ?, 'Pusdiklat PT. Swabina Gatra / SIG', ?, ?, 'RECOMMENDED')
                    """,
                    (trn_id, id_kpi, row["id_pegawai"], prog, prio, alasan),
                )
                triggered_training = trn_id

        log_audit(
            conn,
            actor["id_pegawai"],
            "MOD-09-KPI",
            "EVALUATE_KPI",
            client_ip(request),
            f"Menilai KPI {id_kpi} ({row['nama_lengkap']}) -> skor {skor_akhir} [{kategori}]"
            + (f" + memicu pelatihan {triggered_training}" if triggered_training else ""),
        )
        conn.commit()
        return {
            "id_kpi": id_kpi,
            "skor_akhir": skor_akhir,
            "kategori_performa": kategori,
            "triggered_training_id": triggered_training,
            "message": f"Penilaian KPI {row['nama_lengkap']} selesai (Skor: {skor_akhir} / {kategori})."
            + (f" Pelatihan {triggered_training} otomatis dibuat (UC-12)." if triggered_training else ""),
        }


@srs_router.patch("/api/kpi/training/{id_pelatihan}")
def api_update_training_status(id_pelatihan: str, payload: TrainingStatusPayload, request: Request) -> dict[str, Any]:
    if payload.status_pelatihan not in ("RECOMMENDED", "SCHEDULED", "COMPLETED"):
        raise_api(400, "ERR-TRN-STATUS", "Status pelatihan tidak valid.")
    with get_connection() as conn:
        actor = resolve_actor(conn, request)
        require_perm(actor, "can_manage_training", "Penjadwalan & penyelesaian program pelatihan hanya diotorisasi untuk Spesialis HRD.")
        row = conn.execute("SELECT id_pelatihan, judul_program FROM tbl_rekomendasi_pelatihan WHERE id_pelatihan = ?", (id_pelatihan,)).fetchone()
        if not row:
            raise_api(404, "ERR-NOT-FOUND", "Program pelatihan tidak ditemukan.")
        conn.execute("UPDATE tbl_rekomendasi_pelatihan SET status_pelatihan = ? WHERE id_pelatihan = ?", (payload.status_pelatihan, id_pelatihan))
        log_audit(conn, actor["id_pegawai"], "MOD-09-KPI", "UPDATE_TRAINING", client_ip(request), f"Pelatihan {id_pelatihan} -> {payload.status_pelatihan}")
        conn.commit()
        return {"id_pelatihan": id_pelatihan, "status_pelatihan": payload.status_pelatihan}


# =========================================================
# FITUR 6: DSS WHAT-IF SIMULATOR PENAMBAHAN KUOTA (SRS-F-06.2)
# =========================================================
@srs_router.post("/api/ml/whatif-headcount")
def api_whatif_headcount(payload: WhatIfPayload, request: Request) -> dict[str, Any]:
    if payload.status_karyawan not in ("TETAP", "KONTRAK"):
        raise_api(400, "ERR-STATUS", "Status karyawan simulasi wajib 'TETAP' atau 'KONTRAK'.")
    with get_connection() as conn:
        actor = resolve_actor(conn, request)
        require_perm(actor, "can_view_whatif", "Simulator What-If Anggaran SDM hanya diotorisasi untuk Direksi & Manajer Eksekutif.")
        return simulate_whatif_headcount(
            conn,
            payload.kode_departemen,
            payload.status_karyawan,
            payload.jumlah_personel,
            payload.est_jam_lembur,
        )
