import requests

from utils import fetch_weather_data


def test_fetch_weather_data_falls_back_when_reverse_geocode_fails(monkeypatch) -> None:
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
        if "reverse" in url:
            raise requests.RequestException("reverse geocode unavailable")
        return DummyResponse(
            {
                "current": {
                    "temperature_2m": 24.1,
                    "relative_humidity_2m": 69,
                    "apparent_temperature": 25.0,
                    "precipitation_probability": 15,
                    "weather_code": 1,
                    "wind_speed_10m": 18.2,
                    "wind_direction_10m": 170,
                    "pressure_msl": 1012,
                    "cloud_cover": 35,
                    "visibility": 10000,
                },
                "daily": {
                    "time": ["2024-01-01"],
                    "weather_code": [1],
                    "temperature_2m_max": [24.3],
                    "temperature_2m_min": [20.2],
                    "sunrise": ["06:00"],
                    "sunset": ["18:00"],
                    "precipitation_probability_max": [20],
                },
            }
        )

    monkeypatch.setattr("utils.requests.get", fake_get)

    data = fetch_weather_data(lat="14.4343", lon="79.9932")

    assert data["location"]["city"] == "Current location"
    assert data["location"]["display_name"] == "Current location"
    assert data["current"]["temperature"] == 24.1


def test_fetch_weather_data_returns_fallback_when_forecast_call_fails(monkeypatch) -> None:
    def fake_get(url, params=None, timeout=10):
        if "forecast" in url:
            raise requests.RequestException("forecast unavailable")
        raise requests.RequestException("unexpected")

    monkeypatch.setattr("utils.requests.get", fake_get)

    data = fetch_weather_data(city="Chennai")

    assert data["location"]["city"] == "Chennai"
    assert data["current"]["temperature"] == 24.0
    assert data["sea_status"] == "safe"
