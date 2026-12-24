"""Client for the shared AURA-Sense FastAPI trusted-contact endpoints."""

import json
import re
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import Request, urlopen
from uuid import uuid4


DEVICE_ID_PATTERN = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.-]{0,95}$")
LOCAL_HTTP_HOSTS = {"localhost", "127.0.0.1", "10.0.2.2"}


class BackendApiError(Exception):
    """An actionable error communicating with the configured backend."""


def _validate_config(base_url, device_id, token):
    try:
        parsed = urlsplit(base_url.strip())
        port = parsed.port
    except ValueError as exc:
        raise BackendApiError("URL backend tidak valid.") from exc
    if (parsed.scheme not in {"http", "https"} or not parsed.hostname
            or parsed.username or parsed.password or parsed.query or parsed.fragment
            or parsed.path not in {"", "/"} or (port is not None and not 1 <= port <= 65535)):
        raise BackendApiError("URL backend harus berupa origin HTTP(S), tanpa path, query, atau kredensial.")
    if parsed.scheme == "http" and parsed.hostname not in LOCAL_HTTP_HOSTS:
        raise BackendApiError("Gunakan HTTPS; HTTP hanya diizinkan untuk localhost atau emulator Android.")
    if not DEVICE_ID_PATTERN.fullmatch(device_id.strip()):
        raise BackendApiError("ID perangkat harus 1–96 karakter: huruf, angka, titik, garis bawah, atau tanda hubung.")
    if not token.strip():
        raise BackendApiError("Token akses belum diisi.")
    return parsed, device_id.strip(), token.strip()


def _request(base_url, device_id, token, method, path, payload=None, query=None):
    parsed, device_id, token = _validate_config(base_url, device_id, token)
    params = {"device_id": device_id}
    if query:
        params.update(query)
    url = f"{parsed.scheme}://{parsed.netloc}/v1/{path.lstrip('/')}"
    if method in {"GET", "DELETE"}:
        url = f"{url}?{urlencode(params)}"
    else:
        if payload is None:
            payload = {}
        payload = {"device_id": device_id, **payload}
    data = None if method in {"GET", "DELETE"} else json.dumps(payload).encode("utf-8")
    request = Request(url, data=data, method=method, headers={
        "Authorization": f"Bearer {token}",
        "Accept": "application/json",
        **({"Content-Type": "application/json"} if data is not None else {}),
    })
    try:
        with urlopen(request, timeout=10) as response:
            body = response.read()
    except HTTPError as exc:
        if exc.code in {401, 403}:
            message = "Token akses atau izin perangkat ditolak"
        elif exc.code == 404:
            message = "Route Trusted Contacts tidak tersedia pada backend"
        else:
            message = "Backend menolak permintaan"
        raise BackendApiError(f"{message} (HTTP {exc.code}).") from exc
    except (URLError, TimeoutError, OSError, HTTPException) as exc:
        raise BackendApiError("Tidak dapat menghubungi backend. Periksa URL dan koneksi jaringan.") from exc

    if not body:
        return {}
    try:
        result = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise BackendApiError("Backend mengembalikan respons yang bukan JSON valid.") from exc
    if not isinstance(result, (dict, list)):
        raise BackendApiError("Bentuk respons backend tidak didukung.")
    return result


def list_trusted_contacts(base_url, device_id, token):
    result = _request(base_url, device_id, token, "GET", "trusted-contacts")
    if isinstance(result, list):
        return result
    items = result.get("items")
    if not isinstance(items, list):
        raise BackendApiError("Respons daftar kontak tidak berisi array `items`.")
    return items


def create_invitation(base_url, device_id, token, display_name, inviter_name, phone=None):
    payload = {"display_name": display_name.strip(), "inviter_name": inviter_name.strip()}
    if phone and phone.strip():
        payload["phone"] = phone.strip()
    return _request(base_url, device_id, token, "POST", "trusted-contacts/invitations", payload)


def resend_invitation(base_url, device_id, token, contact_id):
    return _request(base_url, device_id, token, "POST",
                    f"trusted-contacts/{quote(str(contact_id), safe='')}/invitation")


def send_test_notification(base_url, device_id, token, contact_id):
    payload = {"confirmed": True, "idempotency_key": str(uuid4())}
    return _request(base_url, device_id, token, "POST",
                    f"trusted-contacts/{quote(str(contact_id), safe='')}/test", payload)


def revoke_contact(base_url, device_id, token, contact_id):
    return _request(base_url, device_id, token, "DELETE",
                    f"trusted-contacts/{quote(str(contact_id), safe='')}")
