"""Deterministic business rules, independent of HTTP and persistence."""
from datetime import date
from decimal import Decimal
from .services import calculate_efficiency, maintenance_state, money

DROP_THRESHOLD_PERCENT = Decimal('15')


def ratio(distance, fuel_litres):
    return Decimal(distance) / Decimal(fuel_litres)


def efficiency_trend(fuel_rows):
    calculation = calculate_efficiency(fuel_rows)
    intervals = calculation['intervals']
    if len(intervals) < 2:
        return {'status':'insufficient_data', 'required_completed_intervals':2,
                'available_completed_intervals':len(intervals), 'latest_km_per_litre':None,
                'baseline_km_per_litre':None, 'change_percent':None,
                'drop_threshold_percent':float(DROP_THRESHOLD_PERCENT)}
    # Use up to three PREVIOUS intervals, weighted by fuel, as the baseline.
    previous = intervals[max(0,len(intervals)-4):-1]
    baseline = ratio(sum(x['distance_km'] for x in previous),
                     sum((Decimal(x['fuel_litres']) for x in previous),Decimal(0)))
    latest = ratio(intervals[-1]['distance_km'],intervals[-1]['fuel_litres'])
    change = (latest-baseline) / baseline * 100
    return {'status':'declining' if change <= -DROP_THRESHOLD_PERCENT else
                    'improving' if change >= DROP_THRESHOLD_PERCENT else 'stable',
            'baseline_interval_count':len(previous),
            'latest_km_per_litre':round(float(latest),3),
            'baseline_km_per_litre':round(float(baseline),3),
            'change_percent':round(float(change),2),
            'drop_threshold_percent':float(DROP_THRESHOLD_PERCENT)}


def vehicle_insights(vehicle, fuel_rows, schedules, today=None):
    today = today or date.today()
    trend = efficiency_trend(fuel_rows)
    recommendations = []
    for schedule in schedules:
        state = maintenance_state(schedule,vehicle['current_odometer'],today)
        if state not in ('due','upcoming'):
            continue
        recommendations.append({
            'code':'MAINTENANCE_DUE' if state == 'due' else 'MAINTENANCE_UPCOMING',
            'priority':'high' if state == 'due' else 'medium',
            'schedule_id':schedule['schedule_id'],
            'message':f"{'Arrange' if state == 'due' else 'Plan'} {schedule['service_type']} for this vehicle.",
            'evidence':{'due_date':schedule['due_date'],'due_odometer':schedule['due_odometer'],
                        'current_odometer':vehicle['current_odometer'],'state':state}})
    if trend['status'] == 'declining':
        recommendations.append({'code':'EFFICIENCY_DROP','priority':'medium',
            'message':'Mileage has fallen. Check refill records, tyre pressure against the manufacturer guidance, '
                      'driving conditions and scheduled maintenance. Seek a mechanic if the drop persists.',
            'evidence':trend})
    if trend['status'] == 'insufficient_data':
        recommendations.append({'code':'MORE_FUEL_DATA','priority':'info',
            'message':'Record at least three full-tank readings, including all partial refills, to compare two mileage intervals.',
            'evidence':trend})
    recommendations.append({'code':'DRIVING_HABITS','priority':'info',
        'message':'Use smooth acceleration, avoid unnecessary idling and carry only needed loads. '
                  'Follow the vehicle manufacturer service schedule.',
        'evidence':{'basis':'general guidance; no predicted savings or fault diagnosis'}})
    return {'vehicle_id':vehicle['vehicle_id'],'trend':trend,'recommendations':recommendations,
            'analysis_type':'rule_based','notice':'Refill-based estimates vary with tank filling, traffic, load and driving conditions.'}


def monthly_expenses(fuel_rows, service_rows, year):
    months = {month:{'month':f'{year}-{month:02d}','fuel_cents':0,'service_cents':0,
                    'litres_ml':0,'fuel_entries':0,'service_entries':0} for month in range(1,13)}
    for row in fuel_rows:
        d = date.fromisoformat(row['date'])
        if d.year == year:
            bucket = months[d.month]
            bucket['fuel_cents'] += row['total_cost_cents']
            bucket['litres_ml'] += row['litres_ml']
            bucket['fuel_entries'] += 1
    for row in service_rows:
        d = date.fromisoformat(row['date'])
        if d.year == year:
            bucket = months[d.month]
            bucket['service_cents'] += row['cost_cents']
            bucket['service_entries'] += 1
    result = []
    for row in months.values():
        result.append({'month':row['month'],'fuel_cost':money(row['fuel_cents']),
            'service_cost':money(row['service_cents']),
            'total_cost':money(row['fuel_cents']+row['service_cents']),
            'purchased_litres':format(Decimal(row['litres_ml'])/1000,'.3f'),
            'fuel_entries':row['fuel_entries'],'service_entries':row['service_entries']})
    return {'year':year,'months':result,
            'annual_fuel_cost':money(sum(x['fuel_cents'] for x in months.values())),
            'annual_service_cost':money(sum(x['service_cents'] for x in months.values())),
            'annual_total_cost':money(sum(x['fuel_cents']+x['service_cents'] for x in months.values())),
            'basis':'Recorded purchase/service dates; includes baseline and partial fuel purchases.'}
