import base64

from email_triage.gmail_client import _decode_base64url, _extract_body, _html_to_text


def _encode(text: str) -> str:
    return base64.urlsafe_b64encode(text.encode("utf-8")).decode("ascii").rstrip("=")


def test_decode_base64url_without_padding() -> None:
    assert _decode_base64url(_encode("Czesc, test!")) == "Czesc, test!"


def test_html_to_text_strips_scripts_and_styles() -> None:
    html = (
        "<html><head><style>body { color: red; }</style></head>"
        "<body><h1>Temat</h1><script>alert(1)</script><p>Tresc maila</p></body></html>"
    )
    text = _html_to_text(html)
    assert "Temat" in text
    assert "Tresc maila" in text
    assert "alert" not in text
    assert "color: red" not in text


def test_extract_body_prefers_plain_text_over_html() -> None:
    payload = {
        "mimeType": "multipart/alternative",
        "parts": [
            {"mimeType": "text/plain", "body": {"data": _encode("Plain body")}},
            {"mimeType": "text/html", "body": {"data": _encode("<p>HTML body</p>")}},
        ],
    }
    assert _extract_body(payload) == "Plain body"


def test_extract_body_falls_back_to_html() -> None:
    payload = {
        "mimeType": "multipart/alternative",
        "parts": [
            {"mimeType": "text/html", "body": {"data": _encode("<div><b>Hello</b> world</div>")}},
        ],
    }
    assert _extract_body(payload) == "Hello\nworld"
