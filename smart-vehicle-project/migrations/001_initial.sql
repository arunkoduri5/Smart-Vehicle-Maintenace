CREATE TABLE users (
 user_id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE,
 password_hash TEXT NOT NULL
);
CREATE TABLE sessions (
 token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
 expires_at INTEGER NOT NULL
);
CREATE TABLE vehicles (
 vehicle_id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
 registration_number TEXT NOT NULL UNIQUE, brand TEXT NOT NULL, model TEXT NOT NULL,
 fuel_type TEXT NOT NULL CHECK(fuel_type IN ('petrol','diesel','cng','hybrid')),
 current_odometer INTEGER NOT NULL CHECK(current_odometer >= 0)
);
CREATE TABLE fuel_logs (
 log_id INTEGER PRIMARY KEY, vehicle_id INTEGER NOT NULL REFERENCES vehicles(vehicle_id) ON DELETE CASCADE,
 date TEXT NOT NULL, odometer INTEGER NOT NULL CHECK(odometer >= 0),
 litres_ml INTEGER NOT NULL CHECK(litres_ml > 0), price_per_litre_cents INTEGER NOT NULL CHECK(price_per_litre_cents > 0),
 total_cost_cents INTEGER NOT NULL CHECK(total_cost_cents > 0),
 is_full_tank INTEGER NOT NULL CHECK(is_full_tank IN (0,1)), UNIQUE(vehicle_id,odometer)
);
CREATE TABLE service_records (
 service_id INTEGER PRIMARY KEY, vehicle_id INTEGER NOT NULL REFERENCES vehicles(vehicle_id) ON DELETE CASCADE,
 service_type TEXT NOT NULL, date TEXT NOT NULL, odometer INTEGER NOT NULL CHECK(odometer >= 0),
 cost_cents INTEGER NOT NULL CHECK(cost_cents >= 0), notes TEXT NOT NULL DEFAULT ''
);
CREATE TABLE maintenance_schedules (
 schedule_id INTEGER PRIMARY KEY, vehicle_id INTEGER NOT NULL REFERENCES vehicles(vehicle_id) ON DELETE CASCADE,
 service_type TEXT NOT NULL, due_date TEXT, due_odometer INTEGER CHECK(due_odometer >= 0),
 status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','completed')),
 completed_service_id INTEGER REFERENCES service_records(service_id),
 CHECK(due_date IS NOT NULL OR due_odometer IS NOT NULL)
);
CREATE TABLE notifications (
 notification_id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
 vehicle_id INTEGER NOT NULL REFERENCES vehicles(vehicle_id) ON DELETE CASCADE,
 schedule_id INTEGER NOT NULL REFERENCES maintenance_schedules(schedule_id) ON DELETE CASCADE,
 kind TEXT NOT NULL CHECK(kind IN ('upcoming','due')), message TEXT NOT NULL,
 created_at TEXT NOT NULL, is_read INTEGER NOT NULL DEFAULT 0 CHECK(is_read IN (0,1)),
 UNIQUE(schedule_id,kind)
);
CREATE INDEX ix_fuel_vehicle_date ON fuel_logs(vehicle_id,date,odometer);
CREATE INDEX ix_service_vehicle ON service_records(vehicle_id,date);
CREATE INDEX ix_schedule_vehicle_status ON maintenance_schedules(vehicle_id,status);
CREATE INDEX ix_notifications_user ON notifications(user_id,notification_id);
CREATE INDEX ix_sessions_expiry ON sessions(expires_at);
CREATE TABLE login_attempts (email TEXT PRIMARY KEY, failures INTEGER NOT NULL, window_start INTEGER NOT NULL);
