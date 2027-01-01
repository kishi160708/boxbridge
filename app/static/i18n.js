/* Boxbridge trilingual layer: bahasa Indonesia (default), English, 简体中文. */
(function () {
  const ID = {
    skipToContent: 'Lewati ke konten', demoBanner: 'Mode demo publik: data demo dapat direset dan tidak untuk data rahasia.', demoBannerLink: 'Info login',

    navTrack: 'Lacak Paket', navRules: 'Aturan', navLogin: 'Masuk', navDemo: 'Demo',
    loginHeroEyebrow: 'Pre-shipment compliance', loginTitle: 'Masuk ke Boxbridge',
    loginLead: 'Masuk dengan token peran yang diberikan administrator untuk mengelola shipment, dokumen, dan kepatuhan impor.',
    loginFeature1: 'Pre-check HS code & permit sebelum kargo berangkat',
    loginFeature2: 'Audit dokumen otomatis + review broker',
    loginFeature3: 'Peta pelacakan paket real-time untuk tim & partner',
    loginFeature4: 'Jejak audit, peran granular, dan data terenkripsi',
    loginDemoTitle: 'Mode demo publik aktif', loginDemoText: 'Situs ini berjalan dalam mode demo. Anda otomatis masuk sebagai system_admin tanpa token; data demo dapat direset kapan saja.',
    loginDemoContinue: 'Lanjut ke Dashboard demo', loginSignedIn: 'Anda sudah masuk',
    loginGoDashboard: 'Buka Dashboard', loginSwitchHint: 'Token peran diatur oleh administrator server (BOXBRIDGE_ROLE_TOKENS).',
    loginShow: 'Tampilkan token', loginHide: 'Sembunyikan token', loginOtp: 'Kode 2FA (jika aktif)', loginOtpHint: 'Masukkan 6 digit kode TOTP dari aplikasi authenticator. Kosongkan jika 2FA tidak aktif.',

    navPartners: 'Partners', navNotifications: 'Notifikasi', navHelp: 'Bantuan',
    logoutBtn: 'Keluar', footerRights: 'Pelacak kepatuhan pra-kirim',
    footerAbout: 'Tentang', footerHelp: 'Bantuan', footerPrivacy: 'Privasi', footerTerms: 'Ketentuan', footerContact: 'Kontak',
    loggedOut: 'Berhasil keluar', publicLogin: 'Masuk ke Dashboard', backHome: 'Kembali ke beranda',
    roleLabel: 'Peran', orgLabel: 'Organisasi', profileSaved: 'Profil disimpan',

    tagline: 'Pre-shipment compliance · koridor Indonesia–Tiongkok',
    navDashboard: 'Dashboard', navNew: 'Shipment Baru',
    backDashboard: '← Dashboard', backToShipment: '← Kembali ke shipment',
    optional: 'opsional', upload: 'Upload', replaceFile: 'Ganti file',
    notReceived: 'Belum diterima', received: 'Diterima', pending: 'Belum',
    copy: 'Copy', open: 'Buka',
    loadFailed: 'Gagal memuat', backToDashboard: 'Kembali ke Dashboard',
    dashEyebrow: 'Control tower', dashTitle: 'Dashboard Shipment',
    exportCsv: 'Export Metrik Pilot (CSV)',
    dashSub: 'Pre-check kepatuhan sebelum kargo meninggalkan pabrik, lalu pantau tahap clearance.',
    statTotal: 'Total shipment', statReleased: 'Released ke gudang',
    statTransit: 'Sedang di laut / clearance', statMissing: 'Dokumen wajib belum lengkap',
    statReceived: 'Dokumen diterima', statParsed: 'Dokumen terbaca otomatis',
    statDiscrepancies: 'Selisih tertangkap audit',
    statMinutesSaved: 'Menit hemat dari pilot',
    pilotTitle: 'Bukti Pilot',
    pilotDesc: 'Catat waktu audit manual vs Boxbridge dan respons partner untuk membangun bukti traction nyata. Kosongkan jika belum diukur.',
    pilotPartner: 'Partner / broker', pilotBaseline: 'Waktu audit manual (menit)',
    pilotBoxbridge: 'Waktu audit Boxbridge (menit)', pilotSource: 'Sumber baseline (cara mengukur)',
    pilotWtp: 'Kesediaan bayar (USD/shipment)', pilotInterest: 'Status partner',
    pilotNotes: 'Catatan pilot', pilotSave: 'Simpan Bukti Pilot',
    pilotSavedToast: 'Bukti pilot disimpan',
    pilotSavedSummary: 'Hemat {saved} menit ({pct}%) dari baseline {baseline} menit',
    interest_lead: 'Lead', interest_pilot: 'Pilot', interest_paid: 'Paid', interest_loi: 'LOI', interest_churn: 'Churn',
    reportPilotTitle: 'Bukti Pilot',
    reportPilotLine: 'Partner: {partner} · manual {baseline} menit → Boxbridge {boxbridge} menit · hemat {saved} menit ({pct}%) · kesediaan bayar ${wtp}',
    reportPilotNote: 'Angka pilot dicatat tim/partner dan wajib didukung catatan pengukuran asli.',
    thRefBuyer: 'Ref / Buyer', thProduct: 'Produk', thHs: 'HS Code',
    thPermits: 'Izin wajib', thStage: 'Tahap', thReadiness: 'Kesiapan',
    unknownCategory: 'Belum dikenali', manualCheck: 'Cek manual',
    noShipments: 'Belum ada shipment.', createFirst: '+ Buat shipment pertama',
    newTitle: 'Shipment Baru',
    newSub: 'Sistem mencocokkan HS code dengan daftar izin & dokumen wajib, lalu membuat checklist upload untuk pabrik.',
    fBuyer: 'Buyer / importir *', fSupplier: 'Supplier / pabrik',
    fProduct: 'Nama produk & kemasan *', fHs: 'HS Code *', fQty: 'Qty *',
    fUnitValue: 'Nilai per unit (USD) *', fIncoterm: 'Incoterm',
    fOrigin: 'Origin', fDestination: 'Destination',
    submitPrecheck: 'Jalankan Pre-Check →',
    hsUnknownPreview: 'HS belum dikenali - pre-check akan menandai perlu verifikasi manual.',
    requiredDocsLine: 'Dokumen wajib ({n}): {list}',
    toastCreated: 'Shipment {ref} dibuat · {n} temuan pre-check',
    shipmentEyebrow: 'Shipment {ref}', readinessLabel: 'Kesiapan dokumen',
    activeStage: 'Tahap aktif', unitValueLine: '{qty} unit · nilai ${value}',
    reportPdf: 'Laporan Audit (PDF)', cleanDispatch: 'Kirim ke Broker (Clean Dispatch)',
    advanceStage: 'Lanjut tahap →',
    checklistTitle: 'Checklist Dokumen ({done}/{total})',
    hsUnknownBadge: 'HS belum dikenali',
    magicTitle: 'Magic Link Pabrik',
    magicDesc: 'Kirim link ini ke supplier. Mereka bisa upload dokumen tanpa login; dashboard ikut ter-update.',
    sendWaFactory: 'Kirim link via WhatsApp',
    detailTitle: 'Detail Shipment', kvRef: 'Ref', kvHs: 'HS Code',
    kvPermits: 'Izin wajib', kvIncoterm: 'Incoterm', kvTotal: 'Nilai total', kvCreated: 'Dibuat',
    precheckTitle: 'Temuan Pre-Check ({n})',
    precheckClear: 'Semua pre-check lolos - siap dispatch ke broker.',
    auditTitle: 'Audit Dokumen Otomatis',
    auditDesc: 'Ekstraksi teks/OCR lokal (PDF digital, PDF scan, gambar, teks Mandarin) + cek selisih HS, qty, total, consignee, serta konsistensi invoice ↔ packing list ↔ B/L. Hasil parser wajib direview.',
    auditParsed: '{n} terbaca', auditNeedOcr: '{n} perlu OCR', auditFindingsBadge: '{n} temuan',
    auditNoFindingsParsed: 'Tidak ada selisih yang terdeteksi dari dokumen yang terbaca.',
    auditNoDocs: 'Belum ada dokumen terbaca - upload PDF digital (bukan scan) untuk audit otomatis.',
    auditNoFields: 'tidak ada field dikenali',
    ocrUsed: 'OCR lokal', ocrNeeded: 'perlu OCR',
    ruleVerified: 'Terverifikasi broker', ruleUnverified: 'Aturan contoh — belum diverifikasi broker',
    consigneePrefix: 'Consignee: {v}',
    eventsTitle: 'Riwayat', noActivity: 'Belum ada aktivitas.',
    toastStageUpdated: 'Tahap diperbarui', toastDispatched: 'Berkas dikirim ke broker',
    toastLinkCopied: 'Link pabrik disalin', toastDocUploaded: 'Dokumen terunggah: {doc}',
    waFactoryMsg: 'Halo {supplier}, mohon upload dokumen shipment {ref} ({product}) lewat link Boxbridge ini, tanpa perlu login: {url}',
    reportTag: 'Pre-Shipment Compliance Audit Report',
    reportBuyer: 'Buyer / Importir', reportSupplier: 'Supplier', reportProduct: 'Produk',
    reportRoute: 'Rute', reportQtyValue: 'Qty / Nilai', reportSummary: 'Ringkasan',
    reportReadiness: 'Kesiapan dokumen', reportStage: 'Tahap', reportPermits: 'Izin wajib',
    reportUnknownHs: 'HS belum dikenali - perlu verifikasi manual',
    reportChecklist: 'Checklist Dokumen', reportThDoc: 'Dokumen', reportThStatus: 'Status', reportThFile: 'File',
    reportFindingsTitle: 'Temuan Pre-Check & Audit Dokumen',
    reportNote: 'Dokumen terbaca otomatis: {parsed} · perlu OCR/manual: {ocr}. Temuan adalah bantuan review, bukan nasihat hukum/kepabeanan; verifikasi akhir oleh broker/PPJK.',
    reportFooter: 'Boxbridge MVP · aturan HS masih contoh dan wajib diverifikasi broker · dicetak {ts}',
    reportLink: 'Link laporan:', reportNoFindings: 'Tidak ada temuan.',
    sendWaReport: 'Kirim via WhatsApp', printPdf: 'Print / Simpan PDF',
    waReportMsg: 'Laporan Audit Boxbridge {ref} ({product}) - kesiapan {readiness}%: {url}',
    uploadEyebrow: 'Boxbridge · Upload Dokumen Pabrik', uploadTitle: 'Dokumen untuk dikirim',
    uploadDone: '{done}/{total} diterima',
    uploadHint: 'Upload file PDF/gambar (maks 10 MB per file). Tidak perlu login.',
    uploadFooter: 'HS {hs} · Destinasi {dest} · Halaman ini milik Boxbridge untuk pre-shipment compliance.',
    reviewEyebrow: 'Review Broker / PPJK', reviewTitle: 'Review Temuan Audit',
    reviewSub: 'Periksa setiap temuan pre-check dan audit dokumen, lalu tandai konfirmasi, abaikan, atau override. Halaman ini hanya untuk review — tidak ada akses upload atau dispatch.',
    reviewFindingsTitle: 'Temuan untuk direview ({n})', reviewNoFindings: 'Tidak ada temuan aktif untuk direview.',
    reviewSavedCount: '{n} sudah direview',
    reviewHint: 'Pilih keputusan untuk tiap temuan, isi nama reviewer, lalu simpan.',
    reviewDecision: 'Keputusan', reviewDecision_confirm: 'Konfirmasi', reviewDecision_dismiss: 'Abaikan', reviewDecision_override: 'Override',
    reviewReviewer: 'Nama reviewer / broker', reviewReviewerPh: 'Nama broker / PPJK',
    reviewNote: 'Catatan (opsional)', reviewSave: 'Simpan Review', reviewSavedToast: 'Review tersimpan',
    reviewNotReviewed: 'Belum direview', reviewExisting: 'Tersimpan: {decision} oleh {reviewer} · {ts}',
    reviewLast: 'Terakhir direview: {by} · {at}',
    reviewFooter: 'Temuan adalah bantuan review, bukan nasihat hukum/kepabeanan. Verifikasi akhir ada pada broker/PPJK.',
    reviewLinkTitle: 'Link Review Broker / PPJK',
    reviewLinkDesc: 'Link terpisah untuk broker/PPJK mereview temuan audit tanpa akses upload.',
    toastReviewLinkCopied: 'Link review disalin',
    levelError: 'Error', levelWarn: 'Peringatan', levelInfo: 'Info',
    invalidResponse: 'Respons tidak valid',
    notFound: 'tidak ditemukan',
    loginPrompt: 'Masukkan token akses Anda', tokenLabel: 'Token akses',
    trackingTitle: 'Tracking', trackingEmpty: 'Belum ada event tracking eksternal.', trackingUnverified: 'unverified',
    classTitle: 'Klasifikasi HS & Gate', classEmpty: 'Belum ada riwayat klasifikasi.', gateBlockers: 'Blocker gate',
    commentsTitle: 'Kolaborasi & Komentar', commentLoading: 'Memuat komentar...', commentEmpty: 'Belum ada komentar.',
    commentAdd: 'Tambah komentar', commentSend: 'Kirim', commentSaved: 'Komentar disimpan', commentDeleted: '(dihapus)',
    previewTitle: 'Pratinjau dokumen', previewBbox: 'Lihat kotak', previewClose: 'Tutup', previewUnsupported: 'Pratinjau hanya untuk PDF/gambar',
    fieldAccuracyTitle: 'Akurasi field (proxy)', fieldAccuracyDesc: '1 - tingkat override manual per field; bukan ground truth', faDoc: 'Dokumen', faField: 'Field', faCount: 'Terekstrak', faOverrides: 'Override', faOverrideRate: 'Override %', faConfidence: 'Rata-rata confidence', faLowConf: 'Low-conf %', faEmpty: 'Belum ada data field untuk dihitung', faAccuracyProxy: 'Akurasi (proxy)',
};

  const EN = {
    skipToContent: 'Skip to content', demoBanner: 'Public demo mode: demo data may reset and must not contain confidential data.', demoBannerLink: 'Login info',

    navTrack: 'Track Package', navRules: 'Rules', navLogin: 'Sign in', navDemo: 'Demo',
    loginHeroEyebrow: 'Pre-shipment compliance', loginTitle: 'Sign in to Boxbridge',
    loginLead: 'Sign in with the role token issued by your administrator to manage shipments, documents, and import compliance.',
    loginFeature1: 'HS code & permit pre-check before cargo leaves',
    loginFeature2: 'Automated document audit + broker review',
    loginFeature3: 'Live package tracking map for teams & partners',
    loginFeature4: 'Audit trail, granular roles, and encrypted data',
    loginDemoTitle: 'Public demo mode is active', loginDemoText: 'This site runs in demo mode. You are automatically signed in as system_admin without a token; demo data may reset at any time.',
    loginDemoContinue: 'Continue to demo Dashboard', loginSignedIn: 'You are already signed in',
    loginGoDashboard: 'Open Dashboard', loginSwitchHint: 'Role tokens are configured by the server administrator (BOXBRIDGE_ROLE_TOKENS).',
    loginShow: 'Show token', loginHide: 'Hide token', loginOtp: '2FA code (if enabled)', loginOtpHint: 'Enter the 6-digit TOTP code from your authenticator app. Leave blank if 2FA is not enabled.',

    navPartners: 'Partners', navNotifications: 'Notifications', navHelp: 'Help',
    logoutBtn: 'Log out', footerRights: 'Pre-shipment compliance tracker',
    footerAbout: 'About', footerHelp: 'Help', footerPrivacy: 'Privacy', footerTerms: 'Terms', footerContact: 'Contact',
    loggedOut: 'Logged out', publicLogin: 'Sign in to Dashboard', backHome: 'Back to home',
    roleLabel: 'Role', orgLabel: 'Organization', profileSaved: 'Profile saved',

    tagline: 'Pre-shipment compliance · Indonesia–China corridor',
    navDashboard: 'Dashboard', navNew: 'New Shipment',
    backDashboard: '← Dashboard', backToShipment: '← Back to shipment',
    optional: 'optional', upload: 'Upload', replaceFile: 'Replace file',
    notReceived: 'Not received', received: 'Received', pending: 'Pending',
    copy: 'Copy', open: 'Open',
    loadFailed: 'Failed to load', backToDashboard: 'Back to Dashboard',
    dashEyebrow: 'Control tower', dashTitle: 'Shipment Dashboard',
    exportCsv: 'Export Pilot Metrics (CSV)',
    dashSub: 'Pre-check compliance before cargo leaves the factory, then track clearance stages.',
    statTotal: 'Total shipments', statReleased: 'Released to warehouse',
    statTransit: 'At sea / in clearance', statMissing: 'Required documents incomplete',
    statReceived: 'Documents received', statParsed: 'Documents auto-parsed',
    statDiscrepancies: 'Discrepancies caught by audit',
    statMinutesSaved: 'Minutes saved in pilots',
    pilotTitle: 'Pilot Evidence',
    pilotDesc: 'Record manual vs Boxbridge audit time and partner feedback to build real traction evidence. Leave empty if not measured yet.',
    pilotPartner: 'Partner / broker', pilotBaseline: 'Manual audit time (minutes)',
    pilotBoxbridge: 'Boxbridge audit time (minutes)', pilotSource: 'Baseline source (how measured)',
    pilotWtp: 'Willingness to pay (USD/shipment)', pilotInterest: 'Partner status',
    pilotNotes: 'Pilot notes', pilotSave: 'Save Pilot Evidence',
    pilotSavedToast: 'Pilot evidence saved',
    pilotSavedSummary: '{saved} minutes saved ({pct}%) vs {baseline} min baseline',
    interest_lead: 'Lead', interest_pilot: 'Pilot', interest_paid: 'Paid', interest_loi: 'LOI', interest_churn: 'Churn',
    reportPilotTitle: 'Pilot Evidence',
    reportPilotLine: 'Partner: {partner} · manual {baseline} min → Boxbridge {boxbridge} min · saved {saved} min ({pct}%) · willingness to pay ${wtp}',
    reportPilotNote: 'Pilot figures are recorded by the team/partner and must be backed by the original measurement notes.',
    thRefBuyer: 'Ref / Buyer', thProduct: 'Product', thHs: 'HS Code',
    thPermits: 'Required permits', thStage: 'Stage', thReadiness: 'Readiness',
    unknownCategory: 'Unrecognized', manualCheck: 'Manual check',
    noShipments: 'No shipments yet.', createFirst: '+ Create first shipment',
    newTitle: 'New Shipment',
    newSub: 'The system maps the HS code to required permits and documents, then creates an upload checklist for the factory.',
    fBuyer: 'Buyer / importer *', fSupplier: 'Supplier / factory',
    fProduct: 'Product name & packaging *', fHs: 'HS Code *', fQty: 'Qty *',
    fUnitValue: 'Unit value (USD) *', fIncoterm: 'Incoterm',
    fOrigin: 'Origin', fDestination: 'Destination',
    submitPrecheck: 'Run Pre-Check →',
    hsUnknownPreview: 'HS unrecognized - pre-check will flag this for manual verification.',
    requiredDocsLine: 'Required documents ({n}): {list}',
    toastCreated: 'Shipment {ref} created · {n} pre-check findings',
    shipmentEyebrow: 'Shipment {ref}', readinessLabel: 'Document readiness',
    activeStage: 'Active stage', unitValueLine: '{qty} units · value ${value}',
    reportPdf: 'Audit Report (PDF)', cleanDispatch: 'Send to Broker (Clean Dispatch)',
    advanceStage: 'Advance stage →',
    checklistTitle: 'Document Checklist ({done}/{total})',
    hsUnknownBadge: 'HS unrecognized',
    magicTitle: 'Factory Magic Link',
    magicDesc: 'Send this link to the supplier. They can upload documents without logging in; the dashboard updates automatically.',
    sendWaFactory: 'Send link via WhatsApp',
    detailTitle: 'Shipment Details', kvRef: 'Ref', kvHs: 'HS Code',
    kvPermits: 'Required permits', kvIncoterm: 'Incoterm', kvTotal: 'Total value', kvCreated: 'Created',
    precheckTitle: 'Pre-Check Findings ({n})',
    precheckClear: 'All pre-checks passed - ready to dispatch to the broker.',
    auditTitle: 'Automatic Document Audit',
    auditDesc: 'Text/local-OCR extraction (digital PDF, scanned PDF, images, Chinese text) + checks for HS, qty, total, consignee mismatches and invoice ↔ packing list ↔ B/L consistency. Parser output needs human review.',
    auditParsed: '{n} parsed', auditNeedOcr: '{n} need OCR', auditFindingsBadge: '{n} findings',
    auditNoFindingsParsed: 'No discrepancies detected in parsed documents.',
    auditNoDocs: 'No documents parsed yet - upload digital PDFs (not scans) for automatic audit.',
    auditNoFields: 'no recognized fields',
    ocrUsed: 'Local OCR', ocrNeeded: 'needs OCR',
    ruleVerified: 'Broker-verified', ruleUnverified: 'Example rule — not broker-verified',
    consigneePrefix: 'Consignee: {v}',
    eventsTitle: 'History', noActivity: 'No activity yet.',
    toastStageUpdated: 'Stage updated', toastDispatched: 'Documents sent to broker',
    toastLinkCopied: 'Factory link copied', toastDocUploaded: 'Document uploaded: {doc}',
    waFactoryMsg: 'Hello {supplier}, please upload the documents for shipment {ref} ({product}) via this Boxbridge link, no login needed: {url}',
    reportTag: 'Pre-Shipment Compliance Audit Report',
    reportBuyer: 'Buyer / Importer', reportSupplier: 'Supplier', reportProduct: 'Product',
    reportRoute: 'Route', reportQtyValue: 'Qty / Value', reportSummary: 'Summary',
    reportReadiness: 'Document readiness', reportStage: 'Stage', reportPermits: 'Required permits',
    reportUnknownHs: 'HS unrecognized - manual verification required',
    reportChecklist: 'Document Checklist', reportThDoc: 'Document', reportThStatus: 'Status', reportThFile: 'File',
    reportFindingsTitle: 'Pre-Check & Document Audit Findings',
    reportNote: 'Auto-parsed documents: {parsed} · needs OCR/manual review: {ocr}. Findings are review aids, not legal or customs advice; final verification rests with the broker/PPJK.',
    reportFooter: 'Boxbridge MVP · HS rules are examples and must be verified by a broker · printed {ts}',
    reportLink: 'Report link:', reportNoFindings: 'No findings.',
    sendWaReport: 'Send via WhatsApp', printPdf: 'Print / Save PDF',
    waReportMsg: 'Boxbridge Audit Report {ref} ({product}) - readiness {readiness}%: {url}',
    uploadEyebrow: 'Boxbridge · Factory Document Upload', uploadTitle: 'Documents to submit',
    uploadDone: '{done}/{total} received',
    uploadHint: 'Upload PDF/image files (max 10 MB each). No login needed.',
    uploadFooter: 'HS {hs} · Destination {dest} · This is a Boxbridge pre-shipment compliance page.',
    reviewEyebrow: 'Broker / PPJK Review', reviewTitle: 'Review Audit Findings',
    reviewSub: 'Review every pre-check and document audit finding, then mark it confirm, dismiss, or override. This page is for review only — no upload or dispatch access.',
    reviewFindingsTitle: 'Findings to review ({n})', reviewNoFindings: 'No active findings to review.',
    reviewSavedCount: '{n} reviewed',
    reviewHint: 'Choose a decision for each finding, enter the reviewer name, then save.',
    reviewDecision: 'Decision', reviewDecision_confirm: 'Confirm', reviewDecision_dismiss: 'Dismiss', reviewDecision_override: 'Override',
    reviewReviewer: 'Reviewer / broker name', reviewReviewerPh: 'Broker / PPJK name',
    reviewNote: 'Note (optional)', reviewSave: 'Save Review', reviewSavedToast: 'Review saved',
    reviewNotReviewed: 'Not reviewed yet', reviewExisting: 'Saved: {decision} by {reviewer} · {ts}',
    reviewLast: 'Last reviewed: {by} · {at}',
    reviewFooter: 'Findings are review aids, not legal or customs advice. Final verification rests with the broker/PPJK.',
    reviewLinkTitle: 'Broker / PPJK Review Link',
    reviewLinkDesc: 'Separate link for the broker/PPJK to review audit findings without upload access.',
    toastReviewLinkCopied: 'Review link copied',
    levelError: 'Error', levelWarn: 'Warning', levelInfo: 'Info',
    invalidResponse: 'Invalid response',
    notFound: 'not found',
    loginPrompt: 'Enter your access token', tokenLabel: 'Access token',
    trackingTitle: 'Tracking', trackingEmpty: 'No external tracking events yet.', trackingUnverified: 'unverified',
    classTitle: 'HS Classification & Gate', classEmpty: 'No classification history yet.', gateBlockers: 'Gate blockers',
    commentsTitle: 'Collaboration & Comments', commentLoading: 'Loading comments...', commentEmpty: 'No comments yet.',
    commentAdd: 'Add comment', commentSend: 'Send', commentSaved: 'Comment saved', commentDeleted: '(deleted)',
    previewTitle: 'Document preview', previewBbox: 'Show box', previewClose: 'Close', previewUnsupported: 'Preview only for PDF/images',
    fieldAccuracyTitle: 'Field accuracy (proxy)', fieldAccuracyDesc: '1 - manual override rate per field; not ground truth', faDoc: 'Document', faField: 'Field', faCount: 'Extracted', faOverrides: 'Overrides', faOverrideRate: 'Override %', faConfidence: 'Avg confidence', faLowConf: 'Low-conf %', faEmpty: 'No field data to compute yet', faAccuracyProxy: 'Accuracy (proxy)',
};

  const ZH = {
    skipToContent: '跳到内容', demoBanner: '公共演示模式：演示数据可能重置，请勿填入机密数据。', demoBannerLink: '登录说明',

    navTrack: '货运追踪', navRules: '规则', navLogin: '登录', navDemo: '演示',
    loginHeroEyebrow: '发货前合规', loginTitle: '登录 Boxbridge',
    loginLead: '使用管理员分配的角色令牌登录，管理货运、单证和进口合规。',
    loginFeature1: '发货前 HS 编码与许可证预检',
    loginFeature2: '自动单证审计 + 报关审核',
    loginFeature3: '面向团队和合作伙伴的实时货运追踪地图',
    loginFeature4: '审计轨迹、细粒度角色与加密数据',
    loginDemoTitle: '公共演示模式已开启', loginDemoText: '本站运行在演示模式，无需令牌即可自动以 system_admin 登录；演示数据可能随时重置。',
    loginDemoContinue: '继续进入演示仪表盘', loginSignedIn: '您已登录',
    loginGoDashboard: '打开仪表盘', loginSwitchHint: '角色令牌由服务器管理员配置（BOXBRIDGE_ROLE_TOKENS）。',
    loginShow: '显示令牌', loginHide: '隐藏令牌', loginOtp: '两步验证码（如已启用）', loginOtpHint: '输入身份验证器应用中的6位TOTP验证码。未启用两步验证请留空。',

    navPartners: '合作伙伴', navNotifications: '通知', navHelp: '帮助',
    logoutBtn: '退出登录', footerRights: '发货前合规追踪工具',
    footerAbout: '关于', footerHelp: '帮助', footerPrivacy: '隐私', footerTerms: '条款', footerContact: '联系',
    loggedOut: '已退出登录', publicLogin: '登录仪表盘', backHome: '返回首页',
    roleLabel: '角色', orgLabel: '组织', profileSaved: '个人资料已保存',

    tagline: '出货前合规 · 中国—印尼走廊',
    navDashboard: '看板', navNew: '新建货运',
    backDashboard: '← 返回看板', backToShipment: '← 返回货运',
    optional: '可选', upload: '上传', replaceFile: '更换文件',
    notReceived: '尚未收到', received: '已收到', pending: '待上传',
    copy: '复制', open: '打开',
    loadFailed: '加载失败', backToDashboard: '返回看板',
    dashEyebrow: '控制塔', dashTitle: '货运看板',
    exportCsv: '导出试点指标（CSV）',
    dashSub: '货物出厂前完成合规预检，并跟踪清关各阶段。',
    statTotal: '货运总数', statReleased: '已放行入仓',
    statTransit: '海运中 / 清关处理中', statMissing: '必需文件不齐',
    statReceived: '已收文件', statParsed: '自动读取文件',
    statDiscrepancies: '审计发现的差异',
    statMinutesSaved: '试点节省分钟数',
    pilotTitle: '试点证据',
    pilotDesc: '记录人工审计与 Boxbridge 审计耗时及合作方反馈，用于积累真实成效证据。尚未测量可留空。',
    pilotPartner: '合作方 / 报关行', pilotBaseline: '人工审计耗时（分钟）',
    pilotBoxbridge: 'Boxbridge 审计耗时（分钟）', pilotSource: '基线来源（测量方式）',
    pilotWtp: '付费意愿（美元/票）', pilotInterest: '合作方状态',
    pilotNotes: '试点备注', pilotSave: '保存试点证据',
    pilotSavedToast: '试点证据已保存',
    pilotSavedSummary: '相较 {baseline} 分钟基线，节省 {saved} 分钟（{pct}%）',
    interest_lead: '线索', interest_pilot: '试点', interest_paid: '已付费', interest_loi: '意向书', interest_churn: '流失',
    reportPilotTitle: '试点证据',
    reportPilotLine: '合作方：{partner} · 人工 {baseline} 分钟 → Boxbridge {boxbridge} 分钟 · 节省 {saved} 分钟（{pct}%）· 付费意愿 ${wtp}',
    reportPilotNote: '试点数据由团队/合作方记录，须保留原始测量记录作为依据。',
    thRefBuyer: '单号 / 买方', thProduct: '产品', thHs: 'HS 编码',
    thPermits: '必需许可', thStage: '阶段', thReadiness: '准备度',
    unknownCategory: '未识别', manualCheck: '需人工核查',
    noShipments: '暂无货运记录。', createFirst: '+ 创建第一个货运',
    newTitle: '新建货运',
    newSub: '系统根据 HS 编码匹配所需许可与文件，并为工厂生成上传清单。',
    fBuyer: '买方 / 进口商 *', fSupplier: '供应商 / 工厂',
    fProduct: '产品名称与包装 *', fHs: 'HS 编码 *', fQty: '数量 *',
    fUnitValue: '单价（美元）*', fIncoterm: '贸易术语',
    fOrigin: '起运地', fDestination: '目的地',
    submitPrecheck: '运行预检 →',
    hsUnknownPreview: 'HS 未识别——预检将标记为需人工核查。',
    requiredDocsLine: '必需文件（{n}）：{list}',
    toastCreated: '货运 {ref} 已创建 · 预检发现 {n} 项问题',
    shipmentEyebrow: '货运 {ref}', readinessLabel: '文件准备度',
    activeStage: '当前阶段', unitValueLine: '{qty} 件 · 货值 ${value}',
    reportPdf: '审计报告（PDF）', cleanDispatch: '发送给报关行（Clean Dispatch）',
    advanceStage: '进入下一阶段 →',
    checklistTitle: '文件清单（{done}/{total}）',
    hsUnknownBadge: 'HS 未识别',
    magicTitle: '工厂魔法链接',
    magicDesc: '将链接发送给供应商，无需登录即可上传文件，看板会自动更新。',
    sendWaFactory: '通过 WhatsApp 发送链接',
    detailTitle: '货运详情', kvRef: '单号', kvHs: 'HS 编码',
    kvPermits: '必需许可', kvIncoterm: '贸易术语', kvTotal: '总货值', kvCreated: '创建时间',
    precheckTitle: '预检结果（{n}）',
    precheckClear: '所有预检通过——可以发送给报关行。',
    auditTitle: '文件自动审计',
    auditDesc: '文本/本地 OCR 提取（电子 PDF、扫描 PDF、图片、中文文本）+ 核对 HS、数量、金额、收货人差异及发票 ↔ 装箱单 ↔ 提单一致性。解析结果须人工复核。',
    auditParsed: '已读取 {n} 份', auditNeedOcr: '{n} 份需 OCR', auditFindingsBadge: '{n} 项问题',
    auditNoFindingsParsed: '已读取文件中未发现差异。',
    auditNoDocs: '尚未读取任何文件——请上传电子版 PDF（非扫描件）以自动审计。',
    auditNoFields: '未识别到字段',
    ocrUsed: '本地 OCR', ocrNeeded: '需 OCR',
    ruleVerified: '报关行已核验', ruleUnverified: '示例规则——未经报关行核验',
    consigneePrefix: '收货人：{v}',
    eventsTitle: '操作记录', noActivity: '暂无动态。',
    toastStageUpdated: '阶段已更新', toastDispatched: '文件已发送给报关行',
    toastLinkCopied: '工厂链接已复制', toastDocUploaded: '文件已上传：{doc}',
    waFactoryMsg: '您好 {supplier}，请通过此 Boxbridge 链接上传货运 {ref}（{product}）的文件，无需登录：{url}',
    reportTag: 'Pre-Shipment Compliance Audit Report',
    reportBuyer: '买方 / 进口商', reportSupplier: '供应商', reportProduct: '产品',
    reportRoute: '路线', reportQtyValue: '数量 / 货值', reportSummary: '摘要',
    reportReadiness: '文件准备度', reportStage: '阶段', reportPermits: '必需许可',
    reportUnknownHs: 'HS 未识别——需人工核查',
    reportChecklist: '文件清单', reportThDoc: '文件', reportThStatus: '状态', reportThFile: '文件',
    reportFindingsTitle: '预检与文件审计结果',
    reportNote: '自动读取文件：{parsed} 份 · 需 OCR/人工复核：{ocr} 份。结果仅供复核参考，不构成法律或海关意见；最终以报关行/PPJK 核验为准。',
    reportFooter: 'Boxbridge MVP · HS 规则仍为示例，须由报关行核验 · 打印时间 {ts}',
    reportLink: '报告链接：', reportNoFindings: '未发现问题。',
    sendWaReport: '通过 WhatsApp 发送', printPdf: '打印 / 保存 PDF',
    waReportMsg: 'Boxbridge 审计报告 {ref}（{product}）- 准备度 {readiness}%：{url}',
    uploadEyebrow: 'Boxbridge · 工厂文件上传', uploadTitle: '待提交文件',
    uploadDone: '已收 {done}/{total}',
    uploadHint: '上传 PDF/图片文件（每个最大 10 MB），无需登录。',
    uploadFooter: 'HS {hs} · 目的地 {dest} · 本页面由 Boxbridge 提供，用于出货前合规检查。',
    reviewEyebrow: '报关行 / PPJK 复核', reviewTitle: '复核审计问题',
    reviewSub: '逐项查看预检与文件审计问题，并标记确认、忽略或覆盖。本页面仅用于复核——无上传或发送权限。',
    reviewFindingsTitle: '待复核问题（{n}）', reviewNoFindings: '暂无待复核的活跃问题。',
    reviewSavedCount: '已复核 {n} 项',
    reviewHint: '为每项问题选择处理决定，填写复核人姓名后保存。',
    reviewDecision: '处理决定', reviewDecision_confirm: '确认', reviewDecision_dismiss: '忽略', reviewDecision_override: '覆盖',
    reviewReviewer: '复核人 / 报关行姓名', reviewReviewerPh: '报关行 / PPJK 姓名',
    reviewNote: '备注（可选）', reviewSave: '保存复核', reviewSavedToast: '复核已保存',
    reviewNotReviewed: '尚未复核', reviewExisting: '已保存：{decision}，复核人 {reviewer} · {ts}',
    reviewLast: '最近复核：{by} · {at}',
    reviewFooter: '问题仅为复核辅助，不构成法律或海关意见。最终核验由报关行/PPJK 负责。',
    reviewLinkTitle: '报关行 / PPJK 复核链接',
    reviewLinkDesc: '供报关行/PPJK 复核审计问题的独立链接，无上传权限。',
    toastReviewLinkCopied: '复核链接已复制',
    levelError: '错误', levelWarn: '警告', levelInfo: '提示',
    invalidResponse: '响应无效',
    notFound: '未找到',
    loginPrompt: '请输入访问令牌', tokenLabel: '访问令牌',
    trackingTitle: '追踪', trackingEmpty: '暂无外部追踪事件。', trackingUnverified: '未验证',
    classTitle: 'HS 分类与闸门', classEmpty: '暂无分类历史。', gateBlockers: '闸门阻塞项',
    commentsTitle: '协作与评论', commentLoading: '正在加载评论...', commentEmpty: '暂无评论。',
    commentAdd: '添加评论', commentSend: '发送', commentSaved: '评论已保存', commentDeleted: '（已删除）',
    previewTitle: '单证预览', previewBbox: '查看框选', previewClose: '关闭', previewUnsupported: '预览仅支持 PDF/图片',
    fieldAccuracyTitle: '字段准确率（代理）', fieldAccuracyDesc: '1 - 每个字段的人工覆盖比例；并非真实基准', faDoc: '单证', faField: '字段', faCount: '已提取', faOverrides: '覆盖', faOverrideRate: '覆盖 %', faConfidence: '平均置信度', faLowConf: '低置信度 %', faEmpty: '暂无可计算的字段数据', faAccuracyProxy: '准确率（代理）',
};

  const DICTS = { id: ID, en: EN, zh: ZH };

  const STAGE = {
    id: { 'Pre-Check': 'Pra-Cek', 'Documents Verified': 'Dokumen Terverifikasi', 'Permits Filed': 'Izin Diajukan', 'In Transit': 'Dalam Perjalanan', 'Customs & Duties': 'Bea Cukai & Pajak', 'Released': 'Dirilis' },
    en: {},
    zh: { 'Pre-Check': '预检', 'Documents Verified': '文件已验证', 'Permits Filed': '许可已申报', 'In Transit': '运输中', 'Customs & Duties': '海关与税费', 'Released': '已放行' }
  };

  const CATEGORY = {
    id: {},
    en: { 'Kosmetik': 'Cosmetics', 'Pangan Olahan': 'Processed Food', 'Alat Kesehatan': 'Medical Devices', 'Elektronik': 'Electronics', 'Material': 'Materials', 'Alas Kaki': 'Footwear', 'Energi': 'Energy' },
    zh: { 'Kosmetik': '化妆品', 'Pangan Olahan': '加工食品', 'Alat Kesehatan': '医疗器械', 'Elektronik': '电子产品', 'Material': '材料', 'Alas Kaki': '鞋类', 'Energi': '能源' }
  };

  const DOC = {
    id: {},
    en: {
      'Notifikasi BPOM (NA)': 'BPOM Notification (NA)',
      'Izin Edar BPOM (ML)': 'BPOM Distribution Permit (ML)',
      'Izin Edar Alkes (Kemenkes)': 'Medical Device Permit (MoH)',
      'Sertifikat SNI / SPPT-SNI': 'SNI Certificate / SPPT-SNI',
      'Sertifikat Halal BPJPH': 'Halal Certificate (BPJPH)',
      'Sertifikat Karantina': 'Quarantine Certificate',
      'Persetujuan Impor (PI) / LARTAS': 'Import Approval (PI) / LARTAS'
    },
    zh: {
      'Commercial Invoice': '商业发票', 'Packing List': '装箱单',
      'Bill of Lading / Air Waybill': '提单 / 空运单',
      'Certificate of Origin (Form E)': '原产地证书（Form E）',
      'Import License (API-U)': '进口许可证（API-U）',
      'Notifikasi BPOM (NA)': 'BPOM 备案（NA）',
      'Izin Edar BPOM (ML)': 'BPOM 流通许可（ML）',
      'Izin Edar Alkes (Kemenkes)': '医疗器械流通许可（卫生部）',
      'Sertifikat SNI / SPPT-SNI': 'SNI 证书 / SPPT-SNI',
      'Sertifikat Halal BPJPH': 'BPJPH 清真证书',
      'Sertifikat Karantina': '检疫证书',
      'Persetujuan Impor (PI) / LARTAS': '进口批准（PI）/ LARTAS'
    }
  };

  const RULES = {
    '3304.10.00': { en: ['Lip make-up preparations', 'BPOM notification required per SKU; Indonesian label and ingredient list.'], zh: ['唇部彩妆制品', '每个 SKU 须办理 BPOM 备案；须有印尼语标签及成分表。'] },
    '3304.99.00': { en: ['Other beauty / skincare preparations', 'Creams, serums, toners: BPOM notification; halal claims phased in.'], zh: ['其他美容 / 护肤制品', '面霜、精华、爽肤水：须办理 BPOM 备案；清真声明分阶段实施。'] },
    '3401.30.00': { en: ['Skin washing products (facial wash)', 'BPOM notification; check active ingredients for special claims.'], zh: ['洁肤产品（洁面）', '须办理 BPOM 备案；有特殊功效宣称时核查活性成分。'] },
    '2106.90.99': { en: ['Other food preparations', 'Imported processed food: ML distribution permit, halal, quarantine.'], zh: ['其他食品制剂', '进口加工食品：ML 流通许可、清真、检疫。'] },
    '1904.10.00': { en: ['Prepared cereals (cereal)', 'ML distribution permit + Indonesian nutrition label.'], zh: ['谷物制品（麦片）', 'ML 流通许可及印尼语营养标签。'] },
    '9018.90.90': { en: ['Other medical instruments & appliances', 'Medical device distribution permit (MoH); check risk class.'], zh: ['其他医疗器械及器具', '须取得卫生部医疗器械流通许可；核查风险等级。'] },
    '9019.10.00': { en: ['Massage apparatus', 'Medical device distribution permit; check therapeutic claims.'], zh: ['按摩器具', '须取得医疗器械流通许可；核查治疗功效宣称。'] },
    '8507.60.90': { en: ['Lithium-ion accumulators (batteries)', 'SNI for batteries + LARTAS import approval.'], zh: ['锂离子蓄电池', '电池 SNI 认证及 LARTAS 进口批准。'] },
    '8544.42.99': { en: ['Electric conductors with connectors (cables)', 'SNI for cables + LARTAS import approval.'], zh: ['带接头电线电缆', '电缆 SNI 认证及 LARTAS 进口批准。'] },
    '7214.20.00': { en: ['Bars & rods of iron or non-alloy steel', 'SNI for steel + LARTAS import approval.'], zh: ['铁或非合金钢条杆', '钢材 SNI 认证及 LARTAS 进口批准。'] },
    '6403.99.90': { en: ['Footwear with leather uppers', 'Check SNI requirements for leather footwear.'], zh: ['皮革鞋面鞋靴', '核查皮革鞋类的 SNI 要求。'] },
    '8541.43.00': { en: ['Photovoltaic cells assembled in modules (solar panels)', 'SNI for solar panels + LARTAS import approval.'], zh: ['光伏电池组件（太阳能板）', '太阳能板 SNI 认证及 LARTAS 进口批准。'] }
  };

  const MSG_RULES = {
    en: [
      [/^Dokumen wajib belum diterima: (.+)$/, 'Required document not received: $1'],
      [/^HS (\S+) belum ada di basis data - verifikasi manual ke broker sebelum kirim\.$/, 'HS $1 is not in the rule database yet - verify manually with a broker before dispatch.'],
      [/^Incoterm kosong - pastikan pembagian biaya & risiko jelas\.$/, 'Incoterm is empty - make cost and risk allocation explicit.'],
      [/^HS code di (.+) \(([^)]+)\) berbeda dari HS shipment \(([^)]+)\)\.$/, 'HS code on $1 ($2) differs from the shipment HS code ($3).'],
      [/^Total invoice \$([\d,.]+) berbeda ([\d.]+)% dari nilai shipment \$([\d,.]+)\.$/, 'Invoice total \$$1 differs by $2% from the shipment value \$$3.'],
      [/^Qty di (.+) \(([^)]+)\) berbeda dari qty shipment \(([^)]+)\)\.$/, 'Qty on $1 ($2) differs from the shipment qty ($3).'],
      [/^Consignee di (.+) \('([^']*)'\) tidak cocok dengan buyer '([^']*)'\.$/, "Consignee on $1 ('$2') does not match the buyer '$3'."],
      [/^Qty invoice \(([^)]+)\) dan packing list \(([^)]+)\) tidak sama\.$/, 'Invoice qty ($1) and packing list qty ($2) do not match.'],
      [/^Gross weight packing list \(([^)]+) kg\) dan B\/L \(([^)]+) kg\) berbeda lebih dari 2%\.$/, 'Packing list gross weight ($1 kg) and B/L ($2 kg) differ by more than 2%.'],
      [/^Jumlah kemasan di Packing List \(([^)]+)\) dan B\/L \(([^)]+)\) tidak sama\.$/, 'Number of packages on Packing List ($1) and B/L ($2) do not match.'],
      [/^Port of loading di (.+) \('([^']*)'\) tidak cocok dengan origin shipment '([^']*)'\.$/, "Port of loading on $1 ('$2') does not match the shipment origin '$3'."],
      [/^Port of discharge di (.+) \('([^']*)'\) tidak cocok dengan destination shipment '([^']*)'\.$/, "Port of discharge on $1 ('$2') does not match the shipment destination '$3'."],
      [/^Shipper di (.+) \('([^']*)'\) tidak cocok dengan seller di (.+) \('([^']*)'\)\.$/, "Shipper on $1 ('$2') does not match the seller on $3 ('$4')."],
      [/^Invoice no (.+) juga muncul di shipment (.+) - cek duplikasi dokumen\.$/, 'Invoice no $1 also appears in shipment $2 - check for duplicate documents.'],
      [/^Total invoice dalam (\S+) \(([^)]+)\) belum dibandingkan otomatis \(hanya USD\) - verifikasi manual\.$/, 'Invoice total in $1 ($2) was not compared automatically (USD only) - verify manually.'],
      [/^(.+): tidak bisa dibaca otomatis \(scan\/format\) - perlu OCR atau review manual\.$/, '$1: cannot be read automatically (scan/format) - needs OCR or manual review.'],
      [/^Error audit: (.*)$/, 'Audit error: $1'],
      [/^Shipment dibuat · pre-check HS (.+): (\d+) temuan · izin: (.*)$/, 'Shipment created · pre-check HS $1: $2 findings · permits: $3'],
      [/^Dokumen diunggah: (.+) \((.*)\)$/, 'Document uploaded: $1 ($2)'],
      [/^Tahap maju: (.+) -> (.+)$/, 'Stage advanced: $1 -> $2'],
      [/^Clean Dispatch: berkas terverifikasi dikirim ke broker untuk pengajuan izin\.$/, 'Clean Dispatch: verified documents were sent to the broker for permit filing.'],
      [/^Data pilot disimpan: (.+) -> (.+) menit · minat (.+)$/, 'Pilot evidence saved: $1 -> $2 min · status $3'],
      [/^Menit baseline tidak valid\.$/, 'Invalid baseline minutes.'],
      [/^Menit Boxbridge tidak valid\.$/, 'Invalid Boxbridge minutes.'],
      [/^Kesediaan bayar tidak valid\.$/, 'Invalid willingness-to-pay value.'],
      [/^Status minat partner tidak valid\.$/, 'Invalid partner status.'],
      [/^Format HS code harus 8 digit: 1234\.56\.78$/, 'HS code must be 8 digits: 1234.56.78'],
      [/^Buyer dan produk wajib diisi\.$/, 'Buyer and product are required.'],
      [/^Qty \/ nilai unit tidak valid\.$/, 'Qty / unit value is invalid.'],
      [/^Body JSON tidak valid$/, 'Invalid JSON body'],
      [/^Shipment tidak ditemukan$/, 'Shipment not found'],
      [/^Link laporan tidak valid$/, 'Invalid report link'],
      [/^Link upload tidak valid$/, 'Invalid upload link'],
      [/^Dokumen tidak dikenal untuk shipment ini$/, 'Unknown document for this shipment'],
      [/^Shipment sudah di tahap akhir \(Released\)\.$/, 'Shipment is already at the final stage (Released).'],
      [/^Dokumen tidak dikenal untuk shipment ini$/, 'Unknown document for this shipment'],
      [/^File terlalu besar \(maks 10 MB\)\.$/, 'File is too large (max 10 MB).'],
      [/^File kosong\.$/, 'File is empty.'],
      [/^Endpoint tidak ditemukan$/, 'Endpoint not found'],
      [/^Aksi tidak dikenal$/, 'Unknown action'],
      [/^Link review tidak valid$/, 'Invalid review link'],
      [/^Temuan tidak ditemukan pada shipment ini$/, 'Finding not found for this shipment'],
      [/^Nama reviewer wajib diisi \(maks 80 karakter\)\.$/, 'Reviewer name is required (max 80 characters).'],
      [/^Keputusan review harus confirm, dismiss, atau override\.$/, 'Review decision must be confirm, dismiss, or override.'],
      [/^Review broker: (confirm|dismiss|override) - (.*)$/, 'Broker review: $1 - $2']
    ],
    zh: [
      [/^Dokumen wajib belum diterima: (.+)$/, '尚未收到必需文件：$1'],
      [/^HS (\S+) belum ada di basis data - verifikasi manual ke broker sebelum kirim\.$/, 'HS $1 尚未收录于规则库——发货前请向报关行人工核实。'],
      [/^Incoterm kosong - pastikan pembagian biaya & risiko jelas\.$/, '贸易术语为空——请明确费用与风险划分。'],
      [/^HS code di (.+) \(([^)]+)\) berbeda dari HS shipment \(([^)]+)\)\.$/, '$1上的 HS 编码（$2）与货运 HS 编码（$3）不一致。'],
      [/^Total invoice \$([\d,.]+) berbeda ([\d.]+)% dari nilai shipment \$([\d,.]+)\.$/, '发票总额 \$$1 与货运货值 \$$3 相差 $2%。'],
      [/^Qty di (.+) \(([^)]+)\) berbeda dari qty shipment \(([^)]+)\)\.$/, '$1上的数量（$2）与货运数量（$3）不一致。'],
      [/^Consignee di (.+) \('([^']*)'\) tidak cocok dengan buyer '([^']*)'\.$/, '$1上的收货人（$2）与买方（$3）不一致。'],
      [/^Qty invoice \(([^)]+)\) dan packing list \(([^)]+)\) tidak sama\.$/, '发票数量（$1）与装箱单数量（$2）不一致。'],
      [/^Gross weight packing list \(([^)]+) kg\) dan B\/L \(([^)]+) kg\) berbeda lebih dari 2%\.$/, '装箱单毛重（$1 kg）与提单毛重（$2 kg）相差超过 2%。'],
      [/^Jumlah kemasan di Packing List \(([^)]+)\) dan B\/L \(([^)]+)\) tidak sama\.$/, '装箱单包装件数（$1）与提单包装件数（$2）不一致。'],
      [/^Port of loading di (.+) \('([^']*)'\) tidak cocok dengan origin shipment '([^']*)'\.$/, '$1上的装运港（$2）与货运起运地（$3）不一致。'],
      [/^Port of discharge di (.+) \('([^']*)'\) tidak cocok dengan destination shipment '([^']*)'\.$/, '$1上的卸货港（$2）与货运目的地（$3）不一致。'],
      [/^Shipper di (.+) \('([^']*)'\) tidak cocok dengan seller di (.+) \('([^']*)'\)\.$/, '$1上的发货人（$2）与$3上的卖方（$4）不一致。'],
      [/^Invoice no (.+) juga muncul di shipment (.+) - cek duplikasi dokumen\.$/, '发票号 $1 也出现在货运 $2 中——请检查文件是否重复。'],
      [/^Total invoice dalam (\S+) \(([^)]+)\) belum dibandingkan otomatis \(hanya USD\) - verifikasi manual\.$/, '发票总额为 $1（$2），未自动比对（仅支持 USD）——请人工核实。'],
      [/^(.+): tidak bisa dibaca otomatis \(scan\/format\) - perlu OCR atau review manual\.$/, '$1：无法自动读取（扫描/格式）——需要 OCR 或人工复核。'],
      [/^Error audit: (.*)$/, '审计错误：$1'],
      [/^Shipment dibuat · pre-check HS (.+): (\d+) temuan · izin: (.*)$/, '货运已创建 · HS $1 预检：$2 项问题 · 许可：$3'],
      [/^Dokumen diunggah: (.+) \((.*)\)$/, '文件已上传：$1（$2）'],
      [/^Tahap maju: (.+) -> (.+)$/, '阶段推进：$1 → $2'],
      [/^Clean Dispatch: berkas terverifikasi dikirim ke broker untuk pengajuan izin\.$/, 'Clean Dispatch：已验证文件已发送给报关行申请许可。'],
      [/^Data pilot disimpan: (.+) -> (.+) menit · minat (.+)$/, '试点证据已保存：$1 → $2 分钟 · 状态 $3'],
      [/^Menit baseline tidak valid\.$/, '基线分钟数无效。'],
      [/^Menit Boxbridge tidak valid\.$/, 'Boxbridge 分钟数无效。'],
      [/^Kesediaan bayar tidak valid\.$/, '付费意愿数值无效。'],
      [/^Status minat partner tidak valid\.$/, '合作方状态无效。'],
      [/^Format HS code harus 8 digit: 1234\.56\.78$/, 'HS 编码必须为 8 位数字：1234.56.78'],
      [/^Buyer dan produk wajib diisi\.$/, '买方和产品为必填项。'],
      [/^Qty \/ nilai unit tidak valid\.$/, '数量 / 单价无效。'],
      [/^Body JSON tidak valid$/, 'JSON 请求体无效'],
      [/^Shipment tidak ditemukan$/, '未找到该货运'],
      [/^Link laporan tidak valid$/, '报告链接无效'],
      [/^Link upload tidak valid$/, '上传链接无效'],
      [/^Dokumen tidak dikenal untuk shipment ini$/, '该货运不存在此文件类型'],
      [/^Shipment sudah di tahap akhir \(Released\)\.$/, '货运已处于最终阶段（已放行）。'],
      [/^File terlalu besar \(maks 10 MB\)\.$/, '文件过大（最大 10 MB）。'],
      [/^File kosong\.$/, '文件为空。'],
      [/^Endpoint tidak ditemukan$/, '未找到接口'],
      [/^Aksi tidak dikenal$/, '未知操作'],
      [/^Link review tidak valid$/, '复核链接无效'],
      [/^Temuan tidak ditemukan pada shipment ini$/, '该货运中未找到此问题'],
      [/^Nama reviewer wajib diisi \(maks 80 karakter\)\.$/, '复核人姓名必填（最多 80 个字符）。'],
      [/^Keputusan review harus confirm, dismiss, atau override\.$/, '复核决定必须为 confirm、dismiss 或 override。'],
      [/^Review broker: (confirm|dismiss|override) - (.*)$/, '报关行复核：$1 - $2']
    ]
  };

  let lang = 'id';
  try {
    const saved = localStorage.getItem('boxbridge_lang');
    if (saved && DICTS[saved]) lang = saved;
  } catch (e) { /* storage unavailable */ }

  function t(key, vars) {
    let s = (DICTS[lang] && DICTS[lang][key]) ?? ID[key] ?? key;
    if (vars) {
      s = s.replace(/\{(\w+)\}/g, (m, k) => (vars[k] != null ? String(vars[k]) : m));
    }
    return s;
  }

  function stageName(name) {
    const m = STAGE[lang] && STAGE[lang][name];
    return m || name;
  }

  function categoryName(c) {
    if (!c) return c || '';
    return (CATEGORY[lang] && CATEGORY[lang][c]) || c;
  }

  function docLabel(label) {
    if (!label) return label || '';
    return (DOC[lang] && DOC[lang][label]) || label;
  }

  function ruleInfo(rule) {
    if (!rule) return rule;
    if (lang === 'id') return { description: rule.description, notes: rule.notes };
    const ov = RULES[rule.hs_code] && RULES[rule.hs_code][lang];
    if (!ov) return { description: rule.description, notes: rule.notes };
    return { description: ov[0], notes: ov[1] };
  }

  function translateOne(s) {
    const rules = MSG_RULES[lang];
    if (!rules) return s;
    for (const [re, out] of rules) {
      if (re.test(s)) return s.replace(re, out);
    }
    return s;
  }

  function localizeLabels(s) {
    let out = s;
    const docs = DOC[lang];
    if (docs) {
      Object.keys(docs).sort((a, b) => b.length - a.length).forEach(src => {
        out = out.split(src).join(docs[src]);
      });
    }
    const stages = STAGE[lang];
    if (stages) {
      Object.keys(stages).sort((a, b) => b.length - a.length).forEach(src => {
        out = out.split(src).join(stages[src]);
      });
    }
    return out;
  }

  function msg(text) {
    if (!text || lang === 'id') return text;
    return String(text).split('; ').map(seg => {
      const nested = seg.match(/^Error audit: (.*)$/);
      if (nested) {
        return (lang === 'zh' ? '审计错误：' : 'Audit error: ') + localizeLabels(translateOne(nested[1]));
      }
      return localizeLabels(translateOne(seg));
    }).join(lang === 'zh' ? '；' : '; ').replace(/。；/g, lang === 'zh' ? '；' : '; ');
  }

  function setLang(next) {
    if (!DICTS[next]) return;
    lang = next;
    try { localStorage.setItem('boxbridge_lang', next); } catch (e) { /* ignore */ }
    document.documentElement.lang = next === 'zh' ? 'zh-CN' : next;
    chrome();
  }

  function chrome() {
    document.querySelectorAll('[data-i18n]').forEach(el => { el.textContent = t(el.dataset.i18n); });
    const tag = document.querySelector('.tagline');
    if (tag) tag.textContent = t('tagline');
    const navDash = document.querySelector('#nav a[data-route="dashboard"]');
    if (navDash) navDash.textContent = t('navDashboard');
    const navNew = document.querySelector('#nav a[data-route="new"]');
    if (navNew) navNew.textContent = t('navNew');
    document.querySelectorAll('#lang-switch button').forEach(b => {
      const active = b.dataset.lang === lang;
      b.classList.toggle('active', active);
      b.setAttribute('aria-pressed', active ? 'true' : 'false');
    });
  }

  window.BX = { t, msg, stageName, categoryName, docLabel, ruleInfo, setLang, chrome, get lang() { return lang; } };
})();
