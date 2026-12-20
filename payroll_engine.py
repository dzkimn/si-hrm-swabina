"""
Kalkulator Payroll Bulanan SI-HRM PT. Swabina Gatra:
- Rumus upah lembur Kepmenaker 102/2004 (1/173 x 1.5 x jam lembur)
- Iuran BPJS Ketenagakerjaan (2%) & BPJS Kesehatan (1%)
- Pajak PPh 21 Skema TER PP No. 58 Tahun 2023 berdasarkan kategori PTKP & gaji bruto
"""

from __future__ import annotations

import math
import sqlite3
from typing import Any

from db import rows_to_dicts


def compute_ter_rate(gaji_bruto: float, status_ptkp: str) -> float:
    """Estimasi tarif efektif rata-rata PPh 21 TER PP 58/2023 sesuai dataset Swabina."""
    if gaji_bruto >= 20_000_000:
        return 0.09
    if gaji_bruto >= 16_000_000:
        return 0.07
    if gaji_bruto >= 11_800_000:
        return 0.04 if status_ptkp.startswith("TK") else 0.03
    if gaji_bruto >= 10_000_000:
        return 0.03
    if gaji_bruto >= 8_500_000:
        return 0.02
    if gaji_bruto >= 7_200_000:
        return 0.015
    if gaji_bruto >= 5_400_000:
        return 0.01
    return 0.0


def calculate_slip_figures(
    gaji_pokok: float,
    tunjangan_tetap: float,
    total_jam_lembur: float,
    status_ptkp: str,
) -> dict[str, float]:
    """Hitung komponen bruto, BPJS, PPh 21 TER, dan gaji bersih."""
    upah_lembur = round((gaji_pokok * 1.5 / 173.0) * total_jam_lembur)
    gaji_bruto = round(gaji_pokok + tunjangan_tetap + upah_lembur)
    bpjs_tk = min(round(gaji_pokok * 0.02), 192_000)
    bpjs_kes = min(round(gaji_pokok * 0.01), 120_000)
    potongan_bpjs = min(bpjs_tk + bpjs_kes, 312_000)
    tarif_ter = compute_ter_rate(gaji_bruto, status_ptkp)
    potongan_pph21_ter = round(gaji_bruto * tarif_ter)
    gaji_bersih = round(gaji_bruto - potongan_bpjs - potongan_pph21_ter)
    return {
        "upah_lembur": float(upah_lembur),
        "gaji_bruto": float(gaji_bruto),
        "bpjs_tk": float(bpjs_tk),
        "bpjs_kes": float(bpjs_kes),
        "potongan_bpjs": float(potongan_bpjs),
        "potongan_pph21_ter": float(potongan_pph21_ter),
        "gaji_bersih": float(gaji_bersih),
        "tarif_ter_pct": round(tarif_ter * 100, 2),
    }


def get_itemized_components(conn: sqlite3.Connection, slip: dict[str, Any]) -> list[dict[str, Any]]:
    """Ambil rincian dari tbl_komponen_gaji; jika belum tersimpan, susun otomatis dari slip."""
    stored = rows_to_dicts(
        conn.execute(
            """
            SELECT id_komponen, id_slip, kode_komponen, nama_komponen, jenis_komponen, nominal
            FROM tbl_komponen_gaji
            WHERE id_slip = ?
            ORDER BY jenis_komponen ASC, nominal DESC
            """,
            (slip["id_slip"],),
        ).fetchall()
    )
    if stored:
        return stored

    gaji_pokok = float(slip["gaji_pokok"])
    tunj = float(slip["tunjangan_tetap"])
    lembur = float(slip["upah_lembur"])
    jam = float(slip["total_jam_lembur"])
    bpjs = float(slip["potongan_bpjs"])
    pph = float(slip["potongan_pph21_ter"])

    bpjs_kes = round(min(gaji_pokok * 0.01, 120_000, bpjs))
    bpjs_tk = max(0, round(bpjs - bpjs_kes))

    items = [
        {
            "id_komponen": f"AUTO-{slip['id_slip']}-1",
            "id_slip": slip["id_slip"],
            "kode_komponen": "GAPOK",
            "nama_komponen": "Gaji Pokok Bulanan",
            "jenis_komponen": "PENERIMAAN",
            "nominal": gaji_pokok,
        },
        {
            "id_komponen": f"AUTO-{slip['id_slip']}-2",
            "id_slip": slip["id_slip"],
            "kode_komponen": "TUNJ-JAB",
            "nama_komponen": "Tunjangan Tetap & Jabatan",
            "jenis_komponen": "PENERIMAAN",
            "nominal": tunj,
        },
    ]
    if lembur > 0:
        items.append(
            {
                "id_komponen": f"AUTO-{slip['id_slip']}-3",
                "id_slip": slip["id_slip"],
                "kode_komponen": "LEMBUR",
                "nama_komponen": f"Upah Lembur Terverifikasi 1/173 ({jam:.1f} Jam)",
                "jenis_komponen": "PENERIMAAN",
                "nominal": lembur,
            }
        )
    items.extend(
        [
            {
                "id_komponen": f"AUTO-{slip['id_slip']}-4",
                "id_slip": slip["id_slip"],
                "kode_komponen": "BPJS-TK",
                "nama_komponen": "Potongan BPJS Ketenagakerjaan (JHT 2%)",
                "jenis_komponen": "POTONGAN",
                "nominal": bpjs_tk,
            },
            {
                "id_komponen": f"AUTO-{slip['id_slip']}-5",
                "id_slip": slip["id_slip"],
                "kode_komponen": "BPJS-KES",
                "nama_komponen": "Potongan BPJS Kesehatan (1%)",
                "jenis_komponen": "POTONGAN",
                "nominal": bpjs_kes,
            },
            {
                "id_komponen": f"AUTO-{slip['id_slip']}-6",
                "id_slip": slip["id_slip"],
                "kode_komponen": "PPH21-TER",
                "nama_komponen": "Potongan Pajak PPh 21 Skema TER PP 58",
                "jenis_komponen": "POTONGAN",
                "nominal": pph,
            },
        ]
    )
    return items


def haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Hitung jarak antar dua koordinat GPS dalam meter."""
    r = 6_371_000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a)), 2)
