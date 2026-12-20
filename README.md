# Swabina HR — Aplikasi Manajemen SDM PT. Swabina Gatra

Aplikasi web prototipe bergaya **Enterprise HR SaaS** dengan penerapan **Role-Based Access Control (RBAC)** yang konsisten terhadap diagram Use Case, Sequence, & DPPL Tugas Besar *Rekayasa Sistem Informasi* (`CDK3FAB3` / `CSI3D3`), serta siap deploy ke **Vercel Serverless**.

## Matriks Hak Akses (RBAC 4 Peran)

| Peran | Aktor Sampel | Hak Akses Layar & Aksi |
| :--- | :--- | :--- |
| **Karyawan (`ROLE_ESS`)** | `Dimas Wahyu`, `Putri Ayu`, `Fajar`, dll. | **Beranda Pribadi**, **Cuti & Izin** (ajukan & lihat riwayat pribadi), **Presensi & GPS** (pribadi), **Slip Gaji Saya** (pribadi). Tidak memiliki akses ke Direktori, Persetujuan Cuti, Payroll Batch, maupun Laporan Eksekutif. |
| **Manajer / Penyetuju (`ROLE_APPROVER`)** | `Bambang Suryono` (2 antrean), `Agus Pratama` | **Beranda Tim**, **Cuti & Izin** (pribadi & tim), **Persetujuan Cuti** (khusus bawahan langsungnya), **Presensi & GPS** (tim), **Slip Gaji Saya** (pribadi). |
| **Spesialis HRD & Payroll (`ROLE_HRD_PAYROLL`)** | `Rina Kartikasari`, `Siti Nurhaliza`, `Nadia` | **Beranda Perusahaan**, **Direktori Karyawan (CRUD penuh)**, **Cuti & Izin (Audit Surat Dokter S3 & Kuota Kritis)**, **Presensi & GPS (Seluruh Perusahaan)**, **Penggajian & Slip (Proses Batch & Pencairan Transfer)**, **Aktivitas & Keamanan**. |
| **Direksi & Eksekutif (`ROLE_EXECUTIVE`)** | `Ir. Hendra Wijaya`, `Muhammad Dzaki` | **Seluruh Modul Pengawasan**, **Persetujuan Cuti Bawahan**, serta akses eksklusif ke **Laporan Eksekutif (Analitik SDM & Ekspor CSV)**. Perubahan data induk & pencairan payroll dikelola HRD (Pemisahan Tugas). |

## Struktur Siap Deploy Vercel

```text
Aplikasi_SI_HRM_Swabina/
├── api/
│   └── index.py                           # Entrypoint ASGI FastAPI untuk Vercel
├── data/
│   └── SI_HRM_Database_Implementation.sql # Sumber skema 3NF (11 tabel, 228 baris)
├── static/                                # Frontend SPA + Chart.js lokal
├── db.py                                  # Otomatis memakai /tmp saat berjalan di Vercel
├── queries.py                             # 15 Query SQL Operasional & Analitik
├── payroll_engine.py                      # Lembur 1/173, BPJS 3%, PPh 21 TER, Haversine GPS
├── server.py                              # FastAPI + Penegakan RBAC Backend (HTTP 403)
├── requirements.txt
└── vercel.json
```

## Cara Deploy ke Vercel

1. **Via Vercel CLI (`npx vercel`):**
   ```bash
   cd Aplikasi_SI_HRM_Swabina
   npx vercel login
   npx vercel --prod
   ```
2. **Via GitHub + Vercel Dashboard:**
   - Push folder `Aplikasi_SI_HRM_Swabina` ke repository GitHub baru (`git init && git add . && git commit -m "Deploy Swabina HR"`).
   - Buka **Vercel Dashboard -> Add New -> Project**, pilih repository tersebut, biarkan *Root Directory* mengarah ke folder aplikasi ini, lalu klik **Deploy**.

> **Catatan Basis Data di Vercel:** Pada lingkungan *serverless* Vercel (`VERCEL=1`), sistem otomatis menginisialisasi basis data SQLite dengan 11 tabel & 228 baris ke `/tmp/swabina_hr/si_hrm_swabina.db` pada *cold start* pertama sehingga berjalan tanpa konfigurasi server basis data eksternal.

## Pengujian Lokal

```bash
python -m uvicorn server:app --host 127.0.0.1 --port 8500
python test_backend.py
```
