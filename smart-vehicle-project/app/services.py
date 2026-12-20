from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from fastapi import HTTPException
from .db import connect


def cents(amount):
    return int((Decimal(amount) * 100).quantize(Decimal('1'), rounding=ROUND_HALF_UP))


def money(value):
    return format(Decimal(value) / 100, '.2f')


def owned_vehicle(db, vehicle_id, user_id):
    row = db.execute('SELECT * FROM vehicles WHERE vehicle_id=? AND user_id=?', (vehicle_id,user_id)).fetchone()
    if row is None:
        raise HTTPException(404, 'Vehicle not found')
    return dict(row)


def fuel_view(row):
    result = dict(row)
    result['litres'] = format(Decimal(result.pop('litres_ml')) / 1000, '.3f')
    result['price_per_litre'] = money(result.pop('price_per_litre_cents'))
    result['total_cost'] = money(result.pop('total_cost_cents'))
    result['is_full_tank'] = bool(result['is_full_tank'])
    return result


def service_view(row):
    result = dict(row)
    result['cost'] = money(result.pop('cost_cents'))
    return result


def maintenance_state(schedule, odometer, today=None):
    today = today or date.today()
    if schedule['status'] == 'completed':
        return 'completed'
    days = (date.fromisoformat(schedule['due_date']) - today).days if schedule['due_date'] else None
    km = schedule['due_odometer'] - odometer if schedule['due_odometer'] is not None else None
    if (days is not None and days <= 0) or (km is not None and km <= 0):
        return 'due'
    if (days is not None and days <= 7) or (km is not None and km <= 500):
        return 'upcoming'
    return 'pending'


def refresh_reminders(user_id=None):
    created = 0
    with connect(write=True) as db:
        sql = ('SELECT s.*,v.user_id,v.current_odometer,v.registration_number FROM maintenance_schedules s '
               'JOIN vehicles v ON v.vehicle_id=s.vehicle_id WHERE s.status=\'pending\'')
        params = ()
        if user_id is not None:
            sql += ' AND v.user_id=?'
            params = (user_id,)
        for row in db.execute(sql, params).fetchall():
            kind = maintenance_state(row, row['current_odometer'])
            if kind not in ('upcoming','due'):
                continue
            message = f"{row['service_type']} is {kind} for {row['registration_number']}."
            created += db.execute('INSERT OR IGNORE INTO notifications(user_id,vehicle_id,schedule_id,kind,message,created_at) '
                                  'VALUES(?,?,?,?,?,?)', (row['user_id'],row['vehicle_id'],row['schedule_id'],kind,message,
                                                        datetime.now(timezone.utc).isoformat())).rowcount
    return created


def calculate_efficiency(rows):
    intervals = []
    anchor = None
    litres_ml = cost = 0
    for row in rows:
        if anchor is None:
            if row['is_full_tank']:
                anchor = row
            continue
        litres_ml += row['litres_ml']
        cost += row['total_cost_cents']
        if row['is_full_tank']:
            distance = row['odometer'] - anchor['odometer']
            intervals.append({'from_log_id':anchor['log_id'], 'to_log_id':row['log_id'],
                              'distance_km':distance, 'fuel_litres':format(Decimal(litres_ml)/1000,'.3f'),
                              'fuel_cost':money(cost),
                              'km_per_litre':round(distance * 1000 / litres_ml, 3),
                              'cost_per_km':round(cost / 100 / distance, 3)})
            anchor = row
            litres_ml = cost = 0
    distance = sum(x['distance_km'] for x in intervals)
    fuel = sum((Decimal(x['fuel_litres']) for x in intervals), Decimal(0))
    interval_cost = sum((Decimal(x['fuel_cost']) for x in intervals), Decimal(0))
    return {'status':'available' if intervals else 'insufficient_data', 'intervals':intervals,
            'measured_distance_km':distance, 'measured_fuel_litres':format(fuel,'.3f'),
            'average_km_per_litre':round(float(Decimal(distance)/fuel),3) if fuel else None,
            'average_fuel_cost_per_km':round(float(interval_cost/distance),3) if distance else None,
            'total_fuel_cost':money(sum(x['total_cost_cents'] for x in rows)),
            'unmeasured_tail_litres':format(Decimal(litres_ml)/1000,'.3f'),
            'method':'Full tank to full tank; includes all intervening partial fills, excludes baseline fill.'}
