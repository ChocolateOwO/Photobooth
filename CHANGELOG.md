# Changelog

- CI: quick-qc runs on every pull request and on main (backend lint, types, import rules, unit tests, OpenAPI contract; frontend typecheck, eslint, vitest, build).

## 2026-12-05 · Codex

- Use device-neutral camera and pairing labels for phones, tablets, computers and TVs.

## 2026-12-04 · Codex

- Guest screens on MICE open directly over the LAN and keep their session when returning.
- Camera previews resize locally while a shot uses the full Hub frame before the layout crop.

- A bookmarked Admin page on a MICE installation can pair through the Hub automatically.

- Removed the environment badge from all booth screens.

- MICE-managed booths use the Hub's camera when no camera is selected in the booth. The Hub's mount setting applies to the preview and the saved photo.
- Manual Button and Text colours keep the chosen shade. Set a text outline and set the countdown number and its outline separately in each event profile.

- Added Google Drive setup under Admin → System. Choose or paste a Desktop OAuth JSON file, connect, change accounts, or disconnect.
- Assign a Drive folder per event. Connected guest sessions receive a Drive QR when upload succeeds. Admin test sessions and failed Drive uploads use local delivery.
- OAuth files stay in the booth's local configuration folder.
