import json
import os
import random
import shutil
import uuid
from datetime import UTC, datetime
from pathlib import Path

from flask import (
    Flask,
    abort,
    flash,
    redirect,
    render_template,
    request,
    send_from_directory,
    url_for,
)
from werkzeug.utils import safe_join, secure_filename

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_mapping(
        SECRET_KEY=os.getenv("FLASK_SECRET_KEY", "change-me"),
        CAPTURE_DIR=Path(app.root_path) / "captures",
        EXPORT_DIR=Path(app.root_path) / "exports" / "drive",
        PIN_STORE=Path(app.root_path) / "pins.json",
        MAX_CONTENT_LENGTH=10 * 1024 * 1024,
    )

    if test_config:
        app.config.update(test_config)

    Path(app.config["CAPTURE_DIR"]).mkdir(parents=True, exist_ok=True)
    Path(app.config["EXPORT_DIR"]).mkdir(parents=True, exist_ok=True)

    @app.route("/")
    def welcome():
        return render_template("welcome.html")

    @app.route("/start", methods=["GET", "POST"])
    def start():
        if request.method == "POST":
            uploaded = request.files.get("photo")
            if not uploaded or not uploaded.filename:
                flash("Please select a photo first.", "error")
                return redirect(url_for("start"))

            filename = secure_filename(uploaded.filename)
            if not allowed_file(filename):
                flash("Unsupported file type. Use png/jpg/jpeg/webp.", "error")
                return redirect(url_for("start"))

            final_name = f"{datetime.now(UTC).strftime('%Y%m%d%H%M%S')}_{uuid.uuid4().hex[:8]}.{filename.rsplit('.', 1)[1].lower()}"
            destination = Path(app.config["CAPTURE_DIR"]) / final_name
            uploaded.save(destination)

            pin = generate_pin()
            pins = load_pins(Path(app.config["PIN_STORE"]))
            pins[final_name] = pin
            save_pins(Path(app.config["PIN_STORE"]), pins)

            return redirect(url_for("pin_input", filename=final_name))

        return render_template("start.html")

    @app.route("/pin/<path:filename>", methods=["GET", "POST"])
    def pin_input(filename):
        safe_name = secure_filename(filename)
        if safe_name != filename:
            abort(404)

        capture_path = resolve_capture_path(Path(app.config["CAPTURE_DIR"]), safe_name)
        if not capture_path.exists():
            abort(404)

        pins = load_pins(Path(app.config["PIN_STORE"]))
        expected_pin = pins.get(safe_name)
        if not expected_pin:
            abort(404)

        if request.method == "POST":
            entered_pin = request.form.get("pin", "").strip()
            if entered_pin != expected_pin:
                flash("Incorrect PIN. Please try again.", "error")
                return redirect(url_for("pin_input", filename=safe_name))

            return redirect(url_for("export_drive", filename=safe_name))

        return render_template("pin.html", filename=safe_name, pin=expected_pin)

    @app.route("/export/drive/", methods=["GET"])
    def export_drive():
        filename = request.args.get("filename", "")
        safe_name = secure_filename(filename)
        if not safe_name:
            abort(400)

        capture_path = resolve_capture_path(Path(app.config["CAPTURE_DIR"]), safe_name)
        if not capture_path.exists():
            abort(404)

        uploaded, message = try_upload_to_google_drive(capture_path)
        if not uploaded:
            simulated_path = Path(app.config["EXPORT_DIR"]) / safe_name
            shutil.copy2(capture_path, simulated_path)
            message = f"{message} Saved local export to {simulated_path}."

        return render_template(
            "export_result.html",
            filename=safe_name,
            uploaded=uploaded,
            message=message,
        )

    @app.route("/captures/<path:filename>")
    def view_capture(filename):
        safe_name = secure_filename(filename)
        if safe_name != filename:
            abort(404)
        return send_from_directory(Path(app.config["CAPTURE_DIR"]), safe_name)

    return app


def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def resolve_capture_path(capture_dir: Path, filename: str) -> Path:
    joined = safe_join(str(capture_dir), filename)
    if not joined:
        abort(404)
    return Path(joined)


def generate_pin() -> str:
    return f"{random.randint(0, 9999):04d}"


def load_pins(pin_store: Path) -> dict:
    if not pin_store.exists():
        return {}
    with pin_store.open("r", encoding="utf-8") as f:
        return json.load(f)


def save_pins(pin_store: Path, pins: dict) -> None:
    with pin_store.open("w", encoding="utf-8") as f:
        json.dump(pins, f, indent=2)


def try_upload_to_google_drive(capture_path: Path):
    folder_id = os.getenv("GOOGLE_DRIVE_FOLDER_ID")
    credentials_path = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")

    if not folder_id or not credentials_path:
        return False, "Google Drive is not configured."

    try:
        from pydrive2.auth import GoogleAuth
        from pydrive2.drive import GoogleDrive

        gauth = GoogleAuth()
        gauth.settings["client_config_file"] = credentials_path
        gauth.CommandLineAuth()
        drive = GoogleDrive(gauth)

        file_metadata = {"title": capture_path.name, "parents": [{"id": folder_id}]}
        gfile = drive.CreateFile(file_metadata)
        gfile.SetContentFile(str(capture_path))
        gfile.Upload()
        return True, "Exported to Google Drive."
    except Exception as exc:  # pragma: no cover
        return False, f"Google Drive export failed ({exc})."


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")))
