import io
import tempfile
import unittest
from pathlib import Path

from app import create_app, load_pins


class PhotoboothAppTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        base = Path(self.temp_dir.name)
        self.app = create_app(
            {
                "TESTING": True,
                "SECRET_KEY": "test",
                "CAPTURE_DIR": base / "captures",
                "EXPORT_DIR": base / "exports" / "drive",
                "PIN_STORE": base / "pins.json",
            }
        )
        self.client = self.app.test_client()

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_welcome_route(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Welcome", response.data)

    def test_start_upload_generates_pin_and_redirects(self):
        response = self.client.post(
            "/start",
            data={"photo": (io.BytesIO(b"fake-image"), "test.jpg")},
            content_type="multipart/form-data",
        )
        self.assertEqual(response.status_code, 302)
        self.assertIn("/pin/", response.headers["Location"])

        pins = load_pins(self.app.config["PIN_STORE"])
        self.assertEqual(len(pins), 1)

    def test_pin_route_rejects_unknown_file(self):
        response = self.client.get("/pin/missing.jpg")
        self.assertEqual(response.status_code, 404)


if __name__ == "__main__":
    unittest.main()
