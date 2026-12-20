"""Pengujian integrasi backend, RBAC 4 peran DPPL, seluruh 6 Modul SRS, & simulasi Vercel entrypoint."""

from fastapi.testclient import TestClient

from db import init_db
from server import app as vercel_app


def main() -> None:
    stats = init_db(force=True)
    print("Initial DB Stats:", stats)
    assert stats["core_tables"] == 11
    assert stats["core_rows"] == 228
    assert stats["ext_tables"] == 6
    assert stats["total_tables"] == 17

    client = TestClient(vercel_app)
    hdr_ess = {"X-Actor-Id": "PEG-007"}      # Dimas Wahyu (ROLE_ESS)
    hdr_appr = {"X-Actor-Id": "PEG-002"}     # Bambang Suryono (ROLE_APPROVER)
    hdr_appr2 = {"X-Actor-Id": "PEG-005"}    # Agus Pratama (ROLE_APPROVER)
    hdr_hrd = {"X-Actor-Id": "PEG-004"}      # Rina Kartikasari (ROLE_HRD_PAYROLL)
    hdr_exec = {"X-Actor-Id": "PEG-001"}     # Ir. Hendra Wijaya (ROLE_EXECUTIVE)

    # 1. Overview & RBAC views per role
    ov_ess = client.get("/api/overview", headers=hdr_ess).json()
    assert ov_ess["active_permissions"]["views"] == ["home", "cuti", "presensi", "kpi", "payroll"]
    assert ov_ess["badges"]["pending_cuti"] == 0

    ov_bambang = client.get("/api/overview", headers=hdr_appr).json()
    assert ov_bambang["active_permissions"]["views"] == ["home", "cuti", "persetujuan", "presensi", "kpi", "payroll"]
    assert ov_bambang["badges"]["pending_cuti"] == 2
    assert ov_bambang["badges"]["pending_lembur"] >= 1

    ov_hrd = client.get("/api/overview", headers=hdr_hrd).json()
    assert "rekrutmen" in ov_hrd["active_permissions"]["views"]
    assert ov_hrd["badges"]["contract_alerts_30d"] >= 3

    ov_hendra = client.get("/api/overview", headers=hdr_exec).json()
    assert "analitik" in ov_hendra["active_permissions"]["views"]
    assert "rekrutmen" in ov_hendra["active_permissions"]["views"]
    assert ov_hendra["badges"]["pending_cuti"] == 1

    # 2. Strict RBAC 403 Checks (Existing + New SRS Endpoints)
    assert client.get("/api/master/bootstrap", headers=hdr_ess).status_code == 403
    assert client.get("/api/approval/queue", headers=hdr_ess).status_code == 403
    assert client.get("/api/analytics", headers=hdr_ess).status_code == 403
    assert client.get("/api/analytics", headers=hdr_hrd).status_code == 403
    assert client.get("/api/audit-logs", headers=hdr_ess).status_code == 403
    assert client.get("/api/audit-logs?scope=self", headers=hdr_ess).status_code == 200
    assert client.get("/api/recruitment/overview", headers=hdr_ess).status_code == 403
    assert client.get("/api/master/contract-alerts", headers=hdr_ess).status_code == 403
    assert client.get("/api/payroll/export-bank?periode=2026-10", headers=hdr_ess).status_code == 403
    assert client.get("/api/payroll/export-bank?periode=2026-10", headers=hdr_exec).status_code == 403
    assert client.post("/api/ml/whatif-headcount", json={"kode_departemen": "OPS-TBN", "status_karyawan": "KONTRAK", "jumlah_personel": 3, "est_jam_lembur": 10}, headers=hdr_hrd).status_code == 403

    # ESS & Approver hanya melihat slip gaji pribadi & dilarang buka slip/ID Card orang lain
    pay_ess = client.get("/api/payroll?periode=2026-10", headers=hdr_ess).json()
    assert len(pay_ess["slips"]) == 1
    assert pay_ess["slips"][0]["id_pegawai"] == "PEG-007"
    assert client.get("/api/payroll/slip/SLIP-202610-003", headers=hdr_ess).status_code == 403
    assert client.get("/api/payroll/slip/SLIP-202610-007", headers=hdr_ess).status_code == 200
    assert client.get("/api/pegawai/PEG-003/id-card", headers=hdr_ess).status_code == 403
    idc_self = client.get("/api/pegawai/PEG-007/id-card", headers=hdr_ess)
    assert idc_self.status_code == 200 and "<svg" in idc_self.json()["qr_svg"]

    # Segregation of Duties: Direksi tidak generate payroll / CRUD rekrutmen / CRUD pegawai
    assert client.post("/api/payroll/generate", json={"periode_bulan": "2026-11", "tgl_pencairan": "2026-11-28"}, headers=hdr_exec).status_code == 403
    assert client.post("/api/recruitment/jobs", json={"judul_posisi": "Posisi Test RBAC", "id_departemen": "DEPT-01", "status_kerja": "TETAP", "kualifikasi_wajib": "Minimal S1 teknik", "kata_kunci_nlp": "teknik,sql"}, headers=hdr_exec).status_code == 403

    # Approver hierarki: PEG-005 Agus tidak boleh memutus cuti/lembur/KPI bawahan PEG-002
    assert client.post("/api/approval/CUTI-2026-034/decision", json={"decision": "APPROVED", "catatan_approver": "Tes lintas hierarki"}, headers=hdr_appr2).status_code == 403
    assert client.post("/api/lembur/OT-2026-004/decision", json={"decision": "APPROVED", "catatan_approver": "Tes lintas hierarki"}, headers=hdr_appr2).status_code == 403
    assert client.post("/api/kpi/KPI-2026Q4-008/evaluate", json={"skor_atasan": 80, "catatan_atasan": "Tes lintas hierarki"}, headers=hdr_appr2).status_code == 403

    # 3. Baseline 15 SQL Queries + ML Insights + Turnover Risk + DSS What-If Simulator (Dataset Awal 3 Bulan)
    for qid in ["4.1", "4.2", "4.3", "4.4", "4.5", "4.6", "4.7", "4.8",
                "5.1", "5.2", "5.3", "5.4", "5.5", "5.6", "5.7"]:
        qr = client.get(f"/api/queries/{qid}")
        assert qr.status_code == 200, f"Query {qid} failed"
        assert qr.json()["count"] > 0

    ml_json = client.get("/api/ml/insights", headers=hdr_exec).json()
    assert ml_json["forecasting"]["models"]["total_bersih"]["r2"] > 0.95
    assert len(ml_json["clustering"]["clusters"]) == 3
    assert ml_json["attendance_burnout"]["accuracy_pct"] == 100.0
    assert len(ml_json["turnover_risk"]["employees"]) == 15

    whatif = client.post(
        "/api/ml/whatif-headcount",
        json={"kode_departemen": "OPS-TBN", "status_karyawan": "KONTRAK", "jumlah_personel": 4, "est_jam_lembur": 12},
        headers=hdr_exec,
    )
    assert whatif.status_code == 200 and whatif.json()["tambahan_bulanan_bruto"] > 0

    # 4. FITUR 1: Rekrutmen Publik + NLP CV Matching + Interview + Hire to Pegawai
    pub_jobs = client.get("/api/recruitment/public-jobs")
    assert pub_jobs.status_code == 200 and len(pub_jobs.json()["jobs"]) >= 3

    apply_res = client.post(
        "/api/recruitment/apply",
        data={
            "id_lowongan": "LOW-2026-002",
            "nama_pelamar": "Bintang Pratama",
            "email_pelamar": "bintang.pratama@mail.id",
            "no_hp": "081299001122",
            "pendidikan_terakhir": "S1 Sains Data",
            "pengalaman_tahun": "3",
            "ringkasan_cv": "Berpengalaman membangun backend Python FastAPI, SQL 3NF PostgreSQL, model Machine Learning analytics, dan otorisasi RBAC.",
        },
    )
    assert apply_res.status_code == 200 and apply_res.json()["nlp"]["skor_nlp_pct"] >= 60.0
    cand_id = apply_res.json()["id_pelamar"]

    hire_res = client.patch(
        f"/api/recruitment/applicants/{cand_id}/stage",
        json={"tahap_seleksi": "HIRED", "promote_to_pegawai": True, "catatan_hrd": "Diterima sebagai staf TI"},
        headers=hdr_hrd,
    )
    assert hire_res.status_code == 200 and hire_res.json()["promoted_id_pegawai"] is not None

    # 5. FITUR 2: Contract Alerts H-30 & Dokumen AES-256 Upload
    alerts = client.get("/api/master/contract-alerts", headers=hdr_hrd).json()
    assert alerts["urgent_count"] >= 3
    doc_up = client.post(
        "/api/pegawai/PEG-007/dokumen",
        data={"kategori_dokumen": "SERTIFIKAT", "nomor_dokumen": "CERT-K3-2026", "nama_file_simulasi": "Sertifikat_K3.pdf"},
        headers=hdr_ess,
    )
    assert doc_up.status_code == 200

    # 6. FITUR 3: Pengajuan Lembur ESS & Approval -> Sync tbl_presensi
    ot_sub = client.post(
        "/api/lembur",
        json={"id_pegawai": "PEG-007", "tgl_lembur": "2026-12-26", "jam_mulai": "17:00", "jam_selesai": "20:00", "total_jam": 3.0, "alasan_lembur": "Maintenance akhir tahun Tuban"},
        headers=hdr_ess,
    )
    assert ot_sub.status_code == 200
    ot_id = ot_sub.json()["id_lembur"]
    ot_app = client.post(
        f"/api/lembur/{ot_id}/decision",
        json={"decision": "APPROVED", "catatan_approver": "Disetujui lembur maintenance"},
        headers=hdr_appr,
    )
    assert ot_app.status_code == 200

    # 7. FITUR 4: Payroll Generate, Bank CSV Export & Jurnal Akuntansi
    gen = client.post("/api/payroll/generate", json={"periode_bulan": "2026-11", "tgl_pencairan": "2026-11-28"}, headers=hdr_hrd)
    assert gen.status_code == 200 and gen.json()["created"] >= 15
    assert client.patch("/api/payroll/slip/SLIP-202611-007/release", headers=hdr_hrd).status_code == 200
    bank_csv = client.get("/api/payroll/export-bank?periode=2026-10", headers=hdr_hrd)
    assert bank_csv.status_code == 200 and "BANK MANDIRI CORPORATE" in bank_csv.text
    journal = client.get("/api/payroll/journal?periode=2026-10", headers=hdr_exec)
    assert journal.status_code == 200 and len(journal.json()["entries"]) == 5

    # 8. FITUR 5: KPI Self-Assessment -> Supervisor Evaluation -> <<extend>> UC-12 Training Otomatis
    sa_res = client.post(
        "/api/kpi/KPI-2026Q4-007/self-assess",
        json={"skor_mandiri": 68.0, "catatan_mandiri": "Capaian masih di bawah target Q4 karena kendala suku cadang", "bukti_capaian": "Log_Q4.pdf"},
        headers=hdr_ess,
    )
    assert sa_res.status_code == 200
    eval_res = client.post(
        "/api/kpi/KPI-2026Q4-007/evaluate",
        json={"skor_atasan": 65.0, "catatan_atasan": "Direkomendasikan mengikuti pelatihan manajemen pemeliharaan"},
        headers=hdr_appr,
    )
    assert eval_res.status_code == 200 and eval_res.json()["triggered_training_id"] is not None

    # 9. Copilot RBAC Across Modules
    cp_ess = client.post("/api/ai/ask", json={"question": "berapa turnover risk karyawan"}, headers=hdr_ess).json()
    assert cp_ess["intent"] == "RBAC_SCOPED_DENIED"
    cp_exec = client.post("/api/ai/ask", json={"question": "berapa turnover risk dan kontrak pkwt"}, headers=hdr_exec).json()
    assert cp_exec["intent"] == "TURNOVER_RISK_ML"

    # 10. Static asset routes through Vercel ASGI entrypoint
    assert client.get("/").status_code == 200
    assert client.get("/static/styles.css").status_code == 200
    assert client.get("/static/app.js").status_code == 200
    assert client.get("/static/srs_views.js").status_code == 200
    assert client.get("/static/chart.umd.min.js").status_code == 200

    # Reset DB cleanly back to seed baseline
    rst = client.post("/api/system/reset-db")
    assert rst.status_code == 200 and rst.json()["db_stats"]["core_rows"] == 228
    print("ALL FULL-SRS 6-MODULE & VERCEL BACKEND TESTS PASSED!")


if __name__ == "__main__":
    main()
