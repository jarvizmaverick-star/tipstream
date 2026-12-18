# TipStream — PRD

## Original problem statement
Indonesian livestream tipping app (my own version of Sociabuzz). Theme: minimalist, black & white, edgy, gradient, soft yet calming, clean, modern, simple. Two sections: a public tipping page (reachable only by link or QR) and an admin panel locked with a code. Livestream overlays: tip alert, milestones and goals, top 10, QR code. Payment by QRIS using my own QRIS, with a manual verification box so I can check bank activity in real time before the alert goes to the overlay. Overlays customizable in design, amounts and text. "Milky bold, clean" sound effects on toggles.

## User choices
- Audience can only reach the tip page. Overlays are managed in the admin panel and must work in **TikTok Live Studio** (link source).
- QRIS is set by uploading an image.
- 6-digit PIN, default 123456, can be changed.
- Tip Alert and Goal first. Top 10 and QR overlay come later.
- Custom synthesized sounds bundled in the app. Animations at normal 1x speed.

## Architecture
- **Backend:** FastAPI + MongoDB in `server.py`. QRIS handling in `qris.py`: opencv decode, EMVCo validation and CRC, static-to-dynamic conversion with tag 54. HTML pages in `pages.py`: `/api/tip`, `/api/overlay/alert`, `/api/overlay/goal`.
- **Auth:** bcrypt PIN with a 7-day JWT. Lockout for 60s after 5 wrong attempts.
- **Tip lifecycle:** `waiting` → `pending` (viewer claims "Saya sudah bayar") → `approved` / `rejected`. The total is the amount plus a unique code (1–299) to make matching bank activity easier.
- **Overlays:** they poll every 2–3s using an overlay key in the URL, and play a Web Audio synthesized chime.
- **Admin app:** Expo app with a PIN lock screen (`/lock`) and 3 tabs: Verifikasi, Overlay, Pengaturan.

## Implemented (2026-11-28)
- PIN lock with keypad, shake on error and sounds.
- Kotak Verifikasi:
  - realtime polling, stats and filter chips;
  - detail sheet with approve, and reject with a confirm step;
  - sound plus toast when a new tip arrives.
- Overlay editor:
  - Alert and Goal live preview;
  - template text, minimum amount, duration, animation, colors, corner radius, toggles;
  - copy URL, test alert, reset goal.
- Settings: QR of the tip link, copy and share, QRIS upload with validation, profile and presets, change PIN, rotate overlay key, logout.
- Public tip page: presets or custom amount, message, dynamic QRIS with a 15-minute countdown, waiting state, then a result screen.

## Implemented (2026-11-29)
- **QR Overlay** (`/api/overlay/qr?key=`): a permanent QR of the tip page for the live screen.
  - Customizable title, subtitle, show-link toggle, floating animation, size (100–600px), gradient, QR colors and corner radius.
  - Shown as a third "QR Code" tab in the Overlay editor, with a live preview.
- **Goal Milestones**: up to 8 milestones (amount and label), shown as markers and labels on the goal bar.
  - When a milestone or the goal is reached: confetti, a "MILESTONE TERCAPAI" / "GOAL TERCAPAI" banner, a glow and a chime, all of which can be turned off.
  - A "Tes Perayaan Milestone" button triggers the celebration on demand.

## Implemented (2026-11-29, custom message)
- New settings card "Pesan kustom" in the admin app:
  - turn the message field on or off;
  - label, placeholder, maximum length (20–300), minimum tip amount to send a message;
  - blocked words, censored as whole words in both the message and the name.
- Tip page: character counter, a hint when the amount is too low for a message, and a live preview of how the alert will look on stream.
- After the payment is verified and approved, the message shows together with the tip alert on the overlay. It no longer appears twice when the template already includes {message}.

## Bug fix (2026-11-29): QRIS image upload
- Uploading the user's real QRIS image failed. The old reader (OpenCV only) could not open iPhone HEIC photos and missed inverted, transparent or hard-to-read QR codes.
- The new reader uses zxing-cpp plus Pillow (with HEIC support and EXIF rotation). It tries several sizes and contrast/invert variants, with OpenCV as a fallback. It also puts transparent images on a white background and runs off the main request handler.
- Uploads: 15 MB limit, a clear 400 error for empty files, and failure reasons written to the log.
- The app now opens a "Tempel kode QRIS manual" field when an upload fails, and asks the image picker for JPEG-compatible files.

## Implemented (2026-11-29, iteration 6)
- **Color wheel** on every overlay color field (reanimated-color-picker wheel + brightness slider), next to the quick swatches.
- **Overlay position:** a 3x3 alignment grid for Alert, Goal and QR. It is applied on the overlay pages and in the app preview. Defaults: alert centre, goal top centre, QR bottom right.
- **Reset Goal** button in the Milestone card. Both reset buttons need a second tap within 4 seconds to confirm.
- **New Riwayat (history) tab:** transactions grouped by month (Jakarta time) in month columns, with total, count, average, top supporter, and Berhasil/Ditolak filters.
- The tip page runs on the server on its own, so tips arrive even when the creator is offline or the app is closed. It needs Publish for 24/7 availability.

## Implemented (2026-11-29, unique code)
- The unique code now follows the order of tips: 1, 2, … 50, then starts again at 1.
- It uses an atomic Mongo counter (`counters.unique_code`), so codes don't clash when many tips come in at once, and the sequence continues after a restart.

## Implemented (2026-11-29, alert media)
- **Custom alert image:** upload a GIF, PNG, JPG or WEBP (max 10 MB) to Emergent Object Storage. It shows above the alert box and its size can be set from 60 to 600 px.
- **Alert sound:** pick one of 7 built-in sounds (Milky, Bubble, Chime, Koin, Sparkle, Soft Bell, Pop) or upload your own MP3, WAV, OGG or M4A (max 5 MB). Each can be played from the app, and volume is adjustable.
- **Media files:** the server checks the actual file contents and rejects other types. Files are public at `/api/media/{id}`, kept in a memory cache, and removed by soft delete.

## Implemented (2026-11-29, alert background)
- Tip alert box can be set "Dengan background" (gradient) or "Tanpa background".
- Without a background, the box is transparent with no border or shadow, and the text gets a soft shadow so it stays readable on stream.

## Bug fix (2026-11-29): uploads from the phone
- **Root cause:** uploads made on the phone reached the server as about 14 bytes, because the old FormData plus re-wrapped Blob path corrupted the file. This hit alert media, sound files and the QRIS image.
- **Upload fix:** `src/utils/upload.ts` now builds the multipart body byte by byte on the phone, reading the file with expo-file-system `File.bytes()`, and sends it with expo/fetch.
- **Other fixes:**
  - iPhone HEIC photos are converted to JPEG on the server.
  - Deleting an image or sound now needs two taps; before, one tap on an image tile could delete it.

## Implemented (2026-11-29, payment robustness)
- **Payment window:** now 60 minutes. Once the countdown ends, the "Saya sudah bayar" button stays enabled and an expired message is shown instead.
- **Backend:** a waiting tip can move to pending however old it is, and stale ones are left for the admin to reject.
- **Paid confirmation:**
  - The request times out after 15 seconds.
  - On a network error or timeout, an inline retry message appears with no alert popup, and the button comes back as "Coba lagi".
  - Extra clicks while a request is running are ignored, and repeating the request on the server is safe.
- **Admin:** new "Belum klaim" filter in the inbox. "Pindah ke Verifikasi" moves a waiting tip to pending through `POST /api/admin/tips/{id}/move-to-pending`, and the reject button needs two taps.

## Implemented (2026-11-29, delete history)
- **Hapus** button in the Riwayat tip sheet: two taps to confirm, then a hard delete through `DELETE /api/admin/tips/{id}`. Totals, goal and stats recalculate.
- The tip sheet now shows date and time in WIB.
- The user asked to delete 3 production entries (Budi, test_viewer, mape). These must be deleted by the user in the published app after redeploying, since there is no access to production data.

## Implemented (2026-11-29, idle animation)
- Tip alert "Animasi saat tampil (idle)": Diam, Melayang, Denyut, Mantul, Getar, Goyang, Ayun, Bersinar.
- The idle animation starts after the entrance animation and loops until the alert hides. It is shown both on the overlay and in the app preview.

## Implemented (2026-11-29, always-on tip page)
- Confirmed the production tip page (https://tipstream-1.emergent.host/api/tip) is served by the K8s backend and doesn't depend on the app, Expo Go or the preview.
- New `GET /api/admin/links`: tip and overlay links are built from the host that serves them.
- Settings shows a status pill: green "Aktif 24/7" in production, a warning on preview links.
- Overlay URLs are no longer cut off.

## Implemented (2026-11-29, Konten)
- **Admin CRUD:** contents have a thumbnail (stored in object storage), title, caption, description, price, Drive link (admin only) and an active flag. Managed at /content and /content/edit.
- **Public page /api/konten:** list and detail, buyer enters name and Google email, then pays with the same QRIS flow as tips (sequential unique code, 60-minute window, retry-safe "Saya sudah bayar").
- Purchases are stored as tips with `kind='content'` and land in Kotak Verifikasi, which shows the content title and the buyer's email with copy and "Buka Drive" buttons.
- After approval the buyer sees "Pembayaran berhasil, kamu akan diundang ke Google Drive lewat email".
- Content purchases are excluded from overlay alerts and the goal; tip features are unchanged.

## Backlog
- P1: Top 10 supporter overlay.
- P1: Tip history export, and auto-expire waiting tips.
- P2: Custom sound upload, media/TTS alerts, rate limiting on public tip creation.

## Tip page → Konten window (Dec 2026)
- /api/tip shows 'Konten Berbayar' card (up to 4 items, link per item to /api/konten?c=<id>, 'Lihat semua', 'Buka Toko Konten') + shortcut chip under header; hidden when no active content.
- /api/konten supports ?c=<id> deep link and has '← Kirim tip' link.
