# Boxbridge — Demo Video Script (2:55 screen recording)

**Format:** 1920×1080 screen recording of the local MVP; English voiceover; optional Simplified Chinese subtitles.  
**Target runtime:** 2:55 (175 s).  
**Rule:** record only the real local app. No stock footage, no animated mockups, no invented customers or metrics. All data shown is the synthetic demo seed. Keep a persistent lower-third: `LOCAL MVP · SYNTHETIC DEMO DATA · 0 CUSTOMERS / 0 COMPLETED PILOTS`.

**Recording setup**
- From the repo root: `python -X utf8 app/server.py`, then open `http://127.0.0.1:8791`.
- Use a fresh temporary database and upload folder so the two demo shipments seed cleanly (`BOXBRIDGE_DEMO=1` is the default on an empty DB). Do not delete an existing database or uploads folder. Seed refs are random; screenshots show `BX-26525-ID` and `BX-56115-ID` as examples. In the recording, identify shipments by product name if the ref differs.
- Browser at 100–110% zoom, bookmarks bar hidden, notifications off. Large cursor. Use a normal window for the owner, and a private/new window for the factory upload and broker review links.
- The factory upload and broker review pages intentionally hide the top navigation. Return to the shipment detail with the browser back button or the shipment URL.
- All names are fictitious. Never record real client documents, personal contact details, or a real broker's name.

---

## Shot list and narration

### 0:00–0:08 · Cold open on the real dashboard

**Screen action:** Start on the dashboard at `#/`. Hold on the Boxbridge logo and the two shipment rows; no motion graphics of fake screens. Lower-third: `Local MVP · synthetic demo data · not traction`.  
**On-screen caption:** `Boxbridge — pre-shipment compliance audit · China → Indonesia · working local prototype`  
**EN voiceover:** This is Boxbridge: a working local prototype for pre-shipment compliance on the China–Indonesia corridor. All data shown is synthetic.  
**中文字幕:** 这是 Boxbridge：中国至印尼发货前合规审核的本地可运行原型。画面数据均为合成演示数据。

### 0:08–0:26 · Dashboard

**Screen action:** Move the cursor across the KPI cards, then the two rows: the cosmetics row showing `Vitamin C Serum 30ml (2.000 pcs)` at 29% readiness, and the clean solar-panel row at 100%.  
**On-screen caption:** `Two seeded demo shipments · synthetic data`  
**EN voiceover:** The dashboard lists two seeded demo shipments: a cosmetics file at twenty-nine percent readiness, with five missing documents and two audit discrepancies; and a clean solar-panel demo file at one hundred percent. All names and pilot figures are synthetic fixtures, not customers.  
**中文字幕:** 看板显示两条合成演示货运：化妆品文件完整度 29%，缺 5 份必需文件、发现 2 处差异；太阳能板演示文件为 100%。名称与试点数字均为合成测试数据，不是客户数据。

### 0:26–0:47 · New pre-check

**Screen action:** Click `Shipment Baru` / `New Shipment`. Fill buyer `PT Sinar Nusantara`, supplier `Guangzhou Beauty Lab`, product `Vitamin C Serum 30ml (2.000 pcs)`, select HS `3304.99.00`, qty `2000`, unit value `4.50`, incoterm `FOB`, origin `Guangzhou, CN`, destination `Tanjung Priok, ID`. Do **not** submit; pause on the rule-preview card showing the permit badges and the amber `Aturan contoh — belum diverifikasi broker` / `Example rule — not broker-verified` badge.  
**On-screen caption:** `HS 3304.99.00 · example rule · not broker-verified`  
**EN voiceover:** On New Shipment, the buyer enters the HS code and shipment details. The rule card previews required permits, the document checklist, and an amber warning: all twelve HS rules are examples, unverified until a broker signs off. I'll open the seeded cosmetics shipment.  
**中文字幕:** 在“新建货运”中填写 HS 编码与货运信息。规则卡预览所需许可和文件清单，并用黄色标签注明：12 条 HS 规则只是示例，须经报关行核验。接下来打开已预置的化妆品货运。

### 0:47–1:08 · Factory magic link and upload page

**Screen action:** Go back to the dashboard and open the cosmetics shipment detail. Scroll to `Magic Link Pabrik` / `Factory Magic Link`. Click `Buka` / `Open` to show `#/upload/<token>` in the private window. Show the status badge `2/7 diterima` / `2/7 received`, the five pending document rows, and the instruction `Upload file PDF/gambar (maks 10 MB per file). Tidak perlu login.` Hover the upload button; do not overwrite the seeded files.  
**On-screen caption:** `No-login factory upload · 2/7 received · 10 MB cap · synthetic files`  
**EN voiceover:** Each shipment gets a separate factory link: no login, no account. This cosmetics file shows two of seven documents received and five still missing; uploads accept PDFs and images up to ten megabytes. The factory token is separate from the broker review and report links.  
**中文字幕:** 每票货物都有独立的工厂上传链接，无需登录或账号。该化妆品货运已收 2/7 份文件，尚缺 5 份；支持 PDF 和图片，单文件上限 10 MB。工厂令牌与报关行复核、报告分享链接相互独立。

### 1:08–1:40 · Shipment detail: OCR findings on shipment 2

**Screen action:** Return to the owner window on the cosmetics shipment detail. Slowly scroll and zoom-callout: readiness `29%`; checklist `Checklist Dokumen (2/7)` with `OCR lokal` badge on `invoice_demo_scan.pdf`; `Temuan Pre-Check (5)` listing five missing documents; `Audit Dokumen Otomatis` showing `2 terbaca · 2 temuan`; parsed invoice line (No. `INV-DEMO-COSM-002`, HS `3304.99.00`, Qty `1800 pcs`, USD `9,000`, GW `420 kg`) and packing-list line (Qty `2000 pcs`, GW `420 kg`). Hover the disabled `Kirim ke Broker (Clean Dispatch)` button.  
**On-screen caption:** `Scanned invoice → local OCR → 1,800 vs 2,000 → two warnings · Clean Dispatch disabled`  
**EN voiceover:** Here is the audit detail. The commercial invoice is a scanned PDF, marked local OCR. It reads HS 3304.99.00, quantity eighteen hundred, total nine thousand dollars. The packing list says two thousand. The audit flags two quantity mismatches: invoice versus shipment, and invoice versus packing list. Five required documents are missing, so Clean Dispatch is disabled. Unreadable files are flagged for manual review, never guessed.  
**中文字幕:** 这是审核详情。商业发票是扫描 PDF，标记为本地 OCR；识别出 HS 3304.99.00、数量 1,800 件、总价 9,000 美元。装箱单为 2,000 件，系统标出两处数量差异：发票与货运记录、发票与装箱单。另缺 5 份必需文件，因此无法放行。无法读取的文件只标记为需人工复核，绝不猜测。

### 1:40–2:02 · Broker / PPJK review link

**Screen action:** From the detail page, open `Link Review Broker / PPJK` in the second window: `#/review/<review_token>`. Show the header `Review Temuan Audit`, seven findings (five missing-document warnings and two quantity warnings), and the `0 sudah direview` counter. On one quantity finding choose `Konfirmasi` / `Confirm`, enter reviewer `Demo Reviewer (synthetic)` and note `Demo only - not a real broker review`, then click `Simpan Review`. Show the saved badge and the updated `1 sudah direview` counter.  
**On-screen caption:** `Synthetic reviewer name · demo data · not a real broker review`  
**EN voiceover:** The broker or PPJK gets a separate review link, with no upload or dispatch controls. Each of the seven active findings can be confirmed, dismissed, or overridden with a reviewer name and note. I'm saving one confirmation using a synthetic reviewer name. In a real pilot, the licensed broker reviews; Boxbridge does not.  
**中文字幕:** 报关行/PPJK 通过独立链接复核，没有上传或放行权限。七条待复核发现可逐条确认、忽略或覆盖，并填写审核人和备注。这里使用明确标注的合成审核人名称演示保存；真实试点由持牌报关行复核，Boxbridge 不代替报关行。

### 2:02–2:22 · Audit report PDF

**Screen action:** Back in the owner window, click `Laporan Audit (PDF)` to open `#/report/<share_token>`. Scroll the report summary, checklist, findings and footer (`Boxbridge MVP · aturan HS masih contoh dan wajib diverifikasi broker`). Click `Print / Simpan PDF`; in the browser print dialog choose Save as PDF; open the saved one-page PDF in the viewer and scroll it once. If the OS print dialog cannot be captured, record the print preview and the opened PDF; do not mock a PDF in an editor.  
**On-screen caption:** `Share-token report · Print / Save PDF · synthetic demo shipment`  
**EN voiceover:** Boxbridge renders a printable audit report on a separate share link: summary, checklist, findings, and a footer stating that HS rules are examples requiring broker verification. I'm saving it with the browser's Print to PDF. The report UI has no upload control, but the API token leak still needs fixing before real client documents.  
**中文字幕:** Boxbridge 通过独立分享链接生成可打印审计报告，包含摘要、文件清单、审核发现，并注明 HS 规则仅为示例、须经报关行核验。使用浏览器“打印为 PDF”保存。报告界面没有上传入口，但 API 令牌暴露问题仍须在真实客户文件前修复。

### 2:22–2:33 · Trilingual toggle

**Screen action:** Return to the dashboard `#/`. Click `中文` in the top bar; hold on the Chinese dashboard (matches the existing `08-trilingual-zh.png` screenshot). Click `EN` briefly, then back to `ID`.  
**On-screen caption:** `ID · EN · 中文`  
**EN voiceover:** The UI switches between Indonesian, English, and Simplified Chinese. The audit also decodes Mandarin document text, so a Chinese supplier can upload without an account while the buyer works in their own language.  
**中文字幕:** 界面支持印尼语、英语和简体中文切换；审核也支持中文文件文本解码，中国供应商无需账号即可上传，印尼买方可用母语操作。

### 2:33–2:48 · Pilot evidence form and CSV export

**Screen action:** Open the cosmetics shipment detail and scroll to the empty `Bukti Pilot` / `Pilot Evidence` form; point to partner, manual minutes, Boxbridge minutes, baseline source, willingness to pay and partner status fields. Then open the clean solar-panel demo shipment and show its filled `Bukti Pilot` block with a large overlay: `SYNTHETIC DEMO FIXTURE — NOT TRACTION · PPJK Contoh (demo) / Estimasi demo`. Finally, go to the dashboard and click `Export Metrik Pilot (CSV)` / `Export Pilot Metrics (CSV)`; open the downloaded `boxbridge-pilot-metrics.csv` in a text editor and highlight the header, the `PPJK Contoh (demo)` row, and the `Estimasi demo` baseline source.  
**On-screen caption:** `Demo fixture only · real pilot values must be measured`  
**EN voiceover:** For real pilots, this form records partner, manual versus Boxbridge minutes, baseline source, willingness to pay, and status. Values on the clean demo shipment are a labelled synthetic fixture, not traction. Export Pilot Metrics downloads one CSV row per shipment: the evidence pack for a real pilot.  
**中文字幕:** 真实试点时，此表单记录合作方、人工与 Boxbridge 审核分钟数、基线来源、付费意愿和状态。清洁演示货运上的数值是明确标注的合成占位数据，不是业绩。“导出试点指标（CSV）”会导出每票一行的 CSV，作为真实试点的证据包。

### 2:48–2:55 · Closing card

**Screen action:** Back to the dashboard. Slate over the real UI (no fake dashboard): `Working local MVP · 0 paying customers · 0 completed pilots · 12 HS rules unverified examples`.  
**On-screen caption:** `Next: 2–3 real pilot shipments with a broker partner`  
**EN voiceover:** That is the working local MVP as of December twenty-seventh: zero customers, zero completed pilots, twelve unverified example rules. Next: two to three real pilot shipments with a broker partner.  
**中文字幕:** 这是截至 12 月 27 日的本地可运行原型：0 个付费客户、0 次完成试点、12 条未验证示例规则。下一步是与报关行合作完成 2–3 票真实试点货运。

---

## Assets available in `docs/submission/assets/`

All eight screenshots exist and were captured from the local MVP with the synthetic demo seed. Use them as B-roll, thumbnails or fallback stills only; label every one as synthetic demo data.

| Asset | What it shows | Use in video |
|---|---|---|
| `docs/submission/assets/01-dashboard.png` | Control tower with KPIs and two demo shipments | Thumbnail / Shot 2 reference |
| `docs/submission/assets/02-shipment-clean.png` | Clean demo shipment, 7/7 documents, 0 findings | Optional cutaway for contrast; never label it as the OCR shipment |
| `docs/submission/assets/03-shipment-ocr-findings.png` | Cosmetics OCR shipment, 1,800 vs 2,000, 5 missing docs, 2 findings | Shot 5 fallback / thumbnail |
| `docs/submission/assets/04-factory-upload.png` | Factory magic-link page, no login | Shot 4 style reference; it shows the clean 7/7 demo shipment, not the 2/7 OCR shipment. Record the live `2/7` upload page for continuity |
| `docs/submission/assets/05-broker-review.png` | Broker/PPJK review page with 7 findings, 0 reviewed | Shot 6 fallback / thumbnail |
| `docs/submission/assets/06-audit-report.png` | Printable report for the clean demo shipment; pilot row is demo placeholder | Report layout reference; the live Shot 7 report for the OCR shipment will show its own 2 findings and 5 missing docs |
| `docs/submission/assets/07-new-precheck.png` | New shipment form with HS code rule preview (shown with HS 1904.10.00) | Shot 3 layout reference; record live HS `3304.99.00` |
| `docs/submission/assets/08-trilingual-zh.png` | Dashboard in Simplified Chinese | Shot 8 reference / fallback |

---

## Edit and honesty checklist

- Keep the lower-third `LOCAL MVP · SYNTHETIC DEMO DATA · 0 CUSTOMERS / 0 COMPLETED PILOTS` visible throughout.
- Every number spoken or shown must be synthetic demo data or a planning assumption: 29%, 2,000 pcs, 1,800 pcs, $9,000, 5 missing documents, 7 review findings. Do not add market size, accuracy percentages, customer names or revenue.
- Never call the demo `PPJK Contoh (demo)` a partner, LOI or pilot. Never call the clean demo 7/7 shipment a real customer shipment.
- Do not show a fake PDF generator, fake browser, fake terminal or photoshopped UI. If a live action fails, cut the shot and use the real screenshot with the synthetic-data label.
- Blur or avoid browser download paths, OS notifications, personal email addresses and the local URL history. Capability tokens are local demo tokens; do not reuse them in any hosted environment.
- Optional ZH subtitles are provided per shot. Timing: 175 seconds total. If voiceover runs long, shorten Shot 3 and Shot 9 first; keep the honest-status lines in Shots 5, 7 and 10.
