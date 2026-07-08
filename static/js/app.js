// Initialize particles
const pc = document.getElementById('pts');
if (pc) {
  for (let i = 0; i < 24; i += 1) {
    const p = document.createElement('div');
    p.className = 'particle';
    p.style.left = `${Math.random() * 100}vw`;
    p.style.setProperty('--dur', `${7 + Math.random() * 11}s`);
    p.style.setProperty('--delay', `${Math.random() * 10}s`);
    p.style.setProperty('--drift', `${(Math.random() - 0.5) * 60}px`);
    const sz = `${1 + Math.random() * 2}px`;
    p.style.width = sz;
    p.style.height = sz;
    pc.appendChild(p);
  }
}

// Register service worker
if ('serviceWorker' in navigator) {
  window.addEventListener('load', () => navigator.serviceWorker.register('/static/sw.js').catch(() => {}));
}

// Accessibility toggles
const fontToggle = document.getElementById('fontToggle');
const contrastToggle = document.getElementById('contrastToggle');

fontToggle?.addEventListener('click', () => {
  document.body.classList.toggle('font-large');
});

contrastToggle?.addEventListener('click', () => {
  document.body.classList.toggle('high-contrast');
});

// ============================================================================
// SeaGuard Dashboard Application
// ============================================================================

const weatherApi = '/api/weather';
const locationApi = '/api/location';
const geoStorageKey = 'seaguard_geo_state';
const weatherCacheKey = 'seaguard_weather_cache';
const weatherCacheTtl = 5 * 60 * 1000; // 5 minutes

const state = {
  weather: null,
  map: null,
  layers: [],
  refreshTimer: null,
  lastCoords: null,
  lastQuery: '',
  isLoading: false,
  lastWeatherFetch: 0,
};

// Helper: Get skeleton loading line
function getSkeleton() {
  return '<span class="skeleton-line"></span>';
}

// Helper: Render loading state
function renderLoadingState() {
  const ids = [
    'tempValue', 'humidityValue', 'pressureValue', 'windValue',
    'feelsLike', 'humidityCard', 'pressureCard', 'visibilityCard',
    'windCard', 'cloudCard', 'waveHeight', 'windDirection', 'tideStatus',
    'seaTemp', 'waterPressure', 'swellDirection', 'oceanCurrent',
    'marineVisibility', 'tideLevel', 'recommendationTitle', 'recommendationSummary',
    'locationLabel', 'summaryLabel', 'locationDetails', 'locationMeta'
  ];

  ids.forEach(id => {
    const el = document.getElementById(id);
    if (!el) return;

    if (['locationLabel', 'summaryLabel'].includes(id)) {
      el.innerHTML = getSkeleton();
    } else if (id === 'locationDetails') {
      el.innerHTML = 'Detecting your location…';
    } else if (id === 'locationMeta') {
      el.innerHTML = 'Last update: syncing…';
    } else {
      el.innerHTML = getSkeleton();
    }
  });

  document.getElementById('alertStack').innerHTML = `
    <div class="al caution">
      <div class="al-dot"></div>
      <div class="al-body">
        <div class="al-name">Preparing safety guidance</div>
        <div class="al-desc">Weather data is being fetched for your location.</div>
      </div>
    </div>
  `;
  document.getElementById('historyList').innerHTML = '<div class="history-item">Loading weather history…</div>';
  document.getElementById('statusBanner').innerHTML = '';
  document.getElementById('statusBanner').className = 'status-banner';
}

// Helper: Set status message
function setStatus(message, type = 'info') {
  const banner = document.getElementById('statusBanner');
  if (!banner) return;
  banner.className = `status-banner ${type}`;
  banner.innerHTML = message;
}

// Helper: Clear status
function clearStatus() {
  const banner = document.getElementById('statusBanner');
  if (!banner) return;
  banner.innerHTML = '';
  banner.className = 'status-banner';
}

// Helper: Format wind direction
function formatWindDirection(degrees) {
  const directions = ['N', 'NNE', 'NE', 'ENE', 'E', 'ESE', 'SE', 'SSE',
                      'S', 'SSW', 'SW', 'WSW', 'W', 'WNW', 'NW', 'NNW'];
  const index = Math.round(((degrees % 360) / 22.5) + 0.5) % 16;
  return directions[index];
}

// Helper: Format visibility
function formatVisibility(meters) {
  if (meters >= 10000) return 'Excellent';
  if (meters >= 5000) return 'Very Good';
  if (meters >= 2000) return 'Good';
  if (meters >= 1000) return 'Moderate';
  if (meters >= 200) return 'Limited';
  return 'Poor';
}

// Storage: Read geo preference
function readStoredGeoPreference() {
  try {
    const raw = localStorage.getItem(geoStorageKey);
    return raw ? JSON.parse(raw) : null;
  } catch (error) {
    return null;
  }
}

// Storage: Save geo preference
function saveStoredGeoPreference(status, latitude = null, longitude = null) {
  try {
    localStorage.setItem(geoStorageKey, JSON.stringify({
      status, latitude, longitude, updatedAt: Date.now()
    }));
  } catch (error) {
    // Ignore storage failures
  }
}

// Storage: Read weather cache
function readWeatherCache() {
  try {
    const raw = localStorage.getItem(weatherCacheKey);
    if (!raw) return null;
    const data = JSON.parse(raw);
    if (Date.now() - data.timestamp > weatherCacheTtl) {
      localStorage.removeItem(weatherCacheKey);
      return null;
    }
    return data.weather;
  } catch (error) {
    return null;
  }
}

// Storage: Save weather cache
function saveWeatherCache(weather) {
  try {
    localStorage.setItem(weatherCacheKey, JSON.stringify({
      weather,
      timestamp: Date.now()
    }));
  } catch (error) {
    // Ignore storage failures
  }
}

// API: Resolve location from IP
async function resolveLocationFromIpFallback() {
  try {
    const response = await fetch(locationApi, {
      method: 'GET',
      headers: { 'Accept': 'application/json' }
    });

    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const location = await response.json();

    if (location.error) {
      throw new Error(location.error);
    }

    state.lastCoords = { lat: location.latitude, lon: location.longitude };
    await loadWeather('', state.lastCoords, { source: 'ip', animate: true });
  } catch (error) {
    console.error('IP geolocation fallback failed:', error);
    setStatus(
      'Unable to detect your location. Please search for a coastal city.',
      'warning'
    );
  }
}

// API: Auto-locate user
function tryAutoLocate() {
  const stored = readStoredGeoPreference();

  // If previously granted, use cached coordinates
  if (stored?.status === 'granted' && stored.latitude != null && stored.longitude != null) {
    const age = Date.now() - stored.updatedAt;
    if (age < 24 * 60 * 60 * 1000) { // 24 hours
      state.lastCoords = { lat: stored.latitude, lon: stored.longitude };
      loadWeather('', state.lastCoords, { source: 'cached_geo', animate: true });
      return;
    }
  }

  // Check browser support
  if (!('geolocation' in navigator)) {
    setStatus('Browser location access not available. Using IP-based location.', 'warning');
    resolveLocationFromIpFallback();
    return;
  }

  // Request GPS
  renderLoadingState();
  setStatus('Requesting location access…', 'info');

  navigator.geolocation.getCurrentPosition(
    (position) => {
      const coords = {
        lat: position.coords.latitude,
        lon: position.coords.longitude
      };
      state.lastCoords = coords;
      saveStoredGeoPreference('granted', coords.lat, coords.lon);
      loadWeather('', coords, { source: 'geo', animate: true });
    },
    (error) => {
      console.warn('Geolocation failed:', error);
      saveStoredGeoPreference('denied');
      resolveLocationFromIpFallback();
    },
    { enableHighAccuracy: true, timeout: 15000, maximumAge: 600000 }
  );
}

// API: Load weather
async function loadWeather(city = '', coords = null, options = {}) {
  const { source = 'manual', animate = false } = options;

  if (state.isLoading) return;

  // Check cache if not forced refresh
  if (!options.skipCache) {
    const cached = readWeatherCache();
    if (cached && state.lastCoords) {
      renderDashboard(cached, state.lastCoords);
      clearStatus();
      return;
    }
  }

  state.isLoading = true;
  renderLoadingState();

  try {
    const params = new URLSearchParams();
    if (city) params.append('city', city);
    if (coords) {
      params.append('lat', coords.lat);
      params.append('lon', coords.lon);
    }

    const response = await fetch(`${weatherApi}?${params.toString()}`, {
      method: 'GET',
      headers: { 'Accept': 'application/json' }
    });

    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }

    const weather = await response.json();

    if (weather.error) {
      throw new Error(weather.error);
    }

    state.weather = weather;
    state.lastCoords = {
      lat: weather.coordinates.latitude,
      lon: weather.coordinates.longitude
    };

    saveWeatherCache(weather);
    renderDashboard(weather, state.lastCoords);
    clearStatus();
  } catch (error) {
    console.error('Weather loading failed:', error);
    setStatus(
      `Unable to fetch weather: ${error.message}. Please try again.`,
      'error'
    );
  } finally {
    state.isLoading = false;
  }
}

// UI: Render dashboard
function renderDashboard(weather, coords) {
  if (!weather) return;

  const current = weather.current || {};
  const marine = weather.marine || {};
  const location = weather.location || {};
  const recommendation = weather.recommendation || {};
  const forecast = weather.forecast || [];

  // Current conditions
  document.getElementById('tempValue').textContent = `${Math.round(current.temperature || 0)}°C`;
  document.getElementById('humidityValue').textContent = `${Math.round(current.humidity || 0)}%`;
  document.getElementById('pressureValue').textContent = `${Math.round(current.pressure || 0)} hPa`;
  document.getElementById('windValue').textContent = `${Math.round(current.wind_speed || 0)} km/h`;

  // Weather details
  const locationDisplay = location.display_name || 'Current location';
  const weatherDesc = current.weather_description || 'Loading…';
  document.getElementById('locationLabel').textContent = locationDisplay;
  document.getElementById('summaryLabel').textContent = weatherDesc;

  // Location info
  document.getElementById('locationDetails').innerHTML = `
    <div style="font-size: 0.9rem; color: var(--text-primary);">
      ${location.city || 'Unknown'}<br>
      <span style="color: var(--text-muted); font-size: 0.8rem;">
        Latitude: ${coords.lat.toFixed(4)}° | Longitude: ${coords.lon.toFixed(4)}°
      </span>
    </div>
  `;
  document.getElementById('locationMeta').textContent = `Last update: ${new Date().toLocaleTimeString()}`;

  // Weather cards
  document.getElementById('feelsLike').textContent = `${Math.round(current.feels_like || current.temperature || 0)}°C`;
  document.getElementById('humidityCard').textContent = `${Math.round(current.humidity || 0)}%`;
  document.getElementById('pressureCard').textContent = `${Math.round(current.pressure || 0)} hPa`;

  const visibility = current.visibility || 10000;
  document.getElementById('visibilityCard').innerHTML = `
    ${(visibility / 1000).toFixed(1)} km<br>
    <span style="font-size: 0.75rem; color: var(--text-muted);">${formatVisibility(visibility)}</span>
  `;

  document.getElementById('windCard').innerHTML = `
    ${Math.round(current.wind_speed || 0)} km/h<br>
    <span style="font-size: 0.75rem; color: var(--text-muted);">
      ${formatWindDirection(current.wind_direction || 0)}
    </span>
  `;

  document.getElementById('cloudCard').textContent = `${Math.round(current.cloud_cover || 0)}%`;

  // Marine conditions
  document.getElementById('waveHeight').textContent = `${(marine.wave_height || 0).toFixed(1)} m`;
  document.getElementById('windDirection').textContent = `${Math.round(marine.wind_direction || 0)}°`;
  document.getElementById('tideStatus').textContent = marine.tide_status || '—';
  document.getElementById('seaTemp').textContent = `${(marine.sea_temperature || 0).toFixed(1)}°C`;
  document.getElementById('waterPressure').textContent = `${Math.round(marine.water_pressure || 0)} hPa`;
  document.getElementById('swellDirection').textContent = marine.swell_direction || '—';
  document.getElementById('oceanCurrent').textContent = marine.ocean_current || '—';

  const marineVis = marine.visibility || 10000;
  document.getElementById('marineVisibility').textContent = `${(marineVis / 1000).toFixed(1)} km`;
  document.getElementById('tideLevel').textContent = marine.tide_level || '—';

  // Safety recommendation
  const level = recommendation.level || 'safe';
  const levelClass = level === 'danger' ? 'danger-c' : level === 'caution' ? 'caution-c' : 'safe-c';
  document.getElementById('recommendationTitle').innerHTML = `
    <span class="${levelClass}">${recommendation.title || 'Safe to sail'}</span>
  `;
  document.getElementById('recommendationSummary').textContent = recommendation.summary || 'Conditions are suitable for fishing.';

  // Safety alert
  const alertLevel = level;
  const alertIcon = level === 'danger' ? '⚠️' : level === 'caution' ? '⚡' : '✓';
  const alertClass = level === 'danger' ? 'danger' : level === 'caution' ? 'caution' : 'safe';
  document.getElementById('alertStack').innerHTML = `
    <div class="al ${alertClass}">
      <div class="al-dot"></div>
      <div class="al-body">
        <div class="al-name">${alertIcon} ${recommendation.title || 'Safety Status'}</div>
        <div class="al-desc">${recommendation.summary || 'No immediate concerns'}</div>
      </div>
    </div>
  `;

  // Forecast history
  if (forecast.length > 0) {
    let historyHtml = '';
    forecast.slice(0, 7).forEach(day => {
      historyHtml += `
        <div class="history-item">
          <div class="history-date">${day.date}</div>
          <div class="history-weather">
            <span>${day.icon || '🌤️'} ${day.weather || 'Unknown'}</span>
            <span style="margin-left: 1rem; color: var(--text-muted);">
              ${Math.round(day.temperature || 0)}°C | Wind: ${Math.round(day.wind || 0)} km/h
            </span>
          </div>
        </div>
      `;
    });
    document.getElementById('historyList').innerHTML = historyHtml;
  }

  // Update page title with weather
  document.title = `SeaGuard - ${location.city || 'Dashboard'} - ${Math.round(current.temperature || 0)}°C`;
}

// Event: Search weather
document.getElementById('weatherSearchForm')?.addEventListener('submit', (e) => {
  e.preventDefault();
  const input = document.getElementById('weatherSearch');
  const city = (input.value || '').trim();
  if (city) {
    state.lastQuery = city;
    loadWeather(city, null, { skipCache: true });
    input.value = '';
  }
});

// Event: Refresh weather
document.getElementById('refreshWeather')?.addEventListener('click', () => {
  if (state.lastQuery) {
    loadWeather(state.lastQuery, null, { skipCache: true });
  } else if (state.lastCoords) {
    loadWeather('', state.lastCoords, { skipCache: true });
  } else {
    tryAutoLocate();
  }
});

// Event: Profile menu toggle
document.querySelector('.profile-toggle')?.addEventListener('click', (e) => {
  const menu = document.querySelector('.profile-menu');
  if (menu) {
    const isOpen = menu.style.display === 'flex';
    menu.style.display = isOpen ? 'none' : 'flex';
    e.stopPropagation();
  }
});

// Close menu when clicking elsewhere
document.addEventListener('click', () => {
  const menu = document.querySelector('.profile-menu');
  if (menu) {
    menu.style.display = 'none';
  }
});

// Initialize on page load
if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', () => {
    // Only auto-locate on dashboard
    if (document.getElementById('dashboard-view')) {
      tryAutoLocate();
      // Setup auto-refresh every 5 minutes
      setInterval(() => {
        if (state.lastCoords) {
          loadWeather('', state.lastCoords, { skipCache: true });
        }
      }, 5 * 60 * 1000);
    }
  });
} else {
  // DOM already loaded
  if (document.getElementById('dashboard-view')) {
    tryAutoLocate();
    // Setup auto-refresh every 5 minutes
    setInterval(() => {
      if (state.lastCoords) {
        loadWeather('', state.lastCoords, { skipCache: true });
      }
    }, 5 * 60 * 1000);
  }
}

// Logout handler with cleanup
document.querySelector('a[href*="logout"]')?.addEventListener('click', () => {
  localStorage.clear();
  sessionStorage.clear();
});

// Handle logout form submission
document.querySelector('.menu-form button[type="submit"]')?.addEventListener('click', () => {
  localStorage.clear();
  sessionStorage.clear();
});
