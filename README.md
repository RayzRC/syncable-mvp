# SyncAble MVP
**Live demo:** https://rexiles.pythonanywhere.com/

A mobile-first booking calendar built for small independent homestays in Sabah.

## Stack Choice

**Python + Flask + SQLite + Server-Rendered HTML/CSS/Vanilla JS**

Why this stack for an MVP:
- **Zero build step & instant local run**: No Node bundler, TypeScript compile step, or external database server required. Python's built-in `sqlite3` auto-creates and seeds **Demo Homestay** and **Rumah Tamu Kampung** on first run.
- **Simple & maintainable**: One small Flask app (`app.py`), one database/validation module (`db.py`), clean Jinja2 templates, and mobile-first CSS.
- **Free public deployment**:
  - **PythonAnywhere (Recommended for zero-cost SQLite persistence)**: The free tier gives a public `https://<username>.pythonanywhere.com` link with persistent disk storage for the SQLite file and no credit card required.
  - **Render / Koyeb**: Also works on free web service tiers using `gunicorn app:app` (note: free ephemeral disks reset on redeploy unless connected to an external Postgres/Turso database later).

---

## Demo Host Logins

On first startup, the app seeds two demo homestays:

### 1. Demo Homestay (`Kundasang, Sabah`) — Multi-unit
- **3 units**: Kinabalu View Room (`Room`), Tanjung Garden Chalet (`Chalet`), Semporna Loft (`Room`)
- **6 confirmed bookings** across Agoda, Airbnb, WhatsApp, Walk-in, and Direct
- **1 pending booking request**
- **Host Email**: `host@demohomestay.my`
- **Password**: `sabah123`
- **Public Guest Page**: `https://rexiles.pythonanywhere.com/h/demo-homestay`

### 2. Rumah Tamu Kampung (`Kota Belud, Sabah`) — Single whole-house unit
- **1 unit**: Rumah Kampung (3 Bedrooms) (`Whole house`)
- **2 confirmed bookings**
- **Host Email**: `kampung@rumahtamu.my`
- **Password**: `kampung123`
- **Public Guest Page**: `https://rexiles.pythonanywhere.com/h/rumah-tamu-kampung`

---

## How to Run Locally

### Windows (PowerShell)

```powershell
cd C:\syncable-mvp
.\.venv\Scripts\python.exe app.py
```

If you are setting up the virtual environment from scratch:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

### macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Then open **http://127.0.0.1:5000** in your browser (or open from your phone on the same Wi-Fi using your computer's local IP on port `5000`).

---

## Run Tests

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

---

## Deploy for Free with a Public Link (PythonAnywhere)

1. Create a free account at [pythonanywhere.com](https://www.pythonanywhere.com/).
2. Upload or `git clone` this repository into `/home/<username>/syncable-mvp`.
3. Open a Bash console on PythonAnywhere and create a virtualenv:
   ```bash
   cd ~/syncable-mvp
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
4. In the **Web** tab, click **Add a new web app** -> **Manual configuration** -> choose Python 3.10+.
5. Set **Virtualenv** to `/home/<username>/syncable-mvp/.venv`.
6. Edit the **WSGI configuration file** to point to `app`:
   ```python
   import os
   import sys

   path = "/home/<username>/syncable-mvp"
   if path not in sys.path:
       sys.path.insert(0, path)

   os.environ["SECRET_KEY"] = "replace-with-a-random-secret-key"

   from app import app as application
   ```
7. Click **Reload** and visit `https://<username>.pythonanywhere.com`.

---

## Public Guest & Host Pages

Each homestay has a public guest booking page and private token-based status links (with an **EN / BM** language switch):
- **Demo Homestay guest link**: `https://rexiles.pythonanywhere.com/h/demo-homestay`
- **Rumah Tamu Kampung guest link**: `https://rexiles.pythonanywhere.com/h/rumah-tamu-kampung`
- **Private guest status link**: `https://rexiles.pythonanywhere.com/status/<private_token>` (shown automatically after a guest submits a request, and shareable by the host via WhatsApp)
- **Host units page**: `https://rexiles.pythonanywhere.com/units` (add, edit, and delete units: Whole house / Room / Chalet)
- **Host settings page**: `https://rexiles.pythonanywhere.com/settings` (edit WhatsApp number, deposit details, and house rules)

---

## Project Roadmap

- **Stage 1 (Done)**: Host login, one unified mobile-first calendar for all units, manual booking with source label & date/overlap validation, and demo homestay seed data.
- **Stage 2 (Done)**: Public guest page per homestay showing free dates and sending `pending` booking requests, host Confirm/Decline controls with overlap blocking, and host-only guest phone visibility.
- **Stage 3 (Done)**: Earliest-first pending queue with `Requested on` timestamps and overlap notes, Malaysian phone validation (client + server), duplicate pending request protection, private guest status page (`/status/<token>`), editable deposit details & house rules (`/settings`), deposit paid/unpaid toggle, two-way WhatsApp buttons, and BM / English switch on guest pages.
- **Stage 4 (Done)**: Unified "Unit" terminology (Whole house / Room / Chalet), Host "My Units" management page (`/units`), automatic unit-picker skip on single-unit guest pages, second demo homestay (`Rumah Tamu Kampung`), and refreshed green card UI.
