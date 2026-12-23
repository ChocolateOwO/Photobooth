# Changelog

## 2026-12-18 · Claude

- Fixed "The camera could not be started" after the countdown on the Hub-camera booth (every frame, not one): the booth server asked the Hub for its camera list again every few seconds and a photo that arrived during that slow answer waited past the 8 s limit. The list is now renewed in the background and an open camera stream is used without it. A full photo that hangs is dropped after 5 s and asked for again (up to 3 tries), and a photo that still does not come says "The camera is slow to answer. Try again." instead of a start-up error.

## 2026-12-15 · Antigravity

- A TV or phone booth no longer says "The camera was disconnected" after "Please wait" while the camera is fine: pictures may pause up to 20 s (was 3.5 s) while the booth PC saves a photo, and a photo that arrives counts as proof the camera is alive.
- The booth camera on a TV or phone no longer says "No camera is connected" at random: the booth waits up to 10 s for the first picture (was 5), keeps the camera open 2 minutes after the last picture (was 20 s), tries once more before giving up, and keeps the last good Hub camera list when the Hub is slow for a moment.

- Share the active booth palette with the MICE activity toolbar in embedded mode.
- Bring back two Photobooth features that Photobooth-APOE lacks: the opt-in sideways camera turn (`?cameraTurn=90|180|270`) and the unit tests for the Hub cameras.
- Improve the Photobooth title contrast and keep the start screen within the viewport on portrait and landscape displays.

## 2026-12-06 · Claude

- Event Profiles choose how retakes are counted: per photo (each photo may be taken again that many times, as before) or for the whole visit (the photos share that many retakes; retaking every photo together counts once). Guests see how many are left either way. Existing events keep counting per photo (migration 0020).

## 2026-12-05 · Claude (logo area)

- The start page shows the client's logo ("a Place on earth .") when the event has no logo of its own, instead of the plain camera mark. An event can still upload its own logo.
- Every booth screen from choosing a frame on shows the client's mark in the band at the bottom (the space under the raised controls); the start page has its large logo instead. Each Event Profile chooses words (a wordmark, "a Place on earth ." by default), its own logo picture (fitted automatically, never cropped) or nothing, and the height as 4–16% of the screen (migration 0019).
- The studio's own name ("APOE PHOTOBOOTH" until changed) is set in Admin → System and shown on the start page, the Admin sign-in and the Admin header. It is kept in `app_meta`, so no migration.
- Logo pictures have no size limit (was 5 MB and 4096 px); they are fitted automatically. Only a picture with too many pixels to open in memory is refused, with a message. Admin picture and frame uploads are no longer stopped by the general 15 MB request cap (their routes check their own limits).

## 2026-12-05 · Claude (decorate layout)

- The decorate page places the photos beside the tools or above them. A landscape frame (wider than tall) always has the tools below it; a tall frame goes wherever it shows larger, so a strip sits on the left with the tools on its right, even on a 4K portrait TV. Each photo is drawn at its own shape, so the marked photo's outline is the photo itself.
- Beside the photos the tools take the width the photos leave (at least 160 px, at most 45 %): 2 to 4 stickers a row, and filters with room for their names (2 or more a row), scrolled for more.

## 2026-12-05 · Claude

- New Event Profiles start with the guest pressing Start for the first photo only (the others start by themselves) and 2 retakes per photo (changeable in Admin, 1–10). Existing profiles keep their settings.
- Event Profiles can ask guests to press Start for the first photo only; the other photos then start by themselves. When a photo is taken again, its Start button names that photo.
- Event Profiles choose how each photo starts (by itself, or the guest presses Start), the decorating time (default 300 s, 5 minutes, shown to guests and finishing by itself), retakes allowed per photo, and which frames the event shows (others stay in the library for other events).
- The review no longer lists one retake button per photo: guests tap a photo, then retake it, and see how many retakes are left.
- The camera preview has the shape of the frame's photo area, so what guests see is what the photo shows.
- One steady light around the preview from the first photo until the last, instead of a white flash for each photo.
- Done on the QR page asks "Have you got your photos?" before leaving.
- The decorate page has smaller tools and a larger photo on a tall kiosk, and shows progress messages while the photos are made; photos are decoded at their slot size, so they are made faster.
- Built-in frames can be renamed and replaced (not deleted). A frame of any size can be uploaded: its transparent holes become a new photo size.
- Christmas frames are event frames, no longer built-in; "(New)" is removed from their names and the seven original Christmas frames are deleted (migration 0018).
- Fixed the booth screen height so the frame picker is visible again.
- A paired booth or TV browser stays paired after the studio restarts (only hashes are kept, in `config/runtime/paired-devices.json`; delete it to unpair every browser).
- Frame and picture uploads in Admin are no longer stopped by the general 15 MB request cap, so a frame up to 25 MB uploads (their routes check their own limits).
- GitHub Actions CI (`.github/workflows/ci.yml`): `quick-qc` on every pull request in a few minutes (ruff, mypy, import rules, backend unit tests, OpenAPI and generated types, frontend types, eslint, vitest and build); `full` runs every backend test on Windows on a push to main or by hand.
- Tests check every packaged photo size (spec, blank, guide and sample photos), so a size added later is tested without editing the tests.

## 2026-12-05 · Codex

- Identify Photobooth on the participant start screen with a high-contrast heading.

- Use device-neutral camera and pairing labels for phones, tablets, computers and TVs.

## 2026-12-05 · Codex

- Production builds use the Main pairing identity by default. Admin recovers a stale pairing through MICE Hub. Renamed the isolated development instance to Sandbox.

- Keep saving a photo through a preview interruption and retry short camera interruptions at capture.

- Moved the camera, photo resolution and TV connection controls into a dedicated Admin page.

- Moved camera, photo resolution, and guest TV settings to their own Admin page.

- The Guest start page extends the event background behind its reserved back-button row.
- Admin can choose 1080p, 2K (2048 px), 1440p or 4K capture output for Photobooth APOE.

## 2026-12-04 · Codex

- Added 13 Christmas frames, including six Anniversary layouts. The seven original Christmas frames are hidden from the participant picker and retained for past sessions. Existing events can enable the new layouts under Photo sizes.

- Guest screens on MICE open directly over the LAN and keep their session when returning.
- Camera previews resize locally while a shot uses the full Hub frame before the layout crop.

- A bookmarked Admin page on a MICE installation can pair through the Hub automatically. APOE and the original booth keep independent browser cookies.

- Removed the environment badge from all booth screens.

- MICE-managed booths use the Hub's camera when no camera is selected in the booth. The Hub's mount setting applies to the preview and the saved photo.
- Manual Button and Text colours keep the chosen shade. Set a text outline and set the countdown number and its outline separately in each event profile.

- Added Google Drive setup under Admin → System. Choose or paste a Desktop OAuth JSON file, connect, change accounts, or disconnect.
- Assign a Drive folder per event. Connected guest sessions receive a Drive QR when upload succeeds. Admin test sessions and failed Drive uploads use local delivery.
- OAuth files stay in the booth's local configuration folder.

- Match navigation colors to the active event throughout the Guest booth.
