# AI Photobooth (Flask)

Simple Flask-based AI photobooth flow for Raspberry Pi or Windows:

- Welcome page: `/`
- Start/upload page: `/start`
- PIN page: `/pin/<filename>`
- Export route: `/export/drive/?filename=<filename>`

## Quick start

1. Install Python 3.10+
2. Create and activate a virtual env
3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
4. Run:
   ```bash
   python app.py
   ```
5. Open http://localhost:5000

## Google Drive export (optional)

If Google Drive env vars are not configured, export is saved locally in `exports/drive/`.

Set these for live upload:

- `GOOGLE_APPLICATION_CREDENTIALS` (OAuth client JSON path)
- `GOOGLE_DRIVE_FOLDER_ID`
