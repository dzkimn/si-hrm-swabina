-- =================================================================================
-- EKSTENSI SKEMA BASIS DATA PENUH (100% KESELARASAN 6 MODUL & 14 USE CASE SRS)
-- Sistem Informasi Manajemen Sumber Daya Manusia (SI-HRM) — PT. Swabina Gatra
-- Melengkapi 11 Tabel Relasional Inti (Minggu 9) dengan 6 Tabel Modul Lanjutan:
--   12. tbl_lowongan (FITUR 1: Rekrutmen & Kualifikasi NLP - SRS-F-01.1)
--   13. tbl_pelamar (FITUR 1: Portal Pelamar, Skor NLP, Jadwal Seleksi - SRS-F-01.2..01.4)
--   14. tbl_dokumen_pegawai (FITUR 2: Arsip Terenkripsi & Kontrak PKWT H-30 - SRS-F-02.2, 02.4)
--   15. tbl_pengajuan_lembur (FITUR 3: Pengajuan & Approval Lembur - UC-05, UC-06)
--   16. tbl_penilaian_kpi (FITUR 5: Target KPI, Self-Assessment & Penilaian Atasan - SRS-F-05.1..05.3)
--   17. tbl_rekomendasi_pelatihan (FITUR 5: Rule <<extend>> UC-12 Pelatihan Otomatis - SRS-F-05.4)
-- =================================================================================

DROP TABLE IF EXISTS tbl_rekomendasi_pelatihan;
DROP TABLE IF EXISTS tbl_penilaian_kpi;
DROP TABLE IF EXISTS tbl_pengajuan_lembur;
DROP TABLE IF EXISTS tbl_dokumen_pegawai;
DROP TABLE IF EXISTS tbl_pelamar;
DROP TABLE IF EXISTS tbl_lowongan;

-- 12. Tabel Master Lowongan Pekerjaan (FITUR 1: Rekrutmen)
CREATE TABLE tbl_lowongan (
    id_lowongan VARCHAR(20) NOT NULL,
    kode_lowongan VARCHAR(30) NOT NULL UNIQUE,
    judul_posisi VARCHAR(120) NOT NULL,
    id_departemen VARCHAR(15) NOT NULL,
    status_kerja VARCHAR(20) NOT NULL CHECK (status_kerja IN ('TETAP', 'KONTRAK')),
    kualifikasi_wajib TEXT NOT NULL,
    kata_kunci_nlp TEXT NOT NULL,
    kuota_dibutuhkan INT NOT NULL DEFAULT 1 CHECK (kuota_dibutuhkan > 0),
    tgl_dibuka DATE NOT NULL,
    tgl_ditutup DATE NOT NULL,
    status_lowongan VARCHAR(20) NOT NULL CHECK (status_lowongan IN ('OPEN', 'CLOSED')),
    created_by VARCHAR(15) NOT NULL,
    PRIMARY KEY (id_lowongan),
    CONSTRAINT fk_lowongan_dept FOREIGN KEY (id_departemen)
        REFERENCES tbl_departemen(id_departemen) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_lowongan_creator FOREIGN KEY (created_by)
        REFERENCES tbl_pegawai(id_pegawai) ON UPDATE CASCADE ON DELETE RESTRICT
);

-- 13. Tabel Transaksi Pelamar & Hasil Ekstraksi NLP CV
CREATE TABLE tbl_pelamar (
    id_pelamar VARCHAR(20) NOT NULL,
    id_lowongan VARCHAR(20) NOT NULL,
    nama_pelamar VARCHAR(120) NOT NULL,
    email_pelamar VARCHAR(100) NOT NULL,
    no_hp VARCHAR(25) NOT NULL,
    pendidikan_terakhir VARCHAR(60) NOT NULL,
    pengalaman_tahun INT NOT NULL DEFAULT 0 CHECK (pengalaman_tahun >= 0),
    ringkasan_cv TEXT NOT NULL,
    nama_file_cv VARCHAR(150) NOT NULL,
    ukuran_kb INT NOT NULL CHECK (ukuran_kb > 0 AND ukuran_kb <= 5120),
    storage_url_cv VARCHAR(255) NOT NULL,
    skor_nlp_pct REAL NOT NULL DEFAULT 0.0,
    matched_keywords TEXT NOT NULL DEFAULT '',
    jadwal_wawancara VARCHAR(45) NULL,
    lokasi_wawancara VARCHAR(120) NULL,
    tahap_seleksi VARCHAR(30) NOT NULL CHECK (tahap_seleksi IN ('SUBMITTED', 'SCREENING_NLP', 'INTERVIEW_SCHEDULED', 'OFFERED', 'HIRED', 'REJECTED')),
    catatan_hrd TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id_pelamar),
    CONSTRAINT fk_pelamar_lowongan FOREIGN KEY (id_lowongan)
        REFERENCES tbl_lowongan(id_lowongan) ON UPDATE CASCADE ON DELETE CASCADE
);

-- 14. Tabel Repositori Berkas Digital & Masa Kontrak Pegawai (FITUR 2)
CREATE TABLE tbl_dokumen_pegawai (
    id_dok_pegawai VARCHAR(20) NOT NULL,
    id_pegawai VARCHAR(15) NOT NULL,
    kategori_dokumen VARCHAR(30) NOT NULL CHECK (kategori_dokumen IN ('KTP', 'NPWP', 'IJAZAH', 'KONTRAK_PKWT', 'SK_TETAP', 'SERTIFIKAT')),
    nomor_dokumen VARCHAR(60) NOT NULL,
    nama_file VARCHAR(150) NOT NULL,
    ukuran_kb INT NOT NULL CHECK (ukuran_kb > 0 AND ukuran_kb <= 5120),
    storage_url VARCHAR(255) NOT NULL,
    enkripsi_algoritma VARCHAR(30) NOT NULL DEFAULT 'AES-256-GCM',
    tgl_mulai_berlaku DATE NULL,
    tgl_berakhir DATE NULL,
    uploaded_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id_dok_pegawai),
    CONSTRAINT fk_dokpeg_pegawai FOREIGN KEY (id_pegawai)
        REFERENCES tbl_pegawai(id_pegawai) ON UPDATE CASCADE ON DELETE CASCADE
);

-- 15. Tabel Transaksi Pengajuan Kerja Lembur ESS & Approval (FITUR 3: UC-05 & UC-06)
CREATE TABLE tbl_pengajuan_lembur (
    id_lembur VARCHAR(20) NOT NULL,
    nomor_registrasi VARCHAR(35) NOT NULL UNIQUE,
    id_pegawai VARCHAR(15) NOT NULL,
    tgl_lembur DATE NOT NULL,
    jam_mulai VARCHAR(10) NOT NULL,
    jam_selesai VARCHAR(10) NOT NULL,
    total_jam REAL NOT NULL CHECK (total_jam > 0 AND total_jam <= 12),
    alasan_lembur VARCHAR(255) NOT NULL,
    status_lembur VARCHAR(25) NOT NULL CHECK (status_lembur IN ('PENDING_APPROVAL', 'APPROVED', 'REJECTED', 'CANCELLED')),
    id_approver VARCHAR(15) NOT NULL,
    catatan_approver VARCHAR(255) NOT NULL DEFAULT '',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id_lembur),
    CONSTRAINT fk_lembur_pegawai FOREIGN KEY (id_pegawai)
        REFERENCES tbl_pegawai(id_pegawai) ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_lembur_approver FOREIGN KEY (id_approver)
        REFERENCES tbl_pegawai(id_pegawai) ON UPDATE CASCADE ON DELETE RESTRICT
);

-- 16. Tabel Penilaian Kinerja Karyawan / KPI Kuartalan (FITUR 5: UC-09 & UC-11)
CREATE TABLE tbl_penilaian_kpi (
    id_kpi VARCHAR(20) NOT NULL,
    id_pegawai VARCHAR(15) NOT NULL,
    periode_kuartal VARCHAR(15) NOT NULL,
    target_indikator TEXT NOT NULL,
    bobot_pct INT NOT NULL DEFAULT 100 CHECK (bobot_pct > 0 AND bobot_pct <= 100),
    skor_mandiri REAL NULL,
    catatan_mandiri TEXT NOT NULL DEFAULT '',
    bukti_capaian VARCHAR(200) NOT NULL DEFAULT '',
    skor_atasan REAL NULL,
    catatan_atasan TEXT NOT NULL DEFAULT '',
    skor_akhir REAL NULL,
    kategori_performa VARCHAR(40) NOT NULL DEFAULT 'BELUM_DINILAI',
    id_penilai VARCHAR(15) NOT NULL,
    status_kpi VARCHAR(25) NOT NULL CHECK (status_kpi IN ('TARGET_SET', 'SELF_ASSESSED', 'EVALUATED')),
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id_kpi),
    CONSTRAINT uk_kpi_pegawai_kuartal UNIQUE (id_pegawai, periode_kuartal),
    CONSTRAINT fk_kpi_pegawai FOREIGN KEY (id_pegawai)
        REFERENCES tbl_pegawai(id_pegawai) ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_kpi_penilai FOREIGN KEY (id_penilai)
        REFERENCES tbl_pegawai(id_pegawai) ON UPDATE CASCADE ON DELETE RESTRICT
);

-- 17. Tabel Rekomendasi Pelatihan Kompetensi Otomatis (FITUR 5: <<extend>> UC-12)
CREATE TABLE tbl_rekomendasi_pelatihan (
    id_pelatihan VARCHAR(20) NOT NULL,
    id_kpi VARCHAR(20) NOT NULL,
    id_pegawai VARCHAR(15) NOT NULL,
    judul_program VARCHAR(150) NOT NULL,
    penyelenggara VARCHAR(100) NOT NULL,
    prioritas VARCHAR(20) NOT NULL CHECK (prioritas IN ('TINGGI', 'SEDANG', 'RENDAH')),
    alasan_trigger VARCHAR(255) NOT NULL,
    status_pelatihan VARCHAR(25) NOT NULL CHECK (status_pelatihan IN ('RECOMMENDED', 'SCHEDULED', 'COMPLETED')),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id_pelatihan),
    CONSTRAINT fk_pelatihan_kpi FOREIGN KEY (id_kpi)
        REFERENCES tbl_penilaian_kpi(id_kpi) ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_pelatihan_pegawai FOREIGN KEY (id_pegawai)
        REFERENCES tbl_pegawai(id_pegawai) ON UPDATE CASCADE ON DELETE CASCADE
);

-- =================================================================================
-- DATA SEED EKSTENSI SRS (SELARAS KONTEKS PT. SWABINA GATRA PER 21 DESEMBER 2026)
-- =================================================================================

-- 1. Lowongan Kerja (4 Posisi)
INSERT INTO tbl_lowongan VALUES
('LOW-2026-001', 'REQ/SWA/2026/001', 'Operator Produksi & Utilitas Pabrik Tuban', 'DEPT-02', 'KONTRAK',
 'Minimal SMK Teknik Mesin/Elektro atau D3 Teknik Industri, paham K3 pabrik semen, perawatan mesin conveyor, dan siap shift operasional Tuban.',
 'smk,d3,teknik,mesin,elektro,k3,pabrik,conveyor,maintenance,shift,produksi,utilitas,tuban',
 3, '2026-12-01', '2027-01-15', 'OPEN', 'PEG-004'),
('LOW-2026-002', 'REQ/SWA/2026/002', 'Analis Data & Pengembang SI-HRM', 'DEPT-05', 'TETAP',
 'S1 Sains Data / Informatika, menguasai Python, FastAPI, SQL 3NF, Machine Learning prediksi SDM, serta keamanan web RBAC.',
 's1,sains data,informatika,python,fastapi,sql,3nf,machine learning,analytics,rbac,hris,postgresql',
 1, '2026-12-05', '2027-01-20', 'OPEN', 'PEG-004'),
('LOW-2026-003', 'REQ/SWA/2026/003', 'Staf Quality Control AMDK SWA', 'DEPT-03', 'KONTRAK',
 'D3/S1 Teknologi Pangan atau Kimia Analis, memahami standar SNI air minum, ISO 22000, uji mikrobiologi laboratorium, dan GMP.',
 'd3,s1,kimia,pangan,qc,quality control,sni,iso,gmp,mikrobiologi,laboratorium,amdk',
 2, '2026-12-08', '2027-01-25', 'OPEN', 'PEG-004'),
('LOW-2026-004', 'REQ/SWA/2026/004', 'Staf Administrasi SDM & Payroll', 'DEPT-01', 'TETAP',
 'S1 Manajemen SDM / Psikologi, menguasai UU Ketenagakerjaan, perhitungan BPJS, PPh 21 TER PP 58/2023, dan rekap absensi.',
 's1,sdm,hrd,payroll,bpjs,pph21,ter,ketenagakerjaan,rekrutmen,excel',
 1, '2026-10-15', '2026-11-30', 'CLOSED', 'PEG-004');

-- 2. Data Pelamar & Hasil Matching NLP (6 Pelamar)
INSERT INTO tbl_pelamar VALUES
('CAND-2026-001', 'LOW-2026-001', 'Rendra Maulana', 'rendra.maulana@mail.id', '081234001122', 'SMK Teknik Mesin', 3,
 'Teknisi maintenance pabrik berpengalaman 3 tahun menangani perawatan mesin conveyor, instalasi elektro industri, penerapan K3 produksi, dan sistem shift pabrik di Jawa Timur.',
 'CV_Rendra_Maulana.pdf', 842, 's3://swabina-hrm-docs/recruitment/2026/CV_Rendra_Maulana.pdf',
 84.6, 'smk, teknik, mesin, elektro, k3, pabrik, conveyor, maintenance, shift, produksi',
 '2026-12-23 09:30 WIB', 'R. Meeting Lt. 2 Kantor Gresik / Zoom', 'INTERVIEW_SCHEDULED',
 'Kandidat memenuhi kualifikasi teknis utilitas Pabrik SIG Tuban.', '2026-12-10 09:15:00'),
('CAND-2026-002', 'LOW-2026-001', 'Bagas Adi Nugroho', 'bagas.adi@mail.id', '081355667788', 'D3 Teknik Elektro', 2,
 'Lulusan D3 Teknik Elektro dengan pengalaman pengoperasian panel utilitas, sertifikasi K3 umum, dan jadwal shift produksi lini Tuban.',
 'CV_Bagas_Adi_Nugroho.pdf', 715, 's3://swabina-hrm-docs/recruitment/2026/CV_Bagas_Adi_Nugroho.pdf',
 69.2, 'd3, teknik, elektro, k3, utilitas, shift, produksi, tuban',
 NULL, NULL, 'SCREENING_NLP', 'Kandidat potensial tahap screening lanjutan.', '2026-12-14 13:40:00'),
('CAND-2026-003', 'LOW-2026-002', 'Nadia Kusuma Wardani, S.Si.D.', 'nadia.kusuma@mail.id', '081298761234', 'S1 Sains Data', 2,
 'Data Scientist & Backend Engineer terbiasa membangun API Python FastAPI, basis data SQL normalisasi 3NF PostgreSQL, model Machine Learning Scikit-Learn, analytics SDM, serta otorisasi RBAC.',
 'CV_Nadia_Kusuma_DataScience.pdf', 1120, 's3://swabina-hrm-docs/recruitment/2026/CV_Nadia_Kusuma_DataScience.pdf',
 91.7, 's1, sains data, python, fastapi, sql, 3nf, machine learning, analytics, rbac, postgresql',
 '2026-12-24 10:00 WIB', 'Divisi TI & Sistem (Gresik)', 'INTERVIEW_SCHEDULED',
 'Skor kecocokan NLP tertinggi untuk penguatan tim analitik SI-HRM.', '2026-12-11 11:20:00'),
('CAND-2026-004', 'LOW-2026-002', 'Taufik Hidayat', 'taufik.hidayat@mail.id', '085644332211', 'S1 Informatika', 1,
 'Pengembang web PHP dan SQL dasar yang sedang mendalami dashboard analitik perusahaan dan sistem login RBAC.',
 'CV_Taufik_Hidayat.pdf', 530, 's3://swabina-hrm-docs/recruitment/2026/CV_Taufik_Hidayat.pdf',
 33.3, 's1, informatika, sql, rbac',
 NULL, NULL, 'SUBMITTED', 'Menunggu verifikasi portofolio.', '2026-12-18 16:05:00'),
('CAND-2026-005', 'LOW-2026-003', 'Siti Aisyah, A.Md.', 'siti.aisyah@mail.id', '081277889900', 'D3 Analisis Kimia', 3,
 'Analis Quality Control minuman kemasan AMDK selama 3 tahun, terbiasa uji mikrobiologi laboratorium, pengawasan GMP, audit ISO 22000, dan standar mutu SNI.',
 'CV_Siti_Aisyah_QC.pdf', 690, 's3://swabina-hrm-docs/recruitment/2026/CV_Siti_Aisyah_QC.pdf',
 83.3, 'd3, kimia, qc, quality control, sni, iso, gmp, mikrobiologi, laboratorium, amdk',
 '2026-12-22 14:00 WIB', 'Lab Pabrik AMDK Gresik', 'OFFERED',
 'Sudah lulus wawancara teknis dengan Kepala Pabrik AMDK.', '2026-12-09 10:00:00'),
('CAND-2026-006', 'LOW-2026-004', 'Arif Rahman Hakim', 'arif.hakim@mail.id', '082133445566', 'S1 Psikologi', 4,
 'Praktisi HRD berpengalaman mengelola payroll bulanan, BPJS Kesehatan/TK, perhitungan PPh 21 skema TER, serta proses rekrutmen massal.',
 'CV_Arif_Rahman_HRD.pdf', 780, 's3://swabina-hrm-docs/recruitment/2026/CV_Arif_Rahman_HRD.pdf',
 80.0, 's1, hrd, payroll, bpjs, pph21, ter, rekrutmen',
 '2026-11-12 09:00 WIB', 'Kantor Pusat Gresik', 'HIRED',
 'Direkrut pada posisi SDM periode November 2026.', '2026-11-01 08:30:00');

-- 3. Arsip Berkas Pegawai Terenkripsi AES-256 & Kontrak PKWT (Termasuk 3 Kontrak Berakhir <= 30 Hari dari 21 Des 2026)
INSERT INTO tbl_dokumen_pegawai VALUES
('DOK-2026-001', 'PEG-001', 'SK_TETAP', 'SK/DIR/SIG/2018/001', 'SK_Pengangkatan_HendraWijaya.pdf', 1420, 's3://swabina-hrm-docs/vault/PEG-001/SK_Tetap.pdf', 'AES-256-GCM', '2018-01-10', NULL, '2026-08-01 09:00:00'),
('DOK-2026-002', 'PEG-003', 'SK_TETAP', 'SK/IT/SWA/2022/014', 'SK_Tetap_MuhammadDzaki.pdf', 1180, 's3://swabina-hrm-docs/vault/PEG-003/SK_Tetap.pdf', 'AES-256-GCM', '2022-03-01', NULL, '2026-08-01 09:05:00'),
('DOK-2026-003', 'PEG-007', 'KTP', '3525011408990004', 'KTP_Encrypted_DimasWahyu.pdf', 420, 's3://swabina-hrm-docs/vault/PEG-007/KTP_AES256.pdf', 'AES-256-GCM', '2021-07-01', NULL, '2026-08-05 10:10:00'),
('DOK-2026-004', 'PEG-007', 'SK_TETAP', 'SK/OPS/SWA/2021/041', 'SK_Tetap_DimasWahyu.pdf', 980, 's3://swabina-hrm-docs/vault/PEG-007/SK_Tetap.pdf', 'AES-256-GCM', '2021-07-01', NULL, '2026-08-05 10:12:00'),
('DOK-2026-005', 'PEG-008', 'KONTRAK_PKWT', 'PKWT/TBN/2026/008', 'PKWT_2026_RudiHartono.pdf', 1050, 's3://swabina-hrm-docs/vault/PEG-008/PKWT_2026.pdf', 'AES-256-GCM', '2026-01-06', '2027-01-05', '2026-08-10 08:30:00'),
('DOK-2026-006', 'PEG-009', 'KONTRAK_PKWT', 'PKWT/TBN/2026/009', 'PKWT_2026_DewiLestari.pdf', 1020, 's3://swabina-hrm-docs/vault/PEG-009/PKWT_2026.pdf', 'AES-256-GCM', '2026-05-01', '2027-04-30', '2026-08-10 08:35:00'),
('DOK-2026-007', 'PEG-010', 'KONTRAK_PKWT', 'PKWT/TBN/2026/010', 'PKWT_2026_FajarSetiawan.pdf', 990, 's3://swabina-hrm-docs/vault/PEG-010/PKWT_2026.pdf', 'AES-256-GCM', '2026-01-13', '2027-01-12', '2026-08-12 09:00:00'),
('DOK-2026-008', 'PEG-012', 'KONTRAK_PKWT', 'PKWT/AMDK/2026/012', 'PKWT_2026_PutriMaharani.pdf', 940, 's3://swabina-hrm-docs/vault/PEG-012/PKWT_2026.pdf', 'AES-256-GCM', '2026-07-01', '2027-06-30', '2026-08-15 11:00:00'),
('DOK-2026-009', 'PEG-014', 'KONTRAK_PKWT', 'PKWT/TBN/2026/014', 'PKWT_2026_BagusPambudi.pdf', 1010, 's3://swabina-hrm-docs/vault/PEG-014/PKWT_2026.pdf', 'AES-256-GCM', '2026-01-19', '2027-01-18', '2026-08-18 14:20:00'),
('DOK-2026-010', 'PEG-015', 'KONTRAK_PKWT', 'PKWT/AMDK/2026/015', 'PKWT_2026_LarasWulandari.pdf', 960, 's3://swabina-hrm-docs/vault/PEG-015/PKWT_2026.pdf', 'AES-256-GCM', '2026-06-01', '2027-05-31', '2026-08-20 13:15:00'),
('DOK-2026-011', 'PEG-008', 'KTP', '3523062205980009', 'KTP_Encrypted_RudiHartono.pdf', 395, 's3://swabina-hrm-docs/vault/PEG-008/KTP_AES256.pdf', 'AES-256-GCM', '2024-01-01', NULL, '2026-08-10 08:32:00'),
('DOK-2026-012', 'PEG-004', 'NPWP', '41.223.891.4-612.000', 'NPWP_Encrypted_RinaKartikasari.pdf', 360, 's3://swabina-hrm-docs/vault/PEG-004/NPWP_AES256.pdf', 'AES-256-GCM', '2020-04-01', NULL, '2026-08-01 09:30:00');

-- 4. Pengajuan Lembur ESS & Antrean Persetujuan Atasan (5 Pengajuan)
INSERT INTO tbl_pengajuan_lembur VALUES
('OT-2026-001', 'REG/OT/2026/10/001', 'PEG-007', '2026-10-14', '17:00', '20:00', 3.0, 'Overhaul shutdown valve Line 2 Pabrik SIG Tuban', 'APPROVED', 'PEG-002', 'Disetujui sesuai jadwal maintenance kiln', '2026-10-13 15:20:00'),
('OT-2026-002', 'REG/OT/2026/10/002', 'PEG-008', '2026-10-18', '17:00', '21:00', 4.0, 'Lembur bongkar muat klinker akhir pekan', 'APPROVED', 'PEG-002', 'Disetujui - terverifikasi biometrik pabrik', '2026-10-17 16:00:00'),
('OT-2026-003', 'REG/OT/2026/10/003', 'PEG-012', '2026-10-22', '17:00', '19:30', 2.5, 'Inspeksi kualitas botol galon shift malam AMDK', 'APPROVED', 'PEG-005', 'Disetujui sesuai target pengiriman Q4', '2026-10-21 14:45:00'),
('OT-2026-004', 'REG/OT/2026/12/004', 'PEG-007', '2026-12-22', '17:00', '20:00', 3.0, 'Preventive maintenance sensor conveyor Packer 3 menjelang libur akhir tahun', 'PENDING_APPROVAL', 'PEG-002', 'Menunggu persetujuan atasan langsung', '2026-12-20 17:30:00'),
('OT-2026-005', 'REG/OT/2026/12/005', 'PEG-012', '2026-12-23', '17:00', '20:30', 3.5, 'Sterilisasi lini pengemasan batch akhir Desember AMDK SWA', 'PENDING_APPROVAL', 'PEG-005', 'Menunggu persetujuan Kepala Pabrik AMDK', '2026-12-20 18:10:00');

-- 5. Penilaian Kinerja KPI Kuartal 3 (Selesai Evaluasi) & Kuartal 4 (Aktif Berjalan)
INSERT INTO tbl_penilaian_kpi VALUES
('KPI-2026Q3-002', 'PEG-002', '2026-Q3', 'Ketepatan SLA operasi Tuban >= 96% & zero fatality K3', 100, 90.0, 'Zero incident sepanjang Q3 & SLA terpenuhi 97,2%.', 'Laporan_SLA_Tuban_Q3.pdf', 92.0, 'Kepemimpinan shift pabrik solid dan responsif.', 91.2, 'SANGAT_BAIK', 'PEG-001', 'EVALUATED', '2026-10-05 10:00:00'),
('KPI-2026Q3-003', 'PEG-003', '2026-Q3', 'Stabilitas infrastruktur & implementasi modul analitik SI-HRM 100%', 100, 94.0, 'Migrasi basis data 3NF & otomasi pelaporan selesai tepat waktu.', 'Log_Release_SIHRM_Q3.pdf', 95.0, 'Kontribusi inovasi arsitektur digital melampaui target.', 94.6, 'SANGAT_BAIK', 'PEG-001', 'EVALUATED', '2026-10-05 11:00:00'),
('KPI-2026Q3-004', 'PEG-004', '2026-Q3', 'Ketepatan tutup buku payroll H-2 & akurasi pajak PPh 21 TER 100%', 100, 88.0, 'Seluruh slip gaji Agustus-September terbit tanpa koreksi.', 'Rekap_Payroll_Q3.xlsx', 90.0, 'Ketelitian tinggi dan kepatuhan regulasi PP 58/2023 terjaga.', 89.2, 'SANGAT_BAIK', 'PEG-001', 'EVALUATED', '2026-10-06 09:00:00'),
('KPI-2026Q3-005', 'PEG-005', '2026-Q3', 'Efisiensi lini produksi AMDK >= 93% & kelulusan audit BPOM', 100, 84.0, 'Audit BPOM lulus 100% dan downtime lini botol terkendali.', 'Audit_AMDK_Q3.pdf', 86.0, 'Kinerja unit AMDK stabil dengan koordinasi QC yang baik.', 85.2, 'BAIK', 'PEG-001', 'EVALUATED', '2026-10-06 10:30:00'),
('KPI-2026Q3-007', 'PEG-007', '2026-Q3', 'Uptime mesin packer Tuban >= 94% & kedisiplinan presensi', 100, 86.0, 'Perawatan rutin 18 unit mesin selesai tanpa bottleneck.', 'Log_Preventive_Q3.pdf', 88.0, 'Konsisten cepat merespons gangguan lapangan dan disiplin.', 87.2, 'SANGAT_BAIK', 'PEG-002', 'EVALUATED', '2026-10-04 14:00:00'),
('KPI-2026Q3-008', 'PEG-008', '2026-Q3', 'Kedisiplinan check-in geofence <= 50m & akurasi inspeksi harian', 100, 74.0, 'Terkendala kendala HP GPS saat shift malam di area dermaga.', 'Catatan_Kendala_Q3.pdf', 68.0, 'Frekuensi keterlambatan & anomali radius di atas batas; perlu pembinaan K3 & manajemen waktu.', 70.4, 'PERLU_PEMBINAAN', 'PEG-002', 'EVALUATED', '2026-10-04 15:10:00'),
('KPI-2026Q3-012', 'PEG-012', '2026-Q3', 'Tingkat reject kemasan galon < 1,5% & kelengkapan inspeksi lab', 100, 72.0, 'Peralihan vendor tutup galon baru menyebabkan kenaikan defect sementara.', 'Laporan_Defect_Q3.pdf', 69.0, 'Perlu pelatihan teknik kalibrasi Quality Control lanjutan.', 70.2, 'PERLU_PEMBINAAN', 'PEG-005', 'EVALUATED', '2026-10-05 16:00:00'),
('KPI-2026Q3-015', 'PEG-015', '2026-Q3', 'Kecepatan pengepakan & pencapaian target harian >= 90%', 100, 75.0, 'Masih adaptasi kecepatan mesin pengemas lini baru.', 'Rekap_Produksi_Q3.pdf', 72.0, 'Direkomendasikan mengikuti pelatihan standar SOP operasi mesin cepat.', 73.2, 'CUKUP', 'PEG-005', 'EVALUATED', '2026-10-05 16:30:00'),
-- Kuartal Q4 2026 Aktif (untuk demo langsung Self-Assessment UC-09 & Penilaian Atasan UC-11)
('KPI-2026Q4-007', 'PEG-007', '2026-Q4', 'Zero unplanned downtime Line 1-3 & kepatuhan GPS geofencing 100%', 100, NULL, '', '', NULL, '', NULL, 'BELUM_DINILAI', 'PEG-002', 'TARGET_SET', '2026-10-10 08:00:00'),
('KPI-2026Q4-008', 'PEG-008', '2026-Q4', 'Pemulihan kedisiplinan presensi <= 50m & sertifikasi K3 utilitas', 100, 78.0, 'Sudah mengganti perangkat GPS & mengikuti briefing kedisiplinan rutin.', 'Bukti_Kehadiran_OktDes.pdf', NULL, '', NULL, 'BELUM_DINILAI', 'PEG-002', 'SELF_ASSESSED', '2026-12-18 11:00:00'),
('KPI-2026Q4-010', 'PEG-010', '2026-Q4', 'Target efektivitas perbaikan mekanik preventif >= 92%', 100, NULL, '', '', NULL, '', NULL, 'BELUM_DINILAI', 'PEG-002', 'TARGET_SET', '2026-10-10 08:15:00'),
('KPI-2026Q4-012', 'PEG-012', '2026-Q4', 'Penurunan defect rate kemasan galon < 1,0% pada produksi puncak akhir tahun', 100, 82.0, 'Berhasil menurunkan reject ke 1,1% setelah kalibrasi ulang sensor.', 'Grafik_QC_AMDK_Q4.pdf', NULL, '', NULL, 'BELUM_DINILAI', 'PEG-005', 'SELF_ASSESSED', '2026-12-19 09:40:00');

-- 6. Rekomendasi Pelatihan Kompetensi Otomatis (Hasil Rule <<extend>> UC-12 untuk Skor KPI < 75)
INSERT INTO tbl_rekomendasi_pelatihan VALUES
('TRN-2026-001', 'KPI-2026Q3-008', 'PEG-008', 'Disiplin Kerja, K3 Industri & Pemanfaatan Aplikasi Presensi Lapangan', 'Pusdiklat Semen Indonesia Group', 'TINGGI', 'Otomatis <<extend>> UC-12: Skor KPI 2026-Q3 (70.4) di bawah ambang batas standar 75.0', 'SCHEDULED', '2026-10-05 09:00:00'),
('TRN-2026-002', 'KPI-2026Q3-012', 'PEG-012', 'Kalibrasi Quality Control & Statistical Process Control (SPC) AMDK', 'Balai Besar Industri Agro / Internal QC', 'TINGGI', 'Otomatis <<extend>> UC-12: Skor KPI 2026-Q3 (70.2) di bawah ambang batas standar 75.0', 'RECOMMENDED', '2026-10-06 08:30:00'),
('TRN-2026-003', 'KPI-2026Q3-015', 'PEG-015', 'Standardisasi SOP Operasi Mesin Pengemasan & Lean Manufacturing', 'Training Center PT. Swabina Gatra', 'SEDANG', 'Otomatis <<extend>> UC-12: Skor KPI 2026-Q3 (73.2) di bawah ambang batas standar 75.0', 'RECOMMENDED', '2026-10-06 09:00:00');
