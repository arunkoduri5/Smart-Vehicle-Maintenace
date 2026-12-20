# Smart Vehicle Maintenance and Fuel Efficiency — Backend

Python 3.12+, FastAPI and SQLite, with a complete responsive HTML/CSS/JavaScript frontend and an included 15-car sample garage. The UI and API are served together. No Node.js installation or frontend build is needed to run the project.

## Ready-to-use 15-car demo garage

Start with `start.bat` on Windows or `python run.py`. The launcher creates a separate demo account and its records in your local database without replacing existing accounts or vehicles. Click **Open 15-car demo garage** on the website. If you are already signed in to your own account, open **My vehicles → Load 15 demo cars** instead.

Demo login: **demo@motorcare.invalid** / **MotorcareDemo2026!**. This is a public sample account for synthetic data; use your own account for personal records.

The garage has **15 independent vehicles across five exact 3D models**, each in blue, white and red: BMW M4 Competition, 2020 BMW M8 Coupe, BMW X6M Competition, Dodge Challenger R/T, and Toyota Supra MK4 A80. Colour variants are separate vehicle records, not 15 different model designs. Each vehicle has its own registration, odometer, 6 fuel logs, 2 service records, 4 schedules and generated reminders. All values are fictional demonstration data, not manufacturer fuel-efficiency claims.

Choose **View in 3D** on a vehicle card or use the vehicle dropdown on Overview. The viewer loads the matching bundled model and saved paint colour. Use the paint picker to change and persist its colour. Additional vehicles can be entered manually or selected from the exact-model dropdown; unsupported models explicitly report that a matching asset is unavailable.

The seed operation is idempotent. Repeating it does not duplicate existing demo vehicles, overwrite changed colours, or replace personal records. `demo/sample-garage.sqlite3` is also included as a populated sample database with 15 cars, 90 refills, 30 services, 60 schedules and 30 reminders. Run `python seed_demo.py` if starting directly with Uvicorn rather than the launcher.

The M8 and Supra assets use **CC BY-NC 4.0** and are included for this educational project. Replace those assets before commercial use. Full credits and source licenses are in `THIRD_PARTY_NOTICES.md` and accessible from each car's viewer.

When updating an older project, the backend, migration, catalog and frontend all changed. Extract this complete release into a new folder to try the demo. To retain your existing records, copy your previous `data` folder while the previous server is stopped; keep a backup. The new migration adds appearance fields without dropping existing tables.

## Run on Windows (PowerShell)

Open a terminal inside `smart-vehicle-backend`:

```powershell
py -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Linux/macOS:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000** for the working application. Open http://127.0.0.1:8000/docs for interactive API documentation. The database is created and migrated automatically on startup.

## Frontend

On Windows, double-click **start.bat**. On Linux/macOS, run `bash start.sh`. These install the Python dependencies and start the application. `run.py` opens the local application after the server is ready.

- **Overview:** selected catalog vehicle in 3D with its saved paint colour, physical glass, neutral studio reflections and soft ground shadows; automatic full 360-degree orbit, pointer/touch drag, keyboard left/right rotation, pause/resume and reset. Four labels open distinct Vehicle, Fuel Management, Maintenance and Reports pages.
- **My vehicles:** add vehicles, switch the active vehicle, update the odometer and confirm vehicle deletion.
- **Fuel management:** record dated full/partial refills, preview cost, browse paginated fuel history and see mileage and fuel cost/km.
- **Maintenance:** create/edit/delete schedules, record services and complete a matching reminder with a service record.
- **Reports:** select a year, view monthly expenses, mileage trend and recommendations.
- **Notifications:** view maintenance reminders and mark them read.
- **Account:** register/sign in and sign out using the sidebar/header controls.
- **Appearance:** a light workspace with a dark automotive stage and gold accents; switch to full dark mode with the header theme control. The mobile menu provides the same navigation.

The five catalog car models are illustrative, matching the selected model and saved colour; they do not depict wear or condition of an owner’s actual car. The uploaded image was used only as a visual reference; its annotations and data were not copied. A credited 3D model is bundled with all libraries and decoders. There are no CDN requests at runtime. A generated BMW M4 static image is used if WebGL is unavailable, with an explicit message rather than pretending to rotate it in 3D. Automatic rotation starts paused when reduced motion is requested.

Records are stored in SQLite. Session tokens stay in the current browser tab’s session storage. Theme and selected-vehicle preferences use local storage. The application starts with no accounts or sample records. Sign in, add a vehicle, then create your own logs.

## First use through the API

1. Register using `POST /api/auth/register`:

```json
{"name":"Arun","email":"arun@example.com","password":"ChooseYourOwnPassword123"}
```

2. Copy the returned `access_token`; click **Authorize** in `/docs` and paste the token. No `Bearer` prefix is needed there. Sessions expire after one hour; logout immediately revokes the current session.
3. Create a vehicle:

```json
{"registration_number":"TS04AB1234","brand":"Honda","model":"City","fuel_type":"petrol","current_odometer":1000}
```

4. Record fuel purchases using the returned vehicle ID, with a real date on or before today:

```json
{"date":"2026-09-30","odometer":1000,"litres":"30.000","price_per_litre":"100.00","is_full_tank":true}
```

5. Add a partial refill at 1100 km with 5 litres, then a full refill at 1300 km with 15 litres. `/efficiency` gives 15 km/litre: 300 km / 20 litres. The first full fill is the baseline.
6. Add a schedule with `service_type: "Oil change"`, `due_odometer: 1600`. At 1300 km it generates an upcoming notification; updating the odometer to 1600 generates a due notification.
7. Complete the schedule by creating a service record with its ID:

```json
{"service_type":"Oil change","date":"2026-09-30","odometer":1600,"cost":"500.00","notes":"Oil and filter replaced","schedule_id":1}
```

Use the actual vehicle and schedule IDs returned by your API. Create a new schedule for the next maintenance cycle.

## API

All `/api` endpoints except registration/login require `Authorization: Bearer <token>`. List endpoints accept `limit` (1–100; default 50) and `offset` (default 0). Complete request schemas are in `/docs` and `openapi.json`.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Database check |
| POST | `/api/auth/register` | Register |
| POST | `/api/auth/login` | Login |
| GET | `/api/auth/me` | Current user |
| POST | `/api/auth/logout` | Revoke session |
| POST, GET | `/api/vehicles` | Create/list owned vehicles |
| GET, DELETE | `/api/vehicles/{vehicle_id}` | Read/delete vehicle |
| PATCH | `/api/vehicles/{vehicle_id}/odometer` | Increase odometer |
| POST, GET | `/api/vehicles/{vehicle_id}/fuel-logs` | Record/list purchases |
| GET | `/api/vehicles/{vehicle_id}/efficiency` | Full-to-full calculations |
| POST, GET | `/api/vehicles/{vehicle_id}/service-records` | Record/list maintenance |
| POST, GET | `/api/vehicles/{vehicle_id}/maintenance-schedules` | Create/list schedules |
| PUT, DELETE | `/api/vehicles/{vehicle_id}/maintenance-schedules/{schedule_id}` | Edit/delete schedule |
| GET | `/api/vehicles/{vehicle_id}/summary` | Costs and maintenance counts |
| GET | `/api/vehicles/{vehicle_id}/insights` | Mileage trend and rule-based recommendations |
| GET | `/api/vehicles/{vehicle_id}/expenses` | Monthly fuel/service spending |
| GET | `/api/notifications` | Owned notifications |
| PATCH | `/api/notifications/{notification_id}/read` | Mark read |

Errors use `detail`: validation 422, authentication 401, missing/unowned records 404, conflicts 409, login throttle 429, database unavailable 503. Monetary values and decimal quantities are JSON strings; computed ratios are numbers.

## Structure

- `frontend/`: responsive pages, forms, charts, 3D viewer and self-hosted assets.
- `run.py`, `start.bat`, `start.sh`: local startup helpers.
- `app/main.py`: API endpoints, lifecycle, CORS, errors and frontend routing.
- `app/models.py`: input validation.
- `app/security.py`: scrypt password hashes and revocable opaque sessions.
- `app/db.py`: connections, transactions and migrations.
- `app/services.py`: ownership, full-tank calculations and reminders.
- `app/core.py`: efficiency trend, recommendations and monthly expense reports.
- `app/reminders.py`: standalone reminder job.
- `migrations/001_initial.sql`: schema, constraints and indexes.
- `tests/`: isolated integration and business-logic tests.
- `CORE_CONCEPT.md`: Software Engineering explanation of the core project.

The six requested business tables are implemented. Internal tables support sessions, login throttling and migration versioning. Schedules link to completed service records; notifications link to schedules and enforce uniqueness by reminder type.

## Business rules

- Every vehicle and dependent record is protected by owner authorization.
- Odometers use whole kilometres. Fuel entries must be chronological, strictly increasing, and at/above the current odometer. Enter historical fuel data before increasing the reading manually. Future dates are rejected.
- Fuel and service records are append-only through this API. Editing/deleting individual historical records needs a future recalculation/audit policy. Deleting a vehicle cascades its records.
- Quantities allow three decimal places and prices/costs two. SQLite stores millilitres and currency minor units as integers; API fields expose `litres`, `price_per_litre`, `total_cost` and `cost`. Total cost is server-calculated with Decimal and half-up rounding.
- Full-to-full mileage includes all intervening partial fills and excludes the initial fill. Incomplete trailing intervals do not affect mileage. Fewer than two full fills produce `insufficient_data`. Overall mileage is weighted by measured fuel.
- Purchased fuel cost includes all logs; measurable cost/km includes only completed intervals. Expense reports group purchase and service dates, not consumption dates.
- Date or odometer reaching its threshold makes a schedule due. Within 7 days or 500 km it becomes upcoming. Notifications are created once per schedule/type. A worker refreshes every 60 seconds while the server is running; relevant writes and reads refresh too. Run `python -m app.reminders` from a scheduler if needed. No email/SMS/push is sent.
- Stored schedule status tracks pending/completed; `computed_status` shows live due/upcoming state. Completion requires a matching service type and vehicle, and updates both records atomically.
- Supports petrol, diesel and liquid-fuel hybrids. CNG needs kg and EVs need kWh, so they are outside this litre-based version.

## Settings

`.env.example` lists settings; it is not automatically loaded. Set environment variables in your terminal:

```powershell
$env:DATABASE_PATH="data/vehicles.sqlite3"
$env:CORS_ORIGINS="http://localhost:3000,http://localhost:5173"
$env:CURRENCY="INR"
```

Use one currency consistently; the currency setting labels reports and does not convert values. Dates use the server calendar, so configure its timezone for deployment. Notification timestamps and session expiry use UTC. No default accounts or sample database are included.

## Test

```powershell
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
.\.venv\Scripts\python -m pytest -q
```

Linux/macOS: `.venv/bin/python -m pip install -r requirements-dev.txt`, then `.venv/bin/python -m pytest -q`.

`requirements-lock.txt` captures the tested environment. The current Starlette TestClient produces an httpx deprecation warning; it does not affect application behavior.

## Deployment scope

This is a tested local project foundation. A public deployment still needs environment-specific HTTPS, request/body rate limits, monitoring, backups, email verification/account recovery and capacity testing. Five failed logins per email in 15 minutes trigger a lockout. Passwords are salted scrypt hashes; session tokens are random, expire after an hour, are revocable and are stored only as SHA-256 hashes. SQLite uses foreign keys, WAL, parameterized queries and serialized write transactions. Multi-server deployment needs a shared database and centralized scheduling.

Framework reference: https://fastapi.tiangolo.com/tutorial/security/ . This application uses revocable opaque bearer sessions rather than JWT.

## Frontend verification

All 32 Python integration tests passed. The frontend also passed a DOM integration workflow against a running isolated backend: account creation, vehicle creation, three refills including a partial fill, 15 km/l mileage, reminders, service completion, yearly spending, theme switching, navigation and logout. JavaScript syntax was checked. The DOM test substitutes the WebGL renderer and does not verify GPU rendering or visual layout. The environment’s browser cannot open the local app; live visual/3D inspection remains a local-browser check.

The source model, Three.js modules and Draco decoders are bundled and their routes checked. For 3D rotation, use a browser with WebGL2 enabled (recent Chrome, Edge, Firefox or Safari). See `THIRD_PARTY_NOTICES.md` for attribution and licenses.

Optional DOM workflow: install `jsdom@26.1.0` in a development environment, start the app with a separate disposable `DATABASE_PATH`, then run `node tests/frontend_check.cjs`. This creates test records. It substitutes the 3D renderer and must not be run against your personal database.

Additional optional QA: install `jsdom@26.1.0` and `three@0.180.0` in a disposable development environment. Run `node tests/demo_frontend_check.cjs` against an isolated seeded app; run `node tests/viewer_geometry_check.mjs` from the project root to inspect all five model geometries, colours, batching and OrbitControls. Bitmap decoding and GPU rendering are substituted in these checks.
