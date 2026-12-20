"""
Kumpulan 15 Query Operasional (4.1-4.8) & Analitik (5.1-5.7) SI-HRM PT. Swabina Gatra.
Digunakan oleh UI-03, UI-04, UI-05, dan Executive Analytical Dashboard UI-06.
"""

from __future__ import annotations

import sqlite3
from typing import Any

from db import rows_to_dicts

STATIC_QUERIES: dict[str, dict[str, str]] = {
    "4.1": {
        "kode": "Q-4.1",
        "kategori": "OPERASIONAL",
        "layar": "UI-03",
        "judul": "Filter Transaksi Cuti Disetujui (APPROVED) Bulan Agustus 2026",
        "sql": """
SELECT
    c.id_pengajuan,
    c.nomor_registrasi,
    p.nip,
    p.nama_lengkap AS nama_pemohon,
    c.jenis_cuti,
    c.tgl_mulai,
    c.tgl_selesai,
    c.total_hari_kerja,
    c.status_pengajuan
FROM tbl_pengajuan_cuti c
JOIN tbl_pegawai p ON c.id_pegawai = p.id_pegawai
WHERE c.status_pengajuan = 'APPROVED'
  AND c.tgl_pengajuan BETWEEN '2026-08-01' AND '2026-08-31'
ORDER BY c.tgl_mulai ASC;
""".strip(),
    },
    "4.2": {
        "kode": "Q-4.2",
        "kategori": "OPERASIONAL",
        "layar": "UI-04",
        "judul": "Riwayat Cuti Ditolak (REJECTED) & Dibatalkan (CANCELLED) beserta Catatan Atasan",
        "sql": """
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
ORDER BY ah.waktu_keputusan DESC;
""".strip(),
    },
    "4.3": {
        "kode": "Q-4.3",
        "kategori": "OPERASIONAL",
        "layar": "UI-03",
        "judul": "Verifikasi Cuti Sakit dengan Lampiran Surat Dokter S3 (<= 5.120 KB)",
        "sql": """
SELECT
    c.id_pengajuan,
    p.nama_lengkap,
    d.nama_departemen,
    c.tgl_mulai,
    c.total_hari_kerja,
    l.nama_file,
    l.ukuran_kb,
    l.storage_url
FROM tbl_pengajuan_cuti c
JOIN tbl_pegawai p ON c.id_pegawai = p.id_pegawai
JOIN tbl_jabatan j ON p.id_jabatan = j.id_jabatan
JOIN tbl_departemen d ON j.id_departemen = d.id_departemen
JOIN tbl_dokumen_lampiran l ON c.id_pengajuan = l.id_pengajuan
WHERE c.jenis_cuti = 'SAKIT'
  AND l.ukuran_kb <= 5120
ORDER BY c.tgl_mulai ASC;
""".strip(),
    },
    "4.4": {
        "kode": "Q-4.4",
        "kategori": "OPERASIONAL",
        "layar": "UI-04",
        "judul": "Monitoring Antrean Permohonan Cuti Menunggu Persetujuan (PENDING_APPROVAL)",
        "sql": """
SELECT
    c.id_pengajuan,
    c.nomor_registrasi,
    c.id_pegawai,
    p.nama_lengkap AS pemohon,
    j.nama_jabatan,
    d.nama_departemen,
    c.jenis_cuti,
    c.tgl_pengajuan,
    c.tgl_mulai,
    c.tgl_selesai,
    c.total_hari_kerja,
    c.alasan_cuti,
    kc.sisa_kuota AS sisa_saldo_cuti_saat_ini,
    c.id_approver,
    approver.nama_lengkap AS menunggu_persetujuan_dari
FROM tbl_pengajuan_cuti c
JOIN tbl_pegawai p ON c.id_pegawai = p.id_pegawai
JOIN tbl_jabatan j ON p.id_jabatan = j.id_jabatan
JOIN tbl_departemen d ON j.id_departemen = d.id_departemen
JOIN tbl_kuota_cuti kc ON p.id_pegawai = kc.id_pegawai AND kc.tahun_periode = 2026
JOIN tbl_pegawai approver ON c.id_approver = approver.id_pegawai
WHERE c.status_pengajuan = 'PENDING_APPROVAL'
ORDER BY c.tgl_pengajuan ASC;
""".strip(),
    },
    "4.5": {
        "kode": "Q-4.5",
        "kategori": "OPERASIONAL",
        "layar": "UI-04",
        "judul": "Deteksi Keterlambatan Presensi & Anomali Radius Geofencing GPS (> 50 m)",
        "sql": """
SELECT
    pr.id_presensi,
    p.nip,
    p.nama_lengkap,
    d.nama_departemen,
    pr.tgl_presensi,
    pr.jam_masuk,
    pr.metode_presensi,
    pr.jarak_radius_meter,
    pr.status_kehadiran
FROM tbl_presensi pr
JOIN tbl_pegawai p ON pr.id_pegawai = p.id_pegawai
JOIN tbl_jabatan j ON p.id_jabatan = j.id_jabatan
JOIN tbl_departemen d ON j.id_departemen = d.id_departemen
WHERE pr.status_kehadiran = 'TERLAMBAT'
   OR pr.jarak_radius_meter > 50.00
ORDER BY pr.jarak_radius_meter DESC;
""".strip(),
    },
    "4.6": {
        "kode": "Q-4.6",
        "kategori": "OPERASIONAL",
        "layar": "UI-05",
        "judul": "Audit Slip Gaji Pegawai KONTRAK dengan Lembur >= 12 Jam (Oktober 2026)",
        "sql": """
SELECT
    s.nomor_slip,
    p.nip,
    p.nama_lengkap,
    p.status_karyawan,
    s.periode_bulan,
    s.total_jam_lembur,
    s.gaji_pokok,
    s.upah_lembur,
    s.gaji_bruto,
    s.potongan_pph21_ter,
    s.gaji_bersih,
    s.status_transfer
FROM tbl_slip_gaji s
JOIN tbl_pegawai p ON s.id_pegawai = p.id_pegawai
WHERE p.status_karyawan = 'KONTRAK'
  AND s.periode_bulan = '2026-10'
  AND s.total_jam_lembur >= 12.00
ORDER BY s.total_jam_lembur DESC;
""".strip(),
    },
    "4.7": {
        "kode": "Q-4.7",
        "kategori": "OPERASIONAL",
        "layar": "UI-03",
        "judul": "Peringatan Kuota Cuti Tahunan Kritis (<= 7 Hari) beserta Nama Atasan",
        "sql": """
SELECT
    p.nip,
    p.nama_lengkap AS nama_pegawai,
    j.nama_jabatan,
    d.nama_departemen,
    kc.total_hak_tahunan,
    kc.kuota_terpakai,
    kc.sisa_kuota,
    COALESCE(atasan.nama_lengkap, 'Direksi Utama') AS nama_atasan_langsung
FROM tbl_kuota_cuti kc
JOIN tbl_pegawai p ON kc.id_pegawai = p.id_pegawai
JOIN tbl_jabatan j ON p.id_jabatan = j.id_jabatan
JOIN tbl_departemen d ON j.id_departemen = d.id_departemen
LEFT JOIN tbl_pegawai atasan ON p.id_atasan_langsung = atasan.id_pegawai
WHERE kc.tahun_periode = 2026
  AND kc.sisa_kuota <= 7
ORDER BY kc.sisa_kuota ASC, p.nama_lengkap ASC;
""".strip(),
    },
    "4.8": {
        "kode": "Q-4.8",
        "kategori": "OPERASIONAL",
        "layar": "UI-05",
        "judul": "Rincian Itemized Slip Gaji (PEG-003 Muhammad Dzaki — Oktober 2026)",
        "sql": """
SELECT
    s.nomor_slip,
    p.nama_lengkap,
    s.periode_bulan,
    kg.kode_komponen,
    kg.nama_komponen,
    kg.jenis_komponen,
    kg.nominal
FROM tbl_komponen_gaji kg
JOIN tbl_slip_gaji s ON kg.id_slip = s.id_slip
JOIN tbl_pegawai p ON s.id_pegawai = p.id_pegawai
WHERE p.id_pegawai = 'PEG-003'
  AND s.periode_bulan = '2026-10'
ORDER BY kg.jenis_komponen ASC, kg.nominal DESC;
""".strip(),
    },
}


def run_named_query(conn: sqlite3.Connection, query_id: str) -> dict[str, Any]:
    """Eksekusi query statis 4.1-4.8 atau default 5.1-5.7."""
    if query_id in STATIC_QUERIES:
        meta = STATIC_QUERIES[query_id]
        cur = conn.execute(meta["sql"])
        rows = rows_to_dicts(cur.fetchall())
        cols = [d[0] for d in cur.description] if cur.description else []
        return {**meta, "columns": cols, "rows": rows, "count": len(rows)}

    analytics = run_all_analytics(conn)
    key_map = {
        "5.1": "q51_cuti_dept",
        "5.2": "q52_early_warning",
        "5.3": "q53_payroll_dept",
        "5.4": "q54_tren_bulanan",
        "5.5": "q55_approver_bottleneck",
        "5.6": "q56_status_cuti",
        "5.7": "q57_presensi_metode",
    }
    if query_id in key_map:
        item = analytics[key_map[query_id]]
        return {
            "kode": f"Q-{query_id}",
            "kategori": "ANALITIK",
            "layar": "UI-06",
            "judul": item["judul"],
            "sql": item["sql"],
            "columns": item["columns"],
            "rows": item["rows"],
            "count": len(item["rows"]),
        }
    raise KeyError(f"Query {query_id} tidak dikenal.")


def _exec_query(
    conn: sqlite3.Connection, sql: str, params: tuple[Any, ...], meta: dict[str, str]
) -> dict[str, Any]:
    cur = conn.execute(sql, params)
    rows = rows_to_dicts(cur.fetchall())
    cols = [d[0] for d in cur.description] if cur.description else []
    rendered_sql = sql
    for p in params:
        val = f"'{p}'" if isinstance(p, str) else str(p)
        rendered_sql = rendered_sql.replace("?", val, 1)
    return {
        **meta,
        "sql": rendered_sql.strip(),
        "columns": cols,
        "rows": rows,
        "count": len(rows),
    }


def run_all_analytics(
    conn: sqlite3.Connection,
    min_hari_dept: int = 8,
    min_freq_cuti: int = 3,
    min_payroll_dept: float = 50_000_000.0,
    min_lembur_bulan: float = 100.0,
    min_review_approver: int = 5,
    min_avg_cuti: float = 2.0,
    min_lembur_metode: float = 10.0,
    periode_filter: str = "ALL",
    dept_filter: str = "ALL",
    status_filter: str = "ALL",
) -> dict[str, Any]:
    """Eksekusi seluruh 7 Query Analitik (5.1-5.7) dengan filter bisnis & Report Customization."""
    cuti_conds: list[str] = []
    cuti_params: list[Any] = []
    if periode_filter != "ALL":
        cuti_conds.append("substr(c.tgl_pengajuan, 1, 7) = ?")
        cuti_params.append(periode_filter)
    if dept_filter != "ALL":
        cuti_conds.append("d.kode_departemen = ?")
        cuti_params.append(dept_filter)
    if status_filter != "ALL":
        cuti_conds.append("p.status_karyawan = ?")
        cuti_params.append(status_filter)

    where_cuti_all = f"WHERE {' AND '.join(cuti_conds)}" if cuti_conds else ""
    and_cuti_extra = f"AND {' AND '.join(cuti_conds)}" if cuti_conds else ""

    slip_conds: list[str] = []
    slip_params: list[Any] = []
    if periode_filter != "ALL":
        slip_conds.append("s.periode_bulan = ?")
        slip_params.append(periode_filter)
    if dept_filter != "ALL":
        slip_conds.append("d.kode_departemen = ?")
        slip_params.append(dept_filter)
    if status_filter != "ALL":
        slip_conds.append("p.status_karyawan = ?")
        slip_params.append(status_filter)
    where_slip = f"WHERE {' AND '.join(slip_conds)}" if slip_conds else ""

    pres_conds: list[str] = []
    pres_params: list[Any] = []
    if periode_filter != "ALL":
        pres_conds.append("substr(pr.tgl_presensi, 1, 7) = ?")
        pres_params.append(periode_filter)
    if dept_filter != "ALL":
        pres_conds.append("d.kode_departemen = ?")
        pres_params.append(dept_filter)
    if status_filter != "ALL":
        pres_conds.append("p.status_karyawan = ?")
        pres_params.append(status_filter)
    where_pres = f"WHERE {' AND '.join(pres_conds)}" if pres_conds else ""

    q51_sql = f"""
SELECT
    d.kode_departemen,
    d.nama_departemen,
    COUNT(c.id_pengajuan) AS jumlah_transaksi_cuti,
    SUM(c.total_hari_kerja) AS total_hari_cuti_diajukan,
    ROUND(AVG(c.total_hari_kerja), 2) AS rata_rata_durasi_cuti
FROM tbl_departemen d
JOIN tbl_jabatan j ON d.id_departemen = j.id_departemen
JOIN tbl_pegawai p ON j.id_jabatan = p.id_jabatan
JOIN tbl_pengajuan_cuti c ON p.id_pegawai = c.id_pegawai
WHERE c.status_pengajuan IN ('APPROVED', 'PENDING_APPROVAL')
  {and_cuti_extra}
GROUP BY d.id_departemen, d.kode_departemen, d.nama_departemen
HAVING SUM(c.total_hari_kerja) >= ?
ORDER BY total_hari_cuti_diajukan DESC;
"""
    q51 = _exec_query(
        conn,
        q51_sql,
        (*cuti_params, min_hari_dept),
        {
            "kode": "A-5.1",
            "judul": f"Beban Cuti Departemen (HAVING Total Hari >= {min_hari_dept})",
        },
    )

    q52_sql = f"""
SELECT
    p.nip,
    p.nama_lengkap,
    p.status_karyawan,
    d.nama_departemen,
    COUNT(c.id_pengajuan) AS frekuensi_pengajuan,
    SUM(c.total_hari_kerja) AS akumulasi_hari_cuti
FROM tbl_pegawai p
JOIN tbl_jabatan j ON p.id_jabatan = j.id_jabatan
JOIN tbl_departemen d ON j.id_departemen = d.id_departemen
JOIN tbl_pengajuan_cuti c ON p.id_pegawai = c.id_pegawai
{where_cuti_all}
GROUP BY p.id_pegawai, p.nip, p.nama_lengkap, p.status_karyawan, d.nama_departemen
HAVING COUNT(c.id_pengajuan) >= ?
ORDER BY frekuensi_pengajuan DESC, akumulasi_hari_cuti DESC;
"""
    q52 = _exec_query(
        conn,
        q52_sql,
        (*cuti_params, min_freq_cuti),
        {
            "kode": "A-5.2",
            "judul": f"Early Warning Pegawai Sering Cuti (HAVING COUNT >= {min_freq_cuti})",
        },
    )

    q53_sql = f"""
SELECT
    d.kode_departemen,
    d.nama_departemen,
    COUNT(DISTINCT s.id_pegawai) AS jumlah_pegawai_aktif,
    COUNT(s.id_slip) AS total_slip_3_bulan,
    SUM(s.total_jam_lembur) AS total_jam_lembur_dept,
    SUM(s.upah_lembur) AS total_biaya_lembur,
    SUM(s.potongan_pph21_ter) AS total_pajak_pph21_ter,
    SUM(s.gaji_bersih) AS total_pengeluaran_gaji_bersih
FROM tbl_departemen d
JOIN tbl_jabatan j ON d.id_departemen = j.id_departemen
JOIN tbl_pegawai p ON j.id_jabatan = p.id_jabatan
JOIN tbl_slip_gaji s ON p.id_pegawai = s.id_pegawai
{where_slip}
GROUP BY d.id_departemen, d.kode_departemen, d.nama_departemen
HAVING SUM(s.gaji_bersih) > ?
ORDER BY total_pengeluaran_gaji_bersih DESC;
"""
    q53 = _exec_query(
        conn,
        q53_sql,
        (*slip_params, min_payroll_dept),
        {
            "kode": "A-5.3",
            "judul": f"Realisasi Payroll per Departemen (HAVING Gaji Bersih > Rp {min_payroll_dept:,.0f})",
        },
    )

    q54_sql = f"""
SELECT
    s.periode_bulan,
    COUNT(s.id_slip) AS jumlah_karyawan_dibayar,
    SUM(s.total_jam_lembur) AS akumulasi_jam_lembur,
    SUM(s.upah_lembur) AS total_upah_lembur,
    SUM(s.gaji_bruto) AS total_gaji_bruto,
    SUM(s.potongan_bpjs) AS total_iuran_bpjs,
    SUM(s.potongan_pph21_ter) AS total_pph21_ter,
    SUM(s.gaji_bersih) AS total_take_home_pay
FROM tbl_slip_gaji s
JOIN tbl_pegawai p ON s.id_pegawai = p.id_pegawai
JOIN tbl_jabatan j ON p.id_jabatan = j.id_jabatan
JOIN tbl_departemen d ON j.id_departemen = d.id_departemen
{where_slip}
GROUP BY s.periode_bulan
HAVING SUM(s.total_jam_lembur) > ?
ORDER BY s.periode_bulan ASC;
"""
    q54 = _exec_query(
        conn,
        q54_sql,
        (*slip_params, min_lembur_bulan),
        {
            "kode": "A-5.4",
            "judul": f"Tren Pengeluaran Payroll & Lembur Bulanan (HAVING Lembur > {min_lembur_bulan:.0f} Jam)",
        },
    )

    q55_sql = """
SELECT
    approver.nip AS nip_pejabat,
    approver.nama_lengkap AS nama_pejabat_approver,
    j.nama_jabatan,
    COUNT(ah.id_approval) AS total_permohonan_ditinjau,
    SUM(CASE WHEN ah.status_keputusan = 'APPROVED' THEN 1 ELSE 0 END) AS total_disetujui,
    SUM(CASE WHEN ah.status_keputusan = 'REJECTED' THEN 1 ELSE 0 END) AS total_ditolak,
    SUM(CASE WHEN ah.status_keputusan = 'PENDING'  THEN 1 ELSE 0 END) AS total_masih_pending
FROM tbl_approval_history ah
JOIN tbl_pegawai approver ON ah.id_approver = approver.id_pegawai
JOIN tbl_jabatan j ON approver.id_jabatan = j.id_jabatan
GROUP BY approver.id_pegawai, approver.nip, approver.nama_lengkap, j.nama_jabatan
HAVING COUNT(ah.id_approval) >= ?
ORDER BY total_permohonan_ditinjau DESC;
"""
    q55 = _exec_query(
        conn,
        q55_sql,
        (min_review_approver,),
        {
            "kode": "A-5.5",
            "judul": f"Evaluasi Beban Kerja Approver / Bottleneck (HAVING Review >= {min_review_approver})",
        },
    )

    q56_sql = f"""
SELECT
    p.status_karyawan,
    c.jenis_cuti,
    COUNT(c.id_pengajuan) AS jumlah_pengajuan,
    SUM(c.total_hari_kerja) AS total_hari_kerja,
    ROUND(AVG(c.total_hari_kerja), 2) AS rata_rata_hari_cuti
FROM tbl_pengajuan_cuti c
JOIN tbl_pegawai p ON c.id_pegawai = p.id_pegawai
JOIN tbl_jabatan j ON p.id_jabatan = j.id_jabatan
JOIN tbl_departemen d ON j.id_departemen = d.id_departemen
{where_cuti_all}
GROUP BY p.status_karyawan, c.jenis_cuti
HAVING AVG(c.total_hari_kerja) >= ?
ORDER BY p.status_karyawan ASC, total_hari_kerja DESC;
"""
    q56 = _exec_query(
        conn,
        q56_sql,
        (*cuti_params, min_avg_cuti),
        {
            "kode": "A-5.6",
            "judul": f"Komparasi Pola Cuti TETAP vs KONTRAK (HAVING Rata-rata >= {min_avg_cuti:.1f} Hari)",
        },
    )

    q57_sql = f"""
SELECT
    pr.metode_presensi,
    COUNT(pr.id_presensi) AS total_log_presensi,
    ROUND(AVG(pr.jarak_radius_meter), 2) AS rata_rata_radius_meter,
    SUM(pr.jam_lembur) AS total_jam_lembur_tercatat,
    MAX(pr.jam_lembur) AS lembur_harian_tertinggi
FROM tbl_presensi pr
JOIN tbl_pegawai p ON pr.id_pegawai = p.id_pegawai
JOIN tbl_jabatan j ON p.id_jabatan = j.id_jabatan
JOIN tbl_departemen d ON j.id_departemen = d.id_departemen
{where_pres}
GROUP BY pr.metode_presensi
HAVING SUM(pr.jam_lembur) >= ?
ORDER BY total_jam_lembur_tercatat DESC;
"""
    q57 = _exec_query(
        conn,
        q57_sql,
        (*pres_params, min_lembur_metode),
        {
            "kode": "A-5.7",
            "judul": f"Produktivitas Lembur per Metode Presensi (HAVING Lembur >= {min_lembur_metode:.0f} Jam)",
        },
    )

    return {
        "q51_cuti_dept": q51,
        "q52_early_warning": q52,
        "q53_payroll_dept": q53,
        "q54_tren_bulanan": q54,
        "q55_approver_bottleneck": q55,
        "q56_status_cuti": q56,
        "q57_presensi_metode": q57,
    }
