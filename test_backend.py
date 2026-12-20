"""Pengujian integrasi backend, RBAC 4 peran DPPL, & simulasi Vercel entrypoint."""

import os
from fastapi.testclient import TestClient

from db import init_db
from server import app as vercel_app


def main() -> None:
    stats = init_db(force=True)
    print("Initial DB Stats:", stats)
    assert stats["total_tables"] == 11
    assert stats["total_rows"] == 228

    client = TestClient(vercel_app)
    hdr_ess = {"X-Actor-Id": "PEG-007"}      # Dimas Wahyu (ROLE_ESS)
    hdr_appr = {"X-Actor-Id": "PEG-002"}     # Bambang Suryono (ROLE_APPROVER, 2 pending)
    hdr_appr2 = {"X-Actor-Id": "PEG-005"}    # Agus Pratama (ROLE_APPROVER, 0 pending)
    hdr_hrd = {"X-Actor-Id": "PEG-004"}      # Rina Kartikasari (ROLE_HRD_PAYROLL)
    hdr_exec = {"X-Actor-Id": "PEG-001"}     # Ir. Hendra Wijaya (ROLE_EXECUTIVE)

    # 1. Overview per role
    ov_ess = client.get("/api/overview", headers=hdr_ess).json()
    assert ov_ess["active_permissions"]["views"] == ["home", "cuti", "presensi", "payroll"]
    assert ov_ess["badges"]["pending_cuti"] == 0

    ov_bambang = client.get("/api/overview", headers=hdr_appr).json()
    assert ov_bambang["active_permissions"]["views"] == ["home", "cuti", "persetujuan", "presensi", "payroll"]
    assert ov_bambang["badges"]["pending_cuti"] == 2

    ov_hendra = client.get("/api/overview", headers=hdr_exec).json()
    assert "analitik" in ov_hendra["active_permissions"]["views"]
    assert ov_hendra["badges"]["pending_cuti"] == 1

    # 2. Strict RBAC 403 Checks
    assert client.get("/api/master/bootstrap", headers=hdr_ess).status_code == 403
    assert client.get("/api/approval/queue", headers=hdr_ess).status_code == 403
    assert client.get("/api/analytics", headers=hdr_ess).status_code == 403
    assert client.get("/api/analytics", headers=hdr_hrd).status_code == 403
    assert client.get("/api/audit-logs", headers=hdr_ess).status_code == 403
    assert client.get("/api/audit-logs?scope=self", headers=hdr_ess).status_code == 200

    # ESS & Approver hanya melihat slip gaji pribadi & dilarang buka slip orang lain
    pay_ess = client.get("/api/payroll?periode=2026-10", headers=hdr_ess).json()
    assert len(pay_ess["slips"]) == 1
    assert pay_ess["slips"][0]["id_pegawai"] == "PEG-007"
    assert client.get("/api/payroll/slip/SLIP-202610-003", headers=hdr_ess).status_code == 403
    assert client.get("/api/payroll/slip/SLIP-202610-007", headers=hdr_ess).status_code == 200

    # Segregation of Duties: Direksi tidak generate payroll / CRUD pegawai, HRD yang mengeksekusi
    assert client.post("/api/payroll/generate", json={"periode_bulan": "2026-11", "tgl_pencairan": "2026-11-28"}, headers=hdr_exec).status_code == 403
    assert client.post("/api/payroll/generate", json={"periode_bulan": "2026-11", "tgl_pencairan": "2026-11-28"}, headers=hdr_ess).status_code == 403

    # Approver hierarki: PEG-005 Agus tidak boleh memutus cuti bawahan PEG-002 (CUTI-2026-034)
    assert client.post("/api/approval/CUTI-2026-034/decision", json={"decision": "APPROVED", "catatan_approver": "Tes lintas hierarki"}, headers=hdr_appr2).status_code == 403

    # 3. All 15 named queries & Analytics filters
    for qid in ["4.1", "4.2", "4.3", "4.4", "4.5", "4.6", "4.7", "4.8",
                "5.1", "5.2", "5.3", "5.4", "5.5", "5.6", "5.7"]:
        qr = client.get(f"/api/queries/{qid}")
        assert qr.status_code == 200, f"Query {qid} failed"
        assert qr.json()["count"] > 0

    assert client.get("/api/analytics?dept_filter=OPS-TBN&status_filter=KONTRAK&min_payroll_dept=0", headers=hdr_exec).status_code == 200

    # 3B. Machine Learning, Statistik, Forecasting & RBAC AI Copilot (Dataset Awal 3 Bulan)
    assert client.get("/api/ml/insights", headers=hdr_ess).status_code == 403
    assert client.get("/api/ml/insights", headers=hdr_appr).status_code == 403
    assert client.get("/api/ml/insights", headers=hdr_hrd).status_code == 403
    ml_res = client.get("/api/ml/insights", headers=hdr_exec)
    assert ml_res.status_code == 200
    ml_json = ml_res.json()
    assert ml_json["forecasting"]["models"]["total_bersih"]["r2"] > 0.95
    assert len(ml_json["clustering"]["clusters"]) == 3
    assert ml_json["attendance_burnout"]["accuracy_pct"] == 100.0

    assert client.post("/api/ml/leave-simulate", json={"id_pegawai": "PEG-003", "jenis_cuti": "TAHUNAN", "tgl_mulai": "2026-11-18", "tgl_selesai": "2026-11-19", "total_hari_kerja": 2}, headers=hdr_ess).status_code == 403
    sim_ess = client.post("/api/ml/leave-simulate", json={"id_pegawai": "PEG-007", "jenis_cuti": "TAHUNAN", "tgl_mulai": "2026-11-18", "tgl_selesai": "2026-11-19", "total_hari_kerja": 2}, headers=hdr_ess)
    assert sim_ess.status_code == 200 and "kelayakan_pct" in sim_ess.json()

    q_bambang = client.get("/api/approval/queue", headers=hdr_appr).json()
    assert len(q_bambang["pending"]) > 0 and "ai_advice" in q_bambang["pending"][0]

    cp_ess = client.post("/api/ai/ask", json={"question": "prediksi anggaran payroll bulan depan"}, headers=hdr_ess).json()
    assert cp_ess["intent"] == "RBAC_SCOPED_PERSONAL"
    cp_exec = client.post("/api/ai/ask", json={"question": "prediksi anggaran payroll bulan depan"}, headers=hdr_exec).json()
    assert cp_exec["intent"] == "FORECAST_PAYROLL_ML"

    # 4. ESS Submit Cuti + S3 check + Authorized Manager Approval
    bad_sakit = client.post(
        "/api/cuti",
        data={"id_pegawai": "PEG-007", "jenis_cuti": "SAKIT", "tgl_mulai": "2026-11-12", "tgl_selesai": "2026-11-13", "total_hari_kerja": "2", "alasan_cuti": "Demam"},
        headers=hdr_ess,
    )
    assert bad_sakit.status_code == 400

    ok_cuti = client.post(
        "/api/cuti",
        data={"id_pegawai": "PEG-007", "jenis_cuti": "TAHUNAN", "tgl_mulai": "2026-11-18", "tgl_selesai": "2026-11-19", "total_hari_kerja": "2", "alasan_cuti": "Cuti tahunan"},
        headers=hdr_ess,
    )
    assert ok_cuti.status_code == 200
    cid = ok_cuti.json()["id_pengajuan"]
    assert client.post(f"/api/approval/{cid}/decision", json={"decision": "APPROVED", "catatan_approver": "Disetujui atasan langsung"}, headers=hdr_appr).status_code == 200

    # 5. HRD Payroll Generate & Release
    gen = client.post("/api/payroll/generate", json={"periode_bulan": "2026-11", "tgl_pencairan": "2026-11-28"}, headers=hdr_hrd)
    assert gen.status_code == 200 and gen.json()["created"] == 15
    assert client.patch("/api/payroll/slip/SLIP-202611-007/release", headers=hdr_hrd).status_code == 200

    # 6. Static asset routes through Vercel ASGI entrypoint
    assert client.get("/").status_code == 200
    assert client.get("/static/styles.css").status_code == 200
    assert client.get("/static/app.js").status_code == 200
    assert client.get("/static/chart.umd.min.js").status_code == 200

    # Reset DB back to 228 rows
    rst = client.post("/api/system/reset-db")
    assert rst.status_code == 200 and rst.json()["db_stats"]["total_rows"] == 228
    print("ALL RBAC & VERCEL BACKEND TESTS PASSED!")


if __name__ == "__main__":
    main()
