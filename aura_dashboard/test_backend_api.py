import json
import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from backend_api import (
    BackendApiError,
    create_invitation,
    list_trusted_contacts,
    send_test_notification,
)


class FakeResponse:
    def __init__(self, payload):
        self.body = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return self.body


class BackendApiTests(unittest.TestCase):
    def test_list_contacts_uses_bearer_and_device_scope(self):
        with patch("backend_api.urlopen", return_value=FakeResponse({"items": []})) as open_url:
            self.assertEqual(list_trusted_contacts("https://api.example.com", "aura-001", "secret"), [])

        request = open_url.call_args.args[0]
        self.assertEqual(request.full_url, "https://api.example.com/v1/trusted-contacts?device_id=aura-001")
        self.assertEqual(request.get_header("Authorization"), "Bearer secret")

    def test_invitation_posts_device_and_contact_details(self):
        with patch("backend_api.urlopen", return_value=FakeResponse({"invitation_url": "https://t.me/example"})) as open_url:
            result = create_invitation(
                "https://api.example.com", "aura-001", "secret", "Rani", "Ayu", "081234"
            )

        self.assertEqual(result["invitation_url"], "https://t.me/example")
        request = open_url.call_args.args[0]
        self.assertEqual(request.method, "POST")
        self.assertEqual(json.loads(request.data), {
            "device_id": "aura-001",
            "display_name": "Rani",
            "inviter_name": "Ayu",
            "phone": "081234",
        })

    def test_test_notification_requires_valid_config_and_sends_confirmation(self):
        with patch("backend_api.urlopen", return_value=FakeResponse({"state": "queued"})) as open_url:
            send_test_notification("https://api.example.com", "aura-001", "secret", "contact-1")

        payload = json.loads(open_url.call_args.args[0].data)
        self.assertTrue(payload["confirmed"])
        self.assertRegex(payload["idempotency_key"], r"^[A-Za-z0-9_-]{8,64}$")
        with self.assertRaises(BackendApiError):
            list_trusted_contacts("http://api.example.com", "aura-001", "secret")
        with self.assertRaises(BackendApiError):
            list_trusted_contacts("https://api.example.com", "../other", "secret")
        with self.assertRaises(BackendApiError):
            list_trusted_contacts("https://[invalid", "aura-001", "secret")

    def test_dashboard_requires_explicit_consent_for_test_notification(self):
        contacts = {"items": [{"id": "contact-1", "display_name": "Rani", "status": "verified"}]}
        responses = [
            FakeResponse(contacts),
            FakeResponse({"state": "queued"}),
            FakeResponse(contacts),
        ]
        with patch("backend_api.urlopen", side_effect=responses) as open_url:
            app = AppTest.from_file(str(Path(__file__).resolve().with_name("app.py"))).run(timeout=30)
            next(button for button in app.button if button.label == "Pengaturan").click().run(timeout=30)
            for widget in app.text_input:
                if widget.key == "backend_url":
                    widget.set_value("https://api.example.com")
                elif widget.key == "backend_device_id":
                    widget.set_value("aura-001")
                elif widget.key == "backend_token":
                    widget.set_value("test-token")
            next(button for button in app.button if button.label == "Hubungkan dan muat kontak").click().run(timeout=30)
            self.assertFalse(app.exception)
            self.assertEqual(open_url.call_count, 1)
            test_button = next(button for button in app.button if button.label == "Kirim notifikasi uji")
            self.assertTrue(test_button.disabled)

            next(widget for widget in app.checkbox if "pesan uji" in widget.label).set_value(True).run(timeout=30)
            next(button for button in app.button if button.label == "Kirim notifikasi uji").click().run(timeout=30)

        self.assertEqual(open_url.call_count, 3)
        request = open_url.call_args_list[1].args[0]
        self.assertTrue(json.loads(request.data)["confirmed"])
        self.assertFalse(next(widget for widget in app.checkbox if "pesan uji" in widget.label).value)


if __name__ == "__main__":
    unittest.main()
