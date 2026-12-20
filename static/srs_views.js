/* Swabina HR — Controller UI Modul SRS Lengkap (Rekrutmen NLP, ID Card QR, Lembur, Bank CSV, KPI/Training, What-If DSS & Turnover Risk) */

var SrsUI = (window.SrsUI = (() => {
  const s = {
    rekTab: "pelamar",
    rekData: null,
    kpiTab: "eval",
    kpiData: null,
    whatifLoaded: false,
  };

  const api = (...args) => App.api(...args);
  const esc = (v) => App.esc(v);
  const rp = (v) => App.rp(v);

  function _openDrawer(title, subtitle, bodyHtml, footHtml = "") {
    document.getElementById("drawer-title").textContent = title;
    document.getElementById("drawer-subtitle").textContent = subtitle;
    document.getElementById("drawer-body").innerHTML = bodyHtml;
    const foot = document.getElementById("drawer-foot");
    if (footHtml) {
      foot.innerHTML = footHtml;
      foot.classList.remove("hidden");
    } else {
      foot.classList.add("hidden");
    }
    document.getElementById("drawer-backdrop").classList.remove("hidden");
  }

  // =========================================================
  // ALERT BERANDA & NAVIGASI CEPAT SRS
  // =========================================================
  function renderHomeSrsAlert(el) {
    const ov = App.getOverview();
    const p = App.perms();
    if (!ov) return el.classList.add("hidden");
    const b = ov.badges || {};
    const parts = [];
    if (p.can_view_directory && b.contract_alerts_30d > 0) {
      parts.push(`<strong>${b.contract_alerts_30d} Kontrak PKWT berakhir &le; 30 hari</strong> (<a href="#" onclick="event.preventDefault(); App.navigate('karyawan')">Tinjau Direktori</a>)`);
    }
    if (p.can_view_recruitment && b.open_jobs > 0) {
      parts.push(`<strong>${b.open_jobs} Lowongan Aktif NLP</strong> (<a href="#" onclick="event.preventDefault(); App.navigate('rekrutmen')">Buka Rekrutmen</a>)`);
    }
    if (p.can_approve_cuti && b.pending_lembur > 0) {
      parts.push(`<strong>${b.pending_lembur} Pengajuan Lembur menunggu persetujuan</strong> (<a href="#" onclick="event.preventDefault(); App.navigate('persetujuan')">Buka Antrean</a>)`);
    }
    if (b.pending_kpi > 0) {
      parts.push(`<strong>${b.pending_kpi} Kartu KPI menunggu Self-Assessment Anda</strong> (<a href="#" onclick="event.preventDefault(); App.navigate('kpi')">Isi KPI</a>)`);
    }
    if (parts.length === 0) {
      el.classList.add("hidden");
      return;
    }
    el.classList.remove("hidden");
    el.innerHTML = `<div><strong>Pemantauan Operasional Terintegrasi:</strong> ${parts.join(" &nbsp;&bull;&nbsp; ")}</div>`;
  }

  // =========================================================
  // FITUR 1: PORTAL KARIR PUBLIK & REKRUTMEN NLP (SRS-F-01)
  // =========================================================
  async function openCareerPortal() {
    const data = await fetch("/api/recruitment/public-jobs").then((r) => r.json());
    const jobs = data.jobs || [];
    const jobOptions = jobs.map((j) => `<option value="${esc(j.id_lowongan)}">${esc(j.judul_posisi)} — ${esc(j.nama_departemen.replace("Divisi ", ""))} (${esc(j.status_kerja)})</option>`).join("");
    const cards = jobs.map((j) => `
      <div class="career-job-card">
        <div style="display:flex;justify-content:space-between;gap:8px;align-items:center;">
          <h4>${esc(j.judul_posisi)}</h4>
          ${App.statusBadge(j.status_kerja)}
        </div>
        <div class="cell-sub">${esc(j.kode_lowongan)} &bull; ${esc(j.nama_departemen)} (${esc(j.lokasi_kantor)}) &bull; Kuota: ${j.kuota_dibutuhkan} org</div>
        <div style="font-size:12.5px;color:var(--text-secondary);margin-top:6px;">${esc(j.kualifikasi_wajib)}</div>
        <div style="margin-top:6px;">${j.kata_kunci_nlp.split(",").slice(0, 7).map((k) => `<span class="kw-pill">${esc(k.trim())}</span>`).join("")}</div>
      </div>`).join("");

    document.getElementById("career-modal-body").innerHTML = `
      <div style="margin-bottom:16px;">${cards || '<div class="banner banner-info">Belum ada lowongan terbuka saat ini.</div>'}</div>
      ${jobs.length ? `
      <form onsubmit="SrsUI.submitCareerApplication(event)" style="border-top:1px solid var(--border-hairline);padding-top:14px;">
        <h4 style="margin:0 0 10px;">Formulir Pendaftaran Kandidat &amp; Uji Ekstraksi NLP CV</h4>
        <div class="form-row">
          <div class="field"><label>Posisi Dilamar</label><select id="car-job" class="input">${jobOptions}</select></div>
          <div class="field"><label>Nama Lengkap</label><input id="car-nama" class="input" required placeholder="Contoh: Farhan Nugraha" /></div>
        </div>
        <div class="form-row">
          <div class="field"><label>Email Aktif</label><input id="car-email" class="input" type="email" required placeholder="nama@email.com" /></div>
          <div class="field"><label>No. Handphone</label><input id="car-hp" class="input" required placeholder="081234567890" /></div>
        </div>
        <div class="form-row">
          <div class="field"><label>Pendidikan Terakhir</label><input id="car-edu" class="input" required value="S1 Sains Data / Teknik" /></div>
          <div class="field"><label>Pengalaman (Tahun)</label><input id="car-exp" class="input tnum" type="number" min="0" max="30" value="2" /></div>
        </div>
        <div class="field">
          <label>Ringkasan Pengalaman &amp; Kompetensi CV (Diekstrak NLP Matcher)</label>
          <textarea id="car-cv" class="input" rows="3" required placeholder="Tuliskan keahlian teknis, pengalaman kerja, sertifikasi K3/Python/SQL/QC...">Pengalaman 2 tahun mengelola analisis data Python FastAPI, basis data SQL 3NF PostgreSQL, machine learning analytics, dan otorisasi RBAC.</textarea>
        </div>
        <div class="field">
          <label>Unggah Berkas CV (PDF/TXT maks. 5 MB — Opsional)</label>
          <input id="car-file" class="input" type="file" accept=".pdf,.txt,.md" />
        </div>
        <div id="career-nlp-result" class="banner banner-ok hidden" style="margin-bottom:12px;"></div>
        <div style="display:flex;justify-content:flex-end;gap:8px;">
          <button type="button" class="btn btn-secondary" onclick="document.getElementById('career-modal').classList.add('hidden')">Tutup</button>
          <button type="submit" class="btn btn-primary">Kirim Lamaran &amp; Hitung Skor NLP</button>
        </div>
      </form>` : ""}`;
    document.getElementById("career-modal").classList.remove("hidden");
  }

  async function submitCareerApplication(ev) {
    ev.preventDefault();
    const fd = new FormData();
    fd.append("id_lowongan", document.getElementById("car-job").value);
    fd.append("nama_pelamar", document.getElementById("car-nama").value.trim());
    fd.append("email_pelamar", document.getElementById("car-email").value.trim());
    fd.append("no_hp", document.getElementById("car-hp").value.trim());
    fd.append("pendidikan_terakhir", document.getElementById("car-edu").value.trim());
    fd.append("pengalaman_tahun", document.getElementById("car-exp").value || "0");
    fd.append("ringkasan_cv", document.getElementById("car-cv").value.trim());
    const f = document.getElementById("car-file")?.files?.[0];
    if (f) fd.append("file", f);

    try {
      const res = await fetch("/api/recruitment/apply", { method: "POST", body: fd });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail?.message || "Gagal mengirim lamaran.");
      const box = document.getElementById("career-nlp-result");
      box.classList.remove("hidden");
      box.innerHTML = `<div><strong>${esc(data.message)}</strong><br/>Kata Kunci Cocok: ${esc((data.nlp.matched_keywords || []).join(", ") || "-")} &bull; Tahap Otomatis: <strong>${esc(data.tahap_seleksi)}</strong></div>`;
      App.toast(data.message);
      if (App.getActor()) await loadRekrutmenView().catch(() => {});
    } catch (err) {
      App.toast(err.message, true);
    }
  }

  async function loadRekrutmenView() {
    s.rekData = await api("/api/recruitment/overview");
    const jobs = s.rekData.jobs || [];
    const cands = s.rekData.applicants || [];
    const openCnt = jobs.filter((j) => j.status_lowongan === "OPEN").length;
    const avgNlp = cands.length ? (cands.reduce((acc, c) => acc + Number(c.skor_nlp_pct || 0), 0) / cands.length).toFixed(1) : "0";
    const intCnt = cands.filter((c) => ["INTERVIEW_SCHEDULED", "OFFERED"].includes(c.tahap_seleksi)).length;

    document.getElementById("rek-kpi-open").textContent = openCnt;
    document.getElementById("rek-kpi-cand").textContent = cands.length;
    document.getElementById("rek-kpi-nlp").textContent = `${avgNlp}%`;
    document.getElementById("rek-kpi-int").textContent = intCnt;
    setRekTab(s.rekTab);
  }

  function setRekTab(tab) {
    s.rekTab = tab;
    document.querySelectorAll("[data-rek-tab]").forEach((b) => b.classList.toggle("active", b.dataset.rekTab === tab));
    document.getElementById("rek-panel-pelamar").classList.toggle("hidden", tab !== "pelamar");
    document.getElementById("rek-panel-lowongan").classList.toggle("hidden", tab !== "lowongan");
    if (!s.rekData) return;

    const canManage = App.perms().can_manage_recruitment;
    const cands = s.rekData.applicants || [];
    const jobs = s.rekData.jobs || [];
    document.getElementById("rek-count-badge").textContent = tab === "pelamar" ? `${cands.length} pelamar` : `${jobs.length} lowongan`;

    document.getElementById("rek-pelamar-body").innerHTML = cands.map((c) => {
      const kws = (c.matched_keywords || "").split(",").filter((x) => x.trim()).slice(0, 5).map((x) => `<span class="kw-pill">${esc(x.trim())}</span>`).join("");
      const nlpTone = c.skor_nlp_pct >= 75 ? "badge-ok" : (c.skor_nlp_pct >= 55 ? "badge-warn" : "badge-err");
      return `
      <tr>
        <td>
          <div class="cell-person">${App.avatarHtml(c.nama_pelamar, true)}<div><div class="cell-title">${esc(c.nama_pelamar)}</div><div class="cell-sub">${esc(c.judul_posisi)} &bull; ${esc(c.email_pelamar)}</div></div></div>
        </td>
        <td><div style="font-weight:500;">${esc(c.pendidikan_terakhir)} (${c.pengalaman_tahun} thn)</div><div class="cell-sub">${esc(c.nama_file_cv)} (${c.ukuran_kb} KB)</div></td>
        <td>${kws || '<span class="cell-sub">-</span>'}</td>
        <td class="num"><span class="badge ${nlpTone}">${Number(c.skor_nlp_pct).toFixed(1)}%</span></td>
        <td>${App.statusBadge(c.tahap_seleksi)}${c.jadwal_wawancara ? `<div class="cell-sub tnum">${esc(c.jadwal_wawancara)}</div>` : ""}</td>
        <td class="num">
          ${canManage && c.tahap_seleksi !== "HIRED" ? `<button class="btn btn-secondary btn-sm" onclick="SrsUI.openApplicantDrawer('${esc(c.id_pelamar)}')">Proses Seleksi</button>` : `<span class="cell-sub">${esc(c.catatan_hrd.slice(0, 28))}</span>`}
        </td>
      </tr>`;
    }).join("");

    document.getElementById("rek-lowongan-body").innerHTML = jobs.map((j) => `
      <tr>
        <td><div class="cell-title">${esc(j.judul_posisi)}</div><div class="cell-sub">${esc(j.kode_lowongan)} &bull; Tutup ${esc(j.tgl_ditutup)}</div></td>
        <td><div>${esc(j.nama_departemen)}</div><div style="margin-top:3px;">${App.statusBadge(j.status_kerja)}</div></td>
        <td>${j.kata_kunci_nlp.split(",").slice(0, 6).map((k) => `<span class="kw-pill">${esc(k.trim())}</span>`).join("")}</td>
        <td class="num">${j.kuota_dibutuhkan} org</td>
        <td class="num"><strong>${j.jumlah_pelamar}</strong></td>
        <td>${App.statusBadge(j.status_lowongan)}</td>
        <td class="num">${canManage ? `<button class="btn btn-secondary btn-sm" onclick="SrsUI.toggleJobStatus('${esc(j.id_lowongan)}')">${j.status_lowongan === "OPEN" ? "Tutup" : "Buka Lagi"}</button>` : "-"}</td>
      </tr>`).join("");
  }

  function openNewJobDrawer() {
    const depts = s.rekData?.departemen || [];
    const deptOpts = depts.map((d) => `<option value="${esc(d.id_departemen)}">${esc(d.nama_departemen)}</option>`).join("");
    _openDrawer(
      "Buka Lowongan Kerja Baru",
      "SRS-F-01.1 — Kualifikasi & kata kunci NLP otomatis menilai CV pelamar",
      `<form id="drawer-job-form" onsubmit="SrsUI.submitNewJob(event)">
        <div class="field"><label>Judul Posisi Jabatan</label><input id="dj-title" class="input" required placeholder="Contoh: Teknisi Listrik Pabrik Tuban" /></div>
        <div class="form-row">
          <div class="field"><label>Departemen</label><select id="dj-dept" class="input">${deptOpts}</select></div>
          <div class="field"><label>Status Kerja</label><select id="dj-status" class="input"><option value="KONTRAK">KONTRAK (PKWT)</option><option value="TETAP">TETAP</option></select></div>
        </div>
        <div class="form-row">
          <div class="field"><label>Kuota Kebutuhan</label><input id="dj-quota" class="input tnum" type="number" min="1" max="50" value="2" required /></div>
          <div class="field"><label>Batas Lamaran</label><input id="dj-close" class="input tnum" type="date" value="2027-02-15" required /></div>
        </div>
        <div class="field"><label>Deskripsi Kualifikasi Wajib</label><textarea id="dj-qual" class="input" rows="2" required>Minimal D3/SMK Teknik Elektro, berpengalaman panel PLC &amp; K3 pabrik.</textarea></div>
        <div class="field"><label>Kata Kunci Pencocokan NLP (pisahkan koma)</label><input id="dj-kw" class="input" required value="d3,smk,teknik,elektro,plc,k3,pabrik,maintenance" /></div>
      </form>`,
      `<button type="button" class="btn btn-secondary" onclick="App.closeDrawer()">Batal</button><button type="submit" form="drawer-job-form" class="btn btn-primary">Publikasikan Lowongan</button>`
    );
  }

  async function submitNewJob(ev) {
    ev.preventDefault();
    try {
      const res = await api("/api/recruitment/jobs", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          judul_posisi: document.getElementById("dj-title").value.trim(),
          id_departemen: document.getElementById("dj-dept").value,
          status_kerja: document.getElementById("dj-status").value,
          kuota_dibutuhkan: Number(document.getElementById("dj-quota").value),
          tgl_ditutup: document.getElementById("dj-close").value,
          kualifikasi_wajib: document.getElementById("dj-qual").value.trim(),
          kata_kunci_nlp: document.getElementById("dj-kw").value.trim(),
        }),
      });
      App.closeDrawer();
      App.toast(res.message);
      await loadRekrutmenView();
      await App.refreshOverview();
    } catch (err) {
      App.toast(err.message, true);
    }
  }

  async function toggleJobStatus(idLowongan) {
    try {
      await api(`/api/recruitment/jobs/${encodeURIComponent(idLowongan)}/toggle`, { method: "PATCH" });
      App.toast("Status lowongan diperbarui.");
      await loadRekrutmenView();
      await App.refreshOverview();
    } catch (err) {
      App.toast(err.message, true);
    }
  }

  function openApplicantDrawer(idPelamar) {
    const c = (s.rekData?.applicants || []).find((x) => x.id_pelamar === idPelamar);
    if (!c) return;
    _openDrawer(
      `Seleksi Kandidat: ${c.nama_pelamar}`,
      `${c.judul_posisi} • Skor NLP ${c.skor_nlp_pct}%`,
      `<form id="drawer-cand-form" onsubmit="SrsUI.submitApplicantStage(event, '${esc(idPelamar)}')">
        <div class="banner banner-info" style="margin-bottom:12px;"><div><strong>Ringkasan CV:</strong> ${esc(c.ringkasan_cv)}</div></div>
        <div class="field"><label>Tahap Seleksi</label>
          <select id="dcnd-stage" class="input">
            <option value="SCREENING_NLP" ${c.tahap_seleksi === "SCREENING_NLP" ? "selected" : ""}>Lolos Screening NLP</option>
            <option value="INTERVIEW_SCHEDULED" ${c.tahap_seleksi === "INTERVIEW_SCHEDULED" ? "selected" : ""}>Jadwalkan Wawancara / Tes (SRS-F-01.4)</option>
            <option value="OFFERED" ${c.tahap_seleksi === "OFFERED" ? "selected" : ""}>Penawaran Kerja (Offering)</option>
            <option value="HIRED">Terima &amp; Angkat Menjadi Pegawai Aktif</option>
            <option value="REJECTED">Ditolak / Tidak Memenuhi Syarat</option>
          </select>
        </div>
        <div class="form-row">
          <div class="field"><label>Jadwal Wawancara</label><input id="dcnd-jadwal" class="input" value="${esc(c.jadwal_wawancara || "2026-12-24 10:00 WIB")}" /></div>
          <div class="field"><label>Lokasi / Tautan</label><input id="dcnd-lok" class="input" value="${esc(c.lokasi_wawancara || "Kantor Pusat Gresik / Zoom")}" /></div>
        </div>
        <div class="field"><label>Catatan HRD</label><input id="dcnd-note" class="input" value="${esc(c.catatan_hrd || "Dijadwalkan wawancara panel HRD & User")}" /></div>
        <label style="display:flex;align-items:center;gap:8px;font-size:12.5px;cursor:pointer;">
          <input id="dcnd-promote" type="checkbox" checked />
          <span>Otomatis tambahkan ke Master Data Pegawai jika status dipilih <strong>HIRED</strong></span>
        </label>
      </form>`,
      `<button type="button" class="btn btn-secondary" onclick="App.closeDrawer()">Batal</button><button type="submit" form="drawer-cand-form" class="btn btn-primary">Simpan Keputusan</button>`
    );
  }

  async function submitApplicantStage(ev, idPelamar) {
    ev.preventDefault();
    try {
      const res = await api(`/api/recruitment/applicants/${encodeURIComponent(idPelamar)}/stage`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          tahap_seleksi: document.getElementById("dcnd-stage").value,
          jadwal_wawancara: document.getElementById("dcnd-jadwal").value.trim(),
          lokasi_wawancara: document.getElementById("dcnd-lok").value.trim(),
          catatan_hrd: document.getElementById("dcnd-note").value.trim(),
          promote_to_pegawai: document.getElementById("dcnd-promote").checked,
        }),
      });
      App.closeDrawer();
      App.toast(res.message);
      await loadRekrutmenView();
      await App.refreshOverview();
    } catch (err) {
      App.toast(err.message, true);
    }
  }

  // =========================================================
  // FITUR 2: ID CARD DIGITAL QR & REPOSITORI BERKAS AES-256
  // =========================================================
  async function openIdCardDrawer(targetPegId = null) {
    const idPeg = targetPegId || App.getActor()?.id_pegawai || "PEG-003";
    try {
      const res = await api(`/api/pegawai/${encodeURIComponent(idPeg)}/id-card`);
      const p = res.pegawai;
      const docs = res.dokumen || [];
      const docRows = docs.length === 0
        ? `<div class="cell-sub">Belum ada arsip berkas terunggah untuk pegawai ini.</div>`
        : docs.map((d) => `
          <div style="display:flex;justify-content:space-between;align-items:center;padding:8px 0;border-bottom:1px solid var(--border-hairline);gap:8px;">
            <div>
              <div style="font-size:13px;font-weight:600;">${esc(d.kategori_dokumen)} &bull; <span class="mono-subtle">${esc(d.nomor_dokumen)}</span></div>
              <div class="cell-sub">${esc(d.nama_file)} (${d.ukuran_kb} KB) &bull; ${esc(d.enkripsi_algoritma)}</div>
            </div>
            <div style="text-align:right;">
              <span class="badge badge-ok">Terenkripsi</span>
              ${d.tgl_berakhir ? `<div class="cell-sub tnum">Berakhir: ${esc(d.tgl_berakhir)}</div>` : ""}
            </div>
          </div>`).join("");

      const canUpload = idPeg === App.getActor()?.id_pegawai || App.perms().can_manage_employees;
      _openDrawer(
        `ID Card Digital & Arsip AES-256`,
        `${p.nama_lengkap} (${p.nip})`,
        `<div class="idcard-shell">
          <div class="idcard-head">
            <div>
              <div style="font-weight:700;font-size:14px;">PT. SWABINA GATRA</div>
              <div style="font-size:11px;color:#d1d5db;">Semen Indonesia Group &bull; Kartu Identitas Resmi</div>
            </div>
            ${App.statusBadge(p.status_karyawan)}
          </div>
          <div class="idcard-body">
            <div style="flex:1;min-width:190px;">
              <div style="display:flex;align-items:center;gap:10px;margin-bottom:10px;">
                ${App.avatarHtml(p.nama_lengkap)}
                <div>
                  <div style="font-size:16px;font-weight:700;">${esc(p.nama_lengkap)}</div>
                  <div class="mono-subtle">NIP: ${esc(p.nip)}</div>
                </div>
              </div>
              <div style="font-size:12.5px;color:var(--text-secondary);line-height:1.6;">
                <div><strong>Jabatan:</strong> ${esc(p.nama_jabatan)}</div>
                <div><strong>Unit Kerja:</strong> ${esc(p.nama_departemen)} (${esc(p.lokasi_kantor)})</div>
                <div><strong>Email:</strong> ${esc(p.email_perusahaan)}</div>
                <div><strong>Tgl Bergabung:</strong> ${esc(p.tgl_mulai_kerja)}</div>
              </div>
            </div>
            <div class="idcard-qr-box">
              ${res.qr_svg}
              <span class="mono-subtle" style="font-size:10px;">${esc(res.qr_payload)}</span>
            </div>
          </div>
        </div>

        <div style="margin-top:18px;">
          <h4 style="margin:0 0 8px;font-size:13.5px;">Repositori Dokumen Digital Terenkripsi (SRS-F-02.2)</h4>
          ${docRows}
        </div>

        ${canUpload ? `
        <form id="drawer-doc-form" onsubmit="SrsUI.submitEmployeeDoc(event, '${esc(idPeg)}')" style="margin-top:16px;padding-top:14px;border-top:1px solid var(--border-hairline);">
          <h4 style="margin:0 0 8px;font-size:13px;">Unggah Berkas Kepegawaian Baru (AES-256 S3 Vault)</h4>
          <div class="form-row">
            <div class="field"><label>Kategori Dokumen</label>
              <select id="ddoc-cat" class="input">
                <option value="SERTIFIKAT">Sertifikat Kompetensi / K3</option>
                <option value="KONTRAK_PKWT">Perpanjangan Kontrak PKWT</option>
                <option value="KTP">Kartu Tanda Penduduk (KTP)</option>
                <option value="NPWP">Nomor Pokok Wajib Pajak (NPWP)</option>
                <option value="IJAZAH">Ijazah Pendidikan Terakhir</option>
              </select>
            </div>
            <div class="field"><label>Nomor Dokumen</label><input id="ddoc-num" class="input" required placeholder="NO/DOK/2026/001" /></div>
          </div>
          <div class="form-row">
            <div class="field"><label>Tanggal Berakhir (Jika PKWT)</label><input id="ddoc-end" class="input tnum" type="date" /></div>
            <div class="field"><label>Berkas PDF/JPG (Maks 5 MB)</label><input id="ddoc-file" class="input" type="file" accept=".pdf,.jpg,.jpeg,.png" /></div>
          </div>
          <button type="submit" class="btn btn-primary btn-sm">Enkripsi &amp; Simpan ke S3 Vault</button>
        </form>` : ""}`,
        `<button type="button" class="btn btn-secondary" onclick="window.print()">Cetak ID Card PDF</button><button type="button" class="btn btn-secondary" onclick="App.closeDrawer()">Tutup</button>`
      );
    } catch (err) {
      App.toast(err.message, true);
    }
  }

  async function submitEmployeeDoc(ev, idPeg) {
    ev.preventDefault();
    const fd = new FormData();
    fd.append("kategori_dokumen", document.getElementById("ddoc-cat").value);
    fd.append("nomor_dokumen", document.getElementById("ddoc-num").value.trim());
    fd.append("tgl_berakhir", document.getElementById("ddoc-end").value);
    const f = document.getElementById("ddoc-file")?.files?.[0];
    if (f) fd.append("file", f);
    else fd.append("nama_file_simulasi", `${document.getElementById("ddoc-cat").value}_${idPeg}.pdf`);
    try {
      const res = await api(`/api/pegawai/${encodeURIComponent(idPeg)}/dokumen`, { method: "POST", body: fd });
      App.toast(res.message);
      await openIdCardDrawer(idPeg);
    } catch (err) {
      App.toast(err.message, true);
    }
  }

  // =========================================================
  // FITUR 3: PENGAJUAN LEMBUR ESS & APPROVAL (UC-05 & UC-06)
  // =========================================================
  function switchCutiMode(mode) {
    document.querySelectorAll("[data-cl-mode]").forEach((b) => b.classList.toggle("active", b.dataset.clMode === mode));
    document.getElementById("cuti-subview-cuti").classList.toggle("hidden", mode !== "cuti");
    document.getElementById("cuti-subview-lembur").classList.toggle("hidden", mode !== "lembur");
  }

  async function loadLemburList() {
    const res = await api("/api/lembur");
    const rows = res.lembur || [];
    const badge = document.getElementById("lembur-row-count");
    if (badge) badge.textContent = `${rows.length} pengajuan`;
    const body = document.getElementById("lembur-table-body");
    if (!body) return;
    body.innerHTML = rows.length === 0
      ? `<tr><td colspan="7" style="text-align:center;color:var(--text-muted);padding:20px;">Belum ada catatan pengajuan kerja lembur.</td></tr>`
      : rows.map((o) => `
        <tr>
          <td><div class="cell-person">${App.avatarHtml(o.nama_lengkap, true)}<div><div class="cell-title">${esc(o.nama_lengkap)}</div><div class="cell-sub">${esc(o.nomor_registrasi)} &bull; Penyetuju: ${esc(o.nama_approver.split(",")[0])}</div></div></div></td>
          <td class="tnum">${esc(o.tgl_lembur)}</td>
          <td class="tnum">${esc(o.jam_mulai)} – ${esc(o.jam_selesai)}</td>
          <td class="num"><strong>${Number(o.total_jam).toFixed(1)} jam</strong></td>
          <td style="font-size:12.5px;color:var(--text-secondary);">${esc(o.alasan_lembur)}</td>
          <td>${App.statusBadge(o.status_lembur)}</td>
          <td class="num">${o.status_lembur === "PENDING_APPROVAL" && o.id_pegawai === App.getActor()?.id_pegawai ? `<button class="btn btn-secondary btn-sm" onclick="SrsUI.cancelLembur('${esc(o.id_lembur)}')">Batalkan</button>` : ""}</td>
        </tr>`).join("");
  }

  function openOvertimeDrawer() {
    const actor = App.getActor();
    _openDrawer(
      "Ajukan Surat Perintah Lembur (UC-05)",
      `Pemohon: ${actor?.nama_lengkap || "-"} (Dihitung 1.5/173 pada Payroll)`,
      `<form id="drawer-ot-form" onsubmit="SrsUI.submitOvertimeDrawer(event)">
        <div class="field"><label>Tanggal Kerja Lembur</label><input id="dot-tgl" class="input tnum" type="date" value="2026-12-26" required /></div>
        <div class="form-row">
          <div class="field"><label>Jam Mulai</label><input id="dot-start" class="input tnum" type="time" value="17:00" required /></div>
          <div class="field"><label>Jam Selesai</label><input id="dot-end" class="input tnum" type="time" value="20:00" required /></div>
        </div>
        <div class="field"><label>Total Jam Lembur (Maks 12 Jam)</label><input id="dot-jam" class="input tnum" type="number" step="0.5" min="0.5" max="12" value="3.0" required /></div>
        <div class="field"><label>Uraian Pekerjaan Lembur</label><textarea id="dot-alasan" class="input" rows="3" required minlength="6" placeholder="Contoh: Maintenance mesin conveyor & inspeksi utilitas malam"></textarea></div>
      </form>`,
      `<button type="button" class="btn btn-secondary" onclick="App.closeDrawer()">Batal</button><button type="submit" form="drawer-ot-form" class="btn btn-primary">Kirim Pengajuan Lembur</button>`
    );
  }

  async function submitOvertimeDrawer(ev) {
    ev.preventDefault();
    try {
      const res = await api("/api/lembur", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          id_pegawai: App.getActor()?.id_pegawai,
          tgl_lembur: document.getElementById("dot-tgl").value,
          jam_mulai: document.getElementById("dot-start").value,
          jam_selesai: document.getElementById("dot-end").value,
          total_jam: Number(document.getElementById("dot-jam").value),
          alasan_lembur: document.getElementById("dot-alasan").value.trim(),
        }),
      });
      App.closeDrawer();
      App.toast(res.message);
      await loadLemburList();
      await App.refreshOverview();
      switchCutiMode("lembur");
    } catch (err) {
      App.toast(err.message, true);
    }
  }

  async function cancelLembur(idLembur) {
    try {
      await api(`/api/lembur/${encodeURIComponent(idLembur)}/cancel`, { method: "POST" });
      App.toast("Pengajuan lembur dibatalkan.");
      await loadLemburList();
      await App.refreshOverview();
    } catch (err) {
      App.toast(err.message, true);
    }
  }

  async function loadLemburQueue() {
    const wrap = document.getElementById("appr-lembur-wrap");
    const badge = document.getElementById("appr-ot-badge");
    if (!wrap) return;
    const res = await api("/api/lembur");
    const actorId = App.getActor()?.id_pegawai;
    const isExec = App.getActor()?.rbac_role === "ROLE_EXECUTIVE";
    const pending = (res.lembur || []).filter(
      (o) => o.status_lembur === "PENDING_APPROVAL" && (o.id_approver === actorId || isExec)
    );
    if (badge) badge.textContent = pending.length;
    wrap.innerHTML = pending.length === 0
      ? `<div class="banner banner-ok">Tidak ada pengajuan kerja lembur yang menunggu persetujuan Anda.</div>`
      : pending.map((o) => `
        <div class="card">
          <div class="card-body">
            <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:12px;flex-wrap:wrap;">
              <div class="cell-person" style="align-items:flex-start;">
                ${App.avatarHtml(o.nama_lengkap)}
                <div>
                  <div class="cell-title" style="font-size:15px;">${esc(o.nama_lengkap)} <span class="badge badge-info">${Number(o.total_jam).toFixed(1)} Jam Lembur</span></div>
                  <div class="cell-sub">${esc(o.nomor_registrasi)} &bull; ${esc(o.nama_departemen)}</div>
                  <div style="margin-top:6px;font-size:13px;">Jadwal: <strong class="tnum">${esc(o.tgl_lembur)} (${esc(o.jam_mulai)}–${esc(o.jam_selesai)})</strong> &mdash; "${esc(o.alasan_lembur)}"</div>
                </div>
              </div>
              <span class="badge badge-warn">Est. Faktor 1.5/173</span>
            </div>
            <div style="display:flex;flex-wrap:wrap;gap:10px;margin-top:14px;padding-top:12px;border-top:1px solid var(--border-hairline);">
              <input id="otnote-${esc(o.id_lembur)}" class="input" style="flex:1;min-width:220px;" type="text" value="Disetujui, sinkron ke rekap lembur presensi & payroll." />
              <button class="btn btn-success" onclick="SrsUI.decideLembur('${esc(o.id_lembur)}', 'APPROVED')">Setujui Lembur</button>
              <button class="btn btn-danger-ghost" onclick="SrsUI.decideLembur('${esc(o.id_lembur)}', 'REJECTED')">Tolak</button>
            </div>
          </div>
        </div>`).join("");
  }

  async function decideLembur(idLembur, decision) {
    const note = document.getElementById(`otnote-${idLembur}`)?.value?.trim() || "Diputus atasan";
    try {
      const res = await api(`/api/lembur/${encodeURIComponent(idLembur)}/decision`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ decision, catatan_approver: note }),
      });
      App.toast(res.message);
      await loadLemburQueue();
      await App.refreshOverview();
    } catch (err) {
      App.toast(err.message, true);
    }
  }

  // =========================================================
  // FITUR 4: EKSPOR BATCH TRANSFER BANK & JURNAL (SRS-F-04.4)
  // =========================================================
  async function exportBankCsv() {
    const periode = App.getPayrollPeriod();
    const hdrs = { "X-Actor-Id": App.getActor()?.id_pegawai || "PEG-004" };
    try {
      const res = await fetch(`/api/payroll/export-bank?periode=${encodeURIComponent(periode)}`, { headers: hdrs });
      if (!res.ok) {
        const d = await res.json().catch(() => ({}));
        throw new Error(d.detail?.message || "Gagal mengekspor batch bank.");
      }
      const csvText = await res.text();
      const blob = new Blob([csvText], { type: "text/csv;charset=utf-8;" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `MCM_BankTransfer_Swabina_${periode}.csv`;
      a.click();
      URL.revokeObjectURL(url);
      App.toast(`Berkas batch transfer bank (${periode}) berhasil diunduh.`);
    } catch (err) {
      App.toast(err.message, true);
    }
  }

  async function openJournalModal() {
    const periode = App.getPayrollPeriod();
    try {
      const res = await api(`/api/payroll/journal?periode=${encodeURIComponent(periode)}`);
      const rowsHtml = (res.entries || []).map((e) => `
        <tr>
          <td class="mono-subtle">${esc(e.kode_akun)}</td>
          <td><strong>${esc(e.nama_akun)}</strong></td>
          <td class="num">${e.debit > 0 ? rp(e.debit) : "-"}</td>
          <td class="num">${e.kredit > 0 ? rp(e.kredit) : "-"}</td>
        </tr>`).join("");
      _openDrawer(
        `Jurnal Akuntansi Penggajian (${periode})`,
        `SRS-F-04.4 — Rekap Akrual Beban SDM & Kewajiban PPh 21 TER (${res.jumlah_pegawai} Pegawai)`,
        `<div class="table-wrap">
          <table class="sa-table">
            <thead><tr><th>Akun</th><th>Keterangan Akun GL</th><th class="num">Debit</th><th class="num">Kredit</th></tr></thead>
            <tbody>${rowsHtml}</tbody>
          </table>
        </div>`,
        `<button type="button" class="btn btn-secondary" onclick="window.print()">Cetak Jurnal PDF</button><button type="button" class="btn btn-secondary" onclick="App.closeDrawer()">Tutup</button>`
      );
    } catch (err) {
      App.toast(err.message, true);
    }
  }

  // =========================================================
  // FITUR 5: PENILAIAN KINERJA KPI & PELATIHAN (SRS-F-05)
  // =========================================================
  async function loadKpiView() {
    const per = document.getElementById("kpi-period-select")?.value || "ALL";
    s.kpiData = await api(`/api/kpi?periode=${encodeURIComponent(per)}`);
    const kpis = s.kpiData.kpis || [];
    const trns = s.kpiData.trainings || [];
    const waitSelf = kpis.filter((k) => k.status_kpi === "TARGET_SET").length;
    const evals = kpis.filter((k) => k.skor_akhir !== null && k.skor_akhir !== undefined);
    const avg = evals.length ? (evals.reduce((a, x) => a + Number(x.skor_akhir), 0) / evals.length).toFixed(1) : "-";

    document.getElementById("kpi-stat-total").textContent = kpis.length;
    document.getElementById("kpi-stat-wait-self").textContent = waitSelf;
    document.getElementById("kpi-stat-avg").textContent = avg;
    document.getElementById("kpi-stat-trn").textContent = trns.length;
    setKpiTab(s.kpiTab);
  }

  function setKpiTab(tab) {
    s.kpiTab = tab;
    document.querySelectorAll("[data-kpi-tab]").forEach((b) => b.classList.toggle("active", b.dataset.kpiTab === tab));
    document.getElementById("kpi-panel-eval").classList.toggle("hidden", tab !== "eval");
    document.getElementById("kpi-panel-training").classList.toggle("hidden", tab !== "training");
    if (!s.kpiData) return;

    const kpis = s.kpiData.kpis || [];
    const trns = s.kpiData.trainings || [];
    const actor = App.getActor();
    const perms = App.perms();
    document.getElementById("kpi-count-badge").textContent = tab === "eval" ? `${kpis.length} kartu KPI` : `${trns.length} pelatihan`;

    document.getElementById("kpi-eval-body").innerHTML = kpis.length === 0
      ? `<tr><td colspan="7" style="text-align:center;color:var(--text-muted);padding:20px;">Belum ada kartu target KPI pada kuartal terpilih.</td></tr>`
      : kpis.map((k) => {
          const isSelf = k.id_pegawai === actor?.id_pegawai && k.status_kpi !== "EVALUATED";
          const canEval = perms.can_evaluate_kpi_team && (k.id_penilai === actor?.id_pegawai || actor?.rbac_role === "ROLE_EXECUTIVE") && k.status_kpi !== "EVALUATED";
          return `
          <tr>
            <td><div class="cell-person">${App.avatarHtml(k.nama_lengkap, true)}<div><div class="cell-title">${esc(k.nama_lengkap)}</div><div class="cell-sub">${esc(k.periode_kuartal)} &bull; Penilai: ${esc(k.nama_penilai.split(",")[0])}</div></div></div></td>
            <td style="font-size:12.5px;">${esc(k.target_indikator)}</td>
            <td class="num">${k.skor_mandiri !== null ? Number(k.skor_mandiri).toFixed(1) : "-"}</td>
            <td class="num">${k.skor_atasan !== null ? Number(k.skor_atasan).toFixed(1) : "-"}</td>
            <td class="num"><strong>${k.skor_akhir !== null ? Number(k.skor_akhir).toFixed(1) : "-"}</strong></td>
            <td>${App.statusBadge(k.status_kpi === "EVALUATED" ? k.kategori_performa : k.status_kpi)}</td>
            <td class="num">
              <div class="btn-row" style="justify-content:flex-end;">
                ${isSelf ? `<button class="btn btn-primary btn-sm" onclick="SrsUI.openSelfAssessDrawer('${esc(k.id_kpi)}')">Isi Self-Assess</button>` : ""}
                ${canEval ? `<button class="btn btn-secondary btn-sm" onclick="SrsUI.openEvalKpiDrawer('${esc(k.id_kpi)}')">Nilai Atasan</button>` : ""}
              </div>
            </td>
          </tr>`;
        }).join("");

    document.getElementById("kpi-training-body").innerHTML = trns.length === 0
      ? `<tr><td colspan="6" style="text-align:center;color:var(--text-muted);padding:20px;">Belum ada rekomendasi pelatihan otomatis saat ini.</td></tr>`
      : trns.map((t) => `
        <tr>
          <td><div class="cell-person">${App.avatarHtml(t.nama_lengkap, true)}<div><div class="cell-title">${esc(t.nama_lengkap)}</div><div class="cell-sub">${esc(t.periode_kuartal)} &bull; Skor KPI ${Number(t.skor_akhir).toFixed(1)}</div></div></div></td>
          <td><div style="font-weight:600;">${esc(t.judul_program)}</div><div class="cell-sub">${esc(t.penyelenggara)}</div></td>
          <td style="font-size:12px;color:var(--text-secondary);">${esc(t.alasan_trigger)}</td>
          <td><span class="badge ${t.prioritas === "TINGGI" ? "badge-err" : "badge-warn"}">${esc(t.prioritas)}</span></td>
          <td>${App.statusBadge(t.status_pelatihan)}</td>
          <td class="num">
            ${perms.can_manage_training && t.status_pelatihan !== "COMPLETED" ? `<button class="btn btn-secondary btn-sm" onclick="SrsUI.advanceTraining('${esc(t.id_pelatihan)}', '${t.status_pelatihan === "RECOMMENDED" ? "SCHEDULED" : "COMPLETED"}')">${t.status_pelatihan === "RECOMMENDED" ? "Jadwalkan" : "Tandai Selesai"}</button>` : "-"}
          </td>
        </tr>`).join("");
  }

  function openKpiTargetDrawer() {
    const emps = s.kpiData?.employees || [];
    const opts = emps.map((e) => `<option value="${esc(e.id_pegawai)}">${esc(e.nama_lengkap)} (${esc(e.nip)})</option>`).join("");
    _openDrawer(
      "Tetapkan Target KPI Kuartalan (SRS-F-05.1)",
      "Hanya diotorisasi untuk Spesialis HRD",
      `<form id="drawer-kpi-target" onsubmit="SrsUI.submitKpiTarget(event)">
        <div class="field"><label>Karyawan</label><select id="dk-emp" class="input">${opts}</select></div>
        <div class="form-row">
          <div class="field"><label>Periode Kuartal</label><input id="dk-per" class="input tnum" value="2026-Q4" pattern="\\d{4}-Q[1-4]" required /></div>
          <div class="field"><label>Bobot (%)</label><input id="dk-bob" class="input tnum" type="number" min="10" max="100" value="100" required /></div>
        </div>
        <div class="field"><label>Indikator &amp; Target Kinerja</label><textarea id="dk-ind" class="input" rows="3" required>Pencapaian SLA penyelesaian tugas unit kerja &ge; 95% dan zero compliance incident.</textarea></div>
      </form>`,
      `<button type="button" class="btn btn-secondary" onclick="App.closeDrawer()">Batal</button><button type="submit" form="drawer-kpi-target" class="btn btn-primary">Simpan Target KPI</button>`
    );
  }

  async function submitKpiTarget(ev) {
    ev.preventDefault();
    try {
      const res = await api("/api/kpi/targets", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          id_pegawai: document.getElementById("dk-emp").value,
          periode_kuartal: document.getElementById("dk-per").value.trim(),
          bobot_pct: Number(document.getElementById("dk-bob").value),
          target_indikator: document.getElementById("dk-ind").value.trim(),
        }),
      });
      App.closeDrawer();
      App.toast(res.message);
      await loadKpiView();
    } catch (err) {
      App.toast(err.message, true);
    }
  }

  function openSelfAssessDrawer(idKpi) {
    const k = (s.kpiData?.kpis || []).find((x) => x.id_kpi === idKpi);
    if (!k) return;
    _openDrawer(
      `Self-Assessment KPI (${k.periode_kuartal})`,
      `Target: ${k.target_indikator}`,
      `<form id="drawer-kpi-self" onsubmit="SrsUI.submitSelfAssess(event, '${esc(idKpi)}')">
        <div class="field"><label>Skor Capaian Mandiri (0 – 100)</label><input id="dks-skor" class="input tnum" type="number" min="0" max="100" step="0.5" value="${k.skor_mandiri ?? 85}" required /></div>
        <div class="field"><label>Realisasi &amp; Penjelasan Capaian</label><textarea id="dks-note" class="input" rows="3" required>${esc(k.catatan_mandiri || "Seluruh target operasional kuartal berjalan telah diselesaikan sesuai standar K3 dan SLA.")}</textarea></div>
        <div class="field"><label>Bukti Dokumen Pendukung</label><input id="dks-bukti" class="input" value="${esc(k.bukti_capaian || "Laporan_Realisasi_KPI_Q4.pdf")}" /></div>
      </form>`,
      `<button type="button" class="btn btn-secondary" onclick="App.closeDrawer()">Batal</button><button type="submit" form="drawer-kpi-self" class="btn btn-primary">Kirim ke Atasan</button>`
    );
  }

  async function submitSelfAssess(ev, idKpi) {
    ev.preventDefault();
    try {
      const res = await api(`/api/kpi/${encodeURIComponent(idKpi)}/self-assess`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          skor_mandiri: Number(document.getElementById("dks-skor").value),
          catatan_mandiri: document.getElementById("dks-note").value.trim(),
          bukti_capaian: document.getElementById("dks-bukti").value.trim(),
        }),
      });
      App.closeDrawer();
      App.toast(res.message);
      await loadKpiView();
      await App.refreshOverview();
    } catch (err) {
      App.toast(err.message, true);
    }
  }

  function openEvalKpiDrawer(idKpi) {
    const k = (s.kpiData?.kpis || []).find((x) => x.id_kpi === idKpi);
    if (!k) return;
    _openDrawer(
      `Evaluasi Akhir KPI: ${k.nama_lengkap}`,
      `${k.periode_kuartal} • Skor < 75 otomatis memicu Pelatihan Kompetensi (<<extend>> UC-12)`,
      `<form id="drawer-kpi-eval" onsubmit="SrsUI.submitEvalKpi(event, '${esc(idKpi)}')">
        <div class="banner banner-info" style="margin-bottom:12px;"><div><strong>Self-Assessment Pegawai:</strong> Skor ${k.skor_mandiri ?? "-"} &mdash; "${esc(k.catatan_mandiri || "Belum diisi mandiri")}"</div></div>
        <div class="field"><label>Skor Penilaian Atasan (0 – 100)</label><input id="dke-skor" class="input tnum" type="number" min="0" max="100" step="0.5" value="84" required /></div>
        <div class="field"><label>Catatan &amp; Umpan Balik Penilai</label><textarea id="dke-note" class="input" rows="3" required>Kinerja sesuai standar operasional; pertahankan koordinasi tim.</textarea></div>
      </form>`,
      `<button type="button" class="btn btn-secondary" onclick="App.closeDrawer()">Batal</button><button type="submit" form="drawer-kpi-eval" class="btn btn-primary">Simpan Evaluasi</button>`
    );
  }

  async function submitEvalKpi(ev, idKpi) {
    ev.preventDefault();
    try {
      const res = await api(`/api/kpi/${encodeURIComponent(idKpi)}/evaluate`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          skor_atasan: Number(document.getElementById("dke-skor").value),
          catatan_atasan: document.getElementById("dke-note").value.trim(),
        }),
      });
      App.closeDrawer();
      App.toast(res.message);
      await loadKpiView();
    } catch (err) {
      App.toast(err.message, true);
    }
  }

  async function advanceTraining(idPelatihan, nextStatus) {
    try {
      await api(`/api/kpi/training/${encodeURIComponent(idPelatihan)}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ status_pelatihan: nextStatus }),
      });
      App.toast(`Status pelatihan diubah menjadi ${nextStatus}.`);
      await loadKpiView();
    } catch (err) {
      App.toast(err.message, true);
    }
  }

  // =========================================================
  // FITUR 6: TURNOVER RISK & SIMULATOR DSS WHAT-IF
  // =========================================================
  function renderTurnoverTable(tr) {
    const avgBadge = document.getElementById("ml-turnover-avg");
    const body = document.getElementById("ml-turnover-body");
    if (!body || !tr) return;
    if (avgBadge) avgBadge.textContent = `Rata-rata Risiko: ${tr.avg_turnover_risk_pct}% (${tr.high_risk_count} Tinggi)`;
    body.innerHTML = (tr.employees || []).slice(0, 8).map((x) => {
      const tone = x.risk_level === "TINGGI" ? "badge-err" : (x.risk_level === "SEDANG" ? "badge-warn" : "badge-ok");
      const pkwtTxt = x.days_to_contract_end !== null ? `${x.days_to_contract_end} hr` : "-";
      return `
      <tr>
        <td><div class="cell-person">${App.avatarHtml(x.nama_lengkap, true)}<div><div class="cell-title">${esc(x.nama_lengkap)}</div><div class="cell-sub">NIP ${esc(x.nip)}</div></div></div></td>
        <td>${App.statusBadge(x.status_karyawan)} <span class="cell-sub">${esc(x.kode_departemen)}</span></td>
        <td class="num">${Number(x.avg_ot).toFixed(1)} jam</td>
        <td class="num">${x.last_kpi !== null ? Number(x.last_kpi).toFixed(1) : "-"}</td>
        <td class="num">${esc(pkwtTxt)}</td>
        <td class="num"><span class="badge ${tone}">${Number(x.turnover_risk_pct).toFixed(1)}% (${esc(x.risk_level)})</span></td>
        <td style="font-size:12px;color:var(--text-secondary);">${esc(x.drivers.join("; "))}</td>
      </tr>`;
    }).join("");
  }

  function ensureDefaultWhatIf() {
    if (!s.whatifLoaded) {
      s.whatifLoaded = true;
      runWhatIfSim(null).catch(() => {});
    }
  }

  async function runWhatIfSim(ev) {
    if (ev) ev.preventDefault();
    const box = document.getElementById("whatif-output-box");
    if (!box) return;
    try {
      const res = await api("/api/ml/whatif-headcount", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          kode_departemen: document.getElementById("wi-dept").value,
          status_karyawan: document.getElementById("wi-status").value,
          jumlah_personel: Number(document.getElementById("wi-count").value || 3),
          est_jam_lembur: Number(document.getElementById("wi-ot").value || 10),
        }),
      });
      box.innerHTML = `
        <div class="banner banner-info">
          <div><strong>Acuan Posisi:</strong> ${esc(res.posisi_acuan)} (${esc(res.nama_departemen)}) &bull; Status: <strong>${esc(res.status_karyawan)}</strong> &bull; Penambahan: <strong>+${res.jumlah_personel_baru} personel</strong></div>
        </div>
        <div class="whatif-result-grid">
          <div class="kpi-card"><div class="kpi-title">Tambahan Gaji Bruto / Bln</div><div class="kpi-val" style="font-size:20px;">${rp(res.tambahan_bulanan_bruto)}</div><div class="kpi-meta">+${res.kenaikan_payroll_pct}% dari baseline perusahaan</div></div>
          <div class="kpi-card"><div class="kpi-title">Tambahan Bersih (THP) / Bln</div><div class="kpi-val" style="font-size:20px;color:var(--emerald-ink);">${rp(res.tambahan_bulanan_bersih)}</div><div class="kpi-meta">Termasuk lembur ${res.est_jam_lembur} jam/org</div></div>
          <div class="kpi-card"><div class="kpi-title">Pajak PPh 21 TER + BPJS / Bln</div><div class="kpi-val" style="font-size:20px;">${rp(res.tambahan_pph21_bulanan + res.tambahan_bpjs_bulanan)}</div><div class="kpi-meta">PPh21: ${rp(res.tambahan_pph21_bulanan)} | BPJS: ${rp(res.tambahan_bpjs_bulanan)}</div></div>
          <div class="kpi-card"><div class="kpi-title">Proyeksi Total Payroll Baru</div><div class="kpi-val" style="font-size:20px;color:var(--accent-ink);">${rp(res.proyeksi_total_company_bruto)}</div><div class="kpi-meta">Rasio anggaran unit tahunan: ${res.rasio_terhadap_anggaran_dept_pct}%</div></div>
        </div>`;
    } catch (err) {
      App.toast(err.message, true);
    }
  }

  return {
    renderHomeSrsAlert,
    openCareerPortal,
    submitCareerApplication,
    loadRekrutmenView,
    setRekTab,
    openNewJobDrawer,
    submitNewJob,
    toggleJobStatus,
    openApplicantDrawer,
    submitApplicantStage,
    openIdCardDrawer,
    submitEmployeeDoc,
    switchCutiMode,
    loadLemburList,
    openOvertimeDrawer,
    submitOvertimeDrawer,
    cancelLembur,
    loadLemburQueue,
    decideLembur,
    exportBankCsv,
    openJournalModal,
    loadKpiView,
    setKpiTab,
    openKpiTargetDrawer,
    submitKpiTarget,
    openSelfAssessDrawer,
    submitSelfAssess,
    openEvalKpiDrawer,
    submitEvalKpi,
    advanceTraining,
    renderTurnoverTable,
    ensureDefaultWhatIf,
    runWhatIfSim,
  };
})());
