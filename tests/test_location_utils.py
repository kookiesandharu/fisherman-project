from utils import format_location_details, resolve_location_from_ip


def test_format_location_details_builds_composite_label() -> None:
    details = format_location_details(
        {
            "city": "Chennai",
            "district": "Chennai District",
            "state": "Tamil Nadu",
            "country": "India",
        }
    )

    assert details["city"] == "Chennai"
    assert details["district"] == "Chennai District"
    assert details["state"] == "Tamil Nadu"
    assert details["country"] == "India"
    assert details["display_name"] == "Chennai, Chennai District, Tamil Nadu, India"


def test_resolve_location_from_ip_uses_api_payload(monkeypatch) -> None:
    class DummyResponse:
        def __init__(self, payload, status_code=200):
            self._payload = payload
            self.status_code = status_code

        def raise_for_status(self):
            if self.status_code >= 400:
                raise requests.HTTPError("boom")

        def json(self):
            return self._payload

    def fake_get(url, params=None, timeout=10):
        return DummyResponse({"latitude": 12.97, "longitude": 77.59, "city": "Bengaluru", "region": "Karnataka", "country_name": "India"})

    monkeypatch.setattr("utils.requests.get", fake_get)

    location = resolve_location_from_ip()

    assert location["latitude"] == 12.97
    assert location["longitude"] == 77.59
    assert location["city"] == "Bengaluru"
