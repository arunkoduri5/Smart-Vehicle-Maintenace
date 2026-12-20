from datetime import date
from app.core import efficiency_trend, monthly_expenses, vehicle_insights
from test_api import client, signup, vehicle, fill


def readings(distances, quantities):
    result = [{'log_id':1,'odometer':1000,'is_full_tank':1,'litres_ml':30000,'total_cost_cents':300000,'date':'2026-01-01'}]
    odometer = 1000
    for index, (distance, quantity) in enumerate(zip(distances,quantities), start=2):
        odometer += distance
        result.append({'log_id':index,'odometer':odometer,'is_full_tank':1,'litres_ml':quantity*1000,
                       'total_cost_cents':quantity*10000,'date':'2026-01-02'})
    return result


def test_trend_requires_two_intervals():
    trend = efficiency_trend(readings([150],[10]))
    assert trend['status'] == 'insufficient_data'
    assert trend['available_completed_intervals'] == 1


def test_drop_threshold_exact():
    trend = efficiency_trend(readings([200,170],[10,10]))
    assert trend['status'] == 'declining'
    assert trend['change_percent'] == -15.0
    assert efficiency_trend(readings([200,171],[10,10]))['status'] == 'stable'


def test_trend_weighted_baseline_and_three_interval_limit():
    trend = efficiency_trend(readings([900,100,400,300,250],[10,10,20,10,10]))
    assert trend['baseline_interval_count'] == 3
    assert trend['baseline_km_per_litre'] == 20.0
    assert trend['latest_km_per_litre'] == 25.0
    assert trend['status'] == 'improving'
    assert trend['change_percent'] == 25.0


def test_recommendations_due_and_completed():
    v = {'vehicle_id':1,'current_odometer':3000}
    schedules = [{'schedule_id':1,'service_type':'Oil','due_date':'2026-01-01','due_odometer':10000,'status':'pending'},
                 {'schedule_id':2,'service_type':'Tyres','due_date':None,'due_odometer':1000,'status':'completed'}]
    result = vehicle_insights(v,readings([200,150],[10,10]),schedules,today=date(2026,1,1))
    assert {x['code'] for x in result['recommendations']} == {'MAINTENANCE_DUE','EFFICIENCY_DROP','DRIVING_HABITS'}
    assert [x['schedule_id'] for x in result['recommendations'] if 'schedule_id' in x] == [1]


def test_monthly_expenses_include_all_purchases_and_year_filter():
    fuel = readings([100],[10])
    fuel.append({'date':'2025-12-31','total_cost_cents':999,'litres_ml':1000})
    services = [{'date':'2026-02-01','cost_cents':5555},{'date':'2025-12-31','cost_cents':999}]
    result = monthly_expenses(fuel,services,2026)
    assert len(result['months']) == 12
    assert result['months'][0]['fuel_cost'] == '4000.00'
    assert result['months'][0]['purchased_litres'] == '40.000'
    assert result['months'][1]['service_cost'] == '55.55'
    assert result['annual_total_cost'] == '4055.55'
    assert result['months'][2]['total_cost'] == '0.00'


def test_empty_expenses():
    result = monthly_expenses([],[],2026)
    assert result['annual_total_cost'] == '0.00'
    assert all(x['fuel_entries'] == 0 for x in result['months'])


def test_analysis_api_and_ownership(client):
    headers = signup(client)
    other = signup(client,'other@example.com')
    vid = vehicle(client,headers)
    for odo,litres in [(1000,'20'),(1200,'10'),(1350,'10')]:
        assert fill(client,headers,vid,odo,litres).status_code == 201
    path = f'/api/vehicles/{vid}'
    result = client.get(path+'/insights',headers=headers)
    assert result.status_code == 200
    assert result.json()['trend']['status'] == 'declining'
    report = client.get(path+'/expenses',headers=headers,params={'year':date.today().year}).json()
    assert report['annual_fuel_cost'] == '4000.00'
    assert report['currency'] == 'INR'
    for suffix in ['/insights','/expenses']:
        assert client.get(path+suffix,headers=other).status_code == 404
    assert client.get(path+'/expenses',headers=headers,params={'year':0}).status_code == 422
