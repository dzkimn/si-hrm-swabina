/* Swabina HR — Enterprise SaaS Frontend Controller */

const App = (() => {
  const AVATAR_TONES = [
    { bg: "#fee2e2", fg: "#991b1b" },
    { bg: "#dbeafe", fg: "#1e40af" },
    { bg: "#dcfce7", fg: "#166534" },
    { bg: "#fef3c7", fg: "#92400e" },
    { bg: "#f3e8ff", fg: "#6b21a8" },
    { bg: "#e0e7ff", fg: "#3730a3" },
  ];

  const VIEW_NAMES = {
    home: "Beranda",
    rekrutmen: "Rekrutmen & NLP",
    karyawan: "Direktori & Dokumen",
    cuti: "Cuti & Lembur",
    persetujuan: "Persetujuan Cuti & Lembur",
    presensi: "Presensi & GPS",
    kpi: "Kinerja (KPI) & Pelatihan",
    payroll: "Penggajian & Slip",
    analitik: "Laporan Eksekutif & DSS",
    keamanan: "Aktivitas & Keamanan",
  };

  const ROLE_LABELS = {
    ROLE_EXECUTIVE: "Direksi & Eksekutif",
    ROLE_HRD_PAYROLL: "Spesialis HRD & Payroll",
    ROLE_APPROVER: "Manajer / Penyetuju",
    ROLE_ESS: "Karyawan Operasional",
  };

  const ACT_LABELS = {
    LOGIN_SUCCESS: { label: "Masuk Portal", tone: "ok" },
    LOGIN_FAILED: { label: "Gagal Masuk", tone: "err" },
    ACCOUNT_LOCKOUT_15M: { label: "Akun Dikunci Sementara", tone: "err" },
    SUBMIT_CUTI: { label: "Pengajuan Cuti Baru", tone: "info" },
    APPROVE_CUTI: { label: "Cuti Disetujui", tone: "ok" },
    REJECT_CUTI: { label: "Cuti Ditolak", tone: "err" },
    CANCEL_CUTI: { label: "Cuti Dibatalkan", tone: "warn" },
    CHECKIN_PRESENSI: { label: "Catat Kehadiran GPS", tone: "info" },
    GENERATE_PAYROLL: { label: "Proses Payroll Bulanan", tone: "ok" },
    DISBURSE_PAYROLL: { label: "Pencairan Transfer Gaji", tone: "ok" },
    EXPORT_BANK_BATCH: { label: "Ekspor Transfer Bank", tone: "ok" },
    CREATE_PEGAWAI: { label: "Karyawan Baru Ditambahkan", tone: "ok" },
    UPDATE_PEGAWAI: { label: "Profil Karyawan Diperbarui", tone: "info" },
    TOGGLE_ACTIVE_PEGAWAI: { label: "Perubahan Status Aktif", tone: "warn" },
    CREATE_LOWONGAN: { label: "Lowongan Kerja Baru", tone: "info" },
    APPLY_NLP_CANDIDATE: { label: "Pelamar Baru (NLP)", tone: "info" },
    UPDATE_SELEKSI_PELAMAR: { label: "Tahap Seleksi Kandidat", tone: "ok" },
    UPLOAD_DOC_AES256: { label: "Arsip Dokumen AES-256", tone: "ok" },
    SUBMIT_LEMBUR: { label: "Pengajuan Lembur", tone: "info" },
    APPROVED_LEMBUR: { label: "Lembur Disetujui", tone: "ok" },
    REJECTED_LEMBUR: { label: "Lembur Ditolak", tone: "err" },
    CANCEL_LEMBUR: { label: "Lembur Dibatalkan", tone: "warn" },
    SET_KPI_TARGET: { label: "Penetapan Target KPI", tone: "info" },
    SELF_ASSESS_KPI: { label: "Self-Assessment KPI", tone: "info" },
    EVALUATE_KPI: { label: "Evaluasi KPI Atasan", tone: "ok" },
    UPDATE_TRAINING: { label: "Pembaruan Pelatihan", tone: "ok" },
  };

  const state = {
    authenticated: false,
    actor: null,
    overview: null,
    view: "home",
    presentationMode: false,
    master: null,
    empStatusFilter: "ALL",
    cutiDash: null,
    cutiFilter: "all",
    approvalData: null,
    apprTab: "pending",
    presensiData: null,
    presensiFilter: "ALL",
    payrollData: null,
    payrollTab: "all",
    selectedSlip: null,
    analyticsData: null,
    anaTab: "bi",
    mlData: null,
    copilotHistory: [],
    charts: {},
  };

  function esc(val) {
    if (val === null || val === undefined) return "";
    return String(val)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function rp(val) {
    return "Rp " + Math.round(Number(val || 0)).toLocaleString("id-ID");
  }

  function initials(name) {
    const clean = String(name || "U").replace(/^(Ir\.|Dr\.|H\.)\s+/i, "").split(",")[0].trim();
    const parts = clean.split(/\s+/);
    return (parts[0]?.[0] || "U") + (parts[1]?.[0] || "");
  }

  function avatarHtml(name, small = false) {
    let hash = 0;
    const s = String(name || "");
    for (let i = 0; i < s.length; i++) hash = s.charCodeAt(i) + ((hash << 5) - hash);
    const tone = AVATAR_TONES[Math.abs(hash) % AVATAR_TONES.length];
    return `<div class="avatar ${small ? "avatar-sm" : ""}" style="background:${tone.bg};color:${tone.fg};">${esc(initials(name).toUpperCase())}</div>`;
  }

  function statusBadge(status) {
    const s = String(status || "").toUpperCase();
    const map = {
      APPROVED: ["Disetujui", "badge-ok"],
      PAID: ["Sudah Dibayar", "badge-ok"],
      TEPAT_WAKTU: ["Tepat Waktu", "badge-ok"],
      LEMBUR_SAH: ["Lembur Terverifikasi", "badge-ok"],
      TETAP: ["Tetap", "badge-ok"],
      OPEN: ["Terbuka", "badge-ok"],
      HIRED: ["Diterima (Hired)", "badge-ok"],
      OFFERED: ["Penawaran Kerja", "badge-ok"],
      EVALUATED: ["Selesai Dinilai", "badge-ok"],
      COMPLETED: ["Selesai Pelatihan", "badge-ok"],
      SANGAT_BAIK: ["Sangat Baik", "badge-ok"],
      BAIK: ["Baik", "badge-info"],
      SCREENING_NLP: ["Lolos Screening NLP", "badge-info"],
      INTERVIEW_SCHEDULED: ["Jadwal Wawancara", "badge-warn"],
      SELF_ASSESSED: ["Menunggu Nilai Atasan", "badge-warn"],
      TARGET_SET: ["Isi Self-Assessment", "badge-info"],
      SCHEDULED: ["Terjadwal Pelatihan", "badge-info"],
      RECOMMENDED: ["Direkomendasikan", "badge-warn"],
      CUKUP: ["Cukup (<75 Pelatihan)", "badge-warn"],
      PERLU_PEMBINAAN: ["Perlu Pembinaan", "badge-err"],
      SUBMITTED: ["Berkas Masuk", "badge-muted"],
      CLOSED: ["Ditutup", "badge-muted"],
      PENDING_APPROVAL: ["Menunggu Persetujuan", "badge-warn"],
      PENDING_BANK: ["Proses Transfer Bank", "badge-warn"],
      PENDING: ["Menunggu", "badge-warn"],
      KONTRAK: ["Kontrak", "badge-warn"],
      REJECTED: ["Ditolak", "badge-err"],
      CANCELLED: ["Dibatalkan", "badge-muted"],
      TERLAMBAT: ["Terlambat / Anomali", "badge-err"],
      HOLD: ["Ditahan", "badge-err"],
    };
    const [label, cls] = map[s] || [s, "badge-muted"];
    return `<span class="badge ${cls}">${esc(label)}</span>`;
  }

  function humanizeAuditText(txt) {
    return String(txt || "")
      .replace(/ROLE_EXECUTIVE/g, "Direksi & Eksekutif")
      .replace(/ROLE_HRD_PAYROLL/g, "HRD & Payroll")
      .replace(/ROLE_APPROVER/g, "Manajer Penyetuju")
      .replace(/ROLE_ESS/g, "Karyawan")
      .replace(/permohonan cuti tahunan CUTI-2026-(\d+)/gi, "cuti tahunan (#$1)")
      .replace(/permohonan cuti CUTI-2026-(\d+)/gi, "pengajuan cuti (#$1)")
      .replace(/CUTI-2026-(\d+)/g, "pengajuan cuti (#$1)")
      .replace(/PRES-2026-(\d+)/g, "presensi #$1")
      .replace(/MOBILE_GPS/g, "Mobile GPS");
  }

  function perms() {
    return (
      state.actor?.permissions || {
        views: ["home", "cuti", "presensi", "payroll"],
        can_view_directory: false,
        can_manage_employees: false,
        can_view_all_cuti: false,
        can_approve_cuti: false,
        can_view_all_presensi: false,
        can_view_all_payroll: false,
        can_run_payroll: false,
        can_view_analytics: false,
        can_view_audit_logs: false,
      }
    );
  }

  async function api(url, options = {}) {
    const hdrs = new Headers(options.headers || {});
    const actorId = state.actor?.id_pegawai || sessionStorage.getItem("swabina_actor_id");
    if (actorId && !hdrs.has("X-Actor-Id")) {
      hdrs.set("X-Actor-Id", actorId);
    }
    const res = await fetch(url, { ...options, headers: hdrs });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      const detail = data.detail || {};
      const err = new Error(detail.message || data.message || `Gagal memproses permintaan (${res.status}).`);
      err.code = detail.error_code || "ERR";
      throw err;
    }
    return data;
  }

  function toast(msg, isError = false) {
    const stack = document.getElementById("toast-stack");
    const el = document.createElement("div");
    el.className = `toast ${isError ? "err" : ""}`;
    el.textContent = msg;
    stack.appendChild(el);
    setTimeout(() => el.remove(), 4000);
  }

  function showBanner(html, type = "info") {
    const el = document.getElementById("global-banner");
    el.className = `banner banner-${type}`;
    document.getElementById("global-banner-msg").innerHTML = html;
  }

  function hideBanner() {
    document.getElementById("global-banner").classList.add("hidden");
  }

  // =========================================================
  // AUTHENTICATION FLOW
  // =========================================================
  function toggleAuthPass() {
    const el = document.getElementById("login-pass");
    el.type = el.type === "password" ? "text" : "password";
  }

  async function handleLogin(ev) {
    ev.preventDefault();
    await performLogin(
      document.getElementById("login-ident").value.trim(),
      document.getElementById("login-pass").value
    );
  }

  async function quickLogin(email) {
    document.getElementById("login-ident").value = email;
    document.getElementById("login-pass").value = "Swabina@2026";
    await performLogin(email, "Swabina@2026");
  }

  async function simulateLockout() {
    document.getElementById("login-pass").value = "SandiSalahDemo";
    await performLogin(document.getElementById("login-ident").value.trim(), "SandiSalahDemo");
  }

  async function unlockDemo() {
    await api("/api/auth/unlock-demo", { method: "POST" });
    document.getElementById("login-pass").value = "Swabina@2026";
    document.getElementById("auth-error-banner").classList.add("hidden");
    toast("Kunci akun demo berhasil dipulihkan.");
  }

  async function performLogin(identifier, password) {
    const errBox = document.getElementById("auth-error-banner");
    errBox.classList.add("hidden");
    try {
      const res = await api("/api/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ identifier, password }),
      });
      state.authenticated = true;
      state.actor = res.user;
      sessionStorage.setItem("swabina_actor_id", res.user.id_pegawai);
      await enterWorkspace();
      toast(`Selamat datang, ${res.user.nama_lengkap}`);
    } catch (err) {
      document.getElementById("auth-error-msg").textContent = err.message;
      errBox.classList.remove("hidden");
    }
  }

  function logout() {
    state.authenticated = false;
    state.actor = null;
    state.copilotHistory = [];
    sessionStorage.removeItem("swabina_actor_id");
    document.getElementById("app-shell").classList.add("hidden");
    document.getElementById("auth-screen").classList.remove("hidden");
    document.getElementById("auth-error-banner").classList.add("hidden");
  }

  async function refreshOverview() {
    const explicitId = state.actor?.id_pegawai || sessionStorage.getItem("swabina_actor_id") || "PEG-003";
    state.overview = await api(`/api/overview?actor_id=${encodeURIComponent(explicitId)}`);
    document.getElementById("nav-pending-count").textContent =
      state.overview.badges.pending_total_approval ?? state.overview.badges.pending_cuti;
    document.getElementById("pres-db-stats").textContent =
      `${state.overview.db_stats.core_tables || 11} Inti + ${state.overview.db_stats.ext_tables || 0} SRS (${state.overview.db_stats.total_rows} Baris)`;

    const sw = document.getElementById("topbar-actor-switch");
    sw.innerHTML = state.overview.actors
      .map(
        (a) =>
          `<option value="${esc(a.id_pegawai)}">${esc(a.nama_lengkap.split(",")[0])} (${esc(ROLE_LABELS[a.rbac_role] || a.rbac_role)})</option>`
      )
      .join("");

    const savedId = state.actor?.id_pegawai || sessionStorage.getItem("swabina_actor_id");
    state.actor =
      state.overview.actors.find((a) => a.id_pegawai === savedId) ||
      state.overview.actors.find((a) => a.id_pegawai === "PEG-003") ||
      state.overview.actors[0];

    sw.value = state.actor.id_pegawai;
    renderActorProfileChrome();
    applyRbacUi();
  }

  function applyRbacUi() {
    const p = perms();
    const allowed = new Set(p.views || ["home"]);

    document.querySelectorAll(".nav-btn[data-view]").forEach((btn) => {
      btn.classList.toggle("hidden", !allowed.has(btn.dataset.view));
    });
    document.querySelectorAll(".nav-section[data-section-views]").forEach((sec) => {
      const views = sec.dataset.sectionViews.split(",");
      sec.classList.toggle("hidden", !views.some((v) => allowed.has(v)));
    });

    document.getElementById("nav-sec-fin").textContent = p.can_view_all_payroll
      ? "Keuangan & Eksekutif"
      : "Kompensasi Pribadi";
    document.getElementById("nav-payroll-label").textContent = p.can_view_all_payroll
      ? "Penggajian & Slip"
      : "Slip Gaji Saya";

    document.getElementById("btn-add-emp").classList.toggle("hidden", !p.can_manage_employees);
    document.getElementById("emp-readonly-chip").classList.toggle("hidden", p.can_manage_employees || !p.can_view_directory);
    document.getElementById("btn-run-payroll").classList.toggle("hidden", !p.can_run_payroll);
    document.getElementById("pay-tab-kontrak").classList.toggle("hidden", !p.can_view_all_payroll);
    document.getElementById("btn-pay-bank-csv")?.classList.toggle("hidden", !p.can_export_bank);
    document.getElementById("btn-pay-journal")?.classList.toggle("hidden", !p.can_view_all_payroll);
    document.getElementById("btn-add-job")?.classList.toggle("hidden", !p.can_manage_recruitment);
    document.getElementById("btn-add-kpi-target")?.classList.toggle("hidden", !p.can_manage_kpi_targets);

    document.getElementById("pay-heading").textContent = p.can_view_all_payroll
      ? "Penggajian & Slip Gaji"
      : "Slip Gaji Elektronik Saya";
    document.getElementById("pay-subheading").textContent = p.can_view_all_payroll
      ? "Kelola pencairan gaji bulanan, lembur 1/173, iuran BPJS, dan pajak PPh 21 TER PP 58/2023."
      : "Lihat rincian penghasilan, lembur, potongan BPJS & PPh 21 TER, serta unduh slip gaji PDF Anda.";
  }

  function renderActorProfileChrome() {
    const a = state.actor;
    if (!a) return;
    const av = document.getElementById("sidebar-avatar");
    av.outerHTML = `<div id="sidebar-avatar" class="avatar" style="background:#fee2e2;color:#991b1b;">${esc(initials(a.nama_lengkap).toUpperCase())}</div>`;
    document.getElementById("sidebar-user-name").textContent = a.nama_lengkap.split(",")[0];
    document.getElementById("sidebar-user-role").textContent = `${ROLE_LABELS[a.rbac_role] || a.rbac_role}`;
  }

  async function enterWorkspace() {
    document.getElementById("auth-screen").classList.add("hidden");
    document.getElementById("app-shell").classList.remove("hidden");
    await refreshOverview();
    await navigate("home");
  }

  async function switchActor(idPeg) {
    const found = state.overview?.actors?.find((a) => a.id_pegawai === idPeg);
    if (!found) return;
    state.actor = found;
    state.master = null;
    sessionStorage.setItem("swabina_actor_id", found.id_pegawai);
    await refreshOverview();
    const targetView = perms().views.includes(state.view) ? state.view : "home";
    toast(`Beralih ke ${found.nama_lengkap} (${ROLE_LABELS[found.rbac_role] || found.rbac_role})`);
    await navigate(targetView);
  }

  async function navigate(viewKey) {
    const p = perms();
    if (!p.views.includes(viewKey)) {
      viewKey = "home";
    }
    state.view = viewKey;
    document.querySelectorAll(".app-view").forEach((el) => el.classList.add("hidden"));
    document.getElementById(`view-${viewKey}`).classList.remove("hidden");
    document.querySelectorAll(".nav-btn").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.view === viewKey);
    });
    document.getElementById("sidebar").classList.remove("open");
    const pageTitle = viewKey === "payroll" && !p.can_view_all_payroll ? "Slip Gaji Saya" : VIEW_NAMES[viewKey] || "Beranda";
    document.getElementById("topbar-current-name").textContent = pageTitle;
    hideBanner();

    if (viewKey === "home") await loadHomeView();
    if (viewKey === "rekrutmen") await SrsUI.loadRekrutmenView();
    if (viewKey === "karyawan") await loadKaryawanView();
    if (viewKey === "cuti") {
      await loadCutiView(state.actor?.id_pegawai || "PEG-003");
      await SrsUI.loadLemburList();
    }
    if (viewKey === "persetujuan") {
      await loadPersetujuanView();
      await SrsUI.loadLemburQueue();
    }
    if (viewKey === "presensi") await loadPresensiView();
    if (viewKey === "kpi") await SrsUI.loadKpiView();
    if (viewKey === "payroll") await loadPayrollView();
    if (viewKey === "analitik") await loadAnalitikView();
    if (viewKey === "keamanan") await loadKeamananView();
  }

  // =========================================================
  // VIEW 1: BERANDA RINGKASAN (DISESUAIKAN PER ROLE RBAC)
  // =========================================================
  async function loadHomeView() {
    await refreshOverview();
    const srsAlert = document.getElementById("home-srs-alert");
    if (srsAlert && window.SrsUI) {
      SrsUI.renderHomeSrsAlert(srsAlert);
    }
    const a = state.actor;
    const p = perms();
    const hr = new Date().getHours();
    const greet = hr < 11 ? "Selamat Pagi" : hr < 15 ? "Selamat Siang" : hr < 18 ? "Selamat Sore" : "Selamat Malam";
    document.getElementById("home-greeting").textContent = `${greet}, ${a.nama_lengkap.split(",")[0]}`;
    document.getElementById("home-sub").textContent = `${a.nama_jabatan} • ${a.nama_departemen} (${ROLE_LABELS[a.rbac_role] || ""})`;

    const k = state.overview.home_kpis;
    if (p.can_view_directory) {
      document.getElementById("home-kpi1-title").textContent = "Karyawan Aktif";
      document.getElementById("home-kpi-emp").textContent = k.pegawai_aktif;
      document.getElementById("home-kpi1-meta").textContent = "Tersebar di 5 divisi operasional";
    } else {
      document.getElementById("home-kpi1-title").textContent = "Unit Kerja Anda";
      document.getElementById("home-kpi-emp").textContent = a.kode_departemen || "-";
      document.getElementById("home-kpi1-meta").textContent = a.nama_departemen || "PT. Swabina Gatra";
    }

    if (p.can_approve_cuti) {
      document.getElementById("home-kpi2-title").textContent = "Antrean Persetujuan Anda";
      document.getElementById("home-kpi-pending").textContent = state.overview.badges.pending_cuti;
      document.getElementById("home-kpi2-meta").textContent = "Pengajuan tim menunggu keputusan Anda";
    } else {
      document.getElementById("home-kpi2-title").textContent = "Pengajuan Cuti Diproses";
      document.getElementById("home-kpi-pending").textContent = state.overview.badges.my_pending_cuti;
      document.getElementById("home-kpi2-meta").textContent = "Menunggu keputusan atasan langsung";
    }

    document.getElementById("home-kpi3-title").textContent = "Sisa Kuota Cuti Anda";
    document.getElementById("home-kpi-quota").textContent = `${a.sisa_kuota ?? 12} Hari`;
    document.getElementById("home-kpi3-meta").textContent = "Periode hak tahunan 2026";

    document.getElementById("home-kpi4-title").textContent = p.can_view_all_payroll
      ? "Realisasi Payroll Perusahaan"
      : "Gaji Bersih Terakhir Anda";
    document.getElementById("home-kpi-payroll").textContent = rp(k.latest_payroll_bersih);
    document.getElementById("home-kpi-payroll-sub").textContent = `Periode pencairan ${k.latest_periode}`;

    const pendBox = document.getElementById("home-pending-list");
    const leftTitle = document.getElementById("home-left-title");
    const leftSub = document.getElementById("home-left-sub");
    const leftBtn = document.getElementById("home-left-btn");

    if (p.can_approve_cuti) {
      leftTitle.textContent = "Membutuhkan Tinjauan Anda";
      leftSub.textContent = "Permohonan cuti tim yang ditujukan langsung kepada Anda";
      leftBtn.textContent = "Buka Persetujuan";
      leftBtn.onclick = () => navigate("persetujuan");

      const appr = await api("/api/approval/queue");
      pendBox.innerHTML =
        appr.pending.length === 0
          ? `<div style="color:var(--text-muted);font-size:13px;">Tidak ada permohonan cuti tim yang menunggu keputusan Anda saat ini.</div>`
          : appr.pending
              .map(
                (item) => `
            <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;padding:10px 0;border-bottom:1px solid var(--border-hairline);">
              <div class="cell-person">
                ${avatarHtml(item.pemohon, true)}
                <div>
                  <div class="cell-title">${esc(item.pemohon)}</div>
                  <div class="cell-sub">${esc(item.jenis_cuti)} &bull; ${esc(item.tgl_mulai)} (${item.total_hari_kerja} hari)</div>
                </div>
              </div>
              <button class="btn btn-secondary btn-sm" onclick="App.navigate('persetujuan')">Tinjau</button>
            </div>`
              )
              .join("");
    } else {
      leftTitle.textContent = "Riwayat Pengajuan Cuti Anda";
      leftSub.textContent = "Status permohonan cuti & izin terbaru akun Anda";
      leftBtn.textContent = "Kelola Cuti";
      leftBtn.onclick = () => navigate("cuti");

      const myCuti = await api(`/api/cuti/dashboard?id_pegawai=${encodeURIComponent(a.id_pegawai)}`);
      const recentMine = myCuti.transactions.slice(0, 4);
      pendBox.innerHTML =
        recentMine.length === 0
          ? `<div style="color:var(--text-muted);font-size:13px;">Belum ada pengajuan cuti tercatat untuk akun Anda.</div>`
          : recentMine
              .map(
                (c) => `
            <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;padding:10px 0;border-bottom:1px solid var(--border-hairline);">
              <div>
                <div class="cell-title">${esc(c.jenis_cuti)} &bull; ${esc(c.tgl_mulai)} (${c.total_hari_kerja} hari)</div>
                <div class="cell-sub">${esc(c.alasan_cuti)}</div>
              </div>
              ${statusBadge(c.status_pengajuan)}
            </div>`
              )
              .join("");
    }

    const rightTitle = document.getElementById("home-right-title");
    const rightSub = document.getElementById("home-right-sub");
    const rightBtn = document.getElementById("home-right-btn");
    rightTitle.textContent = p.can_view_audit_logs ? "Aktivitas Terbaru Perusahaan" : "Aktivitas Akun Anda";
    rightSub.textContent = p.can_view_audit_logs
      ? "Catatan aktivitas pengajuan, persetujuan, dan penggajian"
      : "Riwayat sesi masuk, pengajuan cuti, dan presensi akun pribadi Anda";
    rightBtn.classList.toggle("hidden", !p.can_view_audit_logs);

    const logScope = p.can_view_audit_logs ? "auto" : "self";
    const logs = await api(`/api/audit-logs?limit=5&scope=${logScope}`);
    const actBox = document.getElementById("home-activity-list");
    actBox.innerHTML =
      logs.logs.length === 0
        ? `<div style="color:var(--text-muted);font-size:13px;">Belum ada catatan aktivitas terbaru pada sesi Anda.</div>`
        : logs.logs
            .map((l) => {
              const meta = ACT_LABELS[l.aksi_aktivitas] || { label: l.aksi_aktivitas, tone: "muted" };
              return `
          <div style="display:flex;align-items:flex-start;justify-content:space-between;gap:10px;padding:10px 0;border-bottom:1px solid var(--border-hairline);">
            <div>
              <div style="font-size:13px;font-weight:600;">${esc(l.nama_lengkap)} <span class="badge badge-${meta.tone}" style="margin-left:4px;">${esc(meta.label)}</span></div>
              <div class="cell-sub">${esc(humanizeAuditText(l.keterangan_audit))}</div>
            </div>
            <div class="mono-subtle" style="white-space:nowrap;">${esc(l.waktu_log.slice(0, 16))}</div>
          </div>`;
            })
            .join("");
  }

  // =========================================================
  // VIEW 2: DIREKTORI KARYAWAN + DRAWER
  // =========================================================
  async function loadKaryawanView() {
    const [masterRes, alertRes] = await Promise.all([
      api("/api/master/bootstrap"),
      api("/api/master/contract-alerts"),
    ]);
    state.master = masterRes;
    const alertBanner = document.getElementById("emp-contract-alert-banner");
    if (alertBanner) {
      if (alertRes.urgent_count > 0) {
        const listTxt = alertRes.urgent_alerts
          .map((a) => `<strong>${esc(a.nama_lengkap.split(",")[0])}</strong> (${a.days_remaining} hr, habis ${esc(a.tgl_berakhir)})`)
          .join(" &bull; ");
        alertBanner.classList.remove("hidden");
        alertBanner.innerHTML = `<div><strong>Peringatan Kontrak PKWT H-30 (${alertRes.urgent_count} Karyawan):</strong> ${listTxt}. Segera evaluasi perpanjangan di Arsip Dokumen.</div>`;
      } else {
        alertBanner.classList.add("hidden");
      }
    }
    document.getElementById("dept-strip").innerHTML = state.master.departemen
      .map((d) => {
        const count = state.master.pegawai.filter((p) => p.kode_departemen === d.kode_departemen && Number(p.is_active) === 1).length;
        return `<div class="dept-card"><strong>${esc(d.nama_departemen.replace("Divisi ", ""))}</strong><span>${count} karyawan &bull; ${esc(d.lokasi_kantor)}</span></div>`;
      })
      .join("");
    renderEmployeeTable();
  }

  function filterEmployees(status) {
    state.empStatusFilter = status;
    document.querySelectorAll("[data-emp-status]").forEach((b) => b.classList.toggle("active", b.dataset.empStatus === status));
    renderEmployeeTable();
  }

  function renderEmployeeTable() {
    if (!state.master) return;
    const q = (document.getElementById("emp-search").value || "").toLowerCase();
    const list = state.master.pegawai.filter((p) => {
      const mStatus = state.empStatusFilter === "ALL" || p.status_karyawan === state.empStatusFilter;
      const hay = `${p.nip} ${p.nama_lengkap} ${p.nama_jabatan} ${p.nama_departemen}`.toLowerCase();
      return mStatus && (!q || hay.includes(q));
    });

    document.getElementById("emp-table-body").innerHTML = list
      .map((p) => {
        const aktif = Number(p.is_active) === 1;
        return `
        <tr style="${aktif ? "" : "opacity:0.6;"}">
          <td>
            <div class="cell-person">
              ${avatarHtml(p.nama_lengkap)}
              <div>
                <div class="cell-title">${esc(p.nama_lengkap)}</div>
                <div class="cell-sub">NIP ${esc(p.nip)} &bull; ${esc(p.email_perusahaan)}</div>
              </div>
            </div>
          </td>
          <td>
            <div style="font-weight:500;">${esc(p.nama_jabatan)}</div>
            <div class="cell-sub">${esc(p.nama_departemen)}</div>
          </td>
          <td>${esc(p.nama_atasan)}</td>
          <td>
            ${statusBadge(p.status_karyawan)}
            ${aktif ? "" : '<span class="badge badge-err" style="margin-left:4px;">Nonaktif</span>'}
            <div class="cell-sub">PTKP ${esc(p.status_ptkp)}</div>
          </td>
          <td class="num">${rp(p.gaji_pokok)}</td>
          <td class="num">${p.sisa_kuota ?? 12} / ${p.total_hak_tahunan ?? 12} hr</td>
          <td class="num">
            <div class="btn-row" style="justify-content:flex-end;">
              <button class="btn btn-secondary btn-sm" onclick="SrsUI.openIdCardDrawer('${esc(p.id_pegawai)}')">ID Card QR</button>
              ${
                perms().can_manage_employees
                  ? `<button class="btn btn-secondary btn-sm" onclick="App.openPegawaiDrawer('${esc(p.id_pegawai)}')">Ubah</button>
                     <button class="btn btn-secondary btn-sm" onclick="App.togglePegawaiStatus('${esc(p.id_pegawai)}')">${aktif ? "Nonaktifkan" : "Aktifkan"}</button>`
                  : ""
              }
            </div>
          </td>
        </tr>`;
      })
      .join("");
  }

  async function openPegawaiDrawer(editId = null) {
    if (!state.master) state.master = await api("/api/master/bootstrap");
    const p = editId ? state.master.pegawai.find((x) => x.id_pegawai === editId) : null;
    const isEdit = Boolean(p);

    document.getElementById("drawer-title").textContent = isEdit ? `Ubah Data ${p.nama_lengkap}` : "Tambah Karyawan Baru";
    document.getElementById("drawer-subtitle").textContent = isEdit ? `NIP ${p.nip}` : "Karyawan baru otomatis mendapat 12 hari hak cuti tahunan";

    const jabOpts = state.master.jabatan
      .map((j) => `<option value="${esc(j.id_jabatan)}" data-gaji="${j.gaji_pokok_standar}" ${p?.id_jabatan === j.id_jabatan ? "selected" : ""}>${esc(j.nama_jabatan)} — ${esc(j.nama_departemen.replace("Divisi ", ""))}</option>`)
      .join("");
    const mgrOpts =
      `<option value="">Tidak ada (Tingkat Direksi)</option>` +
      state.master.pegawai
        .filter((m) => Number(m.level_eselon) <= 3 && m.id_pegawai !== editId)
        .map((m) => `<option value="${esc(m.id_pegawai)}" ${p?.id_atasan_langsung === m.id_pegawai ? "selected" : ""}>${esc(m.nama_lengkap)} (${esc(m.nama_jabatan)})</option>`)
        .join("");

    document.getElementById("drawer-body").innerHTML = `
      <form id="drawer-emp-form" onsubmit="App.savePegawaiDrawer(event, '${esc(editId || "")}')">
        <div class="field">
          <label>Nama Lengkap beserta Gelar</label>
          <input id="d-emp-nama" class="input" type="text" required value="${esc(p?.nama_lengkap || "")}" placeholder="Contoh: Raka Pratama Putra, S.T." />
        </div>
        <div class="form-2col">
          <div class="field">
            <label>NIP (9–18 Digit)</label>
            <input id="d-emp-nip" class="input tnum" type="text" required pattern="\\d{9,18}" value="${esc(p?.nip || "")}" placeholder="200301016" />
          </div>
          <div class="field">
            <label>Nomor Telepon</label>
            <input id="d-emp-telp" class="input tnum" type="text" required value="${esc(p?.no_telepon || "")}" placeholder="081231000016" />
          </div>
        </div>
        <div class="field">
          <label>Email Perusahaan</label>
          <input id="d-emp-email" class="input" type="email" required value="${esc(p?.email_perusahaan || "")}" placeholder="nama@swabinagatra.co.id" />
        </div>
        <div class="field">
          <label>Jabatan &amp; Unit Kerja</label>
          <select id="d-emp-jab" class="input" onchange="App.syncDrawerSalary()">${jabOpts}</select>
        </div>
        <div class="field">
          <label>Atasan Langsung</label>
          <select id="d-emp-mgr" class="input">${mgrOpts}</select>
        </div>
        <div class="form-2col">
          <div class="field">
            <label>Status Kerja</label>
            <select id="d-emp-status" class="input">
              <option value="TETAP" ${p?.status_karyawan === "TETAP" ? "selected" : ""}>Karyawan Tetap</option>
              <option value="KONTRAK" ${p?.status_karyawan === "KONTRAK" ? "selected" : ""}>Karyawan Kontrak</option>
            </select>
          </div>
          <div class="field">
            <label>Status Pajak (PTKP)</label>
            <select id="d-emp-ptkp" class="input">
              ${["TK/0", "K/0", "K/1", "K/2"].map((x) => `<option value="${x}" ${p?.status_ptkp === x ? "selected" : ""}>${x}</option>`).join("")}
            </select>
          </div>
        </div>
        <div class="form-2col">
          <div class="field">
            <label>Tanggal Bergabung</label>
            <input id="d-emp-tgl" class="input tnum" type="date" required value="${esc(p?.tgl_mulai_kerja || "2026-11-01")}" />
          </div>
          <div class="field">
            <label>Gaji Pokok Bulanan (Rp)</label>
            <input id="d-emp-gaji" class="input tnum" type="number" min="1000000" step="50000" required value="${esc(p?.gaji_pokok || state.master.jabatan[0]?.gaji_pokok_standar || 6500000)}" />
          </div>
        </div>
      </form>`;

    document.getElementById("drawer-foot").classList.remove("hidden");
    document.getElementById("drawer-foot").innerHTML = `
      <button type="button" class="btn btn-secondary" onclick="App.closeDrawer()">Batal</button>
      <button type="submit" form="drawer-emp-form" class="btn btn-primary">${isEdit ? "Simpan Perubahan" : "Daftarkan Karyawan"}</button>`;
    document.getElementById("drawer-backdrop").classList.remove("hidden");
  }

  function syncDrawerSalary() {
    const sel = document.getElementById("d-emp-jab");
    const gaji = sel?.options[sel.selectedIndex]?.dataset?.gaji;
    if (gaji) document.getElementById("d-emp-gaji").value = gaji;
  }

  async function savePegawaiDrawer(ev, editId) {
    ev.preventDefault();
    const payload = {
      nip: document.getElementById("d-emp-nip").value.trim(),
      nama_lengkap: document.getElementById("d-emp-nama").value.trim(),
      email_perusahaan: document.getElementById("d-emp-email").value.trim(),
      no_telepon: document.getElementById("d-emp-telp").value.trim(),
      id_jabatan: document.getElementById("d-emp-jab").value,
      id_atasan_langsung: document.getElementById("d-emp-mgr").value || null,
      tgl_mulai_kerja: document.getElementById("d-emp-tgl").value,
      status_karyawan: document.getElementById("d-emp-status").value,
      status_ptkp: document.getElementById("d-emp-ptkp").value,
      gaji_pokok: Number(document.getElementById("d-emp-gaji").value),
    };
    try {
      const res = editId
        ? await api(`/api/pegawai/${encodeURIComponent(editId)}`, {
            method: "PUT",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload),
          })
        : await api("/api/pegawai", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload),
          });
      closeDrawer();
      toast(res.message);
      await loadKaryawanView();
      await refreshOverview();
    } catch (err) {
      toast(err.message, true);
    }
  }

  async function togglePegawaiStatus(idPeg) {
    try {
      const res = await api(`/api/pegawai/${encodeURIComponent(idPeg)}/toggle-active`, { method: "PATCH" });
      toast(`Status karyawan diperbarui menjadi ${res.is_active ? "Aktif" : "Nonaktif"}.`);
      await loadKaryawanView();
      await refreshOverview();
    } catch (err) {
      toast(err.message, true);
    }
  }

  // =========================================================
  // VIEW 3: CUTI & IZIN + DRAWER
  // =========================================================
  async function loadCutiView(idPeg) {
    const p = perms();
    const sel = document.getElementById("cuti-actor-select");
    sel.classList.toggle("hidden", !p.can_view_all_cuti);
    if (p.can_view_all_cuti) {
      if (!state.master) state.master = await api("/api/master/bootstrap");
      sel.innerHTML = state.master.pegawai
        .filter((x) => Number(x.is_active) === 1)
        .map((x) => `<option value="${esc(x.id_pegawai)}">${esc(x.nama_lengkap.split(",")[0])} (Sisa ${x.sisa_kuota} hr)</option>`)
        .join("");
      sel.value = idPeg;
    } else {
      sel.innerHTML = `<option value="${esc(state.actor.id_pegawai)}">${esc(state.actor.nama_lengkap)}</option>`;
      sel.value = state.actor.id_pegawai;
      idPeg = state.actor.id_pegawai;
      state.cutiFilter = "all";
    }

    document.querySelectorAll("[data-cuti-filter]").forEach((btn) => {
      const f = btn.dataset.cutiFilter;
      if (f !== "all") btn.classList.toggle("hidden", !p.can_view_all_cuti);
      btn.classList.toggle("active", f === state.cutiFilter);
    });

    state.cutiDash = await api(`/api/cuti/dashboard?id_pegawai=${encodeURIComponent(idPeg)}`);
    const q = state.cutiDash.quota;
    if (q) {
      document.getElementById("cuti-owner-name").textContent = q.nama_lengkap;
      document.getElementById("cuti-sisa-big").textContent = q.sisa_kuota;
      document.getElementById("cuti-hak-big").textContent = q.total_hak_tahunan;
      document.getElementById("cuti-used-val").textContent = `${q.kuota_terpakai} Hari`;
      document.getElementById("cuti-approver-val").textContent = q.nama_atasan;
      const pct = Math.max(0, Math.min(100, Math.round((q.sisa_kuota / q.total_hak_tahunan) * 100)));
      const bar = document.getElementById("cuti-progress-fill");
      bar.style.width = `${pct}%`;
      bar.style.background = q.sisa_kuota <= 5 ? "var(--accent)" : "var(--blue-600)";
    }
    renderCutiTable();
  }

  function setCutiFilter(f) {
    state.cutiFilter = f;
    document.querySelectorAll("[data-cuti-filter]").forEach((b) => b.classList.toggle("active", b.dataset.cutiFilter === f));
    renderCutiTable();
  }

  function renderCutiTable() {
    if (!state.cutiDash) return;
    const thead = document.getElementById("cuti-table-head");
    const tbody = document.getElementById("cuti-table-body");
    const countBadge = document.getElementById("cuti-row-count");

    if (state.cutiFilter === "all") {
      const rows = state.cutiDash.transactions;
      countBadge.textContent = `${rows.length} pengajuan`;
      thead.innerHTML = `<tr><th>Pemohon &amp; No. Registrasi</th><th>Jenis Cuti</th><th>Tanggal</th><th class="num">Durasi</th><th>Lampiran</th><th>Status</th><th></th></tr>`;
      tbody.innerHTML = rows
        .map(
          (c) => `
        <tr>
          <td>
            <div class="cell-person">
              ${avatarHtml(c.nama_pemohon, true)}
              <div>
                <div class="cell-title">${esc(c.nama_pemohon)}</div>
                <div class="cell-sub">${esc(c.nomor_registrasi)} &bull; Penyetuju: ${esc(c.nama_approver.split(",")[0])}</div>
              </div>
            </div>
          </td>
          <td><span class="badge badge-info">${esc(c.jenis_cuti)}</span></td>
          <td class="tnum">${esc(c.tgl_mulai)} s.d. ${esc(c.tgl_selesai)}</td>
          <td class="num">${c.total_hari_kerja} hari</td>
          <td>${c.nama_file ? `<span class="badge badge-muted">${esc(c.nama_file)} (${c.ukuran_kb} KB)</span>` : '<span style="color:var(--text-muted);">-</span>'}</td>
          <td>${statusBadge(c.status_pengajuan)}</td>
          <td class="num">
            ${c.status_pengajuan === "PENDING_APPROVAL" ? `<button class="btn btn-secondary btn-sm" onclick="App.cancelCuti('${esc(c.id_pengajuan)}')">Batalkan</button>` : ""}
          </td>
        </tr>`
        )
        .join("");
      return;
    }

    if (state.cutiFilter === "approved_aug") {
      const rows = state.cutiDash.queries.q41.rows;
      countBadge.textContent = `${rows.length} pengajuan`;
      thead.innerHTML = `<tr><th>Karyawan</th><th>No. Registrasi</th><th>Kategori</th><th>Periode Cuti</th><th class="num">Durasi</th><th>Status</th></tr>`;
      tbody.innerHTML = rows
        .map(
          (r) => `
        <tr>
          <td><div class="cell-person">${avatarHtml(r.nama_pemohon, true)}<div><div class="cell-title">${esc(r.nama_pemohon)}</div><div class="cell-sub">NIP ${esc(r.nip)}</div></div></div></td>
          <td class="tnum">${esc(r.nomor_registrasi)}</td>
          <td><span class="badge badge-info">${esc(r.jenis_cuti)}</span></td>
          <td class="tnum">${esc(r.tgl_mulai)} s.d. ${esc(r.tgl_selesai)}</td>
          <td class="num">${r.total_hari_kerja} hari</td>
          <td>${statusBadge(r.status_pengajuan)}</td>
        </tr>`
        )
        .join("");
      return;
    }

    if (state.cutiFilter === "medical") {
      const rows = state.cutiDash.queries.q43.rows;
      countBadge.textContent = `${rows.length} berkas`;
      thead.innerHTML = `<tr><th>Karyawan &amp; Unit</th><th>Tanggal Mulai</th><th class="num">Durasi</th><th>Berkas Surat Dokter</th><th class="num">Ukuran</th></tr>`;
      tbody.innerHTML = rows
        .map(
          (r) => `
        <tr>
          <td><div class="cell-person">${avatarHtml(r.nama_lengkap, true)}<div><div class="cell-title">${esc(r.nama_lengkap)}</div><div class="cell-sub">${esc(r.nama_departemen)}</div></div></div></td>
          <td class="tnum">${esc(r.tgl_mulai)}</td>
          <td class="num">${r.total_hari_kerja} hari</td>
          <td><span class="badge badge-ok">${esc(r.nama_file)}</span></td>
          <td class="num">${r.ukuran_kb} KB</td>
        </tr>`
        )
        .join("");
      return;
    }

    const rows = state.cutiDash.queries.q47.rows;
    countBadge.textContent = `${rows.length} karyawan`;
    thead.innerHTML = `<tr><th>Karyawan</th><th>Jabatan &amp; Divisi</th><th>Atasan Langsung</th><th class="num">Terpakai</th><th class="num">Sisa Kuota</th></tr>`;
    tbody.innerHTML = rows
      .map(
        (r) => `
      <tr>
        <td><div class="cell-person">${avatarHtml(r.nama_pegawai, true)}<div><div class="cell-title">${esc(r.nama_pegawai)}</div><div class="cell-sub">NIP ${esc(r.nip)}</div></div></div></td>
        <td><div>${esc(r.nama_jabatan)}</div><div class="cell-sub">${esc(r.nama_departemen)}</div></td>
        <td>${esc(r.nama_atasan_langsung)}</td>
        <td class="num">${r.kuota_terpakai} / ${r.total_hak_tahunan} hr</td>
        <td class="num"><span class="badge badge-warn">${r.sisa_kuota} hari</span></td>
      </tr>`
      )
      .join("");
  }

  function openCutiDrawer() {
    const idPeg = document.getElementById("cuti-actor-select")?.value || state.actor?.id_pegawai || "PEG-003";
    const actorObj = state.overview?.actors?.find((a) => a.id_pegawai === idPeg) || state.actor;

    document.getElementById("drawer-title").textContent = "Ajukan Permohonan Cuti";
    document.getElementById("drawer-subtitle").textContent = `Pemohon: ${actorObj?.nama_lengkap || ""} (Sisa saldo: ${actorObj?.sisa_kuota ?? 12} hari)`;

    document.getElementById("drawer-body").innerHTML = `
      <form id="drawer-cuti-form" data-peg="${esc(idPeg)}" onsubmit="App.submitCutiDrawer(event, '${esc(idPeg)}')">
        <div class="field">
          <label>Kategori Cuti</label>
          <select id="dc-jenis" class="input" onchange="App.toggleSakitHint(); App.checkLeaveAiSim();">
            <option value="TAHUNAN">Cuti Tahunan (Memotong kuota tahunan)</option>
            <option value="SAKIT">Cuti Sakit (Wajib surat keterangan dokter)</option>
            <option value="KHUSUS">Izin / Cuti Khusus (Pernikahan, khitanan, dll.)</option>
            <option value="MELAHIRKAN">Cuti Melahirkan</option>
          </select>
        </div>
        <div class="form-2col">
          <div class="field">
            <label>Tanggal Mulai</label>
            <input id="dc-mulai" class="input tnum" type="date" required value="2026-11-16" onchange="App.calcDrawerWorkdays(); App.checkLeaveAiSim();" />
          </div>
          <div class="field">
            <label>Tanggal Selesai</label>
            <input id="dc-selesai" class="input tnum" type="date" required value="2026-11-17" onchange="App.calcDrawerWorkdays(); App.checkLeaveAiSim();" />
          </div>
        </div>
        <div class="field">
          <label>Jumlah Hari Kerja</label>
          <input id="dc-hari" class="input tnum" type="number" min="1" max="90" required value="2" onchange="App.checkLeaveAiSim()" />
          <span class="field-hint">Otomatis menghitung hari kerja (Senin–Jumat), dapat disesuaikan untuk shift pabrik.</span>
        </div>
        <div class="field">
          <label>Alasan / Keterangan</label>
          <textarea id="dc-alasan" class="input" rows="3" required placeholder="Tuliskan keterangan keperluan cuti Anda..."></textarea>
        </div>
        <div class="field">
          <label>Lampiran Bukti / Surat Dokter (PDF atau JPG, maks. 5 MB)</label>
          <input id="dc-file" class="input" type="file" accept=".pdf,.jpg,.jpeg,.png" onchange="App.checkLeaveAiSim()" />
          <div id="dc-sakit-note" class="field-hint hidden" style="color: var(--accent-ink);">Cuti sakit wajib melampirkan surat keterangan dokter.</div>
          <div class="btn-row" style="margin-top: 8px;">
            <button type="button" class="btn btn-secondary btn-sm" onclick="App.mockDrawerDoc('surat_dokter_klinik.pdf', 460)">Lampirkan Contoh Surat (460 KB)</button>
            <button type="button" class="btn btn-secondary btn-sm" onclick="App.mockDrawerDoc('berkas_terlalu_besar.pdf', 6200)">Uji Batas &gt; 5 MB</button>
          </div>
          <input type="hidden" id="dc-mock-name" value="" />
          <input type="hidden" id="dc-mock-kb" value="0" />
          <div id="dc-mock-info" style="margin-top: 6px;"></div>
        </div>
        <div id="dc-ai-preview" class="ai-advice-bar">Menghitung simulasi kesiapan pengajuan AI...</div>
      </form>`;

    document.getElementById("drawer-foot").classList.remove("hidden");
    document.getElementById("drawer-foot").innerHTML = `
      <button type="button" class="btn btn-secondary" onclick="App.closeDrawer()">Batal</button>
      <button type="submit" form="drawer-cuti-form" class="btn btn-primary">Kirim Pengajuan</button>`;
    document.getElementById("drawer-backdrop").classList.remove("hidden");
    checkLeaveAiSim();
  }

  function calcDrawerWorkdays() {
    const a = document.getElementById("dc-mulai").value;
    const b = document.getElementById("dc-selesai").value;
    if (!a || !b || b < a) return;
    let cur = new Date(a + "T00:00:00");
    const fin = new Date(b + "T00:00:00");
    let c = 0;
    while (cur <= fin) {
      if (cur.getDay() !== 0 && cur.getDay() !== 6) c++;
      cur.setDate(cur.getDate() + 1);
    }
    document.getElementById("dc-hari").value = Math.max(1, c);
  }

  function toggleSakitHint() {
    document.getElementById("dc-sakit-note").classList.toggle("hidden", document.getElementById("dc-jenis").value !== "SAKIT");
  }

  function mockDrawerDoc(name, kb) {
    document.getElementById("dc-mock-name").value = name;
    document.getElementById("dc-mock-kb").value = kb;
    document.getElementById("dc-mock-info").innerHTML = `<span class="badge ${kb > 5120 ? "badge-err" : "badge-ok"}">${esc(name)} (${kb} KB)</span>`;
    checkLeaveAiSim();
  }

  async function checkLeaveAiSim() {
    const box = document.getElementById("dc-ai-preview");
    const form = document.getElementById("drawer-cuti-form");
    if (!box || !form) return;
    const idPeg = form.dataset.peg || state.actor?.id_pegawai || "PEG-003";
    const hasFile = Boolean(document.getElementById("dc-file")?.files?.length) || Boolean(document.getElementById("dc-mock-name")?.value);
    try {
      const adv = await api("/api/ml/leave-simulate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          id_pegawai: idPeg,
          jenis_cuti: document.getElementById("dc-jenis").value,
          tgl_mulai: document.getElementById("dc-mulai").value,
          tgl_selesai: document.getElementById("dc-selesai").value,
          total_hari_kerja: Math.max(1, Number(document.getElementById("dc-hari").value || 1)),
          has_attachment: hasFile,
        }),
      });
      const tone = adv.risk_level === "RENDAH" ? "badge-ok" : adv.risk_level === "SEDANG" ? "badge-warn" : "badge-err";
      const notes = [...(adv.faktor_risiko || []), ...(adv.faktor_pendukung || [])].slice(0, 2);
      box.innerHTML = `
        <div class="ai-advice-head">
          <strong>Evaluasi Kesiapan Cuti AI</strong>
          <span class="badge ${tone}">Peluang Disetujui ${adv.kelayakan_pct}% &bull; ${esc(adv.rekomendasi)}</span>
        </div>
        <div style="color:var(--text-secondary);">${notes.map((n) => `&bull; ${esc(n)}`).join("<br/>")}</div>`;
    } catch (_) {
      box.textContent = "";
    }
  }

  async function submitCutiDrawer(ev, idPeg) {
    ev.preventDefault();
    const fd = new FormData();
    fd.append("id_pegawai", idPeg);
    fd.append("jenis_cuti", document.getElementById("dc-jenis").value);
    fd.append("tgl_mulai", document.getElementById("dc-mulai").value);
    fd.append("tgl_selesai", document.getElementById("dc-selesai").value);
    fd.append("total_hari_kerja", document.getElementById("dc-hari").value);
    fd.append("alasan_cuti", document.getElementById("dc-alasan").value);
    const f = document.getElementById("dc-file").files[0];
    if (f) fd.append("file", f);
    else {
      fd.append("lampiran_simulasi_nama", document.getElementById("dc-mock-name").value);
      fd.append("lampiran_simulasi_kb", document.getElementById("dc-mock-kb").value || "0");
    }

    try {
      const res = await api("/api/cuti", { method: "POST", body: fd });
      closeDrawer();
      toast(res.message);
      await refreshOverview();
      if (state.view === "cuti") await loadCutiView(idPeg);
      if (state.view === "home") await loadHomeView();
    } catch (err) {
      toast(err.message, true);
    }
  }

  async function cancelCuti(idPengajuan) {
    try {
      await api(`/api/cuti/${encodeURIComponent(idPengajuan)}/cancel`, { method: "POST" });
      toast("Pengajuan cuti telah dibatalkan.");
      await refreshOverview();
      await loadCutiView(document.getElementById("cuti-actor-select").value);
    } catch (err) {
      toast(err.message, true);
    }
  }

  // =========================================================
  // VIEW 4: PERSETUJUAN CUTI
  // =========================================================
  async function loadPersetujuanView() {
    state.approvalData = await api("/api/approval/queue");
    const box = document.getElementById("appr-pending-wrap");
    if (state.approvalData.pending.length === 0) {
      box.innerHTML = `<div class="banner banner-ok">Seluruh permohonan cuti tim Anda telah selesai ditinjau.</div>`;
    } else {
      box.innerHTML = state.approvalData.pending
        .map(
          (item) => `
        <div class="card">
          <div class="card-body">
            <div style="display:flex;flex-wrap:wrap;justify-content:space-between;gap:16px;align-items:flex-start;">
              <div class="cell-person" style="align-items:flex-start;">
                ${avatarHtml(item.pemohon)}
                <div>
                  <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
                    <span class="cell-title" style="font-size:15px;">${esc(item.pemohon)}</span>
                    <span class="badge badge-info">${esc(item.jenis_cuti)} &bull; ${item.total_hari_kerja} Hari</span>
                    ${item.nama_file ? `<span class="badge badge-ok">Lampiran: ${esc(item.nama_file)}</span>` : ""}
                  </div>
                  <div class="cell-sub" style="margin-top:4px;">${esc(item.nama_jabatan)} &bull; ${esc(item.nama_departemen)}</div>
                  <div style="margin-top:8px;font-size:13.5px;">
                    Periode: <strong class="tnum">${esc(item.tgl_mulai)} s.d. ${esc(item.tgl_selesai)}</strong> &mdash; "${esc(item.alasan_cuti)}"
                  </div>
                  ${
                    item.ai_advice
                      ? `<div class="ai-advice-bar">
                          <div class="ai-advice-head">
                            <strong>Rekomendasi Sistem AI</strong>
                            <span class="badge ${item.ai_advice.risk_level === "RENDAH" ? "badge-ok" : item.ai_advice.risk_level === "SEDANG" ? "badge-warn" : "badge-err"}">Skor Kelayakan ${item.ai_advice.kelayakan_pct}% &bull; ${esc(item.ai_advice.rekomendasi)}</span>
                          </div>
                          <div style="color:var(--text-secondary);">${[...(item.ai_advice.faktor_risiko || []), ...(item.ai_advice.faktor_pendukung || [])].slice(0, 2).map((x) => `&bull; ${esc(x)}`).join("<br/>")}</div>
                        </div>`
                      : ""
                  }
                </div>
              </div>
              <div style="text-align:right;min-width:150px;">
                <div style="font-size:12px;color:var(--text-muted);">Saldo Kuota Tersisa</div>
                <div class="tnum" style="font-size:20px;font-weight:700;color:${item.sisa_saldo_cuti_saat_ini < item.total_hari_kerja ? "var(--rose-ink)" : "var(--emerald-ink)"};">${item.sisa_saldo_cuti_saat_ini} Hari</div>
                <div class="cell-sub">Peninjau: ${esc(item.menunggu_persetujuan_dari.split(",")[0])}</div>
              </div>
            </div>
            <div style="display:flex;flex-wrap:wrap;gap:10px;margin-top:16px;padding-top:14px;border-top:1px solid var(--border-hairline);align-items:center;">
              <input id="note-${esc(item.id_pengajuan)}" class="input" style="flex:1;min-width:240px;" type="text" value="Disetujui, koordinasi pekerjaan tim sudah diatur." placeholder="Tambahkan catatan keputusan..." />
              <button class="btn btn-success" onclick="App.decideCuti('${esc(item.id_pengajuan)}', 'APPROVED')">Setujui</button>
              <button class="btn btn-danger-ghost" onclick="App.decideCuti('${esc(item.id_pengajuan)}', 'REJECTED')">Tolak</button>
            </div>
          </div>
        </div>`
        )
        .join("");
    }

    document.getElementById("appr-history-body").innerHTML = state.approvalData.rejected_history.rows
      .map(
        (r) => `
      <tr>
        <td class="tnum">${esc(r.nomor_registrasi)}</td>
        <td><div class="cell-person">${avatarHtml(r.nama_pemohon, true)}<span>${esc(r.nama_pemohon)}</span></div></td>
        <td><span class="badge badge-muted">${esc(r.jenis_cuti)} (${r.total_hari_kerja} hr)</span></td>
        <td class="tnum">${esc(r.tgl_mulai)}</td>
        <td>${esc(r.catatan_approver)}</td>
        <td>${esc(r.pejabat_peninjau)}</td>
        <td>${statusBadge(r.status_pengajuan)}</td>
      </tr>`
      )
      .join("");
  }

  function setApprTab(tab) {
    state.apprTab = tab;
    document.querySelectorAll("[data-appr-tab]").forEach((b) => b.classList.toggle("active", b.dataset.apprTab === tab));
    document.getElementById("appr-pending-wrap").classList.toggle("hidden", tab !== "pending");
    document.getElementById("appr-lembur-wrap")?.classList.toggle("hidden", tab !== "lembur");
    document.getElementById("appr-history-wrap").classList.toggle("hidden", tab !== "history");
  }

  async function decideCuti(idPeng, decision) {
    const catatan = document.getElementById(`note-${idPeng}`)?.value?.trim();
    if (!catatan || catatan.length < 3) {
      toast("Mohon isi catatan keputusan minimal 3 karakter.", true);
      return;
    }
    try {
      const res = await api(`/api/approval/${encodeURIComponent(idPeng)}/decision`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          decision,
          catatan_approver: catatan,
          actor_id: state.actor?.id_pegawai || "PEG-001",
        }),
      });
      toast(res.message);
      await Promise.all([loadPersetujuanView(), refreshOverview()]);
    } catch (err) {
      toast(err.message, true);
    }
  }

  // =========================================================
  // VIEW 5: PRESENSI & GPS + DRAWER
  // =========================================================
  async function loadPresensiView() {
    state.presensiData = await api("/api/presensi");
    const anomalies = state.presensiData.anomalies_q45.rows;
    const banner = document.getElementById("presensi-anomaly-banner");
    if (anomalies.length > 0) {
      banner.classList.remove("hidden");
      banner.innerHTML = `<div><strong>Perhatian Kehadiran (${anomalies.length} Catatan):</strong> Ditemukan presensi terlambat atau di luar radius toleransi 50 meter pada ${anomalies.map((a) => `<strong>${esc(a.nama_lengkap.split(",")[0])}</strong> (${a.jarak_radius_meter}m)`).join(", ")}.</div>`;
    } else {
      banner.classList.add("hidden");
    }
    renderPresensiTable();
  }

  function filterPresensi(tab) {
    state.presensiFilter = tab;
    document.querySelectorAll("[data-pres-tab]").forEach((b) => b.classList.toggle("active", b.dataset.presTab === tab));
    renderPresensiTable();
  }

  function renderPresensiTable() {
    if (!state.presensiData) return;
    let rows = state.presensiData.presensi;
    if (state.presensiFilter === "ANOMALY") {
      rows = rows.filter((r) => r.status_kehadiran === "TERLAMBAT" || r.jarak_radius_meter > 50);
    } else if (state.presensiFilter === "LEMBUR") {
      rows = rows.filter((r) => Number(r.jam_lembur) > 0);
    }
    document.getElementById("presensi-count").textContent = `${rows.length} log`;

    const methodLabels = {
      MOBILE_GPS: "Aplikasi Mobile GPS",
      BIOMETRIK_FACE: "Face Recognition Pabrik",
      BIOMETRIK_FINGER: "Sidik Jari Pabrik",
    };

    document.getElementById("presensi-table-body").innerHTML = rows
      .map(
        (pr) => `
      <tr>
        <td>
          <div class="cell-person">
            ${avatarHtml(pr.nama_lengkap, true)}
            <div>
              <div class="cell-title">${esc(pr.nama_lengkap)}</div>
              <div class="cell-sub">${esc(pr.nama_departemen)}</div>
            </div>
          </div>
        </td>
        <td class="tnum">${esc(pr.tgl_presensi)}</td>
        <td class="tnum">${esc(pr.jam_masuk)} &ndash; ${esc(pr.jam_pulang)}</td>
        <td>${esc(methodLabels[pr.metode_presensi] || pr.metode_presensi)}</td>
        <td class="num"><span class="badge ${pr.jarak_radius_meter > 50 ? "badge-err" : "badge-ok"}">${Number(pr.jarak_radius_meter).toFixed(1)} m</span></td>
        <td class="num">${Number(pr.jam_lembur).toFixed(1)} jam</td>
        <td>${statusBadge(pr.status_kehadiran)}</td>
      </tr>`
      )
      .join("");
  }

  async function openPresensiDrawer() {
    const p = perms();
    let empList = [state.actor];
    if (p.can_view_all_presensi) {
      if (!state.master) state.master = await api("/api/master/bootstrap");
      empList = state.master.pegawai.filter((x) => Number(x.is_active) === 1);
    }
    document.getElementById("drawer-title").textContent = "Catat Kehadiran & Verifikasi Lokasi";
    document.getElementById("drawer-subtitle").textContent = "Jarak dihitung otomatis dari koordinat pabrik / kantor pusat";

    const opts = empList
      .map((x) => `<option value="${esc(x.id_pegawai)}" ${state.actor?.id_pegawai === x.id_pegawai ? "selected" : ""}>${esc(x.nama_lengkap)} (${esc(x.kode_departemen)})</option>`)
      .join("");

    document.getElementById("drawer-body").innerHTML = `
      <form id="drawer-gps-form" onsubmit="App.submitPresensiDrawer(event)">
        <div class="field">
          <label>Karyawan</label>
          <select id="dg-peg" class="input">${opts}</select>
        </div>
        <div class="form-2col">
          <div class="field">
            <label>Tanggal</label>
            <input id="dg-tgl" class="input tnum" type="date" required value="2026-11-23" />
          </div>
          <div class="field">
            <label>Perangkat Presensi</label>
            <select id="dg-metode" class="input">
              <option value="MOBILE_GPS">Aplikasi Mobile GPS</option>
              <option value="BIOMETRIK_FACE">Face Recognition Pabrik</option>
              <option value="BIOMETRIK_FINGER">Sidik Jari Pabrik</option>
            </select>
          </div>
        </div>
        <div class="form-2col">
          <div class="field">
            <label>Jam Masuk</label>
            <input id="dg-masuk" class="input tnum" type="text" required value="07:45:00" />
          </div>
          <div class="field">
            <label>Jam Pulang</label>
            <input id="dg-pulang" class="input tnum" type="text" required value="17:30:00" />
          </div>
        </div>
        <div class="form-2col">
          <div class="field">
            <label>Latitude Lokasi</label>
            <input id="dg-lat" class="input tnum" type="number" step="0.000001" required value="-7.165420" />
          </div>
          <div class="field">
            <label>Longitude Lokasi</label>
            <input id="dg-lon" class="input tnum" type="number" step="0.000001" required value="112.651210" />
          </div>
        </div>
        <div class="field">
          <label>Durasi Lembur Terverifikasi (Jam)</label>
          <input id="dg-lembur" class="input tnum" type="number" step="0.5" min="0" value="1.5" />
        </div>
        <div class="btn-row">
          <button type="button" class="btn btn-secondary btn-sm" onclick="App.presetDrawerGps(-7.165420, 112.651210, '07:45:00')">Lokasi Kantor Gresik (Valid)</button>
          <button type="button" class="btn btn-secondary btn-sm" onclick="App.presetDrawerGps(-7.166500, 112.652500, '08:15:00')">Simulasi Di Luar Radius (&gt; 50m)</button>
        </div>
      </form>`;

    document.getElementById("drawer-foot").classList.remove("hidden");
    document.getElementById("drawer-foot").innerHTML = `
      <button type="button" class="btn btn-secondary" onclick="App.closeDrawer()">Batal</button>
      <button type="submit" form="drawer-gps-form" class="btn btn-primary">Simpan Kehadiran</button>`;
    document.getElementById("drawer-backdrop").classList.remove("hidden");
  }

  function presetDrawerGps(lat, lon, masuk) {
    document.getElementById("dg-lat").value = lat;
    document.getElementById("dg-lon").value = lon;
    document.getElementById("dg-masuk").value = masuk;
  }

  async function submitPresensiDrawer(ev) {
    ev.preventDefault();
    try {
      const res = await api("/api/presensi", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          id_pegawai: document.getElementById("dg-peg").value,
          tgl_presensi: document.getElementById("dg-tgl").value,
          jam_masuk: document.getElementById("dg-masuk").value,
          jam_pulang: document.getElementById("dg-pulang").value,
          metode_presensi: document.getElementById("dg-metode").value,
          latitude: Number(document.getElementById("dg-lat").value),
          longitude: Number(document.getElementById("dg-lon").value),
          jam_lembur: Number(document.getElementById("dg-lembur").value || 0),
        }),
      });
      closeDrawer();
      toast(res.message, res.geofencing_alert);
      if (state.view === "presensi") await loadPresensiView();
    } catch (err) {
      toast(err.message, true);
    }
  }

  // =========================================================
  // VIEW 6: PENGGAJIAN & SLIP DRAWER
  // =========================================================
  async function loadPayrollView(periode = null) {
    const sel = document.getElementById("payroll-period-select");
    const target = periode || sel.value || "2026-10";
    state.payrollData = await api(`/api/payroll?periode=${encodeURIComponent(target)}`);
    sel.innerHTML = state.payrollData.periods.map((p) => `<option value="${esc(p)}">${esc(p)}</option>`).join("");
    sel.value = state.payrollData.active_periode;

    const kpi = state.payrollData.kpi;
    document.getElementById("pay-kpi-bruto").textContent = rp(kpi.total_bruto);
    document.getElementById("pay-kpi-count").textContent = `${kpi.jumlah_slip} slip aktif`;
    document.getElementById("pay-kpi-lembur").textContent = rp(kpi.total_lembur_rp);
    document.getElementById("pay-kpi-jam").textContent = `${Number(kpi.total_jam_lembur || 0).toFixed(1)} jam lembur`;
    document.getElementById("pay-kpi-pot").textContent = rp(kpi.total_potongan);
    document.getElementById("pay-kpi-net").textContent = rp(kpi.total_bersih);

    const fcBanner = document.getElementById("pay-forecast-banner");
    const fn = state.payrollData.forecast_next;
    if (fn && perms().can_view_all_payroll) {
      fcBanner.classList.remove("hidden");
      fcBanner.innerHTML = `<div><strong>Prediksi Anggaran Bulan ${esc(fn.periode_bulan)} (Regresi Linear OLS):</strong> Estimasi Take Home Pay sebesar <strong>${rp(fn.total_bersih)}</strong> (+${Number(fn.growth_pct || 0).toFixed(2)}% &bull; R&sup2; = ${Number(fn.r2_bersih || 0).toFixed(4)}) dengan proyeksi lembur <strong>${Number(fn.total_jam_lembur || 0).toFixed(0)} jam</strong>.</div>`;
    } else {
      fcBanner.classList.add("hidden");
    }

    renderPayrollTable();
  }

  function setPayrollTab(tab) {
    state.payrollTab = tab;
    document.querySelectorAll("[data-pay-tab]").forEach((b) => b.classList.toggle("active", b.dataset.payTab === tab));
    renderPayrollTable();
  }

  function renderPayrollTable() {
    if (!state.payrollData) return;
    let slips = state.payrollData.slips;
    if (state.payrollTab === "kontrak_ot") {
      slips = slips.filter((s) => s.status_karyawan === "KONTRAK" && Number(s.total_jam_lembur) >= 12);
    }

    document.getElementById("payroll-table-body").innerHTML = slips
      .map(
        (s) => `
      <tr style="cursor:pointer;" onclick="App.openSlipDrawer('${esc(s.id_slip)}')">
        <td>
          <div class="cell-person">
            ${avatarHtml(s.nama_lengkap, true)}
            <div>
              <div class="cell-title">${esc(s.nama_lengkap)}</div>
              <div class="cell-sub">${esc(s.nomor_slip)} &bull; ${esc(s.nama_departemen.replace("Divisi ", ""))}</div>
            </div>
          </div>
        </td>
        <td>${statusBadge(s.status_karyawan)}</td>
        <td class="num">${Number(s.total_jam_lembur).toFixed(1)} jam</td>
        <td class="num">${rp(s.gaji_bruto)}</td>
        <td class="num">${rp(s.potongan_pph21_ter + s.potongan_bpjs)}</td>
        <td class="num"><strong>${rp(s.gaji_bersih)}</strong></td>
        <td>${statusBadge(s.status_transfer)}</td>
        <td class="num">
          ${
            perms().can_run_payroll && s.status_transfer !== "PAID"
              ? `<button class="btn btn-success btn-sm" onclick="event.stopPropagation(); App.releaseSlip('${esc(s.id_slip)}')">Cairkan</button>`
              : `<button class="btn btn-secondary btn-sm" onclick="event.stopPropagation(); App.openSlipDrawer('${esc(s.id_slip)}')">Rincian</button>`
          }
        </td>
      </tr>`
      )
      .join("");
  }

  async function openSlipDrawer(idSlip) {
    const res = await api(`/api/payroll/slip/${encodeURIComponent(idSlip)}`);
    state.selectedSlip = res;
    const { slip, komponen } = res;
    const penerimaan = komponen.filter((k) => k.jenis_komponen === "PENERIMAAN");
    const potongan = komponen.filter((k) => k.jenis_komponen === "POTONGAN");

    document.getElementById("drawer-title").textContent = `Slip Gaji — ${slip.nama_lengkap.split(",")[0]}`;
    document.getElementById("drawer-subtitle").textContent = `${slip.nomor_slip} • Periode ${slip.periode_bulan} • PTKP ${slip.status_ptkp}`;

    document.getElementById("drawer-body").innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;padding:14px 16px;background:var(--bg-subtle);border-radius:var(--radius-sm);margin-bottom:18px;">
        <div>
          <div style="font-size:12px;color:var(--text-muted);">Penerimaan Bersih</div>
          <div class="tnum" style="font-size:22px;font-weight:700;color:var(--emerald-ink);">${rp(slip.gaji_bersih)}</div>
        </div>
        <div>${statusBadge(slip.status_transfer)}</div>
      </div>

      <h4 style="margin:0 0 8px;font-size:13px;color:var(--text-secondary);">Penerimaan Penghasilan</h4>
      <table class="sa-table" style="margin-bottom:18px;">
        <tbody>
          ${penerimaan.map((k) => `<tr><td>${esc(k.nama_komponen)}</td><td class="num">${rp(k.nominal)}</td></tr>`).join("")}
        </tbody>
      </table>

      <h4 style="margin:0 0 8px;font-size:13px;color:var(--text-secondary);">Potongan Wajib (BPJS &amp; PPh 21 TER)</h4>
      <table class="sa-table">
        <tbody>
          ${potongan.map((k) => `<tr><td>${esc(k.nama_komponen)}</td><td class="num" style="color:var(--rose-ink);">-${rp(k.nominal)}</td></tr>`).join("")}
        </tbody>
      </table>`;

    document.getElementById("drawer-foot").classList.remove("hidden");
    document.getElementById("drawer-foot").innerHTML = `
      <button type="button" class="btn btn-secondary" onclick="App.closeDrawer()">Tutup</button>
      <button type="button" class="btn btn-primary" onclick="App.openPayslipModal()">Pratinjau &amp; Cetak PDF</button>`;
    document.getElementById("drawer-backdrop").classList.remove("hidden");
  }

  function openProcessPayrollModal() {
    document.getElementById("payroll-gen-modal").classList.remove("hidden");
  }

  async function submitPayrollGenerate(ev) {
    ev.preventDefault();
    const periode = document.getElementById("gen-pay-month").value;
    const tgl = document.getElementById("gen-pay-date").value;
    try {
      const res = await api("/api/payroll/generate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          periode_bulan: periode,
          tgl_pencairan: tgl,
          actor_id: state.actor?.id_pegawai || "PEG-004",
        }),
      });
      document.getElementById("payroll-gen-modal").classList.add("hidden");
      toast(res.message);
      await Promise.all([loadPayrollView(periode), refreshOverview()]);
    } catch (err) {
      toast(err.message, true);
    }
  }

  async function releaseSlip(idSlip) {
    try {
      await api(`/api/payroll/slip/${encodeURIComponent(idSlip)}/release?actor_id=${encodeURIComponent(state.actor?.id_pegawai || "PEG-004")}`, { method: "PATCH" });
      toast("Transfer gaji berhasil dicairkan.");
      await Promise.all([loadPayrollView(), refreshOverview()]);
    } catch (err) {
      toast(err.message, true);
    }
  }

  function openPayslipModal() {
    if (!state.selectedSlip) return;
    const { slip, komponen } = state.selectedSlip;
    const penerimaan = komponen.filter((k) => k.jenis_komponen === "PENERIMAAN");
    const potongan = komponen.filter((k) => k.jenis_komponen === "POTONGAN");

    document.getElementById("payslip-modal-body").innerHTML = `
      <div style="border:1px solid var(--border-strong);border-radius:8px;padding:24px;">
        <div style="display:flex;justify-content:space-between;border-bottom:2px solid var(--text-primary);padding-bottom:12px;margin-bottom:16px;">
          <div>
            <div style="font-size:17px;font-weight:700;">PT. SWABINA GATRA (SEMEN INDONESIA GROUP)</div>
            <div style="font-size:12.5px;color:var(--text-muted);">Slip Penghasilan Resmi Karyawan</div>
          </div>
          <div style="text-align:right;" class="tnum">
            <strong>${esc(slip.nomor_slip)}</strong>
            <div style="font-size:12px;color:var(--text-muted);">Periode ${esc(slip.periode_bulan)}</div>
          </div>
        </div>
        <div class="form-2col" style="margin-bottom:16px;font-size:13px;">
          <div><strong>Nama:</strong> ${esc(slip.nama_lengkap)}<br/><strong>NIP:</strong> ${esc(slip.nip)} &bull; <strong>Status:</strong> ${esc(slip.status_karyawan)}</div>
          <div><strong>Jabatan:</strong> ${esc(slip.nama_jabatan)}<br/><strong>Unit:</strong> ${esc(slip.nama_departemen)} &bull; <strong>PTKP:</strong> ${esc(slip.status_ptkp)}</div>
        </div>
        <table class="sa-table">
          <thead><tr><th>Uraian Komponen</th><th class="num">Nominal</th></tr></thead>
          <tbody>
            <tr><td colspan="2" style="background:var(--emerald-soft);font-weight:600;color:var(--emerald-ink);">Penerimaan Bruto</td></tr>
            ${penerimaan.map((k) => `<tr><td>${esc(k.nama_komponen)}</td><td class="num">${rp(k.nominal)}</td></tr>`).join("")}
            <tr><td colspan="2" style="background:var(--rose-soft);font-weight:600;color:var(--rose-ink);">Potongan Wajib</td></tr>
            ${potongan.map((k) => `<tr><td>${esc(k.nama_komponen)}</td><td class="num">-${rp(k.nominal)}</td></tr>`).join("")}
            <tr style="background:var(--bg-subtle);font-weight:700;font-size:14.5px;">
              <td>PENERIMAAN BERSIH (TAKE HOME PAY)</td>
              <td class="num">${rp(slip.gaji_bersih)}</td>
            </tr>
          </tbody>
        </table>
      </div>`;
    document.getElementById("payslip-modal").classList.remove("hidden");
  }

  // =========================================================
  // VIEW 7: LAPORAN EKSEKUTIF + STATISTIK, ML & PREDIKSI
  // =========================================================
  function switchAnaTab(tab) {
    state.anaTab = tab;
    document.querySelectorAll("[data-ana-tab]").forEach((b) => b.classList.toggle("active", b.dataset.anaTab === tab));
    document.getElementById("ana-panel-bi").classList.toggle("hidden", tab !== "bi");
    document.getElementById("ana-panel-ml").classList.toggle("hidden", tab !== "ml");
    document.getElementById("ana-panel-whatif")?.classList.toggle("hidden", tab !== "whatif");
    if (tab === "ml" && state.mlData) {
      renderMlInsights();
    }
    if (tab === "whatif" && window.SrsUI) {
      SrsUI.ensureDefaultWhatIf();
    }
  }

  function resetBusinessFilters() {
    document.getElementById("flt-periode").value = "ALL";
    document.getElementById("flt-dept").value = "ALL";
    document.getElementById("flt-status").value = "ALL";
    loadAnalitikView();
  }

  async function loadAnalitikView() {
    const deptFilter = document.getElementById("flt-dept").value;
    const statusFilter = document.getElementById("flt-status").value;
    const params = new URLSearchParams({
      periode_filter: document.getElementById("flt-periode").value,
      dept_filter: deptFilter,
      status_filter: statusFilter,
      min_payroll_dept: "0",
      min_hari_dept: "1",
      min_freq_cuti: "3",
      min_lembur_bulan: "0",
      min_review_approver: "1",
      min_avg_cuti: "1",
      min_lembur_metode: "0",
    });
    const mlParams = new URLSearchParams({ dept_filter: deptFilter, status_filter: statusFilter });
    const [res, mlRes] = await Promise.all([
      api(`/api/analytics?${params.toString()}`),
      api(`/api/ml/insights?${mlParams.toString()}`),
    ]);
    state.analyticsData = res.analytics;
    state.mlData = mlRes;
    const a = state.analyticsData;

    document.getElementById("ana-ew-body").innerHTML =
      a.q52_early_warning.rows.length === 0
        ? `<tr><td colspan="5" style="text-align:center;color:var(--text-muted);padding:20px;">Tidak ada karyawan dengan frekuensi &ge; 3 kali pada filter terpilih.</td></tr>`
        : a.q52_early_warning.rows
            .map(
              (r) => `
          <tr>
            <td><div class="cell-person">${avatarHtml(r.nama_lengkap, true)}<div><div class="cell-title">${esc(r.nama_lengkap)}</div><div class="cell-sub">NIP ${esc(r.nip)}</div></div></div></td>
            <td>${statusBadge(r.status_karyawan)}</td>
            <td>${esc(r.nama_departemen.replace("Divisi ", ""))}</td>
            <td class="num"><span class="badge badge-warn">${r.frekuensi_pengajuan}x</span></td>
            <td class="num">${r.akumulasi_hari_cuti} hari</td>
          </tr>`
            )
            .join("");

    const mLabels = {
      MOBILE_GPS: "Aplikasi Mobile GPS",
      BIOMETRIK_FACE: "Face Recognition Pabrik",
      BIOMETRIK_FINGER: "Sidik Jari Pabrik",
    };
    document.getElementById("ana-pres-body").innerHTML =
      a.q57_presensi_metode.rows.length === 0
        ? `<tr><td colspan="4" style="text-align:center;color:var(--text-muted);padding:20px;">Belum ada data presensi pada filter terpilih.</td></tr>`
        : a.q57_presensi_metode.rows
            .map(
              (r) => `
          <tr>
            <td><strong>${esc(mLabels[r.metode_presensi] || r.metode_presensi)}</strong></td>
            <td class="num">${r.total_log_presensi} log</td>
            <td class="num">${Number(r.rata_rata_radius_meter).toFixed(1)} m</td>
            <td class="num"><strong>${Number(r.total_jam_lembur_tercatat).toFixed(1)} jam</strong></td>
          </tr>`
            )
            .join("");

    renderExecutiveCharts(a);
    renderMlInsights();
  }

  function renderMlInsights() {
    const ml = state.mlData;
    if (!ml) return;
    const fc = ml.forecasting;
    const st = ml.descriptive_stats;
    const km = ml.clustering;
    const att = ml.attendance_burnout;

    const mNet = fc.models?.total_bersih || {};
    const mOt = fc.models?.total_jam_lembur || {};
    const nov = fc.forecast?.[0] || {};
    document.getElementById("ml-kpi-net").textContent = rp(nov.total_bersih || 0);
    document.getElementById("ml-kpi-net-sub").textContent = `${nov.periode_bulan || "-"} • +${Number(mNet.next_growth_pct || 0).toFixed(2)}% (R² = ${Number(mNet.r2 || 0).toFixed(4)})`;
    document.getElementById("ml-kpi-ot").textContent = `${Number(nov.total_jam_lembur || 0).toFixed(0)} Jam`;
    document.getElementById("ml-kpi-ot-sub").textContent = `Tren +${Number(mOt.slope || 0).toFixed(1)} jam/bln (R² = ${Number(mOt.r2 || 0).toFixed(4)})`;
    document.getElementById("ml-kpi-sil").textContent = Number(km.silhouette_score || 0).toFixed(4);
    document.getElementById("ml-kpi-nb").textContent = `${att.accuracy_pct || 0}%`;
    document.getElementById("ml-kpi-nb-sub").textContent = `${att.flagged_logs?.length || 0} anomali radius • ${att.burnout_alerts?.length || 0} burnout`;

    document.getElementById("ml-desc-body").innerHTML = (st.descriptive || [])
      .map((d) => {
        const isRp = d.key.includes("gaji") || d.key.includes("upah") || d.key.includes("pph");
        const fmt = (v) => (isRp ? rp(v) : Number(v).toFixed(2));
        return `
        <tr>
          <td><strong>${esc(d.label)}</strong></td>
          <td class="num">${fmt(d.mean)}</td>
          <td class="num">${fmt(d.median)}</td>
          <td class="num">${fmt(d.std)}</td>
          <td class="num mono-subtle">${fmt(d.min)} – ${fmt(d.max)}</td>
        </tr>`;
      })
      .join("");

    document.getElementById("ml-corr-body").innerHTML = (st.correlations || [])
      .map(
        (c) => `
      <tr>
        <td><strong>${esc(c.pasangan)}</strong></td>
        <td class="num"><span class="badge ${Math.abs(c.r) >= 0.5 ? "badge-info" : "badge-muted"}">${c.r > 0 ? "+" : ""}${Number(c.r).toFixed(4)}</span></td>
        <td style="color:var(--text-secondary);font-size:12.5px;">${esc(c.interpretasi)}</td>
      </tr>`
      )
      .join("");

    document.getElementById("ml-cluster-body").innerHTML = (km.clusters || [])
      .map(
        (c) => `
      <tr>
        <td><span class="cluster-dot" style="background:${esc(c.warna)};"></span><strong>${esc(c.nama_klaster)}</strong></td>
        <td class="num">${c.jumlah_pegawai} org</td>
        <td class="num">${Number(c.avg_jam_ot).toFixed(1)} jam</td>
        <td class="num">${Number(c.avg_radius_gps).toFixed(1)} m</td>
        <td style="color:var(--text-secondary);font-size:12.5px;">${esc(c.rekomendasi)}</td>
      </tr>`
      )
      .join("");

    document.getElementById("ml-burnout-body").innerHTML = (att.burnout_alerts || [])
      .map(
        (b) => `
      <tr>
        <td><div class="cell-person">${avatarHtml(b.nama_lengkap, true)}<div><div class="cell-title">${esc(b.nama_lengkap)}</div><div class="cell-sub">${esc(b.status_karyawan)}</div></div></div></td>
        <td>${esc(b.kode_departemen)}</td>
        <td class="num">${Number(b.avg_jam_ot).toFixed(1)} jam</td>
        <td class="num">${b.sisa_kuota} hr</td>
        <td class="num"><span class="badge ${b.level === "TINGGI" ? "badge-err" : "badge-warn"}">${b.burnout_score} (${esc(b.level)})</span></td>
      </tr>`
      )
      .join("");

    if (window.SrsUI && ml.turnover_risk) {
      SrsUI.renderTurnoverTable(ml.turnover_risk);
    }

    if (typeof Chart === "undefined") return;
    const upsert = (id, cfg) => {
      if (state.charts[id]) state.charts[id].destroy();
      const canvas = document.getElementById(id);
      if (canvas) state.charts[id] = new Chart(canvas.getContext("2d"), cfg);
    };

    const hist = fc.historical || [];
    const fut = fc.forecast || [];
    const allLabels = [...hist.map((h) => h.periode_bulan), ...fut.map((f) => `${f.periode_bulan} (Pred)`)];
    const actualNet = [...hist.map((h) => Math.round((h.total_bersih / 1e6) * 100) / 100), ...fut.map(() => null)];
    const bridgeVal = hist.length ? Math.round((hist[hist.length - 1].total_bersih / 1e6) * 100) / 100 : null;
    const predNet = [
      ...hist.map((_, i) => (i === hist.length - 1 ? bridgeVal : null)),
      ...fut.map((f) => Math.round((f.total_bersih / 1e6) * 100) / 100),
    ];
    const actualOt = [...hist.map((h) => h.total_jam_lembur), ...fut.map(() => null)];
    const bridgeOt = hist.length ? hist[hist.length - 1].total_jam_lembur : null;
    const predOt = [
      ...hist.map((_, i) => (i === hist.length - 1 ? bridgeOt : null)),
      ...fut.map((f) => Math.round(f.total_jam_lembur * 10) / 10),
    ];

    upsert("ch-ml-forecast", {
      type: "line",
      data: {
        labels: allLabels,
        datasets: [
          { label: "THP Aktual (Juta Rp)", data: actualNet, borderColor: "#b91c1c", backgroundColor: "rgba(185,28,28,0.08)", tension: 0.25 },
          { label: "Proyeksi THP OLS (Juta Rp)", data: predNet, borderColor: "#b91c1c", borderDash: [6, 5], tension: 0.25 },
          { label: "Lembur Aktual (Jam)", data: actualOt, borderColor: "#2563eb", yAxisID: "y1", tension: 0.25 },
          { label: "Proyeksi Lembur OLS (Jam)", data: predOt, borderColor: "#2563eb", borderDash: [6, 5], yAxisID: "y1", tension: 0.25 },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: { y: { beginAtZero: false }, y1: { position: "right", grid: { drawOnChartArea: false } } },
      },
    });

    const dsClusters = (km.clusters || []).map((c) => ({
      label: c.nama_klaster,
      data: (km.members || [])
        .filter((m) => m.cluster === c.cluster)
        .map((m) => ({
          x: m.avg_jam_ot,
          y: Math.round((m.gaji_pokok / 1e6) * 10) / 10,
          nama: m.nama_lengkap,
          rad: m.avg_rad,
        })),
      backgroundColor: c.warna,
      pointRadius: 7,
      pointHoverRadius: 9,
    }));

    upsert("ch-ml-clusters", {
      type: "scatter",
      data: { datasets: dsClusters },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: {
          x: { title: { display: true, text: "Rata-rata Lembur / Bulan (Jam)" } },
          y: { title: { display: true, text: "Gaji Pokok (Juta Rp)" } },
        },
        plugins: {
          tooltip: {
            callbacks: {
              label: (ctx) => `${ctx.raw.nama}: ${ctx.raw.x} jam/bln, Rp ${ctx.raw.y} jt (GPS ${ctx.raw.rad}m)`,
            },
          },
        },
      },
    });
  }

  function renderExecutiveCharts(a) {
    if (typeof Chart === "undefined") return;
    const upsert = (id, cfg) => {
      if (state.charts[id]) state.charts[id].destroy();
      state.charts[id] = new Chart(document.getElementById(id).getContext("2d"), cfg);
    };

    upsert("ch-payroll-dept", {
      type: "bar",
      data: {
        labels: a.q53_payroll_dept.rows.map((r) => r.nama_departemen.replace("Divisi ", "")),
        datasets: [
          {
            label: "Gaji Bersih (Juta Rp)",
            data: a.q53_payroll_dept.rows.map((r) => Math.round((r.total_pengeluaran_gaji_bersih / 1e6) * 10) / 10),
            backgroundColor: "#2563eb",
            borderRadius: 6,
          },
          {
            label: "Biaya Lembur (Juta Rp)",
            data: a.q53_payroll_dept.rows.map((r) => Math.round((r.total_biaya_lembur / 1e6) * 10) / 10),
            backgroundColor: "#d97706",
            borderRadius: 6,
          },
        ],
      },
      options: { responsive: true, maintainAspectRatio: false, indexAxis: "y" },
    });

    upsert("ch-tren-bulanan", {
      type: "line",
      data: {
        labels: a.q54_tren_bulanan.rows.map((r) => r.periode_bulan),
        datasets: [
          {
            label: "Total Bruto (Juta Rp)",
            data: a.q54_tren_bulanan.rows.map((r) => Math.round((r.total_gaji_bruto / 1e6) * 10) / 10),
            borderColor: "#b91c1c",
            backgroundColor: "rgba(185,28,28,0.08)",
            fill: true,
            tension: 0.35,
          },
          {
            label: "Akumulasi Lembur (Jam)",
            data: a.q54_tren_bulanan.rows.map((r) => r.akumulasi_jam_lembur),
            borderColor: "#2563eb",
            yAxisID: "y1",
            tension: 0.35,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: { y: { beginAtZero: false }, y1: { position: "right", grid: { drawOnChartArea: false } } },
      },
    });

    upsert("ch-cuti-dept", {
      type: "bar",
      data: {
        labels: a.q51_cuti_dept.rows.map((r) => r.nama_departemen.replace("Divisi ", "")),
        datasets: [
          {
            label: "Total Hari Cuti",
            data: a.q51_cuti_dept.rows.map((r) => r.total_hari_cuti_diajukan),
            backgroundColor: "#059669",
            borderRadius: 6,
          },
          {
            label: "Jumlah Pengajuan",
            data: a.q51_cuti_dept.rows.map((r) => r.jumlah_transaksi_cuti),
            backgroundColor: "#60a5fa",
            borderRadius: 6,
          },
        ],
      },
      options: { responsive: true, maintainAspectRatio: false },
    });

    upsert("ch-approver-load", {
      type: "bar",
      data: {
        labels: a.q55_approver_bottleneck.rows.map((r) => r.nama_pejabat_approver.split(",")[0]),
        datasets: [
          { label: "Disetujui", data: a.q55_approver_bottleneck.rows.map((r) => r.total_disetujui), backgroundColor: "#10b981" },
          { label: "Ditolak", data: a.q55_approver_bottleneck.rows.map((r) => r.total_ditolak), backgroundColor: "#ef4444" },
          { label: "Menunggu", data: a.q55_approver_bottleneck.rows.map((r) => r.total_masih_pending), backgroundColor: "#f59e0b" },
        ],
      },
      options: { responsive: true, maintainAspectRatio: false, scales: { x: { stacked: true }, y: { stacked: true } } },
    });
  }

  function exportAnalyticsCsv() {
    const rows = state.analyticsData?.q53_payroll_dept?.rows || [];
    if (rows.length === 0) {
      toast("Tidak ada data departemen untuk diekspor.", true);
      return;
    }
    const headers = Object.keys(rows[0]);
    const csv = [headers.join(","), ...rows.map((r) => headers.map((h) => `"${String(r[h]).replace(/"/g, '""')}"`).join(","))].join("\n");
    const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "Laporan_SDM_PT_Swabina_Gatra.csv";
    a.click();
    URL.revokeObjectURL(url);
    toast("Berkas laporan CSV berhasil diunduh.");
  }

  // =========================================================
  // VIEW 8: KEAMANAN & AKTIVITAS
  // =========================================================
  async function loadKeamananView() {
    const res = await api("/api/audit-logs?limit=35");
    document.getElementById("sec-table-body").innerHTML = res.logs
      .map((l) => {
        const meta = ACT_LABELS[l.aksi_aktivitas] || { label: l.aksi_aktivitas, tone: "muted" };
        return `
        <tr>
          <td class="tnum" style="white-space:nowrap;">${esc(l.waktu_log)}</td>
          <td><div class="cell-person">${avatarHtml(l.nama_lengkap, true)}<div><div class="cell-title">${esc(l.nama_lengkap)}</div><div class="cell-sub">NIP ${esc(l.nip)}</div></div></div></td>
          <td><span class="badge badge-${meta.tone}">${esc(meta.label)}</span></td>
          <td>${esc(humanizeAuditText(l.keterangan_audit))}</td>
          <td class="mono-subtle">${esc(l.ip_address)}</td>
        </tr>`;
      })
      .join("");
  }

  // =========================================================
  // MODE PRESENTASI (TERSEMBUNYI SECARA DEFAULT) & UTILITAS
  // =========================================================
  function togglePresentationMode(enabled) {
    state.presentationMode = enabled;
    document.getElementById("pres-bar").classList.toggle("hidden", !enabled);
    document.querySelectorAll(".pres-only").forEach((el) => el.classList.toggle("hidden", !enabled));
    toast(enabled ? "Mode Presentasi Tugas Besar diaktifkan." : "Kembali ke Mode Aplikasi Bisnis.");
  }

  function showSqlModal(analyticsKey) {
    const item = state.analyticsData?.[analyticsKey];
    if (!item) return;
    document.getElementById("sql-modal-select").style.display = "none";
    document.getElementById("sql-modal-result-wrap").classList.add("hidden");
    document.getElementById("sql-modal-title").textContent = `${item.kode} — ${item.judul}`;
    document.getElementById("sql-modal-pre").textContent = item.sql;
    document.getElementById("sql-modal").classList.remove("hidden");
  }

  async function openSqlExplorer() {
    const cat = await api("/api/queries/catalog");
    const sel = document.getElementById("sql-modal-select");
    sel.style.display = "block";
    sel.innerHTML = cat.catalog
      .map((q) => `<option value="${esc(q.id)}">${esc(q.kode)} [${esc(q.kategori)}] — ${esc(q.judul)}</option>`)
      .join("");
    await runExplorerQuery("4.1");
    document.getElementById("sql-modal").classList.remove("hidden");
  }

  async function runExplorerQuery(qid) {
    const q = await api(`/api/queries/${encodeURIComponent(qid)}`);
    document.getElementById("sql-modal-title").textContent = `${q.kode} — ${q.judul} (${q.count} Baris)`;
    document.getElementById("sql-modal-pre").textContent = q.sql;
    const wrap = document.getElementById("sql-modal-result-wrap");
    wrap.classList.remove("hidden");
    document.getElementById("sql-modal-head").innerHTML = `<tr>${q.columns.map((c) => `<th>${esc(c)}</th>`).join("")}</tr>`;
    document.getElementById("sql-modal-body").innerHTML = q.rows
      .map((r) => `<tr>${q.columns.map((c) => `<td>${esc(r[c] ?? "-")}</td>`).join("")}</tr>`)
      .join("");
  }

  async function resetDatabase() {
    const res = await api("/api/system/reset-db", { method: "POST" });
    toast(res.message);
    await refreshOverview();
    await navigate(state.view);
  }

  function closeDrawer() {
    document.getElementById("drawer-backdrop").classList.add("hidden");
  }

  function openHelpModal() {
    document.getElementById("help-modal").classList.remove("hidden");
  }

  function closeHelpModal() {
    document.getElementById("help-modal").classList.add("hidden");
  }

  // =========================================================
  // ASISTEN AI SDM COPILOT (RBAC-SCOPED)
  // =========================================================
  function _miniMd(txt) {
    return esc(txt)
      .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
      .replace(/`([^`]+)`/g, "<code class=\"mono-subtle\">$1</code>")
      .replace(/\n/g, "<br/>");
  }

  function renderCopilotFeed() {
    const feed = document.getElementById("ai-chat-feed");
    if (!feed) return;
    feed.innerHTML = state.copilotHistory
      .map((item) => {
        if (item.role === "user") {
          return `<div class="ai-bubble ai-bubble-user">${esc(item.text)}</div>`;
        }
        const hlHtml = (item.highlights || []).length
          ? `<div class="ai-hl-grid">${item.highlights.map((h) => `<div class="ai-hl-card"><span>${esc(h.label)}</span><strong>${esc(h.value)}</strong></div>`).join("")}</div>`
          : "";
        const fuHtml = (item.followups || []).length
          ? `<div class="ai-chip-row">${item.followups.map((q) => `<button type="button" class="ai-chip" onclick="App.askCopilot('${esc(q).replace(/'/g, "\\'")}')">${esc(q)}</button>`).join("")}</div>`
          : "";
        return `
          <div class="ai-bubble ai-bubble-bot">
            <div class="ai-model-tag">${esc(item.model_used || "Swabina AI")} &bull; ${esc(item.rbac_scope || "")}</div>
            <div>${_miniMd(item.answer || "")}</div>
            ${hlHtml}
            ${fuHtml}
          </div>`;
      })
      .join("");
    feed.scrollTop = feed.scrollHeight;
  }

  async function openCopilotDrawer() {
    const a = state.actor;
    document.getElementById("drawer-title").textContent = "Asisten AI SDM (Swabina Copilot)";
    document.getElementById("drawer-subtitle").textContent = `Sesi aktif: ${a?.nama_lengkap?.split(",")[0] || "-"} (${ROLE_LABELS[a?.rbac_role] || ""})`;

    document.getElementById("drawer-body").innerHTML = `
      <div id="ai-chat-feed" class="ai-chat-feed"></div>
      <form id="ai-copilot-form" onsubmit="event.preventDefault(); App.askCopilot();">
        <div class="field" style="margin-bottom:0;">
          <label for="ai-q-input">Ajukan Pertanyaan SDM atau Analitik</label>
          <div style="display:flex;gap:8px;">
            <input id="ai-q-input" class="input" type="text" placeholder="Contoh: Berapa proyeksi payroll bulan depan?" required />
            <button type="submit" class="btn btn-primary">Kirim</button>
          </div>
        </div>
      </form>`;
    document.getElementById("drawer-foot").classList.add("hidden");
    document.getElementById("drawer-backdrop").classList.remove("hidden");

    state.copilotHistory = [];
    await askCopilot("Ringkasan status dan rekomendasi SDM sesuai hak akses saya");
  }

  async function askCopilot(presetQuestion = null) {
    const input = document.getElementById("ai-q-input");
    const q = (presetQuestion ?? input?.value ?? "").trim();
    if (!q) return;
    if (input && !presetQuestion) input.value = "";
    state.copilotHistory.push({ role: "user", text: q });
    renderCopilotFeed();
    try {
      const res = await api("/api/ai/ask", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: q }),
      });
      state.copilotHistory.push({ role: "bot", ...res });
      renderCopilotFeed();
    } catch (err) {
      state.copilotHistory.push({ role: "bot", model_used: "Error", answer: err.message });
      renderCopilotFeed();
    }
  }

  window.addEventListener("keydown", (e) => {
    if (e.key === "F1") {
      e.preventDefault();
      openHelpModal();
    } else if (e.key === "Escape") {
      closeDrawer();
      closeHelpModal();
      document.getElementById("payslip-modal").classList.add("hidden");
      document.getElementById("payroll-gen-modal").classList.add("hidden");
      document.getElementById("sql-modal").classList.add("hidden");
      document.getElementById("career-modal")?.classList.add("hidden");
    }
  });

  window.addEventListener("DOMContentLoaded", () => {
    const savedId = sessionStorage.getItem("swabina_actor_id");
    if (savedId) {
      state.authenticated = true;
      enterWorkspace().catch(() => logout());
    }
  });

  return {
    api,
    esc,
    rp,
    avatarHtml,
    statusBadge,
    toast,
    perms,
    getActor: () => state.actor,
    getOverview: () => state.overview,
    getPayrollPeriod: () => document.getElementById("payroll-period-select")?.value || "2026-10",
    refreshOverview,
    loadHomeView,
    loadPersetujuanView,
    loadAnalitikView,
    toggleAuthPass,
    handleLogin,
    quickLogin,
    simulateLockout,
    unlockDemo,
    logout,
    switchActor,
    navigate,
    hideBanner,
    filterEmployees,
    renderEmployeeTable,
    openPegawaiDrawer,
    syncDrawerSalary,
    savePegawaiDrawer,
    togglePegawaiStatus,
    loadCutiView,
    setCutiFilter,
    openCutiDrawer,
    calcDrawerWorkdays,
    toggleSakitHint,
    mockDrawerDoc,
    submitCutiDrawer,
    cancelCuti,
    checkLeaveAiSim,
    setApprTab,
    decideCuti,
    filterPresensi,
    openPresensiDrawer,
    presetDrawerGps,
    submitPresensiDrawer,
    loadPayrollView,
    setPayrollTab,
    openSlipDrawer,
    openProcessPayrollModal,
    submitPayrollGenerate,
    releaseSlip,
    openPayslipModal,
    loadAnalitikView,
    switchAnaTab,
    resetBusinessFilters,
    exportAnalyticsCsv,
    openCopilotDrawer,
    askCopilot,
    loadKeamananView,
    togglePresentationMode,
    showSqlModal,
    openSqlExplorer,
    runExplorerQuery,
    resetDatabase,
    closeDrawer,
    openHelpModal,
    closeHelpModal,
  };
})();
