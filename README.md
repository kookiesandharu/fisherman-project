<<<<<<< HEAD
# fisherman-project
The Fisherman Weather Detection System is a web application with a frontend, backend, and database. It helps fishermen access weather information and safety alerts through a simple interface. The backend manages data, while the database stores user and weather records securely.
=======
# SeaGuard – Fisherman Weather Detection System

SeaGuard is a production-ready coastal weather monitoring and safety system designed for fishermen. It provides live weather updates, marine conditions analysis, and safety recommendations using automatic location detection.

## Features

### Core Functionality
- ✅ Automatic GPS-based location detection with IP geolocation fallback
- ✅ Live weather data from Open-Meteo (no API key required)
- ✅ Marine conditions analysis with wave height, tide status, and current predictions
- ✅ AI-driven safety recommendations (Safe/Caution/Danger)
- ✅ 7-day forecast with detailed hourly insights
- ✅ User authentication with session management
- ✅ Emergency SOS alert system with GPS coordinates
- ✅ Admin panel for user and alert management
- ✅ Weather search history per user
- ✅ Responsive design (desktop, tablet, mobile)
- ✅ Accessibility features (high contrast, font size adjustment)
- ✅ Dark theme with ocean/bioluminescent aesthetic

### Technical Features
- Secure password hashing with Werkzeug
- CSRF protection on all forms
- Session timeout enforcement (30 minutes)
- Automatic weather caching (5-minute TTL)
- Auto-refresh weather every 5 minutes
- Fallback weather when API unavailable
- Comprehensive error handling and logging
- SQLite database with audit logs

## Prerequisites

- Python 3.8+
- pip

## Installation

### 1. Clone and Setup
```bash
cd fishermanproject
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

### 2. Install Dependencies
```bash
pip install -r requirements.txt
```

### 3. Configure Environment
```bash
cp .env.example .env
# Edit .env and set SECRET_KEY to a unique value for production
```

### 4. Run Application
```bash
python app.py
```

The app will be available at `http://localhost:5000`

### 5. Default Credentials
- **Admin Account**
  - Username: `admin`
  - Password: `admin123`
  - Email: `admin@seaguard.com`

⚠️ Change the admin password immediately in production!

## Configuration

### Environment Variables (.env)
```env
FLASK_ENV=production              # development or production
SECRET_KEY=your-secret-key        # MUST change in production
DEBUG=False                        # Set to False in production
IP_GEO_API_URL=https://ipapi.co/json/  # Free IP geolocation service
```

### Security
- All user passwords are hashed with bcrypt
- Sessions are HTTP-only and SameSite-protected
- CSRF tokens on all POST requests
- Session timeout: 30 minutes of inactivity
- Admin routes require authentication and role verification

## Database

SQLite database (`database.db`) contains:
- **users**: User accounts, roles, profiles
- **emergency_alerts**: SOS reports with GPS coordinates
- **weather_history**: User weather searches
- **audit_logs**: Security and activity logs

Database is auto-initialized on first run.

## API Endpoints

### Weather
- `GET /api/weather?city=Chennai` - Get weather by city name
- `GET /api/weather?lat=13.0&lon=80.0` - Get weather by coordinates
- `GET /api/weather` - Get weather by IP geolocation

### Location
- `GET /api/location?lat=13.0&lon=80.0` - Reverse geocode coordinates
- `GET /api/location` - Get location from IP

### User Data
- `GET /api/history` - Get user's weather search history
- `GET /api/analytics` - Get user statistics

## Usage Guide

### 1. Login/Register
- Navigate to login page
- Create account or use admin credentials
- Session persists for 30 minutes

### 2. Dashboard
- **Automatic Location Detection**: Grants GPS permission on first load
- **Current Conditions**: Real-time temperature, humidity, pressure, wind
- **Marine Conditions**: Wave height, tide status, sea temperature
- **Safety Recommendation**: Danger/Caution/Safe status with guidance
- **Forecast**: 7-day forecast with weather icons
- **Search Weather**: Enter any coastal city name
- **Refresh Button**: Manual weather update

### 3. Profile
- Update personal information
- Set fishing experience level
- Configure accessibility options
- Dark mode toggle
- Font size adjustment

### 4. Emergency SOS
- Activate emergency alert with GPS location
- Select nearest rescue center
- Add notes and additional details
- Automatic socket broadcast to admins

### 5. Admin Panel
- Manage users (view, delete)
- Monitor emergency alerts
- View weather history
- System statistics
- Audit logs

## Location Detection Flow

### GPS Detection
1. Browser requests permission
2. Geolocation API retrieves coordinates
3. Coordinates cached locally for 24 hours
4. Reverse geocode to get city name
5. Fetch weather for coordinates

### Fallback (GPS Denied/Unavailable)
1. Use IP-based geolocation (ipapi.co)
2. Retrieve city, latitude, longitude
3. Fetch weather for IP location
4. Cache coordinates

### Manual Search
1. User enters city name
2. Geocoding API resolves to coordinates
3. Fetch weather for resolved location

## Weather Data Source

**Open-Meteo API** (Free, No API Key Required)
- Current conditions with 16+ parameters
- 7-day forecast
- Reverse geocoding
- Timezone-aware data
- ~99.9% uptime

## Troubleshooting

### Dashboard Shows "Loading..." Forever
- Check browser console for errors (F12)
- Verify geolocation permission granted
- Clear localStorage: `localStorage.clear()`
- Check that `/api/weather` endpoint is accessible

### Weather Shows "Safe to sail" But with Fallback Data
- API timeout occurred, using cached data
- This is intentional - app never shows blank dashboard
- Try refresh button to retry

### GPS Permission Denied
- App automatically falls back to IP geolocation
- Check browser location permissions in settings
- Try incognito/private mode

### Login Issues
- Verify credentials (admin/admin123 for default)
- Clear cookies: `Ctrl+Shift+Delete`
- Check browser console for CSRF errors
- Ensure session cookie is enabled

### Port Already in Use
- Change port in `app.py`: `app.run(port=5001)`

## Performance Optimization

- Weather data cached for 5 minutes
- Auto-refresh every 5 minutes (no page reload)
- Lazy loading for non-critical data
- Service worker for offline fallback
- Minified CSS/JS
- Optimized images

## Security Considerations

### Development
- `DEBUG=True` is useful for development
- Generated SECRET_KEY is insecure

### Production
- Set `FLASK_ENV=production`
- Set unique `SECRET_KEY` (use `secrets.token_hex(32)`)
- Use HTTPS
- Set `SESSION_COOKIE_SECURE=True` in config
- Use a production WSGI server (Gunicorn, uWSGI)
- Run behind reverse proxy (Nginx)
- Regular security audits

## Browser Support

- Chrome/Edge (latest)
- Firefox (latest)
- Safari (latest)
- Mobile browsers (iOS Safari, Chrome Mobile)

## Accessibility

- ✅ WCAG 2.1 AA compliance
- ✅ High contrast mode
- ✅ Font size adjustment
- ✅ ARIA labels
- ✅ Keyboard navigation
- ✅ Screen reader compatible

## Testing

### Manual Testing Checklist
- [ ] Login with correct credentials
- [ ] Login with wrong credentials shows error
- [ ] GPS location detection works
- [ ] Weather loads automatically
- [ ] Can search for different cities
- [ ] Dashboard updates on refresh
- [ ] Profile settings save
- [ ] Logout clears session
- [ ] Admin panel accessible (admin only)
- [ ] Emergency alert submits successfully
- [ ] History page shows search records
- [ ] Responsive on mobile
- [ ] No console errors
- [ ] No database errors

## File Structure

```
fishermanproject/
├── app.py                 # Flask app factory
├── config.py              # Configuration
├── models.py              # Database functions
├── routes.py              # Route handlers & APIs
├── utils.py               # Weather & location utilities
├── requirements.txt       # Python dependencies
├── .env                   # Environment variables (local)
├── .env.example           # Environment template
├── database.db            # SQLite database
├── static/
│   ├── css/
│   │   └── style.css      # Ocean theme styles
│   ├── js/
│   │   └── app.js         # Dashboard JavaScript
│   ├── manifest.json      # PWA manifest
│   └── sw.js              # Service worker
└── templates/
    ├── base.html          # Base template
    ├── dashboard.html     # Main dashboard
    ├── login.html         # Login page
    ├── register.html      # Registration page
    ├── profile.html       # User profile
    ├── history.html       # Search history
    ├── emergency.html     # Emergency SOS
    └── admin.html         # Admin panel
```

## Logs

Application logs are printed to console with format:
```
2024-01-15 10:30:45,123 INFO routes: Weather request succeeded for city=Chennai
2024-01-15 10:31:02,456 WARNING utils: IP geolocation lookup failed for https://ipapi.co/json/
```

Check logs for debugging:
- API request success/failure
- Location detection status
- Session events
- Authentication attempts

## Contributing

When contributing, ensure:
- Code is properly commented
- Error messages are user-friendly
- All new endpoints return proper HTTP status codes
- Database operations handle connection cleanup
- Frontend uses consistent styling

## License

MIT License - Feel free to use for commercial or personal projects

## Support

For issues or questions:
1. Check the troubleshooting section
2. Review logs for error details
3. Verify API connectivity (curl test)
4. Clear browser cache and try again

## Changelog

See CHANGELOG.md for complete list of changes and improvements.
>>>>>>> b38ed4f (Initial project upload)
