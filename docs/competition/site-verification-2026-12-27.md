# Addendum Verifikasi Situs Lomba — 27 Des 2026

Sumber utama: `https://hiyepsupabase.netlify.app/` (SPA). Isi halaman diambil dari bundle JS publik `https://hiyepsupabase.netlify.app/assets/index-TfxoB6q3.js` (1.095.583 byte, diunduh 27 Des 2026) dan dari portal resmi `https://www.hiyep.cn/#/competition`.
Kutipan di bawah verbatim dari bundle; terjemahan Indonesia ditambahkan penyusun. Tambahan ini melengkapi — bukan menggantikan — [overview.md](overview.md), [track-3.md](track-3.md), dan [rubric-and-schedule.md](rubric-and-schedule.md).

## 1. Kutipan persis (bukti)

| Topik | Kutipan verbatim (EN) |
|---|---|
| Banner atas | "Sail From Hangzhou 2026 Global Youth Cross-Border E-Commerce Competition — Registration Open Until Early January 2027" |
| Label fitur | "Featured Event · Registration Open Until Dec 15" |
| CTA daftar | "Register your group before December 15, 2026 and select your track. Free incubation slots await top performers." |
| Durasi | "Lasting approx. 6 months across 4 stages (November 2026 – April 2027)" |
| Stage 1 | Phase "Stage 1: Registration Stage", period "NOV - EARLY JANUARY 2027" |
| Stage 2 | Phase "Stage 2: Preliminary Stage", period "January–February 2027" — preliminary review via business plans or short video samples |
| Stage 3 | Phase "Stage 3: Semifinal Stage", period "March 2027" — team-enterprise cooperation results |
| Stage 4 | Phase "Stage 4: Final Stage", period "April 2027" — Grand Final at HIYEP |
| Sasaran peserta | "International students studying in China at universities nationwide (including currently enrolled students and those who graduated within the past 10 years)." |
| Ukuran tim | "Participants may register as a team of 1–10 members (including 1-person teams led by the Team Captain). Each team must include international students (nationality unrestricted) and is encouraged to include Chinese students. Team members are not restricted by major or year of study." |
| Roster Applicant Panel | "You are automatically listed as Member 1 (Team Captain). Add up to 9 additional members—every added member must already have an account registered on HIYEP." |
| Evaluasi | "100-Point System assessing initial resources, business logic, and practical data" |
| Hadiah track | "Each track plans to establish a 1st prize (1 winner), 2nd prize (2 winners), and 3rd prize (3 winners), and recommend them to advance to the grand final (dynamically adjusted based on registration conditions)." |
| Hadiah grand final | Grand Champion ¥10.000 (1) · Runner-up ¥5.000 (2, per orang) · Second Runner-up ¥3.000 (3, per orang) · Excellence Award ¥1.000 (4, per orang) |
| Kontak | Email `cnhiyep@163.com` · Consultation Line `+86-17816890686` (keterangan di halaman awal: nomor yang sama untuk WhatsApp) · Portal `https://www.hiyep.cn/#/competition` |

### Timeline persis dari bundle

- Stage 1 — "NOV - EARLY JANUARY 2027" — "Building Momentum · Global Recruitment".
- Stage 2 — "January–February 2027" — "Empowerment · Training & Incubation".
- Stage 3 — "March 2027" — "Acceleration · Practical Transformation".
- Stage 4 — "April 2027" — "Blooming · Peak Competition".

### Rubrik 100 poin persis dari bundle

| Kriteria | Bobot | Deskripsi verbatim (EN) |
|---|---:|---|
| Actual Data and Results | 30 | "Hard data such as store sales, order volume, follower growth, video views, interaction rate, etc." |
| Team's Resources and Abilities | 25 | "Reasonable team composition; the team's own social media, market channels, supply chain, funding, and other resources as well as professional capabilities." |
| Text and Competition Performance | 20 | "Clear business logic and accurate market positioning; good PPT presentation with highlighted key points; smooth on-site presentation and Q&A." |
| Creative Expression | 15 | "Uniqueness of product selection, innovativeness of design, advancement of AI tool application, or novelty of the business model." |
| Cross-border Incorporation | 10 | "Whether international students' native-language advantages and cultural background are fully utilized, and whether content aligns with overseas users' habits." |

## 2. Kontradiksi deadline (masih ada di situs resmi)

Situs memuat dua klaim berbeda dalam satu halaman: banner "Early January 2027" vs "Register before December 15, 2026" / "Registration Open Until Dec 15". Kontradiksi ini sama dengan yang dicatat di [overview.md](overview.md). **Status owner: sudah mendaftar lomba.** Tindakan berikutnya: cek status submission di Applicant Panel (bukan hanya akun) dan simpan bukti pendaftaran; bila ada keraguan deadline/kelengkapan, tanyakan ke `cnhiyep@163.com` atau WhatsApp `+86 17816890686`.

## 3. Fakta teknis Applicant Panel (dari kode bundle)

- Seluruh proses masuk, submission portofolio, dan identitas tim dilakukan di Applicant Panel (`https://www.hiyep.cn/#/competition`).
- Kategori file yang terlihat di kode unggahan: `portfolio` ("Business Plan"), `cv` ("Resume / CV"), `recommendation` ("Recommendation Letter"), `supporting_doc` ("Supporting Document"), `business_license`, `tax_certificate`, `company_profile`, `financial_statement`, `reference_letter`, `legal_document`.
- Batas ukuran file di kode: **5 MB per file** (`const mo=5, Qr=mo*1024*1024`); pesan error menyarankan PDF, DOCX, PPTX, JPG, PNG.
- Bagian formulir mencakup: anggota tim (1–10), kategori track, unggahan Section 4 "Awards & Supporting Docs", dan opsi edit tim yang perlu persetujuan admin.
- Tim yang lolos: 1st/2nd/3rd prize tiap track direkomendasikan ke grand final; grand final April 2027 di HIYEP.
- Pertanyaan FAQ yang tersedia di situs: "Can I apply if I haven't registered my company yet?" (Ya, tim early-stage didorong mendaftar; akan dibantu panduan registrasi badan usaha di Hangzhou).

**Catatan:** daftar kategori & batas 5 MB diekstrak dari kode front-end, bukan dari dokumentasi resmi tertulis; verifikasi tampilan aktual di portal saat login.

## 4. Implikasi praktis untuk Boxbridge

1. **Eligibility pemilik akun:** situs menyasar mahasiswa internasional yang kuliah di China (atau lulusan ≤10 tahun). Pastikan status owner/anggota tim sesuai; bila tidak, konfirmasi ke panitia sebelum investasi waktu lebih jauh.
2. **Tim wajib punya mahasiswa internasional**; ukuran 1–10 (boleh 1 orang sebagai Captain, tetapi syarat "must include international students" tetap). Owner perlu melengkapi roster di Applicant Panel.
3. **Deadline de facto bisa 15 Des 2026** menurut sebagian teks; karena owner sudah mendaftar, fokus pindah ke kelengkapan submission (business plan PDF ≤5 MB, deck, dokumen pendukung) dan kesiapan Stage 2 (Jan–Feb 2027: business plan final, demo, pilot).
4. **Rubrik 30 poin "Actual Data"** tidak bisa dipenuhi klaim deck; perlu shipment pilot nyata + metrik waktu & selisih yang tercatat di aplikasi. Gunakan `docs/plan/pilot-kit/`.
5. **Cross-border 10 poin** cocok dengan UI 3 bahasa (ID/EN/ZH) dan tim lintas budaya; pastikan ada anggota berbahasa Mandarin/latar China di roster.

## 5. Keterbatasan verifikasi

- Konten diekstrak dari JavaScript bundle, bukan render visual halaman; urutan/teks dapat berubah sewaktu-waktu oleh panitia.
- Portal `hiyep.cn` mengembalikan redirect/SPA; status login tidak diakses (tidak ada kredensial owner di repo ini).
- Angka hadiah dalam yuan (¥), bukan USD; tidak dikonversi di dokumen ini.
