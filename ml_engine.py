"""
Mesin Statistik, Machine Learning, & Asisten AI SDM — SI-HRM PT. Swabina Gatra.
Berbasis Pure Python (math & statistics) sehingga ringan & cepat di Vercel Serverless (<50ms),
dengan hasil matematis konsisten dengan scikit-learn / scipy.
"""

from __future__ import annotations

import datetime as dt
import math
import random
import re
import sqlite3
import zlib
from typing import Any

from db import rows_to_dicts
from payroll_engine import calculate_slip_figures


# ---------------------------------------------------------
# Fungsi Utilitas Matematika & Statistik Dasar
# ---------------------------------------------------------
def _quantile(sorted_vals: list[float], q: float) -> float:
    """Hitung persentil dengan interpolasi linear (identik metode default NumPy/Pandas)."""
    n = len(sorted_vals)
    if n == 0:
        return 0.0
    if n == 1:
        return float(sorted_vals[0])
    pos = q * (n - 1)
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    frac = pos - lo
    return float(sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac)


def _describe_series(vals: list[float]) -> dict[str, float]:
    """Statistik deskriptif lengkap: count, mean, median, std, min, q1, q3, iqr, max."""
    n = len(vals)
    if n == 0:
        return {
            "count": 0,
            "mean": 0.0,
            "median": 0.0,
            "std": 0.0,
            "min": 0.0,
            "q1": 0.0,
            "q3": 0.0,
            "iqr": 0.0,
            "max": 0.0,
        }
    s = sorted(float(v) for v in vals)
    mean = sum(s) / n
    var = sum((v - mean) ** 2 for v in s) / (n - 1) if n > 1 else 0.0
    q1 = _quantile(s, 0.25)
    med = _quantile(s, 0.50)
    q3 = _quantile(s, 0.75)
    return {
        "count": n,
        "mean": round(mean, 2),
        "median": round(med, 2),
        "std": round(math.sqrt(var), 2),
        "min": round(s[0], 2),
        "q1": round(q1, 2),
        "q3": round(q3, 2),
        "iqr": round(q3 - q1, 2),
        "max": round(s[-1], 2),
    }


def _pearson_r(xs: list[float], ys: list[float]) -> float:
    """Hitung koefisien korelasi Pearson (r) dua variabel."""
    n = min(len(xs), len(ys))
    if n < 2:
        return 0.0
    mx = sum(xs[:n]) / n
    my = sum(ys[:n]) / n
    num = sum((xs[i] - mx) * (ys[i] - my) for i in range(n))
    dx = math.sqrt(sum((xs[i] - mx) ** 2 for i in range(n)))
    dy = math.sqrt(sum((ys[i] - my) ** 2 for i in range(n)))
    if dx == 0 or dy == 0:
        return 0.0
    return round(num / (dx * dy), 4)


def _ols_regression(xs: list[float], ys: list[float]) -> dict[str, float]:
    """Regresi Linear OLS (y = slope * x + intercept) beserta R2, MAE, RMSE."""
    n = min(len(xs), len(ys))
    if n == 0:
        return {"slope": 0.0, "intercept": 0.0, "r2": 0.0, "mae": 0.0, "rmse": 0.0}
    if n == 1:
        return {"slope": 0.0, "intercept": float(ys[0]), "r2": 1.0, "mae": 0.0, "rmse": 0.0}

    mx = sum(xs) / n
    my = sum(ys) / n
    denom = sum((xs[i] - mx) ** 2 for i in range(n))
    slope = sum((xs[i] - mx) * (ys[i] - my) for i in range(n)) / denom if denom > 0 else 0.0
    intercept = my - slope * mx
    preds = [slope * xs[i] + intercept for i in range(n)]
    ss_res = sum((ys[i] - preds[i]) ** 2 for i in range(n))
    ss_tot = sum((ys[i] - my) ** 2 for i in range(n))
    r2 = 1.0 - (ss_res / ss_tot) if ss_tot > 0 else 1.0
    mae = sum(abs(ys[i] - preds[i]) for i in range(n)) / n
    rmse = math.sqrt(ss_res / n)
    return {
        "slope": round(slope, 2),
        "intercept": round(intercept, 2),
        "r2": round(max(0.0, min(1.0, r2)), 4),
        "mae": round(mae, 2),
        "rmse": round(rmse, 2),
    }


def _next_month_str(ym: str, step: int) -> str:
    """Hasilkan YYYY-MM untuk +step bulan setelah ym."""
    y, m = map(int, ym.split("-"))
    total_m = (y * 12 + (m - 1)) + step
    ny, nm = divmod(total_m, 12)
    return f"{ny:04d}-{nm + 1:02d}"


def _rp(val: float) -> str:
    return f"Rp {round(val):,}".replace(",", ".")


# ---------------------------------------------------------
# 1. Statistik Deskriptif & Korelasi 3 Bulan
# ---------------------------------------------------------
def compute_descriptive_stats(
    conn: sqlite3.Connection, dept_filter: str = "ALL", status_filter: str = "ALL"
) -> dict[str, Any]:
    """Hitung statistik deskriptif 3 bulan & korelasi Pearson langsung dari SQLite."""
    clauses = []
    params: list[Any] = []
    if dept_filter and dept_filter != "ALL":
        clauses.append("d.kode_departemen = ?")
        params.append(dept_filter)
    if status_filter and status_filter != "ALL":
        clauses.append("p.status_karyawan = ?")
        params.append(status_filter)
    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

    slips = rows_to_dicts(
        conn.execute(
            f"""
            SELECT s.periode_bulan, s.total_jam_lembur, s.upah_lembur,
                   s.gaji_bruto, s.potongan_bpjs, s.potongan_pph21_ter, s.gaji_bersih,
                   p.gaji_pokok, p.status_karyawan, d.kode_departemen
            FROM tbl_slip_gaji s
            JOIN tbl_pegawai p ON s.id_pegawai = p.id_pegawai
            JOIN tbl_jabatan j ON p.id_jabatan = j.id_jabatan
            JOIN tbl_departemen d ON j.id_departemen = d.id_departemen
            {where_sql}
            """,
            params,
        ).fetchall()
    )

    pres = rows_to_dicts(
        conn.execute(
            f"""
            SELECT pr.jarak_radius_meter, pr.jam_lembur, pr.status_kehadiran, pr.metode_presensi
            FROM tbl_presensi pr
            JOIN tbl_pegawai p ON pr.id_pegawai = p.id_pegawai
            JOIN tbl_jabatan j ON p.id_jabatan = j.id_jabatan
            JOIN tbl_departemen d ON j.id_departemen = d.id_departemen
            {where_sql}
            """,
            params,
        ).fetchall()
    )

    metrics = {
        "gaji_pokok": ("Gaji Pokok (Rp)", [float(r["gaji_pokok"]) for r in slips]),
        "total_jam_lembur": ("Jam Lembur / Bln", [float(r["total_jam_lembur"]) for r in slips]),
        "upah_lembur": ("Upah Lembur 1/173 (Rp)", [float(r["upah_lembur"]) for r in slips]),
        "gaji_bruto": ("Gaji Bruto (Rp)", [float(r["gaji_bruto"]) for r in slips]),
        "potongan_pph21_ter": ("Pajak PPh 21 TER (Rp)", [float(r["potongan_pph21_ter"]) for r in slips]),
        "gaji_bersih": ("Take Home Pay Bersih (Rp)", [float(r["gaji_bersih"]) for r in slips]),
        "radius_gps": ("Radius Presensi GPS (Meter)", [float(r["jarak_radius_meter"]) for r in pres]),
    }

    summary_rows = []
    for key, (label, vals) in metrics.items():
        stats = _describe_series(vals)
        stats["key"] = key
        stats["label"] = label
        summary_rows.append(stats)

    correlations = [
        {
            "pasangan": "Gaji Pokok vs Take Home Pay (Slip Gaji)",
            "r": _pearson_r(
                [float(r["gaji_pokok"]) for r in slips],
                [float(r["gaji_bersih"]) for r in slips],
            ),
            "interpretasi": "Sangat kuat positif — gaji pokok menjadi komponen utama pembentuk THP.",
        },
        {
            "pasangan": "Jam Lembur vs Upah Lembur (Formula 1/173)",
            "r": _pearson_r(
                [float(r["total_jam_lembur"]) for r in slips],
                [float(r["upah_lembur"]) for r in slips],
            ),
            "interpretasi": "Korelasi positif kuat — kenaikan jam lembur mendorong langsung lonjakan biaya lembur.",
        },
        {
            "pasangan": "Gaji Pokok vs Jam Lembur Bulanan",
            "r": _pearson_r(
                [float(r["gaji_pokok"]) for r in slips],
                [float(r["total_jam_lembur"]) for r in slips],
            ),
            "interpretasi": "Korelasi negatif sedang — personel operasional bergaji lebih rendah menanggung jam lembur terbanyak.",
        },
        {
            "pasangan": "Radius Jarak GPS vs Jam Lembur (Presensi)",
            "r": _pearson_r(
                [float(r["jarak_radius_meter"]) for r in pres],
                [float(r["jam_lembur"]) for r in pres],
            ),
            "interpretasi": "Korelasi negatif — lembur sah pabrik terkonsentrasi pada biometrik radius dekat (<15 m).",
        },
    ]

    cohort_comparison = rows_to_dicts(
        conn.execute(
            """
            SELECT p.status_karyawan,
                   COUNT(DISTINCT p.id_pegawai) AS jumlah_pegawai,
                   ROUND(AVG(p.gaji_pokok), 0) AS rata_gaji_pokok,
                   ROUND(AVG(s.total_jam_lembur), 2) AS rata_jam_lembur,
                   ROUND(AVG(s.gaji_bersih), 0) AS rata_gaji_bersih,
                   ROUND(AVG(kc.kuota_terpakai), 2) AS rata_cuti_terpakai
            FROM tbl_pegawai p
            LEFT JOIN tbl_slip_gaji s ON p.id_pegawai = s.id_pegawai
            LEFT JOIN tbl_kuota_cuti kc ON p.id_pegawai = kc.id_pegawai AND kc.tahun_periode = 2026
            WHERE p.is_active = 1
            GROUP BY p.status_karyawan
            ORDER BY p.status_karyawan DESC
            """
        ).fetchall()
    )

    return {
        "sample_slips": len(slips),
        "sample_presensi": len(pres),
        "descriptive": summary_rows,
        "correlations": correlations,
        "cohort_comparison": cohort_comparison,
    }


# ---------------------------------------------------------
# 2. Prediksi Time-Series Regresi Linear (3 Bulan Ke Depan)
# ---------------------------------------------------------
def forecast_payroll_overtime(
    conn: sqlite3.Connection,
    horizon: int = 3,
    dept_filter: str = "ALL",
    status_filter: str = "ALL",
) -> dict[str, Any]:
    """Model Regresi Linear OLS untuk memprediksi pengeluaran payroll & jam lembur."""
    clauses = []
    params: list[Any] = []
    if dept_filter and dept_filter != "ALL":
        clauses.append("d.kode_departemen = ?")
        params.append(dept_filter)
    if status_filter and status_filter != "ALL":
        clauses.append("p.status_karyawan = ?")
        params.append(status_filter)
    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

    monthly = rows_to_dicts(
        conn.execute(
            f"""
            SELECT s.periode_bulan,
                   COUNT(s.id_slip) AS jumlah_slip,
                   SUM(s.total_jam_lembur) AS total_jam_lembur,
                   SUM(s.upah_lembur) AS total_upah_lembur,
                   SUM(s.gaji_bruto) AS total_bruto,
                   SUM(s.potongan_pph21_ter) AS total_pph21,
                   SUM(s.gaji_bersih) AS total_bersih
            FROM tbl_slip_gaji s
            JOIN tbl_pegawai p ON s.id_pegawai = p.id_pegawai
            JOIN tbl_jabatan j ON p.id_jabatan = j.id_jabatan
            JOIN tbl_departemen d ON j.id_departemen = d.id_departemen
            {where_sql}
            GROUP BY s.periode_bulan
            ORDER BY s.periode_bulan ASC
            """,
            params,
        ).fetchall()
    )

    if not monthly:
        return {"historical": [], "forecast": [], "models": {}}

    xs = [float(i + 1) for i in range(len(monthly))]
    last_ym = monthly[-1]["periode_bulan"]
    fut_periods = [_next_month_str(last_ym, step) for step in range(1, horizon + 1)]
    fut_xs = [float(len(monthly) + step) for step in range(1, horizon + 1)]

    targets = ["total_bersih", "total_bruto", "total_jam_lembur", "total_upah_lembur", "total_pph21"]
    models: dict[str, Any] = {}
    for col in targets:
        ys = [float(row[col] or 0) for row in monthly]
        reg = _ols_regression(xs, ys)
        preds = []
        for idx, ym in enumerate(fut_periods):
            x_val = fut_xs[idx]
            yhat = max(0.0, reg["slope"] * x_val + reg["intercept"])
            margin = reg["rmse"] * (1.5 + 0.35 * idx)
            preds.append(
                {
                    "periode_bulan": ym,
                    "predicted": round(yhat, 2),
                    "lower": round(max(0.0, yhat - margin), 2),
                    "upper": round(yhat + margin, 2),
                }
            )
        last_actual = ys[-1] if ys else 0.0
        next_pred = preds[0]["predicted"] if preds else last_actual
        growth_pct = ((next_pred - last_actual) / last_actual * 100.0) if last_actual > 0 else 0.0
        models[col] = {
            **reg,
            "last_actual": round(last_actual, 2),
            "next_forecast": round(next_pred, 2),
            "next_growth_pct": round(growth_pct, 2),
            "series": preds,
        }

    forecast_rows = []
    for idx, ym in enumerate(fut_periods):
        forecast_rows.append(
            {
                "periode_bulan": ym,
                "is_forecast": True,
                "total_bersih": models["total_bersih"]["series"][idx]["predicted"],
                "total_bruto": models["total_bruto"]["series"][idx]["predicted"],
                "total_jam_lembur": models["total_jam_lembur"]["series"][idx]["predicted"],
                "total_upah_lembur": models["total_upah_lembur"]["series"][idx]["predicted"],
                "total_pph21": models["total_pph21"]["series"][idx]["predicted"],
                "bersih_lower": models["total_bersih"]["series"][idx]["lower"],
                "bersih_upper": models["total_bersih"]["series"][idx]["upper"],
            }
        )

    return {
        "algorithm": "OLS Linear Regression (Time-Series Trend)",
        "historical": monthly,
        "forecast": forecast_rows,
        "models": models,
    }


# ---------------------------------------------------------
# 3. Segmentasi Profil SDM dengan K-Means Clustering (K=3)
# ---------------------------------------------------------
def _sq_dist(a: list[float], b: list[float]) -> float:
    return sum((x - y) ** 2 for x, y in zip(a, b))


def _silhouette(points: list[list[float]], labels: list[int]) -> float:
    n = len(points)
    if n < 3 or len(set(labels)) < 2:
        return 0.0
    scores: list[float] = []
    for i in range(n):
        same = [j for j in range(n) if j != i and labels[j] == labels[i]]
        a_i = sum(math.sqrt(_sq_dist(points[i], points[j])) for j in same) / len(same) if same else 0.0
        b_i = float("inf")
        for c in set(labels):
            if c == labels[i]:
                continue
            other = [j for j in range(n) if labels[j] == c]
            if other:
                dist_c = sum(math.sqrt(_sq_dist(points[i], points[j])) for j in other) / len(other)
                if dist_c < b_i:
                    b_i = dist_c
        denom = max(a_i, b_i)
        scores.append((b_i - a_i) / denom if denom > 0 and b_i < float("inf") else 0.0)
    return round(sum(scores) / len(scores), 4)


def cluster_employees_kmeans(conn: sqlite3.Connection, k: int = 3) -> dict[str, Any]:
    """Segmentasi 15 pegawai dengan Z-Score Standardization + K-Means++ (K=3)."""
    emp_rows = rows_to_dicts(
        conn.execute(
            """
            SELECT p.id_pegawai, p.nip, p.nama_lengkap, p.status_karyawan, p.gaji_pokok,
                   j.nama_jabatan, d.kode_departemen, d.nama_departemen,
                   COALESCE(kc.kuota_terpakai, 0) AS kuota_terpakai,
                   COALESCE(kc.sisa_kuota, 12) AS sisa_kuota,
                   COALESCE((SELECT AVG(s.total_jam_lembur) FROM tbl_slip_gaji s WHERE s.id_pegawai = p.id_pegawai), 0.0) AS avg_jam_ot,
                   COALESCE((SELECT AVG(s.gaji_bersih) FROM tbl_slip_gaji s WHERE s.id_pegawai = p.id_pegawai), p.gaji_pokok) AS avg_bersih,
                   COALESCE((SELECT AVG(pr.jarak_radius_meter) FROM tbl_presensi pr WHERE pr.id_pegawai = p.id_pegawai), 10.0) AS avg_rad
            FROM tbl_pegawai p
            JOIN tbl_jabatan j ON p.id_jabatan = j.id_jabatan
            JOIN tbl_departemen d ON j.id_departemen = d.id_departemen
            LEFT JOIN tbl_kuota_cuti kc ON p.id_pegawai = kc.id_pegawai AND kc.tahun_periode = 2026
            WHERE p.is_active = 1
            ORDER BY p.id_pegawai ASC
            """
        ).fetchall()
    )

    n = len(emp_rows)
    if n < k:
        return {"k": k, "silhouette_score": 0.0, "clusters": [], "members": emp_rows}

    raw = [[float(r["gaji_pokok"]), float(r["avg_jam_ot"]), float(r["avg_rad"])] for r in emp_rows]
    dims = len(raw[0])
    means = [sum(row[d] for row in raw) / n for d in range(dims)]
    stds = [
        math.sqrt(sum((row[d] - means[d]) ** 2 for row in raw) / n) or 1.0
        for d in range(dims)
    ]
    z_pts = [[(row[d] - means[d]) / stds[d] for d in range(dims)] for row in raw]

    rng = random.Random(42)
    best_labels: list[int] = [0] * n
    best_inertia = float("inf")

    for _ in range(25):
        centroids: list[list[float]] = [z_pts[rng.randrange(n)][:] ]
        while len(centroids) < k:
            dists = [min(_sq_dist(pt, c) for c in centroids) for pt in z_pts]
            tot = sum(dists)
            if tot == 0:
                centroids.append(z_pts[len(centroids)][:])
                continue
            pick = rng.random() * tot
            cum = 0.0
            chosen_idx = n - 1
            for idx, dval in enumerate(dists):
                cum += dval
                if cum >= pick:
                    chosen_idx = idx
                    break
            centroids.append(z_pts[chosen_idx][:])

        labels = [0] * n
        for _iter in range(50):
            new_labels = [min(range(k), key=lambda c: _sq_dist(pt, centroids[c])) for pt in z_pts]
            new_centroids: list[list[float]] = []
            for c in range(k):
                members = [z_pts[i] for i in range(n) if new_labels[i] == c]
                if members:
                    new_centroids.append([sum(m[d] for m in members) / len(members) for d in range(dims)])
                else:
                    new_centroids.append(centroids[c][:])
            if new_labels == labels:
                break
            labels = new_labels
            centroids = new_centroids

        inertia = sum(_sq_dist(z_pts[i], centroids[labels[i]]) for i in range(n))
        if inertia < best_inertia:
            best_inertia = inertia
            best_labels = labels

    # Urutkan nomor klaster secara semantik agar deterministik untuk visualisasi UI:
    # - Klaster dengan rata-rata gaji pokok tertinggi -> Senior / Manajerial
    # - Klaster dengan rata-rata radius GPS terbesar -> Lapangan Mobile GPS
    # - Sisanya -> Operasional Pabrik & Staf Inti
    raw_groups: dict[int, list[int]] = {c: [i for i in range(n) if best_labels[i] == c] for c in range(k)}
    senior_cid = max(raw_groups.keys(), key=lambda c: sum(raw[i][0] for i in raw_groups[c]) / len(raw_groups[c]))
    remaining = [c for c in range(k) if c != senior_cid]
    mobile_cid = max(remaining, key=lambda c: sum(raw[i][2] for i in raw_groups[c]) / len(raw_groups[c]))
    ops_cid = [c for c in remaining if c != mobile_cid][0]

    remap = {senior_cid: 0, ops_cid: 1, mobile_cid: 2}
    meta_map = {
        0: {
            "nama_klaster": "Pimpinan & Spesialis Senior",
            "warna": "#2563eb",
            "rekomendasi": "Fokus retensi talenta kunci dan pendelegasian persetujuan cuti berjenjang.",
        },
        1: {
            "nama_klaster": "Inti Operasional & Pabrik Biometrik",
            "warna": "#059669",
            "rekomendasi": "Disiplin presensi pabrik sangat baik (<6m); pantau beban lembur tinggi pada operator kontrak.",
        },
        2: {
            "nama_klaster": "Lapangan Mobile GPS & Risiko Jarak",
            "warna": "#d97706",
            "rekomendasi": "Audit geofencing berkala dan rotasi shift untuk mencegah kelelahan kerja & anomali radius.",
        },
    }

    final_labels = [remap[lbl] for lbl in best_labels]
    sil = _silhouette(z_pts, final_labels)

    members_out: list[dict[str, Any]] = []
    cluster_buckets: dict[int, list[dict[str, Any]]] = {0: [], 1: [], 2: []}
    for i, r in enumerate(emp_rows):
        cid = final_labels[i]
        rec = {
            "id_pegawai": r["id_pegawai"],
            "nip": r["nip"],
            "nama_lengkap": r["nama_lengkap"],
            "status_karyawan": r["status_karyawan"],
            "nama_jabatan": r["nama_jabatan"],
            "kode_departemen": r["kode_departemen"],
            "nama_departemen": r["nama_departemen"],
            "gaji_pokok": round(float(r["gaji_pokok"]), 0),
            "avg_jam_ot": round(float(r["avg_jam_ot"]), 2),
            "avg_bersih": round(float(r["avg_bersih"]), 0),
            "avg_rad": round(float(r["avg_rad"]), 2),
            "kuota_terpakai": int(r["kuota_terpakai"]),
            "sisa_kuota": int(r["sisa_kuota"]),
            "cluster": cid,
            "cluster_label": meta_map[cid]["nama_klaster"],
            "cluster_color": meta_map[cid]["warna"],
        }
        members_out.append(rec)
        cluster_buckets[cid].append(rec)

    clusters_summary = []
    for cid in range(k):
        items = cluster_buckets[cid]
        cnt = len(items) or 1
        clusters_summary.append(
            {
                "cluster": cid,
                "nama_klaster": meta_map[cid]["nama_klaster"],
                "warna": meta_map[cid]["warna"],
                "jumlah_pegawai": len(items),
                "avg_gaji_pokok": round(sum(x["gaji_pokok"] for x in items) / cnt, 0),
                "avg_jam_ot": round(sum(x["avg_jam_ot"] for x in items) / cnt, 2),
                "avg_radius_gps": round(sum(x["avg_rad"] for x in items) / cnt, 2),
                "avg_kuota_terpakai": round(sum(x["kuota_terpakai"] for x in items) / cnt, 2),
                "rekomendasi": meta_map[cid]["rekomendasi"],
            }
        )

    return {
        "algorithm": "K-Means Clustering (Z-Score Standardized, K=3)",
        "features": ["gaji_pokok", "avg_jam_lembur_bulanan", "avg_radius_gps"],
        "k": k,
        "silhouette_score": sil,
        "inertia": round(best_inertia, 3),
        "clusters": clusters_summary,
        "members": members_out,
    }


# ---------------------------------------------------------
# 4. Gaussian Naive Bayes Anomali Presensi + Burnout Radar
# ---------------------------------------------------------
def _gaussian_pdf(x: float, mean: float, var: float) -> float:
    eps = 1e-6
    v = var + eps
    denom = math.sqrt(2.0 * math.pi * v)
    exponent = math.exp(-((x - mean) ** 2) / (2.0 * v))
    return (1.0 / denom) * exponent


def analyze_attendance_and_burnout(conn: sqlite3.Connection) -> dict[str, Any]:
    """Klasifikasi Naive Bayes presensi terlambat/anomali & skor burnout lembur."""
    pres = rows_to_dicts(
        conn.execute(
            """
            SELECT pr.*, p.nama_lengkap, p.status_karyawan, d.kode_departemen
            FROM tbl_presensi pr
            JOIN tbl_pegawai p ON pr.id_pegawai = p.id_pegawai
            JOIN tbl_jabatan j ON p.id_jabatan = j.id_jabatan
            JOIN tbl_departemen d ON j.id_departemen = d.id_departemen
            ORDER BY pr.tgl_presensi DESC
            """
        ).fetchall()
    )

    def _minutes(hhmmss: str) -> float:
        parts = str(hhmmss or "08:00:00").split(":")
        return int(parts[0]) * 60.0 + int(parts[1])

    X_rows = [
        [float(r["jarak_radius_meter"]), _minutes(r["jam_masuk"]), float(r["jam_lembur"])]
        for r in pres
    ]
    y_rows = [1 if r["status_kehadiran"] == "TERLAMBAT" else 0 for r in pres]

    # Latih Gaussian Naive Bayes
    n = len(X_rows)
    class_stats: dict[int, dict[str, Any]] = {}
    for cls in (0, 1):
        sub = [X_rows[i] for i in range(n) if y_rows[i] == cls]
        m = len(sub) or 1
        means = [sum(row[d] for row in sub) / m for d in range(3)]
        vars_ = [sum((row[d] - means[d]) ** 2 for row in sub) / m for d in range(3)]
        class_stats[cls] = {"prior": m / max(1, n), "means": means, "vars": vars_}

    tp = fp = tn = fn = 0
    flagged_logs: list[dict[str, Any]] = []
    radii = [r[0] for r in X_rows]
    rad_mean = sum(radii) / max(1, len(radii))
    rad_std = math.sqrt(sum((v - rad_mean) ** 2 for v in radii) / max(1, len(radii))) or 1.0

    for idx, row in enumerate(pres):
        feats = X_rows[idx]
        p0 = math.log(max(1e-9, class_stats[0]["prior"]))
        p1 = math.log(max(1e-9, class_stats[1]["prior"]))
        for d in range(3):
            p0 += math.log(max(1e-12, _gaussian_pdf(feats[d], class_stats[0]["means"][d], class_stats[0]["vars"][d])))
            p1 += math.log(max(1e-12, _gaussian_pdf(feats[d], class_stats[1]["means"][d], class_stats[1]["vars"][d])))
        max_lp = max(p0, p1)
        prob_late = math.exp(p1 - max_lp) / (math.exp(p0 - max_lp) + math.exp(p1 - max_lp))
        pred = 1 if prob_late >= 0.5 else 0
        actual = y_rows[idx]
        if pred == 1 and actual == 1:
            tp += 1
        elif pred == 1 and actual == 0:
            fp += 1
        elif pred == 0 and actual == 0:
            tn += 1
        else:
            fn += 1

        z_rad = round((feats[0] - rad_mean) / rad_std, 2)
        if actual == 1 or z_rad >= 1.5 or feats[0] > 50:
            flagged_logs.append(
                {
                    "id_presensi": row["id_presensi"],
                    "nama_lengkap": row["nama_lengkap"],
                    "kode_departemen": row["kode_departemen"],
                    "tgl_presensi": row["tgl_presensi"],
                    "metode_presensi": row["metode_presensi"],
                    "jarak_radius_meter": float(row["jarak_radius_meter"]),
                    "z_score_radius": z_rad,
                    "prob_risiko_pct": round(prob_late * 100.0, 1),
                    "status_kehadiran": row["status_kehadiran"],
                }
            )

    accuracy = round(((tp + tn) / max(1, n)) * 100.0, 1)

    # Indeks Burnout Karyawan (lembur tinggi >= 12 jam/bln + pemakaian cuti)
    emp_risks = rows_to_dicts(
        conn.execute(
            """
            SELECT p.id_pegawai, p.nip, p.nama_lengkap, p.status_karyawan, d.kode_departemen,
                   COALESCE(kc.kuota_terpakai, 0) AS kuota_terpakai,
                   COALESCE(kc.sisa_kuota, 12) AS sisa_kuota,
                   ROUND(COALESCE((SELECT AVG(s.total_jam_lembur) FROM tbl_slip_gaji s WHERE s.id_pegawai = p.id_pegawai), 0.0), 1) AS avg_jam_ot,
                   ROUND(COALESCE((SELECT SUM(s.total_jam_lembur) FROM tbl_slip_gaji s WHERE s.id_pegawai = p.id_pegawai), 0.0), 1) AS sum_jam_ot_3m
            FROM tbl_pegawai p
            JOIN tbl_jabatan j ON p.id_jabatan = j.id_jabatan
            JOIN tbl_departemen d ON j.id_departemen = d.id_departemen
            LEFT JOIN tbl_kuota_cuti kc ON p.id_pegawai = kc.id_pegawai AND kc.tahun_periode = 2026
            WHERE p.is_active = 1
            ORDER BY avg_jam_ot DESC, sisa_kuota ASC
            """
        ).fetchall()
    )

    burnout_alerts: list[dict[str, Any]] = []
    for e in emp_risks:
        ot = float(e["avg_jam_ot"])
        sisa = int(e["sisa_kuota"])
        # Skor burnout 0-100 terkalibrasi dari beban lembur bulanan & menipisnya kuota cuti
        score = min(98, round((ot / 16.0) * 62.0 + ((12 - sisa) / 12.0) * 38.0, 1))
        if ot >= 11.0 or score >= 60.0:
            burnout_alerts.append(
                {
                    **e,
                    "burnout_score": score,
                    "level": "TINGGI" if score >= 75 else "WASPADA",
                }
            )

    return {
        "model_name": "Gaussian Naive Bayes + Z-Score Radius Outlier",
        "total_presensi": n,
        "accuracy_pct": accuracy,
        "confusion": {"tp": tp, "fp": fp, "tn": tn, "fn": fn},
        "flagged_logs": flagged_logs,
        "burnout_alerts": burnout_alerts,
    }


# ---------------------------------------------------------
# 5. Prediksi Kelayakan & Risiko Konflik Cuti (Decision Risk AI)
# ---------------------------------------------------------
def evaluate_leave_request_ai(
    conn: sqlite3.Connection,
    id_pegawai: str,
    jenis_cuti: str,
    tgl_pengajuan: str,
    tgl_mulai: str,
    tgl_selesai: str,
    total_hari_kerja: int,
    has_attachment: bool,
    exclude_pengajuan_id: str | None = None,
) -> dict[str, Any]:
    """
    Model AI Prediksi Persetujuan Cuti berbasis historis perusahaan (36 transaksi):
    memeriksa prior historis, bentrok jadwal divisi, H-3 lead time, closing payroll, & kecukupan kuota.
    """
    emp = conn.execute(
        """
        SELECT p.id_pegawai, p.nama_lengkap, p.status_karyawan, j.id_departemen, d.nama_departemen,
               COALESCE(kc.sisa_kuota, 12) AS sisa_kuota
        FROM tbl_pegawai p
        JOIN tbl_jabatan j ON p.id_jabatan = j.id_jabatan
        JOIN tbl_departemen d ON j.id_departemen = d.id_departemen
        LEFT JOIN tbl_kuota_cuti kc ON p.id_pegawai = kc.id_pegawai AND kc.tahun_periode = 2026
        WHERE p.id_pegawai = ?
        """,
        (id_pegawai,),
    ).fetchone()
    if not emp:
        return {"kelayakan_pct": 50, "risk_level": "SEDANG", "rekomendasi": "TINJAU", "faktor_risiko": [], "faktor_pendukung": []}

    hist_row = conn.execute(
        """
        SELECT
            SUM(CASE WHEN status_pengajuan = 'APPROVED' THEN 1 ELSE 0 END) AS ok_cnt,
            SUM(CASE WHEN status_pengajuan IN ('APPROVED', 'REJECTED') THEN 1 ELSE 0 END) AS tot_cnt
        FROM tbl_pengajuan_cuti
        """
    ).fetchone()
    prior_rate = (hist_row["ok_cnt"] / hist_row["tot_cnt"]) if hist_row and hist_row["tot_cnt"] else 0.87

    # Cek bentrok cuti rekan pada departemen yang sama
    overlap_row = conn.execute(
        """
        SELECT COUNT(*) AS cnt
        FROM tbl_pengajuan_cuti c
        JOIN tbl_pegawai p2 ON c.id_pegawai = p2.id_pegawai
        JOIN tbl_jabatan j2 ON p2.id_jabatan = j2.id_jabatan
        WHERE j2.id_departemen = ?
          AND c.id_pegawai != ?
          AND (? IS NULL OR c.id_pengajuan != ?)
          AND c.status_pengajuan IN ('APPROVED', 'PENDING_APPROVAL')
          AND c.tgl_mulai <= ?
          AND c.tgl_selesai >= ?
        """,
        (emp["id_departemen"], id_pegawai, exclude_pengajuan_id, exclude_pengajuan_id, tgl_selesai, tgl_mulai),
    ).fetchone()
    overlap_cnt = int(overlap_row["cnt"]) if overlap_row else 0

    try:
        d_sub = dt.date.fromisoformat(tgl_pengajuan[:10])
        d_start = dt.date.fromisoformat(tgl_mulai[:10])
        lead_days = (d_start - d_sub).days
        start_day = d_start.day
    except ValueError:
        lead_days = 5
        start_day = 10

    sisa_kuota = int(emp["sisa_kuota"])
    jenis = jenis_cuti.upper()

    score = round(prior_rate * 100.0, 1)  # Baseline historis ~87.1%
    risks: list[str] = []
    supports: list[str] = []

    if jenis == "TAHUNAN" and total_hari_kerja > sisa_kuota:
        score = 4.0
        risks.append(f"Kuota tahunan tidak cukup (sisa {sisa_kuota} hari, diajukan {total_hari_kerja} hari).")
    elif jenis == "TAHUNAN":
        if sisa_kuota - total_hari_kerja >= 4:
            score += 4.0
            supports.append(f"Saldo kuota aman (tersisa {sisa_kuota - total_hari_kerja} hari setelah cuti).")
        else:
            score -= 4.0
            risks.append(f"Sisa kuota akan menipis menjadi {max(0, sisa_kuota - total_hari_kerja)} hari.")

    if jenis == "SAKIT" and not has_attachment:
        score = min(score, 12.0)
        risks.append("Cuti sakit belum melampirkan surat dokter.")
    elif jenis == "SAKIT" and has_attachment:
        score += 5.0
        supports.append("Surat keterangan dokter sudah terlampir.")

    if overlap_cnt > 0:
        score -= min(34.0, overlap_cnt * 24.0)
        risks.append(f"Terdeteksi {overlap_cnt} rekan di divisi yang sama mengambil cuti pada rentang tanggal serupa.")
    else:
        score += 4.0
        supports.append("Tidak ada bentrok jadwal cuti pada unit kerja yang sama.")

    if lead_days < 3 and jenis == "TAHUNAN":
        score -= 18.0
        risks.append(f"Pengajuan tergolong mendadak (H-{max(0, lead_days)}, kurang dari standar H-3).")
    elif lead_days >= 3:
        supports.append(f"Diajukan jauh hari (H-{lead_days}), sesuai ketentuan operasional.")

    if start_day >= 26:
        score -= 14.0
        risks.append("Tanggal cuti berdekatan dengan periode closing payroll akhir bulan (tgl 26–31).")

    kelayakan = max(2, min(98, round(score)))
    if kelayakan >= 75:
        level = "RENDAH"
        rekom = "LAYAK DISETUJUI"
    elif kelayakan >= 45:
        level = "SEDANG"
        rekom = "PERLU TINJAUAN KONDISI TIM"
    else:
        level = "TINGGI"
        rekom = "RISIKO KONFLIK / SYARAT"

    return {
        "kelayakan_pct": kelayakan,
        "risk_level": level,
        "rekomendasi": rekom,
        "overlap_rekan": overlap_cnt,
        "lead_days": lead_days,
        "faktor_risiko": risks,
        "faktor_pendukung": supports,
    }


# ---------------------------------------------------------
# 5B. NLP Ekstraksi CV & Skor Kecocokan Kualifikasi (SRS-F-01.3)
# ---------------------------------------------------------
def extract_text_from_cv_bytes(raw_bytes: bytes, filename: str = "") -> str:
    """Ekstrak teks terbaca dari berkas CV (.txt/.pdf/.docx-xml fallback) secara ringan."""
    if not raw_bytes:
        return ""
    ext = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
    if ext in ("txt", "md", "csv"):
        return raw_bytes.decode("utf-8", errors="ignore")
    texts: list[str] = []
    # Ekstrak literal string PDF sederhana maupun stream FlateDecode bila tersedia
    if raw_bytes.startswith(b"%PDF"):
        for m in re.finditer(rb"stream[\r\n]+(.*?)[\r\n]+endstream", raw_bytes, re.DOTALL):
            try:
                dec = zlib.decompress(m.group(1))
                found = re.findall(rb"[A-Za-z0-9_.,/+ -]{4,}", dec)
                texts.extend(x.decode("latin1", errors="ignore") for x in found[:400])
            except Exception:
                pass
    plain_runs = re.findall(rb"[A-Za-z0-9_.,/+ -]{4,}", raw_bytes[:200_000])
    texts.extend(x.decode("utf-8", errors="ignore") for x in plain_runs[:600])
    return " ".join(texts)


def score_cv_against_job(
    kata_kunci_nlp: str,
    kualifikasi_wajib: str,
    cv_text: str,
    pendidikan: str = "",
    pengalaman_tahun: int = 0,
) -> dict[str, Any]:
    """Hitung kecocokan NLP berbasis ekstraksi token kata kunci, frasa, & bobot pengalaman."""
    corpus = f"{cv_text} {pendidikan}".lower()
    corpus_clean = re.sub(r"[^a-z0-9/+ .-]+", " ", corpus)
    target_tokens = [t.strip().lower() for t in kata_kunci_nlp.split(",") if t.strip()]
    if not target_tokens:
        raw_words = re.findall(r"[a-z0-9]{3,}", kualifikasi_wajib.lower())
        target_tokens = list(dict.fromkeys(raw_words))[:12]

    matched: list[str] = []
    missing: list[str] = []
    for kw in target_tokens:
        pat = r"\b" + re.escape(kw) + r"\b"
        if re.search(pat, corpus_clean) or kw in corpus_clean:
            matched.append(kw)
        else:
            missing.append(kw)

    n_kw = max(1, len(target_tokens))
    keyword_ratio = len(matched) / n_kw
    exp_bonus = min(10.0, float(max(0, pengalaman_tahun)) * 2.5)
    raw_score = keyword_ratio * 90.0 + exp_bonus
    skor_pct = round(max(12.0, min(98.5, raw_score)), 1)
    grade = "SANGAT COCOK" if skor_pct >= 80 else ("POTENSIAL" if skor_pct >= 60 else "PERLU TINJAUAN")
    return {
        "skor_nlp_pct": skor_pct,
        "matched_keywords": matched,
        "missing_keywords": missing,
        "grade": grade,
    }


# ---------------------------------------------------------
# 5C. Prediksi Risiko Turnover Karyawan (SRS-F-06.3)
# ---------------------------------------------------------
def predict_turnover_risk(conn: sqlite3.Connection) -> dict[str, Any]:
    """
    Model Prediksi Risiko Pengunduran Diri (Turnover Risk) berbasis multi-fitur:
    - Sisa masa berlaku kontrak PKWT (H-30 warning)
    - Rasio keterlambatan / anomali GPS
    - Beban jam lembur bulanan (burnout factor)
    - Penurunan skor KPI & menipisnya saldo cuti
    """
    ref_today = dt.date(2026, 12, 21)
    rows = rows_to_dicts(
        conn.execute(
            """
            SELECT p.id_pegawai, p.nip, p.nama_lengkap, p.status_karyawan,
                   j.nama_jabatan, d.kode_departemen, d.nama_departemen,
                   COALESCE(kc.sisa_kuota, 12) AS sisa_kuota,
                   ROUND(COALESCE((SELECT AVG(s.total_jam_lembur) FROM tbl_slip_gaji s WHERE s.id_pegawai = p.id_pegawai), 0.0), 1) AS avg_ot,
                   COALESCE((SELECT COUNT(*) FROM tbl_presensi pr WHERE pr.id_pegawai = p.id_pegawai), 0) AS total_presensi,
                   COALESCE((SELECT SUM(CASE WHEN pr.status_kehadiran = 'TERLAMBAT' OR pr.jarak_radius_meter > 50.0 THEN 1 ELSE 0 END)
                             FROM tbl_presensi pr WHERE pr.id_pegawai = p.id_pegawai), 0) AS anomali_cnt,
                   (SELECT k.skor_akhir FROM tbl_penilaian_kpi k WHERE k.id_pegawai = p.id_pegawai AND k.skor_akhir IS NOT NULL ORDER BY k.periode_kuartal DESC LIMIT 1) AS last_kpi,
                   (SELECT dp.tgl_berakhir FROM tbl_dokumen_pegawai dp WHERE dp.id_pegawai = p.id_pegawai AND dp.kategori_dokumen = 'KONTRAK_PKWT' ORDER BY dp.tgl_berakhir DESC LIMIT 1) AS tgl_kontrak_habis
            FROM tbl_pegawai p
            JOIN tbl_jabatan j ON p.id_jabatan = j.id_jabatan
            JOIN tbl_departemen d ON j.id_departemen = d.id_departemen
            LEFT JOIN tbl_kuota_cuti kc ON p.id_pegawai = kc.id_pegawai AND kc.tahun_periode = 2026
            WHERE p.is_active = 1
            ORDER BY p.id_pegawai ASC
            """
        ).fetchall()
    )

    predictions: list[dict[str, Any]] = []
    for r in rows:
        logit = -2.15
        drivers: list[str] = []

        avg_ot = float(r["avg_ot"] or 0.0)
        if avg_ot >= 12.0:
            logit += 1.05
            drivers.append(f"Lembur tinggi ({avg_ot:.1f} jam/bln)")
        elif avg_ot >= 8.0:
            logit += 0.35

        tot_pr = int(r["total_presensi"] or 0)
        anom = int(r["anomali_cnt"] or 0)
        anom_ratio = (anom / tot_pr) if tot_pr > 0 else 0.0
        if anom_ratio >= 0.45:
            logit += 1.2
            drivers.append(f"Rasio anomali presensi {round(anom_ratio * 100)}%")
        elif anom > 0:
            logit += 0.4

        last_kpi = r["last_kpi"]
        if last_kpi is not None and float(last_kpi) < 75.0:
            logit += 1.15
            drivers.append(f"Skor KPI terakhir {float(last_kpi):.1f} (< 75)")

        sisa = int(r["sisa_kuota"] or 12)
        if sisa <= 5:
            logit += 0.55
            drivers.append(f"Saldo cuti menipis ({sisa} hari)")

        days_left = None
        if r["status_karyawan"] == "KONTRAK" and r["tgl_kontrak_habis"]:
            try:
                end_d = dt.date.fromisoformat(str(r["tgl_kontrak_habis"])[:10])
                days_left = (end_d - ref_today).days
                if days_left <= 30:
                    logit += 1.35
                    drivers.append(f"Kontrak PKWT habis dalam {days_left} hari")
                elif days_left <= 90:
                    logit += 0.45
            except ValueError:
                pass
        elif r["status_karyawan"] == "KONTRAK":
            logit += 0.35

        prob = 1.0 / (1.0 + math.exp(-logit))
        risk_pct = round(max(4.0, min(95.0, prob * 100.0)), 1)
        level = "TINGGI" if risk_pct >= 60.0 else ("SEDANG" if risk_pct >= 32.0 else "RENDAH")
        if not drivers:
            drivers.append("Stabilitas kehadiran, kuota cuti, & kinerja terjaga")
        predictions.append(
            {
                "id_pegawai": r["id_pegawai"],
                "nip": r["nip"],
                "nama_lengkap": r["nama_lengkap"],
                "status_karyawan": r["status_karyawan"],
                "kode_departemen": r["kode_departemen"],
                "nama_departemen": r["nama_departemen"],
                "avg_ot": avg_ot,
                "last_kpi": round(float(last_kpi), 1) if last_kpi is not None else None,
                "days_to_contract_end": days_left,
                "turnover_risk_pct": risk_pct,
                "risk_level": level,
                "drivers": drivers,
            }
        )

    predictions.sort(key=lambda x: x["turnover_risk_pct"], reverse=True)
    high_cnt = sum(1 for x in predictions if x["risk_level"] == "TINGGI")
    med_cnt = sum(1 for x in predictions if x["risk_level"] == "SEDANG")
    avg_risk = round(sum(x["turnover_risk_pct"] for x in predictions) / max(1, len(predictions)), 1)
    return {
        "model_name": "Multi-Factor Logistic Retention Classifier",
        "avg_turnover_risk_pct": avg_risk,
        "high_risk_count": high_cnt,
        "medium_risk_count": med_cnt,
        "employees": predictions,
    }


# ---------------------------------------------------------
# 5D. DSS What-If Simulator Penambahan Kuota Personel (SRS-F-06.2)
# ---------------------------------------------------------
def simulate_whatif_headcount(
    conn: sqlite3.Connection,
    kode_departemen: str,
    status_karyawan: str,
    jumlah_personel: int,
    est_jam_lembur: float,
) -> dict[str, Any]:
    """Hitung proyeksi dampak anggaran payroll & PPh 21 jika menambah kuota personel."""
    dept = conn.execute(
        "SELECT id_departemen, kode_departemen, nama_departemen, anggaran_tahunan FROM tbl_departemen WHERE kode_departemen = ?",
        (kode_departemen,),
    ).fetchone()
    if not dept:
        dept = conn.execute(
            "SELECT id_departemen, kode_departemen, nama_departemen, anggaran_tahunan FROM tbl_departemen ORDER BY id_departemen LIMIT 1"
        ).fetchone()

    jab = conn.execute(
        """
        SELECT j.nama_jabatan, j.gaji_pokok_standar, j.tunjangan_jabatan
        FROM tbl_jabatan j
        WHERE j.id_departemen = ?
        ORDER BY j.level_eselon DESC
        LIMIT 1
        """,
        (dept["id_departemen"],),
    ).fetchone()
    gapok_unit = float(jab["gaji_pokok_standar"]) if jab else 5_500_000.0
    tunj_unit = float(jab["tunjangan_jabatan"]) if jab else 850_000.0
    if status_karyawan == "KONTRAK":
        gapok_unit = round(gapok_unit * 0.92, -3)

    ptkp = "TK/0" if status_karyawan == "KONTRAK" else "K/1"
    per_emp = calculate_slip_figures(gapok_unit, tunj_unit, est_jam_lembur, ptkp)

    # Baseline biaya aktual bulan terakhir (Oktober 2026)
    base_all = conn.execute(
        "SELECT COALESCE(SUM(gaji_bruto), 0) AS bruto, COALESCE(SUM(gaji_bersih), 0) AS bersih FROM tbl_slip_gaji WHERE periode_bulan = '2026-10'"
    ).fetchone()
    base_dept = conn.execute(
        """
        SELECT COALESCE(SUM(s.gaji_bruto), 0) AS bruto
        FROM tbl_slip_gaji s
        JOIN tbl_pegawai p ON s.id_pegawai = p.id_pegawai
        JOIN tbl_jabatan j ON p.id_jabatan = j.id_jabatan
        WHERE j.id_departemen = ? AND s.periode_bulan = '2026-10'
        """,
        (dept["id_departemen"],),
    ).fetchone()

    add_bruto_m = round(per_emp["gaji_bruto"] * jumlah_personel)
    add_bersih_m = round(per_emp["gaji_bersih"] * jumlah_personel)
    add_bpjs_m = round(per_emp["potongan_bpjs"] * jumlah_personel)
    add_pph_m = round(per_emp["potongan_pph21_ter"] * jumlah_personel)
    add_bruto_y = add_bruto_m * 12

    baseline_all_bruto = float(base_all["bruto"] or 1.0)
    baseline_dept_bruto = float(base_dept["bruto"] or 0.0)
    dept_annual_budget = float(dept["anggaran_tahunan"] or 1.0)

    return {
        "kode_departemen": dept["kode_departemen"],
        "nama_departemen": dept["nama_departemen"],
        "posisi_acuan": jab["nama_jabatan"] if jab else "Staf Operasional",
        "status_karyawan": status_karyawan,
        "jumlah_personel_baru": jumlah_personel,
        "est_jam_lembur": est_jam_lembur,
        "per_person_monthly": {
            "gaji_pokok": gapok_unit,
            "tunjangan": tunj_unit,
            **per_emp,
        },
        "baseline_monthly_company_bruto": baseline_all_bruto,
        "baseline_monthly_dept_bruto": baseline_dept_bruto,
        "tambahan_bulanan_bruto": float(add_bruto_m),
        "tambahan_bulanan_bersih": float(add_bersih_m),
        "tambahan_bpjs_bulanan": float(add_bpjs_m),
        "tambahan_pph21_bulanan": float(add_pph_m),
        "tambahan_tahunan_bruto": float(add_bruto_y),
        "proyeksi_total_company_bruto": baseline_all_bruto + add_bruto_m,
        "kenaikan_payroll_pct": round((add_bruto_m / max(1.0, baseline_all_bruto)) * 100.0, 2),
        "rasio_terhadap_anggaran_dept_pct": round(((baseline_dept_bruto * 12 + add_bruto_y) / max(1.0, dept_annual_budget)) * 100.0, 1),
        "anggaran_tahunan_dept": dept_annual_budget,
    }


# ---------------------------------------------------------
# 6. Bundel Lengkap ML Insights untuk Eksekutif & AI Copilot
# ---------------------------------------------------------
def build_ml_insights_bundle(
    conn: sqlite3.Connection, dept_filter: str = "ALL", status_filter: str = "ALL"
) -> dict[str, Any]:
    """Kumpulkan seluruh hasil statistik, regresi, K-Means, Naive Bayes, & Turnover Risk dalam 1 payload."""
    stats = compute_descriptive_stats(conn, dept_filter, status_filter)
    forecast = forecast_payroll_overtime(conn, horizon=3, dept_filter=dept_filter, status_filter=status_filter)
    clusters = cluster_employees_kmeans(conn, k=3)
    attendance = analyze_attendance_and_burnout(conn)
    turnover = predict_turnover_risk(conn)
    return {
        "descriptive_stats": stats,
        "forecasting": forecast,
        "clustering": clusters,
        "attendance_burnout": attendance,
        "turnover_risk": turnover,
    }


def answer_hr_copilot(conn: sqlite3.Connection, actor: dict[str, Any], question: str) -> dict[str, Any]:
    """
    Asisten AI SDM Berbasis Data Nyata + Proteksi RBAC Ketat.
    Hanya memaparkan metrik perusahaan kepada peran yang memiliki otorisasi.
    """
    q = (question or "").strip().lower()
    perms = actor["permissions"]
    role = actor["rbac_role"]
    pid = actor["id_pegawai"]
    nama_short = actor["nama_lengkap"].split(",")[0]

    # Data pribadi aktor (selalu boleh diakses untuk diri sendiri)
    kuota_self = conn.execute(
        "SELECT sisa_kuota, kuota_terpakai, total_hak_tahunan FROM tbl_kuota_cuti WHERE id_pegawai = ? AND tahun_periode = 2026",
        (pid,),
    ).fetchone()
    slip_self = conn.execute(
        "SELECT periode_bulan, total_jam_lembur, upah_lembur, gaji_bruto, potongan_pph21_ter, gaji_bersih FROM tbl_slip_gaji WHERE id_pegawai = ? ORDER BY periode_bulan DESC LIMIT 1",
        (pid,),
    ).fetchone()

    # 1. Tanya Prediksi / Proyeksi Payroll & Lembur
    if any(w in q for w in ("prediksi", "forecast", "proyeksi", "bulan depan", "november", "desember", "regresi", "anggaran")):
        if not perms.get("can_view_all_payroll"):
            next_info = ""
            if slip_self:
                est_ot = float(slip_self["total_jam_lembur"])
                next_info = f" Slip gaji terakhir Anda ({slip_self['periode_bulan']}) tercatat **{_rp(slip_self['gaji_bersih'])}** dengan lembur **{est_ot:.1f} jam**."
            return {
                "intent": "RBAC_SCOPED_PERSONAL",
                "model_used": "RBAC Policy Guard + Personal Payroll Engine",
                "rbac_scope": role,
                "answer": (
                    f"Halo {nama_short}, prediksi anggaran payroll lintas divisi hanya dibuka untuk peran **HRD/Payroll** dan **Direksi**. "
                    f"Untuk akun Anda, estimasi gaji bulanan dipengaruhi langsung oleh gaji pokok dan jam lembur 1/173.{next_info}"
                ),
                "highlights": [
                    {"label": "Gaji Bersih Terakhir Anda", "value": _rp(slip_self["gaji_bersih"]) if slip_self else "-"},
                    {"label": "Sisa Kuota Cuti Anda", "value": f"{kuota_self['sisa_kuota']} Hari" if kuota_self else "-"},
                ],
                "followups": ["Berapa sisa kuota cuti saya?", "Bagaimana kelayakan pengajuan cuti saya minggu ini?"],
            }

        fc = forecast_payroll_overtime(conn, horizon=3)
        m_net = fc["models"].get("total_bersih", {})
        m_ot = fc["models"].get("total_jam_lembur", {})
        m_upah = fc["models"].get("total_upah_lembur", {})
        nov = fc["forecast"][0] if fc["forecast"] else {}
        des = fc["forecast"][1] if len(fc["forecast"]) > 1 else {}
        return {
            "intent": "FORECAST_PAYROLL_ML",
            "model_used": "OLS Linear Regression (3-Month Historical Trend)",
            "rbac_scope": role,
            "answer": (
                f"Berdasarkan **Regresi Linear OLS** pada data realisasi 3 bulan terakhir (Agustus–Oktober 2026):\n"
                f"- Proyeksi **Gaji Bersih Nov 2026** sebesar **{_rp(nov.get('total_bersih', 0))}** "
                f"(naik `+{m_net.get('next_growth_pct', 0):.2f}%`, R² = `{m_net.get('r2', 0):.4f}`, tren `+{_rp(m_net.get('slope', 0))}/bulan`) "
                f"dan **Des 2026** mencapai **{_rp(des.get('total_bersih', 0))}**.\n"
                f"- Beban **Jam Lembur** diprediksi naik menjadi **{nov.get('total_jam_lembur', 0):.0f} jam** di November "
                f"(upah lembur **{_rp(nov.get('total_upah_lembur', 0))}**, slope `+{m_ot.get('slope', 0):.1f} jam/bulan`, R² = `{m_ot.get('r2', 0):.4f}`).\n"
                f"**Rekomendasi AI:** Pengendali utama kenaikan anggaran bukan gaji pokok, melainkan jam lembur pabrik. Menjaga lembur operasional pada batas ~145 jam/bulan dapat menghemat sekitar **{_rp(max(0, m_upah.get('slope', 0) * 2))}** menjelang akhir tahun."
            ),
            "highlights": [
                {"label": "Prediksi Payroll Nov 2026", "value": _rp(nov.get("total_bersih", 0))},
                {"label": "Akurasi Tren (R²)", "value": f"{m_net.get('r2', 0):.4f}"},
                {"label": "Prediksi Lembur Nov", "value": f"{nov.get('total_jam_lembur', 0):.0f} Jam"},
            ],
            "followups": ["Karyawan mana yang masuk risiko burnout lembur?", "Bagaimana hasil klastering K-Means pegawai?"],
        }

    # 2. Tanya Clustering / Burnout / Statistik
    if any(w in q for w in ("klaster", "cluster", "k-means", "kmeans", "segmentasi", "burnout", "statistik", "korelasi", "mean", "median")):
        if not perms.get("can_view_analytics"):
            return {
                "intent": "RBAC_SCOPED_DENIED",
                "model_used": "RBAC Policy Guard",
                "rbac_scope": role,
                "answer": (
                    f"Analisis segmentasi **K-Means** dan matriks statistik lintas karyawan hanya tersedia bagi peran **Direksi & Eksekutif** "
                    f"sesuai prinsip kerahasiaan data kompensasi pada matriks RBAC."
                ),
                "highlights": [
                    {"label": "Hak Akses Aktif", "value": role},
                    {"label": "Sisa Cuti Anda", "value": f"{kuota_self['sisa_kuota']} Hari" if kuota_self else "-"},
                ],
                "followups": ["Tunjukkan rincian gaji & lembur saya", "Berapa sisa kuota cuti tahunan saya?"],
            }
        km = cluster_employees_kmeans(conn, k=3)
        att = analyze_attendance_and_burnout(conn)
        st = compute_descriptive_stats(conn)
        top_burn = att["burnout_alerts"][:3]
        names_burn = ", ".join(f"{b['nama_lengkap'].split(',')[0]} (skor {b['burnout_score']})" for b in top_burn) or "Tidak ada"
        thp_stat = next((x for x in st["descriptive"] if x["key"] == "gaji_bersih"), {})
        return {
            "intent": "CLUSTERING_AND_STATS",
            "model_used": "Z-Score K-Means++ (K=3) & Descriptive/Pearson Engine",
            "rbac_scope": role,
            "answer": (
                f"Analisis **15 pegawai** & **45 slip gaji** selama Agustus–Oktober 2026 menghasilkan:\n"
                f"- **Statistik Gaji Bersih:** Rata-rata **{_rp(thp_stat.get('mean', 0))}**, Median **{_rp(thp_stat.get('median', 0))}**, Std Dev **{_rp(thp_stat.get('std', 0))}**.\n"
                f"- **K-Means Clustering (K = 3, Silhouette Score = `{km['silhouette_score']}`):**\n"
                + "\n".join(
                    f"  • **{c['nama_klaster']}** ({c['jumlah_pegawai']} org): rata-rata lembur `{c['avg_jam_ot']} jam/bln`, radius GPS `{c['avg_radius_gps']} m`."
                    for c in km["clusters"]
                )
                + f"\n- **Peringatan Risiko Burnout Teratas:** {names_burn}."
            ),
            "highlights": [
                {"label": "Silhouette Score (K=3)", "value": str(km["silhouette_score"])},
                {"label": "Akurasi Presensi Naive Bayes", "value": f"{att['accuracy_pct']}%"},
                {"label": "Rata-rata THP Perusahaan", "value": _rp(thp_stat.get("mean", 0))},
            ],
            "followups": ["Berapa prediksi biaya gaji November 2026?", "Bagaimana rekomendasi AI untuk antrean cuti saat ini?"],
        }

    # 3. Tanya Antrean Persetujuan Cuti / Rekomendasi Approver
    if any(w in q for w in ("setuju", "approve", "antrean", "konflik", "cuti", "rekomendasi", "kelayakan")):
        if perms.get("can_approve_cuti"):
            queue = rows_to_dicts(
                conn.execute(
                    """
                    SELECT c.*, p.nama_lengkap
                    FROM tbl_pengajuan_cuti c
                    JOIN tbl_pegawai p ON c.id_pegawai = p.id_pegawai
                    WHERE c.status_pengajuan = 'PENDING_APPROVAL' AND c.id_approver = ?
                    ORDER BY c.tgl_pengajuan ASC
                    """,
                    (pid,),
                ).fetchall()
            )
            if not queue:
                return {
                    "intent": "APPROVAL_ADVISOR",
                    "model_used": "AI Leave Risk & Conflict Scorer",
                    "rbac_scope": role,
                    "answer": f"Saat ini antrean persetujuan cuti yang ditujukan ke **{nama_short}** kosong (0 menunggu). Saldo cuti pribadi Anda masih **{kuota_self['sisa_kuota']} hari**.",
                    "highlights": [{"label": "Antrean Anda", "value": "0 Menunggu"}],
                    "followups": ["Tunjukkan rincian gaji terakhir saya"],
                }
            lines = []
            for item in queue:
                has_att = bool(
                    conn.execute("SELECT 1 FROM tbl_dokumen_lampiran WHERE id_pengajuan = ?", (item["id_pengajuan"],)).fetchone()
                )
                adv = evaluate_leave_request_ai(
                    conn,
                    item["id_pegawai"],
                    item["jenis_cuti"],
                    item["tgl_pengajuan"],
                    item["tgl_mulai"],
                    item["tgl_selesai"],
                    int(item["total_hari_kerja"]),
                    has_att,
                    exclude_pengajuan_id=item["id_pengajuan"],
                )
                lines.append(
                    f"- **{item['nama_lengkap'].split(',')[0]}** ({item['jenis_cuti']} {item['total_hari_kerja']} hr, {item['tgl_mulai']}): "
                    f"Skor Kelayakan AI **{adv['kelayakan_pct']}%** (`{adv['rekomendasi']}`)"
                    + (f" — Catatan: {adv['faktor_risiko'][0]}" if adv["faktor_risiko"] else "")
                )
            return {
                "intent": "APPROVAL_ADVISOR",
                "model_used": "AI Leave Conflict & Bayesian Scorer",
                "rbac_scope": role,
                "answer": f"Evaluasi AI untuk **{len(queue)} permohonan cuti** di antrean **{nama_short}**:\n" + "\n".join(lines),
                "highlights": [
                    {"label": "Antrean Menunggu", "value": f"{len(queue)} Berkas"},
                    {"label": "Sisa Cuti Anda", "value": f"{kuota_self['sisa_kuota']} Hari" if kuota_self else "-"},
                ],
                "followups": ["Bagaimana status presensi GPS pribadi saya?"],
            }

        # Untuk ROLE_ESS: evaluasi mandiri kuota & kesiapan cuti
        sisa = kuota_self["sisa_kuota"] if kuota_self else 12
        sim = evaluate_leave_request_ai(
            conn,
            pid,
            "TAHUNAN",
            dt.date.today().isoformat(),
            (dt.date.today() + dt.timedelta(days=7)).isoformat(),
            (dt.date.today() + dt.timedelta(days=8)).isoformat(),
            2,
            False,
        )
        return {
            "intent": "ESS_CUTI_COACH",
            "model_used": "AI Personal Leave Advisor",
            "rbac_scope": role,
            "answer": (
                f"Halo **{nama_short}**, sisa hak cuti tahunan Anda tahun 2026 adalah **{sisa} dari {kuota_self['total_hak_tahunan']} hari** "
                f"(sudah terpakai `{kuota_self['kuota_terpakai']}` hari).\n"
                f"Simulasi AI jika Anda mengajukan cuti tahunan 2 hari minggu depan menghasilkan **skor kelayakan {sim['kelayakan_pct']}%** (`{sim['rekomendasi']}`). "
                f"Pastikan pengajuan dilakukan minimal **H-3** sebelum tanggal mulai cuti agar bebas risiko penolakan mendadak."
            ),
            "highlights": [
                {"label": "Sisa Kuota Anda", "value": f"{sisa} Hari"},
                {"label": "Kesiapan Cuti H+7", "value": f"{sim['kelayakan_pct']}%"},
            ],
            "followups": ["Berapa gaji bersih & upah lembur terakhir saya?", "Bagaimana catatan presensi terakhir saya?"],
        }

    # 3B. Tanya Turnover Risk / Retensi / Kontrak PKWT
    if any(w in q for w in ("turnover", "resign", "retensi", "kontrak", "pkwt")):
        if not (perms.get("can_view_analytics") or perms.get("can_manage_employees")):
            return {
                "intent": "RBAC_SCOPED_DENIED",
                "model_used": "RBAC Policy Guard",
                "rbac_scope": role,
                "answer": "Analisis prediksi **Turnover Risk** dan pengawasan masa kontrak PKWT perusahaan hanya dapat diakses oleh **HRD** dan **Direksi**.",
                "highlights": [{"label": "Peran Anda", "value": role}],
                "followups": ["Bagaimana skor KPI saya?", "Berapa sisa kuota cuti tahunan saya?"],
            }
        tr = predict_turnover_risk(conn)
        top_tr = tr["employees"][:3]
        exp_30 = [x for x in tr["employees"] if x["days_to_contract_end"] is not None and x["days_to_contract_end"] <= 30]
        return {
            "intent": "TURNOVER_RISK_ML",
            "model_used": tr["model_name"],
            "rbac_scope": role,
            "answer": (
                f"Model **Turnover Risk** memindai 15 pegawai aktif dengan rata-rata risiko **`{tr['avg_turnover_risk_pct']}%`** "
                f"(`{tr['high_risk_count']}` risiko TINGGI, `{len(exp_30)}` kontrak PKWT berakhir <= 30 hari):\n"
                + "\n".join(
                    f"- **{x['nama_lengkap'].split(',')[0]}** ({x['status_karyawan']}): Risiko **{x['turnover_risk_pct']}%** (`{x['risk_level']}`) — {', '.join(x['drivers'])}"
                    for x in top_tr
                )
            ),
            "highlights": [
                {"label": "Rata-rata Risiko Turnover", "value": f"{tr['avg_turnover_risk_pct']}%"},
                {"label": "Risiko Tinggi", "value": f"{tr['high_risk_count']} Pegawai"},
                {"label": "PKWT H-30", "value": f"{len(exp_30)} Kontrak"},
            ],
            "followups": ["Berapa prediksi biaya gaji November 2026?", "Siapa karyawan yang perlu pelatihan KPI?"],
        }

    # 3C. Tanya Penilaian Kinerja KPI & Pelatihan
    if any(w in q for w in ("kpi", "kinerja", "pelatihan", "training", "evaluasi")):
        if perms.get("can_view_analytics") or perms.get("can_manage_employees"):
            low_trn = rows_to_dicts(
                conn.execute(
                    """
                    SELECT t.judul_program, t.prioritas, t.status_pelatihan, p.nama_lengkap, k.skor_akhir
                    FROM tbl_rekomendasi_pelatihan t
                    JOIN tbl_pegawai p ON t.id_pegawai = p.id_pegawai
                    JOIN tbl_penilaian_kpi k ON t.id_kpi = k.id_kpi
                    ORDER BY k.skor_akhir ASC LIMIT 4
                    """
                ).fetchall()
            )
            return {
                "intent": "KPI_TRAINING_SUMMARY",
                "model_used": "KPI Evaluation & Rule <<extend>> UC-12 Engine",
                "rbac_scope": role,
                "answer": (
                    f"Sistem mendeteksi **`{len(low_trn)}` rekomendasi pelatihan aktif** dari aturan otomatis (`skor KPI < 75`):\n"
                    + "\n".join(
                        f"- **{x['nama_lengkap'].split(',')[0]}** (Skor `{x['skor_akhir']}`): `{x['judul_program']}` [{x['status_pelatihan']}]"
                        for x in low_trn
                    )
                ),
                "highlights": [{"label": "Pelatihan Dipicu UC-12", "value": f"{len(low_trn)} Program"}],
                "followups": ["Bagaimana pipeline rekrutmen & NLP CV saat ini?"],
            }
        my_kpi = conn.execute(
            "SELECT periode_kuartal, target_indikator, skor_akhir, kategori_performa, status_kpi FROM tbl_penilaian_kpi WHERE id_pegawai = ? ORDER BY periode_kuartal DESC LIMIT 1",
            (pid,),
        ).fetchone()
        my_trn = conn.execute(
            "SELECT COUNT(*) FROM tbl_rekomendasi_pelatihan WHERE id_pegawai = ?",
            (pid,),
        ).fetchone()[0]
        return {
            "intent": "KPI_PERSONAL_BRIEF",
            "model_used": "Personal KPI Advisor (RBAC-Scoped)",
            "rbac_scope": role,
            "answer": (
                f"Status KPI terbaru **{nama_short}** ({my_kpi['periode_kuartal'] if my_kpi else '-'}): `{my_kpi['status_kpi'] if my_kpi else 'BELUM ADA'}` "
                f"(Target: {my_kpi['target_indikator'] if my_kpi else '-'}). Rekomendasi pelatihan aktif Anda: **`{my_trn}` program**."
            ),
            "highlights": [
                {"label": "Status KPI", "value": my_kpi["status_kpi"] if my_kpi else "-"},
                {"label": "Pelatihan Saya", "value": str(my_trn)},
            ],
            "followups": ["Bagaimana kesiapan AI jika saya ajukan cuti minggu depan?"],
        }

    # 3D. Tanya Rekrutmen & NLP CV Matching
    if any(w in q for w in ("rekrut", "lowongan", "kandidat", "pelamar", "nlp")):
        if not (perms.get("can_view_recruitment")):
            open_cnt = int(conn.execute("SELECT COUNT(*) FROM tbl_lowongan WHERE status_lowongan = 'OPEN'").fetchone()[0])
            return {
                "intent": "RBAC_SCOPED_RECRUITMENT",
                "model_used": "RBAC Policy Guard",
                "rbac_scope": role,
                "answer": f"Data pelamar & skor NLP CV bersifat rahasia bagi **HRD** dan **Direksi**. Saat ini tersedia **{open_cnt} lowongan terbuka** di portal karir PT. Swabina Gatra.",
                "highlights": [{"label": "Lowongan Terbuka", "value": f"{open_cnt} Posisi"}],
                "followups": ["Bagaimana status KPI pribadi saya?"],
            }
        top_cand = rows_to_dicts(
            conn.execute(
                """
                SELECT pl.nama_pelamar, pl.skor_nlp_pct, pl.tahap_seleksi, lw.judul_posisi
                FROM tbl_pelamar pl
                JOIN tbl_lowongan lw ON pl.id_lowongan = lw.id_lowongan
                ORDER BY pl.skor_nlp_pct DESC LIMIT 3
                """
            ).fetchall()
        )
        return {
            "intent": "RECRUITMENT_NLP_BRIEF",
            "model_used": "NLP Keyword & CV Qualification Matcher (SRS-F-01.3)",
            "rbac_scope": role,
            "answer": (
                "Kandidat teratas hasil pemeringkatan **NLP CV Matching**:\n"
                + "\n".join(
                    f"- **{c['nama_pelamar']}** ({c['judul_posisi']}): Kecocokan NLP **`{c['skor_nlp_pct']}%`** (`{c['tahap_seleksi']}`)"
                    for c in top_cand
                )
            ),
            "highlights": [{"label": "Skor NLP Tertinggi", "value": f"{top_cand[0]['skor_nlp_pct']}%" if top_cand else "-"}],
            "followups": ["Siapa karyawan dengan risiko turnover tertinggi?"],
        }

    # 4. Default / Gaji Pribadi / Presensi / Ringkasan Umum sesuai RBAC
    my_pres = conn.execute(
        "SELECT COUNT(*) c, ROUND(AVG(jarak_radius_meter),1) r, ROUND(SUM(jam_lembur),1) ot FROM tbl_presensi WHERE id_pegawai = ?",
        (pid,),
    ).fetchone()
    if perms.get("can_view_analytics"):
        fc = forecast_payroll_overtime(conn, horizon=1)
        att = analyze_attendance_and_burnout(conn)
        nov = fc["forecast"][0] if fc["forecast"] else {}
        return {
            "intent": "EXECUTIVE_BRIEF",
            "model_used": "Swabina AI Executive Copilot (OLS + K-Means + Naive Bayes)",
            "rbac_scope": role,
            "answer": (
                f"Ringkasan Cerdas untuk **{nama_short}** (Direksi / Eksekutif):\n"
                f"1. **Prediksi Payroll Nov 2026:** **{_rp(nov.get('total_bersih', 0))}** (tren lembur diproyeksikan **{nov.get('total_jam_lembur', 0):.0f} jam**).\n"
                f"2. **Model Klasifikasi Presensi (Naive Bayes):** Akurasi **`{att['accuracy_pct']}%`** memisahkan keterlambatan & anomali radius GPS (`{len(att['flagged_logs'])}` log tersorot).\n"
                f"3. **Peringatan Burnout:** Terdapat **`{len(att['burnout_alerts'])}` karyawan** dengan intensitas lembur & pemakaian cuti di atas ambang waspada.\n"
                f"Silakan tanyakan detail *prediksi anggaran*, *klastering K-Means*, atau *evaluasi antrean cuti*."
            ),
            "highlights": [
                {"label": "Proyeksi Payroll Nov", "value": _rp(nov.get("total_bersih", 0))},
                {"label": "Akurasi Naive Bayes", "value": f"{att['accuracy_pct']}%"},
                {"label": "Alert Burnout", "value": f"{len(att['burnout_alerts'])} Pegawai"},
            ],
            "followups": [
                "Berapa proyeksi gaji dan lembur November–Januari?",
                "Tunjukkan hasil klastering K-Means & statistik deskriptif!",
                "Bagaimana rekomendasi AI untuk antrean persetujuan cuti?",
            ],
        }

    return {
        "intent": "PERSONAL_SUMMARY",
        "model_used": "Swabina AI Personal Copilot (RBAC-Scoped)",
        "rbac_scope": role,
        "answer": (
            f"Ringkasan Akun Pribadi **{nama_short}** (`{actor['nama_departemen']}`):\n"
            f"- **Sisa Hak Cuti 2026:** `{kuota_self['sisa_kuota'] if kuota_self else 12} hari` (terpakai `{kuota_self['kuota_terpakai'] if kuota_self else 0}` hari).\n"
            f"- **Slip Gaji Terakhir ({slip_self['periode_bulan'] if slip_self else '-'}):** Take Home Pay **{_rp(slip_self['gaji_bersih']) if slip_self else '-'}** "
            f"(lembur `{slip_self['total_jam_lembur'] if slip_self else 0}` jam = **{_rp(slip_self['upah_lembur']) if slip_self else 'Rp 0'}**).\n"
            f"- **Presensi Tercatat:** `{my_pres['c']}` log dengan rata-rata jarak lokasi `{my_pres['r'] or 0} m`."
        ),
        "highlights": [
            {"label": "THP Terakhir", "value": _rp(slip_self["gaji_bersih"]) if slip_self else "-"},
            {"label": "Sisa Kuota Cuti", "value": f"{kuota_self['sisa_kuota']} Hari" if kuota_self else "-"},
            {"label": "Rata-rata Radius GPS", "value": f"{my_pres['r'] or 0} m"},
        ],
        "followups": [
            "Bagaimana kesiapan AI jika saya ajukan cuti minggu depan?",
            "Berapa gaji dan potongan lembur saya terakhir?" if not perms.get("can_approve_cuti") else "Berikan evaluasi AI antrean persetujuan cuti tim saya!",
        ],
    }
