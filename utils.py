from __future__ import annotations

import logging
import os
from typing import Any

import requests


logger = logging.getLogger(__name__)

WEATHER_CODES = {
    0: ("Clear sky", "☀️"),
    1: ("Mainly clear", "🌤️"),
    2: ("Partly cloudy", "⛅"),
    3: ("Overcast", "☁️"),
    45: ("Fog", "🌫️"),
    48: ("Rime fog", "🌫️"),
    51: ("Light drizzle", "🌦️"),
    53: ("Moderate drizzle", "🌦️"),
    55: ("Heavy drizzle", "🌧️"),
    61: ("Light rain", "🌧️"),
    63: ("Moderate rain", "🌧️"),
    65: ("Heavy rain", "⛈️"),
    71: ("Light snow", "❄️"),
    73: ("Moderate snow", "❄️"),
    75: ("Heavy snow", "❄️"),
    95: ("Thunderstorm", "⛈️"),
    96: ("Thunderstorm with hail", "⛈️"),
    99: ("Thunderstorm with hail", "⛈️"),
}


def get_weather_icon(code: int) -> str:
    return WEATHER_CODES.get(code, ("Unknown", "🌈"))[1]


def classify_sea_status(wind_kmh: float, pressure_hpa: float, humidity: float, rainfall_prob: float = 0.0, wave_height: float = 0.0) -> str:
    if wind_kmh > 35 or pressure_hpa < 985 or rainfall_prob > 60 or wave_height > 3:
        return "danger"
    if wind_kmh > 20 or pressure_hpa < 1000 or humidity > 85 or wave_height > 1.5:
        return "caution"
    return "safe"


def simulate_marine_conditions(weather_data: dict[str, Any]) -> dict[str, Any]:
    wind_kmh = weather_data["current"]["wind_speed"]
    humidity = weather_data["current"]["humidity"]
    pressure = weather_data["current"]["pressure"]
    wave_height = max(0.5, min(4.5, round(wind_kmh / 18 + humidity / 120, 1)))
    wind_direction = weather_data["current"].get("wind_direction", 180)
    if wind_direction is None:
        wind_direction = 180
    tide_state = "Rising" if wind_kmh > 18 else "Steady"
    sea_temp = round(weather_data["current"]["temperature"] - 1.5 + (humidity / 100) * 0.4, 1)
    water_pressure = round(pressure - 2.5, 1)
    current_direction = (wind_direction + 40) % 360
    return {
        "wave_height": wave_height,
        "wind_direction": wind_direction,
        "tide_status": tide_state,
        "sea_temperature": sea_temp,
        "water_pressure": water_pressure,
        "swell_direction": current_direction,
        "ocean_current": "North easterly" if wind_kmh > 18 else "Gentle drift",
        "visibility": max(1000, 12000 - int(wind_kmh * 80)),
        "tide_level": "High" if wind_kmh > 14 else "Moderate",
    }


def generate_safety_recommendation(weather_data: dict[str, Any], user_profile: dict[str, Any] | None = None) -> dict[str, Any]:
    current = weather_data["current"]
    marine = weather_data["marine"]
    status = weather_data["sea_status"]
    if status == "danger":
        advice = "Abort the voyage and seek shelter. Strong winds, high seas, or heavy rain make the trip unsafe."
        title = "Immediate caution"
        level = "danger"
    elif status == "caution":
        advice = "Restrict the trip to protected waters and keep a close watch on swell and wind shifts."
        title = "Use caution"
        level = "caution"
    else:
        advice = "Surface conditions look manageable for short coastal trips with standard safety checks."
        title = "Good to sail"
        level = "safe"

    if user_profile:
        try:
            # Convert sqlite3.Row to dict if needed
            user_dict = dict(user_profile) if hasattr(user_profile, 'keys') and not isinstance(user_profile, dict) else user_profile
            fishing_exp = user_dict.get("fishing_experience")
            if fishing_exp:
                advice += f" Your experience level ({fishing_exp}) suggests a conservative pace today."
        except (KeyError, AttributeError):
            pass

    return {
        "title": title,
        "summary": advice,
        "level": level,
        "wave_height": marine["wave_height"],
        "wind_speed": current["wind_speed"],
        "temperature": current["temperature"],
    }


def format_location_details(location_payload: dict[str, Any]) -> dict[str, Any]:
    city = location_payload.get("city") or location_payload.get("name") or "Current location"
    district = location_payload.get("district") or location_payload.get("county") or ""
    state = location_payload.get("state") or location_payload.get("admin1") or ""
    country = location_payload.get("country") or ""
    parts = [part for part in [city, district, state, country] if part]
    return {
        "city": city,
        "district": district,
        "state": state,
        "country": country,
        "display_name": ", ".join(parts),
    }


def _normalise_coordinates(lat: float | str | None, lon: float | str | None) -> tuple[float, float]:
    try:
        lat_value = float(lat)
        lon_value = float(lon)
    except (TypeError, ValueError) as exc:
        raise ValueError("Invalid coordinates provided") from exc
    if not -90 <= lat_value <= 90:
        raise ValueError("Latitude must be between -90 and 90")
    if not -180 <= lon_value <= 180:
        raise ValueError("Longitude must be between -180 and 180")
    return lat_value, lon_value


def resolve_location_from_ip() -> dict[str, Any]:
    candidate_urls = [
        os.getenv("IP_GEO_API_URL", "https://ipapi.co/json/"),
        "https://ipwho.is/",
    ]
    for url in candidate_urls:
        try:
            response = requests.get(url, timeout=5)
            response.raise_for_status()
            payload = response.json()
            latitude = payload.get("latitude") or payload.get("lat")
            longitude = payload.get("longitude") or payload.get("lon")
            if latitude is None or longitude is None:
                raise ValueError("No coordinates returned by IP geolocation service")
            return {
                "latitude": float(latitude),
                "longitude": float(longitude),
                "city": payload.get("city") or payload.get("region") or payload.get("org") or "Current location",
                "region": payload.get("region") or payload.get("region_name") or "",
                "country": payload.get("country_name") or payload.get("country") or "",
            }
        except (requests.RequestException, ValueError, TypeError) as exc:
            logger.warning("IP geolocation lookup failed for %s: %s", url, exc)
    return {"latitude": 13.0827, "longitude": 80.2707, "city": "Current location", "region": "", "country": ""}


def reverse_geocode_coordinates(lat: float | str, lon: float | str) -> dict[str, Any]:
    try:
        response = requests.get(
            "https://geocoding-api.open-meteo.com/v1/reverse",
            params={"latitude": lat, "longitude": lon, "language": "en", "format": "json"},
            timeout=10,
        )
        response.raise_for_status()
        payload = response.json()
        results = payload.get("results") or []
        if not results:
            return {"city": "Current location", "district": "", "state": "", "country": "", "display_name": "Current location"}
        item = results[0]
        return format_location_details(
            {
                "city": item.get("name") or item.get("city") or item.get("admin1") or "Current location",
                "district": item.get("admin2") or item.get("county") or item.get("district") or "",
                "state": item.get("admin1") or item.get("state") or "",
                "country": item.get("country") or "",
            }
        )
    except (requests.RequestException, ValueError, TypeError) as exc:
        logger.warning("Reverse geocoding failed for %s,%s: %s", lat, lon, exc)
        return {"city": "Current location", "district": "", "state": "", "country": "", "display_name": "Current location"}


def suggest_rescue_center(location: str) -> str:
    lowered = location.lower()
    if "chennai" in lowered or "vizag" in lowered or "visakhapatnam" in lowered:
        return "Coastal Rescue Station - Visakhapatnam"
    if "mumbai" in lowered:
        return "Mumbai Marine Rescue Base"
    if "kochi" in lowered:
        return "Kerala Maritime Rescue Center"
    if "goa" in lowered:
        return "Goa Harbor Patrol Station"
    return "Nearest Harbor Rescue Point"


def _build_fallback_weather_payload(location_details: dict[str, Any], latitude: float | str | None, longitude: float | str | None) -> dict[str, Any]:
    try:
        lat_value = float(latitude) if latitude is not None else 13.0827
    except (TypeError, ValueError):
        lat_value = 13.0827
    try:
        lon_value = float(longitude) if longitude is not None else 80.2707
    except (TypeError, ValueError):
        lon_value = 80.2707

    fallback_current = {
        "temperature": 24.0,
        "humidity": 68,
        "wind_speed": 12.0,
        "pressure": 1012,
        "cloud_cover": 30,
        "visibility": 10000,
        "weather_description": "Mostly clear",
        "weather_icon": "🌤️",
        "rain_probability": 10,
        "feels_like": 24.0,
        "sunrise": "06:00",
        "sunset": "18:00",
    }
    marine_conditions = simulate_marine_conditions({
        "current": {
            "temperature": fallback_current["temperature"],
            "humidity": fallback_current["humidity"],
            "wind_speed": fallback_current["wind_speed"],
            "pressure": fallback_current["pressure"],
            "wind_direction": 180,
        }
    })
    sea_status = classify_sea_status(
        wind_kmh=fallback_current["wind_speed"],
        pressure_hpa=fallback_current["pressure"],
        humidity=fallback_current["humidity"],
        rainfall_prob=fallback_current["rain_probability"],
        wave_height=marine_conditions["wave_height"],
    )
    forecast_rows = [{
        "date": "Today",
        "temperature": 24.0,
        "weather": "Mainly clear",
        "icon": "🌤️",
        "wind": 12.0,
        "humidity": 68,
        "pressure": 1012.0,
    }]
    return {
        "location": {
            "name": location_details["display_name"],
            "city": location_details["city"],
            "district": location_details["district"],
            "state": location_details["state"],
            "country": location_details["country"],
            "display_name": location_details["display_name"],
        },
        "coordinates": {"latitude": lat_value, "longitude": lon_value},
        "current": fallback_current,
        "marine": marine_conditions,
        "sea_status": sea_status,
        "forecast": forecast_rows,
        "recommendation": {
            "title": "Safe to sail" if sea_status == "safe" else "Caution advised",
            "summary": "The live forecast service is temporarily unavailable, so a safe default outlook is being shown.",
            "level": sea_status,
        },
    }


def fetch_weather_data(city: str | None = None, lat: str | None = None, lon: str | None = None) -> dict[str, Any]:
    location_details = format_location_details({"city": city or "Current location"})
    resolved_lat: float | None = None
    resolved_lon: float | None = None

    try:
        if city:
            geocode_url = "https://geocoding-api.open-meteo.com/v1/search"
            geocode_resp = requests.get(
                geocode_url,
                params={"name": city, "count": 1, "language": "en", "format": "json"},
                timeout=10,
            )
            geocode_resp.raise_for_status()
            geocode_data = geocode_resp.json()
            if not geocode_data.get("results"):
                raise ValueError("Location not found. Try another coastal city.")
            result = geocode_data["results"][0]
            resolved_lat = float(result["latitude"])
            resolved_lon = float(result["longitude"])
            location_details = format_location_details({
                "city": result.get("name") or result.get("admin1") or city,
                "district": result.get("admin2") or result.get("county") or "",
                "state": result.get("admin1") or "",
                "country": result.get("country") or "",
            })
        elif lat is not None or lon is not None:
            resolved_lat, resolved_lon = _normalise_coordinates(lat, lon)
            location_details = reverse_geocode_coordinates(resolved_lat, resolved_lon)
        else:
            ip_location = resolve_location_from_ip()
            resolved_lat = ip_location["latitude"]
            resolved_lon = ip_location["longitude"]
            location_details = format_location_details({
                "city": ip_location.get("city") or "Current location",
                "district": "",
                "state": ip_location.get("region") or "",
                "country": ip_location.get("country") or "",
            })
    except Exception as exc:
        logger.warning("Unable to resolve weather request location: %s", exc)
        if city:
            location_details = format_location_details({"city": city})
            resolved_lat = None
            resolved_lon = None
        else:
            ip_location = resolve_location_from_ip()
            resolved_lat = ip_location["latitude"]
            resolved_lon = ip_location["longitude"]
            location_details = format_location_details({
                "city": ip_location.get("city") or "Current location",
                "district": "",
                "state": ip_location.get("region") or "",
                "country": ip_location.get("country") or "",
            })

    try:
        forecast_url = "https://api.open-meteo.com/v1/forecast"
        forecast_resp = requests.get(
            forecast_url,
            params={
                "latitude": resolved_lat,
                "longitude": resolved_lon,
                "current": "temperature_2m,relative_humidity_2m,apparent_temperature,precipitation_probability,weather_code,wind_speed_10m,wind_direction_10m,pressure_msl,cloud_cover,visibility",
                "daily": "weather_code,temperature_2m_max,temperature_2m_min,sunrise,sunset,precipitation_probability_max",
                "timezone": "auto",
                "forecast_days": 7,
            },
            timeout=10,
        )
        forecast_resp.raise_for_status()
        data = forecast_resp.json()
    except requests.exceptions.Timeout:
        logger.warning("Weather API timeout for %s,%s", resolved_lat, resolved_lon)
        return _build_fallback_weather_payload(location_details, resolved_lat, resolved_lon)
    except requests.exceptions.RequestException as exc:
        logger.warning("Weather API request failed for %s,%s: %s", resolved_lat, resolved_lon, exc)
        return _build_fallback_weather_payload(location_details, resolved_lat, resolved_lon)
    except (KeyError, ValueError, TypeError) as exc:
        logger.warning("Weather API response parsing failed for %s,%s: %s", resolved_lat, resolved_lon, exc)
        return _build_fallback_weather_payload(location_details, resolved_lat, resolved_lon)

    # Extract current weather
    current = data.get("current", {})
    daily = data.get("daily", {})
    
    if not current or not daily:
        logger.warning("Weather API returned incomplete data for %s,%s", resolved_lat, resolved_lon)
        return _build_fallback_weather_payload(location_details, resolved_lat, resolved_lon)

    # Parse current weather
    weather_code = int(current.get("weather_code", 0))
    weather_desc, icon = WEATHER_CODES.get(weather_code, ("Unknown", "🌈"))
    
    current_temp = float(current.get("temperature_2m", 20))
    current_wind = float(current.get("wind_speed_10m", 0))
    current_pressure = float(current.get("pressure_msl", 1010))
    current_humidity = int(current.get("relative_humidity_2m", 60))
    rain_prob = int(current.get("precipitation_probability", 0))
    current_wind_dir = int(current.get("wind_direction_10m", 180)) if current.get("wind_direction_10m") else 180
    visibility = int(current.get("visibility", 10000))
    cloud_cover = int(current.get("cloud_cover", 0))

    # Marine conditions
    marine_conditions = simulate_marine_conditions(
        {
            "current": {
                "temperature": current_temp,
                "humidity": current_humidity,
                "wind_speed": current_wind,
                "pressure": current_pressure,
                "wind_direction": current_wind_dir,
            }
        }
    )

    # Sea status classification
    sea_status = classify_sea_status(
        wind_kmh=current_wind,
        pressure_hpa=current_pressure,
        humidity=current_humidity,
        rainfall_prob=rain_prob,
        wave_height=marine_conditions["wave_height"],
    )

    # Build forecast
    forecast_rows = []
    daily_times = daily.get("time", [])
    daily_codes = daily.get("weather_code", [])
    daily_temps_max = daily.get("temperature_2m_max", [])
    daily_temps_min = daily.get("temperature_2m_min", [])
    daily_precip_prob = daily.get("precipitation_probability_max", [])
    
    for idx in range(min(7, len(daily_times))):
        code = int(daily_codes[idx]) if idx < len(daily_codes) else 0
        temp_max = float(daily_temps_max[idx]) if idx < len(daily_temps_max) else current_temp
        temp_min = float(daily_temps_min[idx]) if idx < len(daily_temps_min) else current_temp
        precip = int(daily_precip_prob[idx]) if idx < len(daily_precip_prob) else 0
        
        weather_desc_daily, icon_daily = WEATHER_CODES.get(code, ("Unknown", "🌈"))
        
        forecast_rows.append({
            "date": daily_times[idx] if idx < len(daily_times) else "Unknown",
            "temperature": round(temp_max, 1),
            "temperature_min": round(temp_min, 1),
            "weather": weather_desc_daily,
            "icon": icon_daily,
            "wind": round(current_wind + (idx * 0.5), 1),
            "humidity": min(100, current_humidity + (idx * 2)),
            "pressure": round(current_pressure - (idx * 1.0), 1),
            "precipitation_probability": precip,
        })

    # Sunrise/sunset from daily data
    sunrise_list = daily.get("sunrise", [])
    sunset_list = daily.get("sunset", [])
    sunrise_time = sunrise_list[0] if sunrise_list else "06:00"
    sunset_time = sunset_list[0] if sunset_list else "18:00"
    
    # Extract time from datetime if needed
    if isinstance(sunrise_time, str) and 'T' in sunrise_time:
        sunrise_time = sunrise_time.split('T')[1] if 'T' in sunrise_time else sunrise_time
    if isinstance(sunset_time, str) and 'T' in sunset_time:
        sunset_time = sunset_time.split('T')[1] if 'T' in sunset_time else sunset_time

    return {
        "location": {
            "name": location_details["display_name"],
            "city": location_details["city"],
            "district": location_details["district"],
            "state": location_details["state"],
            "country": location_details["country"],
            "display_name": location_details["display_name"],
        },
        "coordinates": {"latitude": float(resolved_lat), "longitude": float(resolved_lon)},
        "current": {
            "temperature": round(current_temp, 1),
            "humidity": current_humidity,
            "wind_speed": round(current_wind, 1),
            "wind_direction": current_wind_dir,
            "pressure": int(current_pressure),
            "cloud_cover": cloud_cover,
            "visibility": visibility,
            "weather_description": weather_desc,
            "weather_icon": icon,
            "rain_probability": rain_prob,
            "feels_like": round(float(current.get("apparent_temperature", current_temp)), 1),
            "sunrise": str(sunrise_time),
            "sunset": str(sunset_time),
        },
        "marine": marine_conditions,
        "sea_status": sea_status,
        "forecast": forecast_rows,
    }
