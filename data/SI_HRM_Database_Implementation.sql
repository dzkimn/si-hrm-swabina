-- =================================================================================
-- TUGAS KELOMPOK / TUGAS BESAR REKAYASA SISTEM INFORMASI (CDK3FAB3 / CSI3D3)
-- IMPLEMENTASI BASIS DATA RELASIONAL 3NF (DDL, DML 3 BULAN, & ANALYTICAL QUERIES)
-- Studi Kasus : Sistem Informasi Manajemen Sumber Daya Manusia (SI-HRM)
--               PT. Swabina Gatra (Anak Perusahaan Semen Indonesia Group)
-- Penyusun    : Muhammad Dzaki (NIM: 103052430017 | Kelas: DS-48-02)
-- =================================================================================

-- =================================================================================
-- BAGIAN 2: PEMBUATAN BASIS DATA DAN SKEMA TABEL (DDL - DATA DEFINITION LANGUAGE)
-- =================================================================================

CREATE DATABASE db_sihrm_swabina;
-- Jika menggunakan MySQL / MariaDB:
-- USE db_sihrm_swabina;

-- Pembersihan tabel jika sudah ada sebelumnya (Urutan Child -> Parent)
DROP TABLE IF EXISTS tbl_audit_log;
DROP TABLE IF EXISTS tbl_komponen_gaji;
DROP TABLE IF EXISTS tbl_slip_gaji;
DROP TABLE IF EXISTS tbl_presensi;
DROP TABLE IF EXISTS tbl_dokumen_lampiran;
DROP TABLE IF EXISTS tbl_approval_history;
DROP TABLE IF EXISTS tbl_pengajuan_cuti;
DROP TABLE IF EXISTS tbl_kuota_cuti;
DROP TABLE IF EXISTS tbl_pegawai;
DROP TABLE IF EXISTS tbl_jabatan;
DROP TABLE IF EXISTS tbl_departemen;

-- 1. Tabel Master Departemen
CREATE TABLE tbl_departemen (
    id_departemen VARCHAR(15) NOT NULL,
    kode_departemen VARCHAR(10) NOT NULL UNIQUE,
    nama_departemen VARCHAR(100) NOT NULL,
    lokasi_kantor VARCHAR(100) NOT NULL,
    anggaran_tahunan DECIMAL(15,2) NOT NULL DEFAULT 0.00,
    PRIMARY KEY (id_departemen)
);

-- 2. Tabel Master Jabatan
CREATE TABLE tbl_jabatan (
    id_jabatan VARCHAR(15) NOT NULL,
    id_departemen VARCHAR(15) NOT NULL,
    kode_jabatan VARCHAR(15) NOT NULL UNIQUE,
    nama_jabatan VARCHAR(100) NOT NULL,
    level_eselon INT NOT NULL CHECK (level_eselon BETWEEN 1 AND 5),
    gaji_pokok_standar DECIMAL(12,2) NOT NULL,
    tunjangan_jabatan DECIMAL(12,2) NOT NULL DEFAULT 0.00,
    PRIMARY KEY (id_jabatan),
    CONSTRAINT fk_jabatan_dept FOREIGN KEY (id_departemen)
        REFERENCES tbl_departemen(id_departemen) ON UPDATE CASCADE ON DELETE RESTRICT
);

-- 3. Tabel Master Pegawai (Self-Referencing Foreign Key untuk Atasan Langsung)
CREATE TABLE tbl_pegawai (
    id_pegawai VARCHAR(15) NOT NULL,
    nip VARCHAR(20) NOT NULL UNIQUE,
    nama_lengkap VARCHAR(150) NOT NULL,
    email_perusahaan VARCHAR(100) NOT NULL UNIQUE,
    no_telepon VARCHAR(20) NOT NULL,
    id_jabatan VARCHAR(15) NOT NULL,
    id_atasan_langsung VARCHAR(15) NULL,
    tgl_mulai_kerja DATE NOT NULL,
    status_karyawan VARCHAR(20) NOT NULL CHECK (status_karyawan IN ('TETAP', 'KONTRAK')),
    status_ptkp VARCHAR(10) NOT NULL DEFAULT 'TK/0',
    gaji_pokok DECIMAL(12,2) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    PRIMARY KEY (id_pegawai),
    CONSTRAINT fk_pegawai_jabatan FOREIGN KEY (id_jabatan)
        REFERENCES tbl_jabatan(id_jabatan) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_pegawai_atasan FOREIGN KEY (id_atasan_langsung)
        REFERENCES tbl_pegawai(id_pegawai) ON UPDATE CASCADE ON DELETE SET NULL
);

-- 4. Tabel Kuota Cuti Tahunan Pegawai
CREATE TABLE tbl_kuota_cuti (
    id_kuota VARCHAR(15) NOT NULL,
    id_pegawai VARCHAR(15) NOT NULL,
    tahun_periode INT NOT NULL,
    total_hak_tahunan INT NOT NULL DEFAULT 12,
    kuota_terpakai INT NOT NULL DEFAULT 0,
    sisa_kuota INT NOT NULL DEFAULT 12,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id_kuota),
    CONSTRAINT uk_kuota_pegawai_tahun UNIQUE (id_pegawai, tahun_periode),
    CONSTRAINT fk_kuota_pegawai FOREIGN KEY (id_pegawai)
        REFERENCES tbl_pegawai(id_pegawai) ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT chk_sisa_kuota CHECK (sisa_kuota >= 0)
);

-- 5. Tabel Transaksi Pengajuan Cuti & Izin (Order/Transaksi Utama ESS)
CREATE TABLE tbl_pengajuan_cuti (
    id_pengajuan VARCHAR(20) NOT NULL,
    nomor_registrasi VARCHAR(30) NOT NULL UNIQUE,
    id_pegawai VARCHAR(15) NOT NULL,
    jenis_cuti VARCHAR(25) NOT NULL CHECK (jenis_cuti IN ('TAHUNAN', 'SAKIT', 'KHUSUS', 'MELAHIRKAN')),
    tgl_pengajuan DATE NOT NULL,
    tgl_mulai DATE NOT NULL,
    tgl_selesai DATE NOT NULL,
    total_hari_kerja INT NOT NULL CHECK (total_hari_kerja > 0),
    alasan_cuti VARCHAR(255) NOT NULL,
    status_pengajuan VARCHAR(25) NOT NULL CHECK (status_pengajuan IN ('DRAFT', 'PENDING_APPROVAL', 'APPROVED', 'REJECTED', 'CANCELLED')),
    id_approver VARCHAR(15) NOT NULL,
    PRIMARY KEY (id_pengajuan),
    CONSTRAINT fk_cuti_pegawai FOREIGN KEY (id_pegawai)
        REFERENCES tbl_pegawai(id_pegawai) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_cuti_approver FOREIGN KEY (id_approver)
        REFERENCES tbl_pegawai(id_pegawai) ON UPDATE CASCADE ON DELETE RESTRICT
);

-- 6. Tabel Transaksi Riwayat Persetujuan (Approval History)
CREATE TABLE tbl_approval_history (
    id_approval VARCHAR(20) NOT NULL,
    id_pengajuan VARCHAR(20) NOT NULL,
    id_approver VARCHAR(15) NOT NULL,
    level_hierarki INT NOT NULL DEFAULT 1,
    status_keputusan VARCHAR(20) NOT NULL CHECK (status_keputusan IN ('PENDING', 'APPROVED', 'REJECTED')),
    catatan_approver VARCHAR(255) NOT NULL,
    waktu_keputusan TIMESTAMP NOT NULL,
    PRIMARY KEY (id_approval),
    CONSTRAINT fk_appr_pengajuan FOREIGN KEY (id_pengajuan)
        REFERENCES tbl_pengajuan_cuti(id_pengajuan) ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_appr_pejabat FOREIGN KEY (id_approver)
        REFERENCES tbl_pegawai(id_pegawai) ON UPDATE CASCADE ON DELETE RESTRICT
);

-- 7. Tabel Dokumen Lampiran Medis / Surat Bukti (S3 Object Metadata)
CREATE TABLE tbl_dokumen_lampiran (
    id_lampiran VARCHAR(20) NOT NULL,
    id_pengajuan VARCHAR(20) NOT NULL,
    nama_file VARCHAR(150) NOT NULL,
    tipe_mime VARCHAR(50) NOT NULL,
    ukuran_kb INT NOT NULL CHECK (ukuran_kb <= 5120),
    storage_url VARCHAR(255) NOT NULL,
    uploaded_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id_lampiran),
    CONSTRAINT fk_lampiran_cuti FOREIGN KEY (id_pengajuan)
        REFERENCES tbl_pengajuan_cuti(id_pengajuan) ON UPDATE CASCADE ON DELETE CASCADE
);

-- 8. Tabel Transaksi Presensi Harian & Lembur (Mobile GPS & Biometrik)
CREATE TABLE tbl_presensi (
    id_presensi VARCHAR(20) NOT NULL,
    id_pegawai VARCHAR(15) NOT NULL,
    tgl_presensi DATE NOT NULL,
    jam_masuk TIME NOT NULL,
    jam_pulang TIME NOT NULL,
    metode_presensi VARCHAR(20) NOT NULL CHECK (metode_presensi IN ('MOBILE_GPS', 'BIOMETRIK_FINGER', 'BIOMETRIK_FACE')),
    latitude DECIMAL(9,6) NOT NULL,
    longitude DECIMAL(9,6) NOT NULL,
    jarak_radius_meter DECIMAL(6,2) NOT NULL,
    jam_lembur DECIMAL(4,2) NOT NULL DEFAULT 0.00,
    status_kehadiran VARCHAR(25) NOT NULL CHECK (status_kehadiran IN ('TEPAT_WAKTU', 'TERLAMBAT', 'LEMBUR_SAH', 'CUTI_RESMI')),
    PRIMARY KEY (id_presensi),
    CONSTRAINT uk_presensi_harian UNIQUE (id_pegawai, tgl_presensi),
    CONSTRAINT fk_presensi_pegawai FOREIGN KEY (id_pegawai)
        REFERENCES tbl_pegawai(id_pegawai) ON UPDATE CASCADE ON DELETE RESTRICT
);

-- 9. Tabel Transaksi Slip Gaji Bulanan (Payroll)
CREATE TABLE tbl_slip_gaji (
    id_slip VARCHAR(20) NOT NULL,
    nomor_slip VARCHAR(30) NOT NULL UNIQUE,
    id_pegawai VARCHAR(15) NOT NULL,
    periode_bulan VARCHAR(7) NOT NULL, -- Format: YYYY-MM (2026-08, 2026-09, 2026-10)
    tgl_pencairan DATE NOT NULL,
    total_hadir INT NOT NULL,
    total_jam_lembur DECIMAL(5,2) NOT NULL DEFAULT 0.00,
    gaji_pokok DECIMAL(12,2) NOT NULL,
    tunjangan_tetap DECIMAL(12,2) NOT NULL,
    upah_lembur DECIMAL(12,2) NOT NULL DEFAULT 0.00,
    gaji_bruto DECIMAL(12,2) NOT NULL,
    potongan_bpjs DECIMAL(12,2) NOT NULL,
    potongan_pph21_ter DECIMAL(12,2) NOT NULL,
    gaji_bersih DECIMAL(12,2) NOT NULL,
    status_transfer VARCHAR(20) NOT NULL CHECK (status_transfer IN ('PAID', 'PENDING_BANK', 'HOLD')),
    PRIMARY KEY (id_slip),
    CONSTRAINT uk_slip_periode UNIQUE (id_pegawai, periode_bulan),
    CONSTRAINT fk_slip_pegawai FOREIGN KEY (id_pegawai)
        REFERENCES tbl_pegawai(id_pegawai) ON UPDATE CASCADE ON DELETE RESTRICT
);

-- 10. Tabel Rincian Komponen Gaji (Composition dari Slip Gaji)
CREATE TABLE tbl_komponen_gaji (
    id_komponen VARCHAR(20) NOT NULL,
    id_slip VARCHAR(20) NOT NULL,
    kode_komponen VARCHAR(20) NOT NULL,
    nama_komponen VARCHAR(100) NOT NULL,
    jenis_komponen VARCHAR(15) NOT NULL CHECK (jenis_komponen IN ('PENERIMAAN', 'POTONGAN')),
    nominal DECIMAL(12,2) NOT NULL,
    PRIMARY KEY (id_komponen),
    CONSTRAINT fk_komponen_slip FOREIGN KEY (id_slip)
        REFERENCES tbl_slip_gaji(id_slip) ON UPDATE CASCADE ON DELETE CASCADE
);

-- 11. Tabel Audit Log Keamanan Sistem
CREATE TABLE tbl_audit_log (
    id_log INT NOT NULL,
    id_pegawai VARCHAR(15) NOT NULL,
    modul_sistem VARCHAR(30) NOT NULL,
    aksi_aktivitas VARCHAR(50) NOT NULL,
    ip_address VARCHAR(45) NOT NULL,
    keterangan_audit VARCHAR(255) NOT NULL,
    waktu_log TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id_log),
    CONSTRAINT fk_audit_pegawai FOREIGN KEY (id_pegawai)
        REFERENCES tbl_pegawai(id_pegawai) ON UPDATE CASCADE ON DELETE RESTRICT
);

-- =================================================================================
-- BAGIAN 3: PENGISIAN DATA MASTER & TRANSAKSI SELAMA 3 BULAN (DML - INSERT INTO)
-- Periode Transaksi: Agustus 2026, September 2026, dan Oktober 2026
-- =================================================================================

-- 3.1 INSERT DATA MASTER DEPARTEMEN (5 Departemen)
INSERT INTO tbl_departemen (id_departemen, kode_departemen, nama_departemen, lokasi_kantor, anggaran_tahunan) VALUES
('DEPT-01', 'SDM-GA', 'Divisi Sumber Daya Manusia & Umum', 'Kantor Pusat Gresik', 1850000000.00),
('DEPT-02', 'OPS-TBN', 'Divisi Operasional Alih Daya Pabrik', 'Pabrik SIG Tuban', 4200000000.00),
('DEPT-03', 'AMDK-SWA', 'Divisi Produksi Air Minum SWA', 'Pabrik AMDK Gresik', 2750000000.00),
('DEPT-04', 'FIN-ACC', 'Divisi Keuangan & Akuntansi', 'Kantor Pusat Gresik', 1500000000.00),
('DEPT-05', 'IT-DIG', 'Divisi Teknologi Informasi & Sistem', 'Kantor Pusat Gresik', 2100000000.00);

-- 3.2 INSERT DATA MASTER JABATAN (8 Jabatan)
INSERT INTO tbl_jabatan (id_jabatan, id_departemen, kode_jabatan, nama_jabatan, level_eselon, gaji_pokok_standar, tunjangan_jabatan) VALUES
('JAB-01', 'DEPT-01', 'MGR-SDM', 'Manajer SDM & Umum', 2, 14500000.00, 3500000.00),
('JAB-02', 'DEPT-02', 'MGR-OPS', 'Manajer Operasional Lapangan', 2, 14000000.00, 3250000.00),
('JAB-03', 'DEPT-05', 'MGR-IT', 'Manajer TI & Rekayasa Sistem', 2, 15000000.00, 3750000.00),
('JAB-04', 'DEPT-01', 'SPV-HRD', 'Supervisor Administrasi Payroll & HRIS', 3, 9500000.00, 1800000.00),
('JAB-05', 'DEPT-02', 'SPV-OPS', 'Supervisor Pengawas Alih Daya Tuban', 3, 9200000.00, 1750000.00),
('JAB-06', 'DEPT-03', 'STF-AMDK', 'Teknisi Quality Control AMDK SWA', 4, 6500000.00, 950000.00),
('JAB-07', 'DEPT-04', 'STF-FIN', 'Staf Akuntansi & Pajak PPh 21', 4, 7200000.00, 1100000.00),
('JAB-08', 'DEPT-02', 'OPR-OUT', 'Personel Operasional & Keamanan Pabrik', 5, 5400000.00, 750000.00);

-- 3.3 INSERT DATA MASTER PEGAWAI (15 Pegawai: 3 Manajer, 2 Supervisor, 10 Staf/Operasional)
INSERT INTO tbl_pegawai (id_pegawai, nip, nama_lengkap, email_perusahaan, no_telepon, id_jabatan, id_atasan_langsung, tgl_mulai_kerja, status_karyawan, status_ptkp, gaji_pokok, is_active) VALUES
('PEG-001', '198801001', 'Ir. Hendra Wijaya, M.M.', 'hendra.wijaya@swabinagatra.co.id', '081231000001', 'JAB-01', NULL, '2016-03-01', 'TETAP', 'K/2', 14500000.00, TRUE),
('PEG-002', '198904002', 'Bambang Suryono, S.T.', 'bambang.suryono@swabinagatra.co.id', '081231000002', 'JAB-02', 'PEG-001', '2017-06-15', 'TETAP', 'K/1', 14000000.00, TRUE),
('PEG-003', '199108003', 'Muhammad Dzaki, S.Si.D.', 'muhammad.dzaki@swabinagatra.co.id', '081231000003', 'JAB-03', 'PEG-001', '2019-01-10', 'TETAP', 'TK/0', 15000000.00, TRUE),
('PEG-004', '199402004', 'Rina Kartikasari, S.Psi.', 'rina.kartika@swabinagatra.co.id', '081231000004', 'JAB-04', 'PEG-001', '2020-02-01', 'TETAP', 'K/0', 9500000.00, TRUE),
('PEG-005', '199311005', 'Agus Pratama, S.T.', 'agus.pratama@swabinagatra.co.id', '081231000005', 'JAB-05', 'PEG-002', '2020-07-01', 'TETAP', 'K/1', 9200000.00, TRUE),
('PEG-006', '199705006', 'Siti Nurhaliza, S.Ak.', 'siti.nurhaliza@swabinagatra.co.id', '081231000006', 'JAB-07', 'PEG-001', '2021-04-12', 'TETAP', 'TK/0', 7200000.00, TRUE),
('PEG-007', '199809007', 'Dimas Wahyu Saputra, A.Md.', 'dimas.wahyu@swabinagatra.co.id', '081231000007', 'JAB-06', 'PEG-002', '2022-01-03', 'TETAP', 'TK/0', 6500000.00, TRUE),
('PEG-008', '199912008', 'Putri Ayu Lestari, S.TP.', 'putri.ayu@swabinagatra.co.id', '081231000008', 'JAB-06', 'PEG-002', '2022-08-15', 'KONTRAK', 'TK/0', 6500000.00, TRUE),
('PEG-009', '200003009', 'Fajar Ramadhan', 'fajar.ramadhan@swabinagatra.co.id', '081231000009', 'JAB-08', 'PEG-005', '2023-01-10', 'KONTRAK', 'K/0', 5400000.00, TRUE),
('PEG-010', '200007010', 'Rizky Aditya Pratama', 'rizky.aditya@swabinagatra.co.id', '081231000010', 'JAB-08', 'PEG-005', '2023-03-01', 'KONTRAK', 'TK/0', 5400000.00, TRUE),
('PEG-011', '200101011', 'Dewi Sartika Putri, S.E.', 'dewi.sartika@swabinagatra.co.id', '081231000011', 'JAB-07', 'PEG-004', '2023-06-01', 'KONTRAK', 'TK/0', 7200000.00, TRUE),
('PEG-012', '200105012', 'Bagus Setiawan', 'bagus.setiawan@swabinagatra.co.id', '081231000012', 'JAB-08', 'PEG-005', '2023-09-01', 'KONTRAK', 'K/1', 5400000.00, TRUE),
('PEG-013', '200110013', 'Nadia Maharani, S.Kom.', 'nadia.maharani@swabinagatra.co.id', '081231000013', 'JAB-04', 'PEG-003', '2024-01-15', 'TETAP', 'TK/0', 9500000.00, TRUE),
('PEG-014', '200202014', 'Eko Prasetyo', 'eko.prasetyo@swabinagatra.co.id', '081231000014', 'JAB-08', 'PEG-005', '2024-04-01', 'KONTRAK', 'TK/0', 5400000.00, TRUE),
('PEG-015', '200206015', 'Lukman Hakim', 'lukman.hakim@swabinagatra.co.id', '081231000015', 'JAB-08', 'PEG-005', '2024-06-01', 'KONTRAK', 'K/2', 5400000.00, TRUE);

-- 3.4 INSERT DATA KUOTA CUTI TAHUN PERIODE 2026 (15 Baris)
INSERT INTO tbl_kuota_cuti (id_kuota, id_pegawai, tahun_periode, total_hak_tahunan, kuota_terpakai, sisa_kuota) VALUES
('KC-2026-001', 'PEG-001', 2026, 12, 3, 9),
('KC-2026-002', 'PEG-002', 2026, 12, 4, 8),
('KC-2026-003', 'PEG-003', 2026, 12, 2, 10),
('KC-2026-004', 'PEG-004', 2026, 12, 5, 7),
('KC-2026-005', 'PEG-005', 2026, 12, 3, 9),
('KC-2026-006', 'PEG-006', 2026, 12, 6, 6),
('KC-2026-007', 'PEG-007', 2026, 12, 4, 8),
('KC-2026-008', 'PEG-008', 2026, 12, 5, 7),
('KC-2026-009', 'PEG-009', 2026, 12, 7, 5),
('KC-2026-010', 'PEG-010', 2026, 12, 4, 8),
('KC-2026-011', 'PEG-011', 2026, 12, 3, 9),
('KC-2026-012', 'PEG-012', 2026, 12, 6, 6),
('KC-2026-013', 'PEG-013', 2026, 12, 2, 10),
('KC-2026-014', 'PEG-014', 2026, 12, 5, 7),
('KC-2026-015', 'PEG-015', 2026, 12, 4, 8);

-- =================================================================================
-- 3.5 INSERT DATA TRANSAKSI PENGAJUAN CUTI & IZIN SELAMA 3 BULAN (36 DATA TRANSAKSI)
--     Bulan 1: Agustus 2026 (CUTI-001 s.d. CUTI-012)
--     Bulan 2: September 2026 (CUTI-013 s.d. CUTI-024)
--     Bulan 3: Oktober 2026 (CUTI-025 s.d. CUTI-036)
-- =================================================================================
INSERT INTO tbl_pengajuan_cuti (id_pengajuan, nomor_registrasi, id_pegawai, jenis_cuti, tgl_pengajuan, tgl_mulai, tgl_selesai, total_hari_kerja, alasan_cuti, status_pengajuan, id_approver) VALUES
-- BULAN AGUSTUS 2026 (12 Transaksi)
('CUTI-2026-001', 'REG/CUTI/2026/08/001', 'PEG-004', 'TAHUNAN', '2026-08-01', '2026-08-05', '2026-08-07', 3, 'Keperluan acara keluarga inti di Surabaya', 'APPROVED', 'PEG-001'),
('CUTI-2026-002', 'REG/CUTI/2026/08/002', 'PEG-006', 'SAKIT',   '2026-08-03', '2026-08-03', '2026-08-04', 2, 'Demam tinggi dan observasi medis di RS Semen Gresik', 'APPROVED', 'PEG-001'),
('CUTI-2026-003', 'REG/CUTI/2026/08/003', 'PEG-007', 'TAHUNAN', '2026-08-04', '2026-08-10', '2026-08-11', 2, 'Mengurus perpanjangan dokumen administrasi kependudukan', 'APPROVED', 'PEG-002'),
('CUTI-2026-004', 'REG/CUTI/2026/08/004', 'PEG-009', 'TAHUNAN', '2026-08-06', '2026-08-12', '2026-08-14', 3, 'Mudik peringatan hari keluarga di Lamongan', 'APPROVED', 'PEG-005'),
('CUTI-2026-005', 'REG/CUTI/2026/08/005', 'PEG-010', 'TAHUNAN', '2026-08-07', '2026-08-13', '2026-08-14', 2, 'Permohonan liburan akhir pekan bersama keluarga', 'REJECTED', 'PEG-005'),
('CUTI-2026-006', 'REG/CUTI/2026/08/006', 'PEG-008', 'KHUSUS',  '2026-08-10', '2026-08-18', '2026-08-19', 2, 'Cuti khusus pernikahan saudara kandung', 'APPROVED', 'PEG-002'),
('CUTI-2026-007', 'REG/CUTI/2026/08/007', 'PEG-012', 'SAKIT',   '2026-08-14', '2026-08-14', '2026-08-16', 2, 'Istirahat medis pasca tindakan pencabutan gigi impaksi', 'APPROVED', 'PEG-005'),
('CUTI-2026-008', 'REG/CUTI/2026/08/008', 'PEG-011', 'TAHUNAN', '2026-08-15', '2026-08-20', '2026-08-21', 2, 'Mendampingi orang tua pemeriksaan kesehatan rutin', 'APPROVED', 'PEG-004'),
('CUTI-2026-009', 'REG/CUTI/2026/08/009', 'PEG-014', 'TAHUNAN', '2026-08-18', '2026-08-24', '2026-08-26', 3, 'Menghadiri wisuda adik kandung di Malang', 'APPROVED', 'PEG-005'),
('CUTI-2026-010', 'REG/CUTI/2026/08/010', 'PEG-003', 'TAHUNAN', '2026-08-20', '2026-08-27', '2026-08-28', 2, 'Keperluan pribadi dan penyegaran pasca rilis sistem', 'APPROVED', 'PEG-001'),
('CUTI-2026-011', 'REG/CUTI/2026/08/011', 'PEG-015', 'TAHUNAN', '2026-08-21', '2026-08-27', '2026-08-28', 2, 'Permohonan cuti bersamaan jadwal audit pabrik', 'REJECTED', 'PEG-005'),
('CUTI-2026-012', 'REG/CUTI/2026/08/012', 'PEG-005', 'TAHUNAN', '2026-08-22', '2026-08-31', '2026-09-02', 3, 'Liburan keluarga tahunan ke Yogyakarta', 'APPROVED', 'PEG-002'),

-- BULAN SEPTEMBER 2026 (12 Transaksi)
('CUTI-2026-013', 'REG/CUTI/2026/09/001', 'PEG-002', 'TAHUNAN', '2026-09-01', '2026-09-07', '2026-09-10', 4, 'Perjalanan keluarga dan ibadah ke luar kota', 'APPROVED', 'PEG-001'),
('CUTI-2026-014', 'REG/CUTI/2026/09/002', 'PEG-009', 'SAKIT',   '2026-09-03', '2026-09-03', '2026-09-04', 2, 'Gejala tifus dan rawat jalan sesuai surat dokter klinik', 'APPROVED', 'PEG-005'),
('CUTI-2026-015', 'REG/CUTI/2026/09/003', 'PEG-010', 'TAHUNAN', '2026-09-04', '2026-09-09', '2026-09-11', 3, 'Urusan keluarga di Bojonegoro setelah jadwal shift aman', 'APPROVED', 'PEG-005'),
('CUTI-2026-016', 'REG/CUTI/2026/09/004', 'PEG-013', 'TAHUNAN', '2026-09-07', '2026-09-14', '2026-09-15', 2, 'Menghadiri seminar teknologi dan urusan keluarga', 'APPROVED', 'PEG-003'),
('CUTI-2026-017', 'REG/CUTI/2026/09/005', 'PEG-006', 'TAHUNAN', '2026-09-08', '2026-09-16', '2026-09-18', 3, 'Cuti tahunan terjadwal pasca pelaporan pajak bulanan', 'APPROVED', 'PEG-001'),
('CUTI-2026-018', 'REG/CUTI/2026/09/006', 'PEG-012', 'TAHUNAN', '2026-09-10', '2026-09-17', '2026-09-18', 2, 'Renovasi atap rumah tinggal di Tuban', 'APPROVED', 'PEG-005'),
('CUTI-2026-019', 'REG/CUTI/2026/09/007', 'PEG-008', 'SAKIT',   '2026-09-14', '2026-09-14', '2026-09-16', 3, 'Infeksi saluran pernapasan akut dengan surat dokter RS', 'APPROVED', 'PEG-002'),
('CUTI-2026-020', 'REG/CUTI/2026/09/008', 'PEG-014', 'TAHUNAN', '2026-09-15', '2026-09-21', '2026-09-22', 2, 'Pengajuan cuti mendadak tanpa pengganti shift', 'REJECTED', 'PEG-005'),
('CUTI-2026-021', 'REG/CUTI/2026/09/009', 'PEG-015', 'KHUSUS',  '2026-09-17', '2026-09-23', '2026-09-24', 2, 'Cuti khusus khitanan anak pertama sesuai PKB perusahaan', 'APPROVED', 'PEG-005'),
('CUTI-2026-022', 'REG/CUTI/2026/09/010', 'PEG-001', 'TAHUNAN', '2026-09-18', '2026-09-24', '2026-09-26', 3, 'Cuti tahunan manajemen semester ganjil', 'APPROVED', 'PEG-001'),
('CUTI-2026-023', 'REG/CUTI/2026/09/011', 'PEG-007', 'TAHUNAN', '2026-09-21', '2026-09-28', '2026-09-29', 2, 'Keperluan pengurusan STNK dan pajak kendaraan bermotor', 'APPROVED', 'PEG-002'),
('CUTI-2026-024', 'REG/CUTI/2026/09/012', 'PEG-004', 'TAHUNAN', '2026-09-22', '2026-09-29', '2026-09-30', 2, 'Mendampingi anak lomba akademik tingkat provinsi', 'APPROVED', 'PEG-001'),

-- BULAN OKTOBER 2026 (12 Transaksi)
('CUTI-2026-025', 'REG/CUTI/2026/10/001', 'PEG-009', 'TAHUNAN', '2026-10-01', '2026-10-06', '2026-10-07', 2, 'Keperluan keluarga di kampung halaman', 'APPROVED', 'PEG-005'),
('CUTI-2026-026', 'REG/CUTI/2026/10/002', 'PEG-011', 'SAKIT',   '2026-10-05', '2026-10-05', '2026-10-05', 1, 'Migrain akut dan pemeriksaan klinik perusahaan', 'APPROVED', 'PEG-004'),
('CUTI-2026-027', 'REG/CUTI/2026/10/003', 'PEG-012', 'TAHUNAN', '2026-10-06', '2026-10-12', '2026-10-13', 2, 'Menghadiri acara pernikahan kerabat di Semarang', 'APPROVED', 'PEG-005'),
('CUTI-2026-028', 'REG/CUTI/2026/10/004', 'PEG-010', 'SAKIT',   '2026-10-08', '2026-10-08', '2026-10-09', 2, 'Cedera engkel ringan dan istirahat medis 2 hari', 'APPROVED', 'PEG-005'),
('CUTI-2026-029', 'REG/CUTI/2026/10/005', 'PEG-014', 'TAHUNAN', '2026-10-10', '2026-10-15', '2026-10-16', 2, 'Keperluan pengurusan sertifikat tanah keluarga', 'APPROVED', 'PEG-005'),
('CUTI-2026-030', 'REG/CUTI/2026/10/006', 'PEG-015', 'TAHUNAN', '2026-10-12', '2026-10-19', '2026-10-20', 2, 'Cuti tahunan setelah penjadwalan ulang shift disetujui', 'APPROVED', 'PEG-005'),
('CUTI-2026-031', 'REG/CUTI/2026/10/007', 'PEG-006', 'TAHUNAN', '2026-10-14', '2026-10-26', '2026-10-28', 3, 'Permohonan cuti di minggu penutupan buku akuntansi', 'REJECTED', 'PEG-001'),
('CUTI-2026-032', 'REG/CUTI/2026/10/008', 'PEG-008', 'TAHUNAN', '2026-10-16', '2026-10-22', '2026-10-23', 2, 'Dibatalkan sendiri oleh pemohon karena jadwal rapat berubah', 'CANCELLED', 'PEG-002'),
('CUTI-2026-033', 'REG/CUTI/2026/10/009', 'PEG-003', 'TAHUNAN', '2026-10-20', '2026-11-02', '2026-11-04', 3, 'Rencana cuti tahunan awal bulan November 2026', 'PENDING_APPROVAL', 'PEG-001'),
('CUTI-2026-034', 'REG/CUTI/2026/10/010', 'PEG-007', 'SAKIT',   '2026-10-22', '2026-10-22', '2026-10-23', 2, 'Observasi kesehatan lambung di RS Petrokimia Gresik', 'PENDING_APPROVAL', 'PEG-002'),
('CUTI-2026-035', 'REG/CUTI/2026/10/011', 'PEG-013', 'TAHUNAN', '2026-10-25', '2026-11-05', '2026-11-06', 2, 'Keperluan keluarga di Bandung', 'PENDING_APPROVAL', 'PEG-003'),
('CUTI-2026-036', 'REG/CUTI/2026/10/012', 'PEG-005', 'KHUSUS',  '2026-10-27', '2026-11-09', '2026-11-10', 2, 'Cuti khusus mendampingi istri melahirkan', 'PENDING_APPROVAL', 'PEG-002');

-- =================================================================================
-- 3.6 INSERT DATA RIWAYAT PERSETUJUAN (APPROVAL HISTORY - 36 DATA TRANSAKSI)
-- =================================================================================
INSERT INTO tbl_approval_history (id_approval, id_pengajuan, id_approver, level_hierarki, status_keputusan, catatan_approver, waktu_keputusan) VALUES
('APPR-2026-001', 'CUTI-2026-001', 'PEG-001', 1, 'APPROVED', 'Disetujui, tugas administrasi HR didelegasikan ke Nadia', '2026-08-02 09:15:00'),
('APPR-2026-002', 'CUTI-2026-002', 'PEG-001', 1, 'APPROVED', 'Surat keterangan dokter RS Semen Gresik valid dan terverifikasi', '2026-08-03 10:30:00'),
('APPR-2026-003', 'CUTI-2026-003', 'PEG-002', 1, 'APPROVED', 'Disetujui, jadwal shift QC AMDK telah diatur', '2026-08-05 14:20:00'),
('APPR-2026-004', 'CUTI-2026-004', 'PEG-005', 1, 'APPROVED', 'Kuota personel pos keamanan Tuban mencukupi, disetujui', '2026-08-07 08:45:00'),
('APPR-2026-005', 'CUTI-2026-005', 'PEG-005', 1, 'REJECTED', 'Ditolak karena Fajar sudah mengambil cuti di tanggal yang sama', '2026-08-08 11:10:00'),
('APPR-2026-006', 'CUTI-2026-006', 'PEG-002', 1, 'APPROVED', 'Disetujui sesuai hak cuti khusus karyawan', '2026-08-11 13:05:00'),
('APPR-2026-007', 'CUTI-2026-007', 'PEG-005', 1, 'APPROVED', 'Surat dokter gigi terlampir di S3, disetujui', '2026-08-14 09:00:00'),
('APPR-2026-008', 'CUTI-2026-008', 'PEG-004', 1, 'APPROVED', 'Disetujui, pekerjaan pajak harian telah diselesaikan', '2026-08-16 15:40:00'),
('APPR-2026-009', 'CUTI-2026-009', 'PEG-005', 1, 'APPROVED', 'Disetujui, backup personel oleh Lukman Hakim', '2026-08-19 10:00:00'),
('APPR-2026-010', 'CUTI-2026-010', 'PEG-001', 1, 'APPROVED', 'Disetujui, deployment sistem telah stabil', '2026-08-21 16:00:00'),
('APPR-2026-011', 'CUTI-2026-011', 'PEG-005', 1, 'REJECTED', 'Ditolak karena ada jadwal inspeksi K3 pabrik SIG Tuban', '2026-08-22 09:30:00'),
('APPR-2026-012', 'CUTI-2026-012', 'PEG-002', 1, 'APPROVED', 'Disetujui, pengawasan lapangan dihandel langsung Manajer Ops', '2026-08-24 11:25:00'),
('APPR-2026-013', 'CUTI-2026-013', 'PEG-001', 1, 'APPROVED', 'Disetujui, koordinasi pabrik didelegasikan ke Supervisor Agus', '2026-09-02 10:15:00'),
('APPR-2026-014', 'CUTI-2026-014', 'PEG-005', 1, 'APPROVED', 'Surat keterangan medis klinik valid, semoga lekas sembuh', '2026-09-03 11:00:00'),
('APPR-2026-015', 'CUTI-2026-015', 'PEG-005', 1, 'APPROVED', 'Disetujui sebagai pengganti pengajuan bulan Agustus', '2026-09-05 09:50:00'),
('APPR-2026-016', 'CUTI-2026-016', 'PEG-003', 1, 'APPROVED', 'Disetujui, tiket bantuan TI telah bersih', '2026-09-08 14:15:00'),
('APPR-2026-017', 'CUTI-2026-017', 'PEG-001', 1, 'APPROVED', 'Disetujui setelah pelaporan SPT Masa PPh 21 tuntas', '2026-09-09 16:30:00'),
('APPR-2026-018', 'CUTI-2026-018', 'PEG-005', 1, 'APPROVED', 'Disetujui, kuota personel shift pagi aman', '2026-09-11 08:20:00'),
('APPR-2026-019', 'CUTI-2026-019', 'PEG-002', 1, 'APPROVED', 'Surat dokter RS terverifikasi, disetujui 3 hari', '2026-09-14 10:45:00'),
('APPR-2026-020', 'CUTI-2026-020', 'PEG-005', 1, 'REJECTED', 'Ditolak karena pengajuan kurang dari H-3 dan kuota shift penuh', '2026-09-16 13:10:00'),
('APPR-2026-021', 'CUTI-2026-021', 'PEG-005', 1, 'APPROVED', 'Disetujui sesuai hak cuti khusus PKB PT Swabina Gatra', '2026-09-18 09:40:00'),
('APPR-2026-022', 'CUTI-2026-022', 'PEG-001', 1, 'APPROVED', 'Disetujui melalui otorisasi Direksi SDM', '2026-09-19 15:00:00'),
('APPR-2026-023', 'CUTI-2026-023', 'PEG-002', 1, 'APPROVED', 'Disetujui, pekerjaan QC digantikan Putri Ayu', '2026-09-22 11:30:00'),
('APPR-2026-024', 'CUTI-2026-024', 'PEG-001', 1, 'APPROVED', 'Disetujui, sisa kuota cuti tahunan masih mencukupi', '2026-09-23 14:00:00'),
('APPR-2026-025', 'CUTI-2026-025', 'PEG-005', 1, 'APPROVED', 'Disetujui, sisa kuota cuti Fajar tinggal 5 hari', '2026-10-02 09:10:00'),
('APPR-2026-026', 'CUTI-2026-026', 'PEG-004', 1, 'APPROVED', 'Surat istirahat klinik perusahaan terverifikasi', '2026-10-05 09:30:00'),
('APPR-2026-027', 'CUTI-2026-027', 'PEG-005', 1, 'APPROVED', 'Disetujui, jadwal piket telah disesuaikan', '2026-10-07 10:20:00'),
('APPR-2026-028', 'CUTI-2026-028', 'PEG-005', 1, 'APPROVED', 'Surat keterangan medis terlampir, disetujui', '2026-10-08 08:50:00'),
('APPR-2026-029', 'CUTI-2026-029', 'PEG-005', 1, 'APPROVED', 'Disetujui karena diajukan sesuai prosedur H-5', '2026-10-11 11:15:00'),
('APPR-2026-030', 'CUTI-2026-030', 'PEG-005', 1, 'APPROVED', 'Disetujui, personel pengganti telah siap', '2026-10-13 14:40:00'),
('APPR-2026-031', 'CUTI-2026-031', 'PEG-001', 1, 'REJECTED', 'Ditolak karena tanggal 26-28 Oktober adalah jadwal closing payroll', '2026-10-15 16:05:00'),
('APPR-2026-032', 'CUTI-2026-032', 'PEG-002', 1, 'REJECTED', 'Dibatalkan atas permintaan pemohon sendiri sebelum tanggal mulai', '2026-10-17 09:00:00'),
('APPR-2026-033', 'CUTI-2026-033', 'PEG-001', 1, 'PENDING',  'Menunggu konfirmasi jadwal rilis modul dashboard eksekutif', '2026-10-20 10:00:00'),
('APPR-2026-034', 'CUTI-2026-034', 'PEG-002', 1, 'PENDING',  'Menunggu unggahan berkas surat dokter dari RS Petrokimia', '2026-10-22 08:30:00'),
('APPR-2026-035', 'CUTI-2026-035', 'PEG-003', 1, 'PENDING',  'Sedang ditinjau oleh Manajer TI', '2026-10-25 13:20:00'),
('APPR-2026-036', 'CUTI-2026-036', 'PEG-002', 1, 'PENDING',  'Menunggu lampiran surat keterangan HPL rumah sakit bersalin', '2026-10-27 15:10:00');

-- =================================================================================
-- 3.7 INSERT DATA LAMPIRAN DOKUMEN MEDIS & SURAT BUKTI (8 DATA)
-- =================================================================================
INSERT INTO tbl_dokumen_lampiran (id_lampiran, id_pengajuan, nama_file, tipe_mime, ukuran_kb, storage_url) VALUES
('DOC-2026-001', 'CUTI-2026-002', 'surat_dokter_siti_agustus.pdf', 'application/pdf', 420, 's3://swabina-hrm-docs/2026/08/surat_dokter_siti_agustus.pdf'),
('DOC-2026-002', 'CUTI-2026-006', 'undangan_nikah_putri_agustus.pdf', 'application/pdf', 680, 's3://swabina-hrm-docs/2026/08/undangan_nikah_putri_agustus.pdf'),
('DOC-2026-003', 'CUTI-2026-007', 'ket_medis_gigi_bagus.pdf', 'application/pdf', 350, 's3://swabina-hrm-docs/2026/08/ket_medis_gigi_bagus.pdf'),
('DOC-2026-004', 'CUTI-2026-014', 'surat_klinik_fajar_sept.pdf', 'application/pdf', 510, 's3://swabina-hrm-docs/2026/09/surat_klinik_fajar_sept.pdf'),
('DOC-2026-005', 'CUTI-2026-019', 'surat_rs_ispa_putri.pdf', 'application/pdf', 490, 's3://swabina-hrm-docs/2026/09/surat_rs_ispa_putri.pdf'),
('DOC-2026-006', 'CUTI-2026-021', 'surat_ket_khitan_lukman.pdf', 'application/pdf', 390, 's3://swabina-hrm-docs/2026/09/surat_ket_khitan_lukman.pdf'),
('DOC-2026-007', 'CUTI-2026-026', 'resep_klinik_dewi_okt.jpg', 'image/jpeg', 280, 's3://swabina-hrm-docs/2026/10/resep_klinik_dewi_okt.jpg'),
('DOC-2026-008', 'CUTI-2026-028', 'surat_medis_engkel_rizky.pdf', 'application/pdf', 460, 's3://swabina-hrm-docs/2026/10/surat_medis_engkel_rizky.pdf');

-- =================================================================================
-- 3.8 INSERT DATA TRANSAKSI PRESENSI & LEMBUR SELAMA 3 BULAN (35 DATA TRANSAKSI)
--     Mencakup Mobile GPS Geofencing & Mesin Biometrik Pabrik (Agustus - Oktober 2026)
-- =================================================================================
INSERT INTO tbl_presensi (id_presensi, id_pegawai, tgl_presensi, jam_masuk, jam_pulang, metode_presensi, latitude, longitude, jarak_radius_meter, jam_lembur, status_kehadiran) VALUES
-- AGUSTUS 2026
('PRES-2026-001', 'PEG-001', '2026-08-03', '07:45:10', '16:30:00', 'MOBILE_GPS',       -7.165420, 112.651210, 18.50, 0.00, 'TEPAT_WAKTU'),
('PRES-2026-002', 'PEG-002', '2026-08-03', '07:38:22', '18:30:00', 'BIOMETRIK_FACE',   -6.897510, 111.982340,  5.00, 2.00, 'LEMBUR_SAH'),
('PRES-2026-003', 'PEG-003', '2026-08-03', '07:50:05', '19:30:00', 'MOBILE_GPS',       -7.165450, 112.651190, 22.40, 3.00, 'LEMBUR_SAH'),
('PRES-2026-004', 'PEG-004', '2026-08-03', '07:55:12', '16:05:00', 'BIOMETRIK_FINGER', -7.165410, 112.651200,  2.00, 0.00, 'TEPAT_WAKTU'),
('PRES-2026-005', 'PEG-005', '2026-08-03', '07:30:00', '18:00:00', 'BIOMETRIK_FACE',   -6.897520, 111.982310,  4.20, 2.00, 'LEMBUR_SAH'),
('PRES-2026-006', 'PEG-007', '2026-08-04', '07:48:30', '17:00:00', 'BIOMETRIK_FINGER', -7.168120, 112.648910,  3.50, 1.00, 'LEMBUR_SAH'),
('PRES-2026-007', 'PEG-008', '2026-08-04', '08:12:45', '16:15:00', 'BIOMETRIK_FINGER', -7.168125, 112.648915,  3.50, 0.00, 'TERLAMBAT'),
('PRES-2026-008', 'PEG-009', '2026-08-05', '06:50:11', '18:00:00', 'BIOMETRIK_FACE',   -6.897505, 111.982330,  6.10, 3.00, 'LEMBUR_SAH'),
('PRES-2026-009', 'PEG-010', '2026-08-05', '08:18:20', '16:00:00', 'MOBILE_GPS',       -6.897900, 111.982800, 64.20, 0.00, 'TERLAMBAT'),
('PRES-2026-010', 'PEG-011', '2026-08-06', '07:52:00', '18:00:00', 'BIOMETRIK_FINGER', -7.165415, 112.651205,  2.10, 2.00, 'LEMBUR_SAH'),
('PRES-2026-011', 'PEG-012', '2026-08-07', '06:55:40', '17:00:00', 'BIOMETRIK_FACE',   -6.897512, 111.982335,  5.30, 2.00, 'LEMBUR_SAH'),
('PRES-2026-012', 'PEG-013', '2026-08-10', '07:49:18', '18:30:00', 'MOBILE_GPS',       -7.165490, 112.651260, 31.80, 2.50, 'LEMBUR_SAH'),

-- SEPTEMBER 2026
('PRES-2026-013', 'PEG-001', '2026-09-01', '07:40:00', '16:15:00', 'MOBILE_GPS',       -7.165430, 112.651220, 15.20, 0.00, 'TEPAT_WAKTU'),
('PRES-2026-014', 'PEG-003', '2026-09-02', '07:51:33', '20:00:00', 'MOBILE_GPS',       -7.165460, 112.651230, 24.10, 3.50, 'LEMBUR_SAH'),
('PRES-2026-015', 'PEG-004', '2026-09-03', '07:54:10', '17:30:00', 'BIOMETRIK_FINGER', -7.165410, 112.651200,  2.00, 1.50, 'LEMBUR_SAH'),
('PRES-2026-016', 'PEG-005', '2026-09-04', '07:35:00', '19:00:00', 'BIOMETRIK_FACE',   -6.897520, 111.982310,  4.00, 3.00, 'LEMBUR_SAH'),
('PRES-2026-017', 'PEG-006', '2026-09-07', '07:56:00', '18:00:00', 'BIOMETRIK_FINGER', -7.165412, 112.651202,  2.50, 2.00, 'LEMBUR_SAH'),
('PRES-2026-018', 'PEG-007', '2026-09-08', '07:47:12', '18:00:00', 'BIOMETRIK_FINGER', -7.168120, 112.648910,  3.20, 2.00, 'LEMBUR_SAH'),
('PRES-2026-019', 'PEG-009', '2026-09-10', '06:52:00', '18:00:00', 'BIOMETRIK_FACE',   -6.897508, 111.982328,  5.80, 3.00, 'LEMBUR_SAH'),
('PRES-2026-020', 'PEG-010', '2026-09-14', '06:58:15', '17:00:00', 'BIOMETRIK_FACE',   -6.897515, 111.982332,  5.50, 2.00, 'LEMBUR_SAH'),
('PRES-2026-021', 'PEG-012', '2026-09-15', '08:09:40', '16:00:00', 'MOBILE_GPS',       -6.897850, 111.982790, 58.90, 0.00, 'TERLAMBAT'),
('PRES-2026-022', 'PEG-014', '2026-09-16', '06:54:00', '18:00:00', 'BIOMETRIK_FACE',   -6.897510, 111.982340,  4.90, 3.00, 'LEMBUR_SAH'),
('PRES-2026-023', 'PEG-015', '2026-09-18', '06:51:20', '17:00:00', 'BIOMETRIK_FACE',   -6.897518, 111.982336,  5.10, 2.00, 'LEMBUR_SAH'),

-- OKTOBER 2026
('PRES-2026-024', 'PEG-001', '2026-10-01', '07:42:15', '16:20:00', 'MOBILE_GPS',       -7.165425, 112.651215, 16.40, 0.00, 'TEPAT_WAKTU'),
('PRES-2026-025', 'PEG-002', '2026-10-02', '07:36:50', '18:30:00', 'BIOMETRIK_FACE',   -6.897510, 111.982340,  4.80, 2.50, 'LEMBUR_SAH'),
('PRES-2026-026', 'PEG-003', '2026-10-05', '07:48:00', '19:30:00', 'MOBILE_GPS',       -7.165455, 112.651195, 21.00, 3.00, 'LEMBUR_SAH'),
('PRES-2026-027', 'PEG-005', '2026-10-06', '07:32:10', '18:30:00', 'BIOMETRIK_FACE',   -6.897522, 111.982312,  4.10, 2.50, 'LEMBUR_SAH'),
('PRES-2026-028', 'PEG-006', '2026-10-08', '07:53:40', '18:30:00', 'BIOMETRIK_FINGER', -7.165412, 112.651202,  2.30, 2.50, 'LEMBUR_SAH'),
('PRES-2026-029', 'PEG-007', '2026-10-09', '07:46:00', '17:30:00', 'BIOMETRIK_FINGER', -7.168120, 112.648910,  3.40, 1.50, 'LEMBUR_SAH'),
('PRES-2026-030', 'PEG-008', '2026-10-12', '07:55:25', '17:30:00', 'BIOMETRIK_FINGER', -7.168125, 112.648915,  3.50, 1.50, 'LEMBUR_SAH'),
('PRES-2026-031', 'PEG-009', '2026-10-14', '06:49:30', '18:00:00', 'BIOMETRIK_FACE',   -6.897505, 111.982330,  5.90, 3.00, 'LEMBUR_SAH'),
('PRES-2026-032', 'PEG-011', '2026-10-15', '07:50:10', '18:00:00', 'BIOMETRIK_FINGER', -7.165415, 112.651205,  2.20, 2.00, 'LEMBUR_SAH'),
('PRES-2026-033', 'PEG-013', '2026-10-19', '07:47:50', '18:30:00', 'MOBILE_GPS',       -7.165485, 112.651255, 29.50, 2.50, 'LEMBUR_SAH'),
('PRES-2026-034', 'PEG-014', '2026-10-21', '08:15:10', '16:00:00', 'MOBILE_GPS',       -6.897920, 111.982850, 72.10, 0.00, 'TERLAMBAT'),
('PRES-2026-035', 'PEG-015', '2026-10-23', '06:53:40', '18:00:00', 'BIOMETRIK_FACE',   -6.897518, 111.982336,  5.00, 3.00, 'LEMBUR_SAH');

-- =================================================================================
-- 3.9 INSERT DATA TRANSAKSI SLIP GAJI (PAYROLL) SELAMA 3 BULAN (45 DATA TRANSAKSI)
--     15 Pegawai x 3 Bulan (2026-08, 2026-09, 2026-10) = 45 Transaksi Slip Gaji
-- =================================================================================
INSERT INTO tbl_slip_gaji (id_slip, nomor_slip, id_pegawai, periode_bulan, tgl_pencairan, total_hadir, total_jam_lembur, gaji_pokok, tunjangan_tetap, upah_lembur, gaji_bruto, potongan_bpjs, potongan_pph21_ter, gaji_bersih, status_transfer) VALUES
-- PERIODE AGUSTUS 2026 (15 Slip Gaji)
('SLIP-202608-001', 'PAY/2026/08/001', 'PEG-001', '2026-08', '2026-08-28', 21,  0.00, 14500000.00, 3500000.00,      0.00, 18000000.00, 312000.00, 1260000.00, 16428000.00, 'PAID'),
('SLIP-202608-002', 'PAY/2026/08/002', 'PEG-002', '2026-08', '2026-08-28', 21,  8.00, 14000000.00, 3250000.00, 971098.00, 18221098.00, 312000.00, 1275477.00, 16633621.00, 'PAID'),
('SLIP-202608-003', 'PAY/2026/08/003', 'PEG-003', '2026-08', '2026-08-28', 19, 10.00, 15000000.00, 3750000.00,1300578.00, 20050578.00, 312000.00, 1804552.00, 17934026.00, 'PAID'),
('SLIP-202608-004', 'PAY/2026/08/004', 'PEG-004', '2026-08', '2026-08-28', 18,  4.00,  9500000.00, 1800000.00, 329480.00, 11629480.00, 312000.00,  348884.00, 10968596.00, 'PAID'),
('SLIP-202608-005', 'PAY/2026/08/005', 'PEG-005', '2026-08', '2026-08-28', 20, 12.00,  9200000.00, 1750000.00, 957225.00, 11907225.00, 304000.00,  357217.00, 11246008.00, 'PAID'),
('SLIP-202608-006', 'PAY/2026/08/006', 'PEG-006', '2026-08', '2026-08-28', 19,  6.00,  7200000.00, 1100000.00, 374566.00,  8674566.00, 216000.00,  173491.00,  8285075.00, 'PAID'),
('SLIP-202608-007', 'PAY/2026/08/007', 'PEG-007', '2026-08', '2026-08-28', 19,  8.00,  6500000.00,  950000.00, 450867.00,  7900867.00, 195000.00,  118513.00,  7587354.00, 'PAID'),
('SLIP-202608-008', 'PAY/2026/08/008', 'PEG-008', '2026-08', '2026-08-28', 19,  5.00,  6500000.00,  950000.00, 281792.00,  7731792.00, 195000.00,  115977.00,  7420815.00, 'PAID'),
('SLIP-202608-009', 'PAY/2026/08/009', 'PEG-009', '2026-08', '2026-08-28', 18, 14.00,  5400000.00,  750000.00, 655491.00,  6805491.00, 162000.00,   68055.00,  6575436.00, 'PAID'),
('SLIP-202608-010', 'PAY/2026/08/010', 'PEG-010', '2026-08', '2026-08-28', 21, 10.00,  5400000.00,  750000.00, 468208.00,  6618208.00, 162000.00,   66182.00,  6390026.00, 'PAID'),
('SLIP-202608-011', 'PAY/2026/08/011', 'PEG-011', '2026-08', '2026-08-28', 19,  8.00,  7200000.00, 1100000.00, 499422.00,  8799422.00, 216000.00,  175988.00,  8407434.00, 'PAID'),
('SLIP-202608-012', 'PAY/2026/08/012', 'PEG-012', '2026-08', '2026-08-28', 19, 12.00,  5400000.00,  750000.00, 561850.00,  6711850.00, 162000.00,   67119.00,  6482731.00, 'PAID'),
('SLIP-202608-013', 'PAY/2026/08/013', 'PEG-013', '2026-08', '2026-08-28', 21,  9.00,  9500000.00, 1800000.00, 741329.00, 12041329.00, 312000.00,  481653.00, 11247676.00, 'PAID'),
('SLIP-202608-014', 'PAY/2026/08/014', 'PEG-014', '2026-08', '2026-08-28', 18, 11.00,  5400000.00,  750000.00, 515029.00,  6665029.00, 162000.00,   66650.00,  6436379.00, 'PAID'),
('SLIP-202608-015', 'PAY/2026/08/015', 'PEG-015', '2026-08', '2026-08-28', 21, 15.00,  5400000.00,  750000.00, 702312.00,  6852312.00, 162000.00,   68523.00,  6621789.00, 'PAID'),

-- PERIODE SEPTEMBER 2026 (15 Slip Gaji)
('SLIP-202609-001', 'PAY/2026/09/001', 'PEG-001', '2026-09', '2026-09-28', 19,  0.00, 14500000.00, 3500000.00,      0.00, 18000000.00, 312000.00, 1260000.00, 16428000.00, 'PAID'),
('SLIP-202609-002', 'PAY/2026/09/002', 'PEG-002', '2026-09', '2026-09-28', 18,  6.00, 14000000.00, 3250000.00, 728324.00, 17978324.00, 312000.00, 1258483.00, 16407841.00, 'PAID'),
('SLIP-202609-003', 'PAY/2026/09/003', 'PEG-003', '2026-09', '2026-09-28', 22, 12.00, 15000000.00, 3750000.00,1560694.00, 20310694.00, 312000.00, 1827962.00, 18170732.00, 'PAID'),
('SLIP-202609-004', 'PAY/2026/09/004', 'PEG-004', '2026-09', '2026-09-28', 20,  6.00,  9500000.00, 1800000.00, 494220.00, 11794220.00, 312000.00,  353827.00, 11128393.00, 'PAID'),
('SLIP-202609-005', 'PAY/2026/09/005', 'PEG-005', '2026-09', '2026-09-28', 20, 14.00,  9200000.00, 1750000.00,1116763.00, 12066763.00, 304000.00,  362003.00, 11400760.00, 'PAID'),
('SLIP-202609-006', 'PAY/2026/09/006', 'PEG-006', '2026-09', '2026-09-28', 19,  8.00,  7200000.00, 1100000.00, 499422.00,  8799422.00, 216000.00,  175988.00,  8407434.00, 'PAID'),
('SLIP-202609-007', 'PAY/2026/09/007', 'PEG-007', '2026-09', '2026-09-28', 20, 10.00,  6500000.00,  950000.00, 563584.00,  8013584.00, 195000.00,  120204.00,  7698380.00, 'PAID'),
('SLIP-202609-008', 'PAY/2026/09/008', 'PEG-008', '2026-09', '2026-09-28', 19,  6.00,  6500000.00,  950000.00, 338150.00,  7788150.00, 195000.00,  116822.00,  7476328.00, 'PAID'),
('SLIP-202609-009', 'PAY/2026/09/009', 'PEG-009', '2026-09', '2026-09-28', 20, 16.00,  5400000.00,  750000.00, 749133.00,  6899133.00, 162000.00,   68991.00,  6668142.00, 'PAID'),
('SLIP-202609-010', 'PAY/2026/09/010', 'PEG-010', '2026-09', '2026-09-28', 19, 12.00,  5400000.00,  750000.00, 561850.00,  6711850.00, 162000.00,   67119.00,  6482731.00, 'PAID'),
('SLIP-202609-011', 'PAY/2026/09/011', 'PEG-011', '2026-09', '2026-09-28', 22,  9.00,  7200000.00, 1100000.00, 561850.00,  8861850.00, 216000.00,  177237.00,  8468613.00, 'PAID'),
('SLIP-202609-012', 'PAY/2026/09/012', 'PEG-012', '2026-09', '2026-09-28', 20, 11.00,  5400000.00,  750000.00, 515029.00,  6665029.00, 162000.00,   66650.00,  6436379.00, 'PAID'),
('SLIP-202609-013', 'PAY/2026/09/013', 'PEG-013', '2026-09', '2026-09-28', 20,  7.00,  9500000.00, 1800000.00, 576590.00, 11876590.00, 312000.00,  475064.00, 11089526.00, 'PAID'),
('SLIP-202609-014', 'PAY/2026/09/014', 'PEG-014', '2026-09', '2026-09-28', 22, 13.00,  5400000.00,  750000.00, 608671.00,  6758671.00, 162000.00,   67587.00,  6529084.00, 'PAID'),
('SLIP-202609-015', 'PAY/2026/09/015', 'PEG-015', '2026-09', '2026-09-28', 20, 14.00,  5400000.00,  750000.00, 655491.00,  6805491.00, 162000.00,   68055.00,  6575436.00, 'PAID'),

-- PERIODE OKTOBER 2026 (15 Slip Gaji)
('SLIP-202610-001', 'PAY/2026/10/001', 'PEG-001', '2026-10', '2026-10-28', 22,  0.00, 14500000.00, 3500000.00,      0.00, 18000000.00, 312000.00, 1260000.00, 16428000.00, 'PAID'),
('SLIP-202610-002', 'PAY/2026/10/002', 'PEG-002', '2026-10', '2026-10-28', 22, 10.00, 14000000.00, 3250000.00,1213873.00, 18463873.00, 312000.00, 1292471.00, 16859402.00, 'PAID'),
('SLIP-202610-003', 'PAY/2026/10/003', 'PEG-003', '2026-10', '2026-10-28', 22, 11.00, 15000000.00, 3750000.00,1430636.00, 20180636.00, 312000.00, 1816257.00, 18052379.00, 'PAID'),
('SLIP-202610-004', 'PAY/2026/10/004', 'PEG-004', '2026-10', '2026-10-28', 22,  5.00,  9500000.00, 1800000.00, 411850.00, 11711850.00, 312000.00,  351356.00, 11048494.00, 'PAID'),
('SLIP-202610-005', 'PAY/2026/10/005', 'PEG-005', '2026-10', '2026-10-28', 22, 15.00,  9200000.00, 1750000.00,1196532.00, 12146532.00, 304000.00,  364396.00, 11478136.00, 'PAID'),
('SLIP-202610-006', 'PAY/2026/10/006', 'PEG-006', '2026-10', '2026-10-28', 22, 10.00,  7200000.00, 1100000.00, 624277.00,  8924277.00, 216000.00,  178486.00,  8529791.00, 'PAID'),
('SLIP-202610-007', 'PAY/2026/10/007', 'PEG-007', '2026-10', '2026-10-28', 22,  9.00,  6500000.00,  950000.00, 507225.00,  7957225.00, 195000.00,  119358.00,  7642867.00, 'PAID'),
('SLIP-202610-008', 'PAY/2026/10/008', 'PEG-008', '2026-10', '2026-10-28', 22,  8.00,  6500000.00,  950000.00, 450867.00,  7900867.00, 195000.00,  118513.00,  7587354.00, 'PAID'),
('SLIP-202610-009', 'PAY/2026/10/009', 'PEG-009', '2026-10', '2026-10-28', 20, 15.00,  5400000.00,  750000.00, 702312.00,  6852312.00, 162000.00,   68523.00,  6621789.00, 'PAID'),
('SLIP-202610-010', 'PAY/2026/10/010', 'PEG-010', '2026-10', '2026-10-28', 20, 11.00,  5400000.00,  750000.00, 515029.00,  6665029.00, 162000.00,   66650.00,  6436379.00, 'PAID'),
('SLIP-202610-011', 'PAY/2026/10/011', 'PEG-011', '2026-10', '2026-10-28', 21,  7.00,  7200000.00, 1100000.00, 436994.00,  8736994.00, 216000.00,  174740.00,  8346254.00, 'PAID'),
('SLIP-202610-012', 'PAY/2026/10/012', 'PEG-012', '2026-10', '2026-10-28', 20, 13.00,  5400000.00,  750000.00, 608671.00,  6758671.00, 162000.00,   67587.00,  6529084.00, 'PAID'),
('SLIP-202610-013', 'PAY/2026/10/013', 'PEG-013', '2026-10', '2026-10-28', 22, 10.00,  9500000.00, 1800000.00, 823699.00, 12123699.00, 312000.00,  484948.00, 11326751.00, 'PAID'),
('SLIP-202610-014', 'PAY/2026/10/014', 'PEG-014', '2026-10', '2026-10-28', 20, 10.00,  5400000.00,  750000.00, 468208.00,  6618208.00, 162000.00,   66182.00,  6390026.00, 'PENDING_BANK'),
('SLIP-202610-015', 'PAY/2026/10/015', 'PEG-015', '2026-10', '2026-10-28', 20, 16.00,  5400000.00,  750000.00, 749133.00,  6899133.00, 162000.00,   68991.00,  6668142.00, 'PENDING_BANK');

-- =================================================================================
-- 3.10 INSERT DATA KOMPONEN RINCIAN SLIP GAJI (15 DATA SAMPEL REPRESENTATIF)
-- =================================================================================
INSERT INTO tbl_komponen_gaji (id_komponen, id_slip, kode_komponen, nama_komponen, jenis_komponen, nominal) VALUES
('KOMP-001', 'SLIP-202610-003', 'GAPOK',    'Gaji Pokok Bulanan',                     'PENERIMAAN', 15000000.00),
('KOMP-002', 'SLIP-202610-003', 'TUNJ-JAB', 'Tunjangan Jabatan Manajerial',           'PENERIMAAN',  3750000.00),
('KOMP-003', 'SLIP-202610-003', 'LEMBUR',   'Upah Lembur Terverifikasi (11 Jam)',     'PENERIMAAN',  1430636.00),
('KOMP-004', 'SLIP-202610-003', 'BPJS-TK',  'Potongan BPJS Ketenagakerjaan JHT 2%',   'POTONGAN',     192000.00),
('KOMP-005', 'SLIP-202610-003', 'BPJS-KES', 'Potongan BPJS Kesehatan 1%',             'POTONGAN',     120000.00),
('KOMP-006', 'SLIP-202610-003', 'PPH21-TER','Potongan Pajak PPh 21 Skema TER PP 58',  'POTONGAN',    1816257.00),
('KOMP-007', 'SLIP-202610-005', 'GAPOK',    'Gaji Pokok Bulanan',                     'PENERIMAAN',  9200000.00),
('KOMP-008', 'SLIP-202610-005', 'TUNJ-JAB', 'Tunjangan Supervisor Lapangan',          'PENERIMAAN',  1750000.00),
('KOMP-009', 'SLIP-202610-005', 'LEMBUR',   'Upah Lembur Terverifikasi (15 Jam)',     'PENERIMAAN',  1196532.00),
('KOMP-010', 'SLIP-202610-005', 'BPJS-ALL', 'Potongan Gabungan BPJS TK & Kesehatan',  'POTONGAN',     304000.00),
('KOMP-011', 'SLIP-202610-005', 'PPH21-TER','Potongan Pajak PPh 21 Skema TER PP 58',  'POTONGAN',     364396.00),
('KOMP-012', 'SLIP-202610-009', 'GAPOK',    'Gaji Pokok Personel Operasional',        'PENERIMAAN',  5400000.00),
('KOMP-013', 'SLIP-202610-009', 'TUNJ-OPS', 'Tunjangan Operasional Pabrik',           'PENERIMAAN',   750000.00),
('KOMP-014', 'SLIP-202610-009', 'LEMBUR',   'Upah Lembur Shift Pabrik (15 Jam)',      'PENERIMAAN',   702312.00),
('KOMP-015', 'SLIP-202610-009', 'POT-WAJIB','Potongan BPJS & PPh 21 TER Kategori A',  'POTONGAN',     230523.00);

-- =================================================================================
-- 3.11 INSERT DATA AUDIT LOG KEAMANAN TRANSAKSI (10 DATA)
-- =================================================================================
INSERT INTO tbl_audit_log (id_log, id_pegawai, modul_sistem, aksi_aktivitas, ip_address, keterangan_audit, waktu_log) VALUES
(1,  'PEG-004', 'MOD-05-CUTI',     'SUBMIT_CUTI',       '10.15.22.104', 'Mengajukan permohonan cuti tahunan CUTI-2026-001 (3 hari)', '2026-08-01 08:30:12'),
(2,  'PEG-001', 'MOD-05-CUTI',     'APPROVE_CUTI',      '10.15.10.001', 'Menyetujui permohonan cuti CUTI-2026-001 & potong kuota 3 hari', '2026-08-02 09:15:00'),
(3,  'PEG-005', 'MOD-05-CUTI',     'REJECT_CUTI',       '10.18.40.012', 'Menolak permohonan cuti CUTI-2026-005 karena konflik jadwal', '2026-08-08 11:10:00'),
(4,  'PEG-004', 'MOD-07-PAYROLL',  'GENERATE_PAYROLL',  '10.15.22.104', 'Mengeksekusi batch kalkulasi payroll periode 2026-08 (15 slip)', '2026-08-28 10:00:00'),
(5,  'PEG-002', 'MOD-05-CUTI',     'SUBMIT_CUTI',       '10.18.40.002', 'Mengajukan cuti tahunan CUTI-2026-013 selama 4 hari kerja', '2026-09-01 09:05:44'),
(6,  'PEG-004', 'MOD-07-PAYROLL',  'GENERATE_PAYROLL',  '10.15.22.104', 'Mengeksekusi batch kalkulasi payroll periode 2026-09 (15 slip)', '2026-09-28 10:15:00'),
(7,  'PEG-001', 'MOD-05-CUTI',     'REJECT_CUTI',       '10.15.10.001', 'Menolak permohonan cuti CUTI-2026-031 pada jadwal tutup buku', '2026-10-15 16:05:00'),
(8,  'PEG-008', 'MOD-05-CUTI',     'CANCEL_CUTI',       '10.16.30.088', 'Membatalkan mandiri permohonan cuti CUTI-2026-032', '2026-10-17 09:00:00'),
(9,  'PEG-003', 'MOD-05-CUTI',     'SUBMIT_CUTI',       '10.15.19.003', 'Mengajukan cuti tahunan CUTI-2026-033 menunggu persetujuan', '2026-10-20 09:55:00'),
(10, 'PEG-004', 'MOD-07-PAYROLL',  'GENERATE_PAYROLL',  '10.15.22.104', 'Mengeksekusi batch kalkulasi payroll periode 2026-10 (15 slip)', '2026-10-28 11:00:00');


-- =================================================================================
-- BAGIAN 4: BERAGAM QUERY SQL OPERASIONAL (SELECT ... FROM ... WHERE ...)
-- =================================================================================

-- QUERY 4.1: Filter Transaksi Pengajuan Cuti yang Disetujui (APPROVED) pada Bulan Agustus 2026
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

-- QUERY 4.2: Melacak Transaksi Cuti yang Ditolak (REJECTED) atau Dibatalkan (CANCELLED) beserta Catatan Atasan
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

-- QUERY 4.3: Memeriksa Daftar Permohonan Cuti Sakit yang Memiliki Lampiran Surat Dokter Terenkripsi di S3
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

-- QUERY 4.4: Monitoring Antrean Permohonan Cuti yang Masih Menunggu Persetujuan (PENDING_APPROVAL)
SELECT 
    c.nomor_registrasi,
    p.nama_lengkap AS pemohon,
    j.nama_jabatan,
    c.jenis_cuti,
    c.tgl_mulai,
    c.tgl_selesai,
    c.total_hari_kerja,
    kc.sisa_kuota AS sisa_saldo_cuti_saat_ini,
    approver.nama_lengkap AS menunggu_persetujuan_dari
FROM tbl_pengajuan_cuti c
JOIN tbl_pegawai p ON c.id_pegawai = p.id_pegawai
JOIN tbl_jabatan j ON p.id_jabatan = j.id_jabatan
JOIN tbl_kuota_cuti kc ON p.id_pegawai = kc.id_pegawai AND kc.tahun_periode = 2026
JOIN tbl_pegawai approver ON c.id_approver = approver.id_pegawai
WHERE c.status_pengajuan = 'PENDING_APPROVAL'
ORDER BY c.tgl_pengajuan ASC;

-- QUERY 4.5: Deteksi Keterlambatan Presensi dan Validasi Radius Geofencing GPS (> 50 Meter dari Titik Pusat)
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

-- QUERY 4.6: Daftar Slip Gaji Pegawai Kontrak (Outsourcing) dengan Jam Lembur >= 12 Jam pada Oktober 2026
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

-- QUERY 4.7: Pencarian Pegawai dengan Sisa Kuota Cuti Tahunan Kritis (<= 7 Hari) beserta Nama Atasan Langsungnya
SELECT 
    p.nip,
    p.nama_lengkap AS nama_pegawai,
    j.nama_jabatan,
    d.nama_departemen,
    kc.total_hak_tahunan,
    kc.kuota_terpakai,
    kc.sisa_kuota,
    atasan.nama_lengkap AS nama_atasan_langsung
FROM tbl_kuota_cuti kc
JOIN tbl_pegawai p ON kc.id_pegawai = p.id_pegawai
JOIN tbl_jabatan j ON p.id_jabatan = j.id_jabatan
JOIN tbl_departemen d ON j.id_departemen = d.id_departemen
LEFT JOIN tbl_pegawai atasan ON p.id_atasan_langsung = atasan.id_pegawai
WHERE kc.tahun_periode = 2026
  AND kc.sisa_kuota <= 7
ORDER BY kc.sisa_kuota ASC, p.nama_lengkap ASC;

-- QUERY 4.8: Rincian Itemized Slip Gaji (Penerimaan vs Potongan) untuk Pegawai Tertentu pada Oktober 2026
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


-- =================================================================================
-- BAGIAN 5: QUERY SQL ANALITIK & EKSEKUTIF (SELECT ... FROM ... GROUP BY ... HAVING ...)
-- =================================================================================

-- ANALITIK 5.1: Analisis Departemen dengan Beban Pengajuan Cuti Tertinggi Selama 3 Bulan (HAVING Total Hari >= 8 Hari)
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
GROUP BY d.id_departemen, d.kode_departemen, d.nama_departemen
HAVING SUM(c.total_hari_kerja) >= 8
ORDER BY total_hari_cuti_diajukan DESC;

-- ANALITIK 5.2: Identifikasi Pegawai dengan Frekuensi Pengajuan Cuti >= 3 Kali dalam 3 Bulan (Early Warning Absensi)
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
GROUP BY p.id_pegawai, p.nip, p.nama_lengkap, p.status_karyawan, d.nama_departemen
HAVING COUNT(c.id_pengajuan) >= 3
ORDER BY frekuensi_pengajuan DESC, akumulasi_hari_cuti DESC;

-- ANALITIK 5.3: Analisis Realisasi Pengeluaran Payroll, Lembur, dan Pajak PPh 21 TER per Departemen (HAVING Total Payroll > Rp 50 Juta)
SELECT 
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
GROUP BY d.id_departemen, d.nama_departemen
HAVING SUM(s.gaji_bersih) > 50000000.00
ORDER BY total_pengeluaran_gaji_bersih DESC;

-- ANALITIK 5.4: Tren Bulanan Pengeluaran Gaji Bruto, Upah Lembur, dan Pajak PPh 21 Selama 3 Bulan (HAVING Total Lembur > 100 Jam)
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
GROUP BY s.periode_bulan
HAVING SUM(s.total_jam_lembur) > 100.00
ORDER BY s.periode_bulan ASC;

-- ANALITIK 5.5: Evaluasi Beban Kerja Pejabat Penyetuju (Approver Bottleneck Analysis - HAVING Jumlah Review >= 5 Permohonan)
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
HAVING COUNT(ah.id_approval) >= 5
ORDER BY total_permohonan_ditinjau DESC;

-- ANALITIK 5.6: Analisis Komparasi Kesejahteraan & Jam Lembur Berdasarkan Status Karyawan & Jenis Cuti (HAVING Rata-rata Hari >= 2)
SELECT 
    p.status_karyawan,
    c.jenis_cuti,
    COUNT(c.id_pengajuan) AS jumlah_pengajuan,
    SUM(c.total_hari_kerja) AS total_hari_kerja,
    ROUND(AVG(c.total_hari_kerja), 2) AS rata_rata_hari_cuti
FROM tbl_pengajuan_cuti c
JOIN tbl_pegawai p ON c.id_pegawai = p.id_pegawai
GROUP BY p.status_karyawan, c.jenis_cuti
HAVING AVG(c.total_hari_kerja) >= 2.00
ORDER BY p.status_karyawan ASC, total_hari_kerja DESC;

-- ANALITIK 5.7: Audit Produktivitas Lembur Harian Berdasarkan Metode Presensi (HAVING Akumulasi Lembur >= 10 Jam)
SELECT 
    pr.metode_presensi,
    COUNT(pr.id_presensi) AS total_log_presensi,
    ROUND(AVG(pr.jarak_radius_meter), 2) AS rata_rata_radius_meter,
    SUM(pr.jam_lembur) AS total_jam_lembur_tercatat,
    MAX(pr.jam_lembur) AS lembur_harian_tertinggi
FROM tbl_presensi pr
GROUP BY pr.metode_presensi
HAVING SUM(pr.jam_lembur) >= 10.00
ORDER BY total_jam_lembur_tercatat DESC;
