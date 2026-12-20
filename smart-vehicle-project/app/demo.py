"""Synthetic, owner-scoped demo records. No personal data or published MPG claims."""
from datetime import date, timedelta
from random import Random
from .catalog import CATALOG

DEMO_EMAIL = 'demo@motorcare.invalid'
DEMO_PASSWORD = 'MotorcareDemo2026!'
COLORS = [('Ocean blue', '#245673'), ('Alpine white', '#e5e7e8'), ('Crimson red', '#991e2b')]


def seed_garage(db, user_id):
    rng = Random(260930 + user_id)
    today = date.today()
    created = 0
    for model_index, model in enumerate(CATALOG):
        for color_index, (_, color) in enumerate(COLORS):
            key = f"garage-v1-{model['id']}-{color_index}"
            if db.execute('SELECT 1 FROM vehicles WHERE user_id=? AND demo_key=?', (user_id, key)).fetchone():
                continue
            ordinal = model_index * 3 + color_index
            registration = f'DEMO{user_id:06d}{ordinal:02d}'
            start = rng.randint(8000, 55000)
            odometer = start
            fuel_rows = []
            mileage = rng.uniform(8, 13)
            for i, days in enumerate([105, 84, 63, 42, 21, 2]):
                litres_ml = rng.randint(22000, 45000) if i not in (1, 4) else rng.randint(8000, 16000)
                if i:
                    odometer += round(litres_ml / 1000 * mileage)
                price = rng.randint(10100, 10800)
                total = (litres_ml * price + 500) // 1000
                fuel_rows.append(((today - timedelta(days=days)).isoformat(), odometer, litres_ml, price, total, int(i not in (1, 4))))
            cursor = db.execute('INSERT INTO vehicles(user_id,registration_number,brand,model,fuel_type,current_odometer,color,viewer_model,demo_key) VALUES(?,?,?,?,?,?,?,?,?)',
                                (user_id, registration, model['brand'], model['model'], 'petrol', odometer, color, model['id'], key))
            vehicle_id = cursor.lastrowid
            db.executemany('INSERT INTO fuel_logs(vehicle_id,date,odometer,litres_ml,price_per_litre_cents,total_cost_cents,is_full_tank) VALUES(?,?,?,?,?,?,?)',
                           [(vehicle_id, *row) for row in fuel_rows])
            completed_service = None
            for kind, days, reading in [('Oil and filter change', 90, start + 50), ('Brake inspection', 35, fuel_rows[3][1])]:
                service = db.execute('INSERT INTO service_records(vehicle_id,service_type,date,odometer,cost_cents,notes) VALUES(?,?,?,?,?,?)',
                                     (vehicle_id, kind, (today - timedelta(days=days)).isoformat(), reading, rng.randint(250000, 950000), 'Synthetic demo record for project testing.'))
                if completed_service is None:
                    completed_service = service.lastrowid
            db.execute('INSERT INTO maintenance_schedules(vehicle_id,service_type,due_date,due_odometer,status,completed_service_id) VALUES(?,?,?,?,?,?)',
                       (vehicle_id, 'Oil and filter change', (today-timedelta(days=90)).isoformat(), start+50, 'completed', completed_service))
            for kind, days, distance in [('Tyre inspection', -3, -100), ('Air filter check', 4, 200), ('General service', 35, 5000)]:
                db.execute('INSERT INTO maintenance_schedules(vehicle_id,service_type,due_date,due_odometer) VALUES(?,?,?,?)',
                           (vehicle_id, kind, (today+timedelta(days=days)).isoformat(), odometer+distance))
            created += 1
    return created
