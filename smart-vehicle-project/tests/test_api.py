from datetime import date, timedelta
import time
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.db import connect, migrate
from app.services import refresh_reminders

@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv('DATABASE_PATH',str(tmp_path / 'test.sqlite3'))
    with TestClient(app) as client:
        yield client


def signup(client, email='arun@example.com'):
    response = client.post('/api/auth/register',json={'name':'Arun','email':email,'password':'SafePassword123'})
    assert response.status_code == 201, response.text
    return {'Authorization':'Bearer '+response.json()['access_token']}


def vehicle(client, headers, registration='TS04AB1234'):
    response = client.post('/api/vehicles',headers=headers,json={'registration_number':registration,'brand':'Honda',
                        'model':'City','fuel_type':'petrol','current_odometer':1000})
    assert response.status_code == 201, response.text
    return response.json()['vehicle_id']


def fill(client, headers, vid, odometer, litres='10.000', full=True, **overrides):
    body = {'date':date.today().isoformat(),'odometer':odometer,'litres':litres,
            'price_per_litre':'100.00','is_full_tank':full,**overrides}
    return client.post(f'/api/vehicles/{vid}/fuel-logs',headers=headers,json=body)


def test_auth_and_logout(client):
    headers = signup(client)
    response = client.get('/api/auth/me',headers=headers)
    assert response.json()['email'] == 'arun@example.com'
    assert 'password_hash' not in response.text
    assert client.get('/api/vehicles').status_code == 401
    assert client.post('/api/auth/logout',headers=headers).status_code == 204
    assert client.get('/api/auth/me',headers=headers).status_code == 401


def test_duplicates_and_password_storage(client):
    signup(client)
    assert client.post('/api/auth/register',json={'name':'A','email':'ARUN@example.com','password':'SafePassword123'}).status_code == 409
    with connect() as db:
        saved = db.execute('SELECT password_hash FROM users').fetchone()[0]
        assert saved.startswith('scrypt$') and 'SafePassword123' not in saved
    assert client.post('/api/auth/login',json={'email':'arun@example.com','password':'SafePassword123'}).status_code == 200


def test_failed_login_throttle(client):
    signup(client)
    for _ in range(5):
        assert client.post('/api/auth/login',json={'email':'arun@example.com','password':'WrongPassword123'}).status_code == 401
    assert client.post('/api/auth/login',json={'email':'arun@example.com','password':'SafePassword123'}).status_code == 429


def test_expired_session(client):
    headers = signup(client)
    with connect(write=True) as db:
        db.execute('UPDATE sessions SET expires_at=?',(int(time.time())-1,))
    assert client.get('/api/auth/me',headers=headers).status_code == 401


def test_ownership(client):
    owner, other = signup(client), signup(client,'other@example.com')
    vid = vehicle(client,owner)
    for suffix in ['', '/fuel-logs','/efficiency','/service-records','/maintenance-schedules','/summary']:
        assert client.get(f'/api/vehicles/{vid}{suffix}',headers=other).status_code == 404
    assert fill(client,other,vid,1000).status_code == 404
    assert client.patch(f'/api/vehicles/{vid}/odometer',headers=other,json={'current_odometer':1500}).status_code == 404
    assert client.delete(f'/api/vehicles/{vid}',headers=other).status_code == 404
    assert client.get('/api/vehicles',headers=other).json() == []


def test_full_tank_partial_fills_and_costs(client):
    headers = signup(client)
    vid = vehicle(client,headers)
    assert fill(client,headers,vid,1000,'30.000').status_code == 201
    assert fill(client,headers,vid,1100,'5.000',False).status_code == 201
    assert fill(client,headers,vid,1300,'15.000').status_code == 201
    result = client.get(f'/api/vehicles/{vid}/efficiency',headers=headers).json()
    assert result['average_km_per_litre'] == 15.0
    assert result['average_fuel_cost_per_km'] == 6.667
    assert result['measured_fuel_litres'] == '20.000'
    assert result['total_fuel_cost'] == '5000.00'
    assert fill(client,headers,vid,1400,'10.000',False).status_code == 201
    result = client.get(f'/api/vehicles/{vid}/efficiency',headers=headers).json()
    assert result['average_km_per_litre'] == 15.0
    assert result['unmeasured_tail_litres'] == '10.000'


def test_weighted_average(client):
    headers = signup(client)
    vid = vehicle(client,headers)
    for odo, litres in [(1000,'10'),(1100,'10'),(1500,'20')]:
        assert fill(client,headers,vid,odo,litres).status_code == 201
    result = client.get(f'/api/vehicles/{vid}/efficiency',headers=headers).json()
    assert result['average_km_per_litre'] == 16.667


def test_no_fake_mileage(client):
    headers = signup(client)
    vid = vehicle(client,headers)
    fill(client,headers,vid,1000,full=False)
    fill(client,headers,vid,1100)
    result = client.get(f'/api/vehicles/{vid}/efficiency',headers=headers).json()
    assert result['status'] == 'insufficient_data'
    assert result['average_km_per_litre'] is None


def test_decimal_rounding(client):
    headers = signup(client)
    vid = vehicle(client,headers)
    response = fill(client,headers,vid,1000,'1.005',price_per_litre='1.00')
    assert response.status_code == 201
    assert response.json()['total_cost'] == '1.01'
    assert response.json()['litres'] == '1.005'


def test_bad_input_and_odometer(client):
    headers = signup(client)
    vid = vehicle(client,headers)
    assert fill(client,headers,vid,999).status_code == 409
    assert fill(client,headers,vid,1000,litres='0').status_code == 422
    assert fill(client,headers,vid,1000,litres='1.0001').status_code == 422
    assert fill(client,headers,vid,1000,date=(date.today()+timedelta(days=1)).isoformat()).status_code == 422
    assert fill(client,headers,vid,1000,total_cost='5').status_code == 422
    assert fill(client,headers,vid,1000).status_code == 201
    assert fill(client,headers,vid,1000).status_code == 409
    assert client.patch(f'/api/vehicles/{vid}/odometer',headers=headers,json={'current_odometer':999}).status_code == 409
    assert client.get('/api/vehicles',headers=headers,params={'limit':101}).status_code == 422


def test_date_order(client):
    headers = signup(client)
    vid = vehicle(client,headers)
    fill(client,headers,vid,1000)
    assert fill(client,headers,vid,1100,date=(date.today()-timedelta(days=1)).isoformat()).status_code == 409


def test_reminder_transitions_and_deduplication(client):
    headers = signup(client)
    vid = vehicle(client,headers)
    schedule = client.post(f'/api/vehicles/{vid}/maintenance-schedules',headers=headers,
                          json={'service_type':'Oil change','due_odometer':1600}).json()
    assert client.get('/api/notifications',headers=headers).json() == []
    assert client.patch(f'/api/vehicles/{vid}/odometer',headers=headers,json={'current_odometer':1200}).status_code == 200
    assert refresh_reminders() == 0
    assert len(client.get('/api/notifications',headers=headers).json()) == 1
    client.patch(f'/api/vehicles/{vid}/odometer',headers=headers,json={'current_odometer':1600})
    notifications = client.get('/api/notifications',headers=headers).json()
    assert {n['kind'] for n in notifications} == {'upcoming','due'}
    assert refresh_reminders() == 0
    response = client.post(f'/api/vehicles/{vid}/service-records',headers=headers,
                 json={'date':date.today().isoformat(),'odometer':1600,'service_type':'Oil change',
                       'cost':'500.00','schedule_id':schedule['schedule_id']})
    assert response.status_code == 201, response.text
    assert client.get(f'/api/vehicles/{vid}/maintenance-schedules',headers=headers).json()[0]['computed_status'] == 'completed'
    assert all(n['is_read'] for n in client.get('/api/notifications',headers=headers).json())
    assert client.get(f'/api/vehicles/{vid}/summary',headers=headers).json()['service_cost'] == '500.00'


def test_date_trigger_and_notification_ownership(client):
    headers, other = signup(client), signup(client,'other@example.com')
    vid = vehicle(client,headers)
    client.post(f'/api/vehicles/{vid}/maintenance-schedules',headers=headers,
                json={'service_type':'Inspection','due_date':date.today().isoformat(),'due_odometer':50000})
    notification = client.get('/api/notifications',headers=headers).json()[0]
    assert notification['kind'] == 'due'
    assert client.patch(f"/api/notifications/{notification['notification_id']}/read",headers=other).status_code == 404
    assert client.patch(f"/api/notifications/{notification['notification_id']}/read",headers=headers).status_code == 200


def test_schedule_validation_and_edit(client):
    headers = signup(client)
    vid = vehicle(client,headers)
    path = f'/api/vehicles/{vid}/maintenance-schedules'
    assert client.post(path,headers=headers,json={'service_type':'Oil'}).status_code == 422
    schedule = client.post(path,headers=headers,json={'service_type':'Oil','due_odometer':1000}).json()
    assert len(client.get('/api/notifications',headers=headers).json()) == 1
    assert client.put(f"{path}/{schedule['schedule_id']}",headers=headers,
                      json={'service_type':'Oil','due_odometer':10000}).status_code == 200
    assert client.get('/api/notifications',headers=headers).json() == []


def test_completion_vehicle_and_type_checks(client):
    headers = signup(client)
    vid = vehicle(client,headers)
    other_vid = vehicle(client,headers,'TS04XY4321')
    schedule = client.post(f'/api/vehicles/{vid}/maintenance-schedules',headers=headers,
                           json={'service_type':'Oil','due_odometer':1500}).json()
    body = {'date':date.today().isoformat(),'odometer':1500,'cost':'300','service_type':'Oil','schedule_id':schedule['schedule_id']}
    assert client.post(f'/api/vehicles/{other_vid}/service-records',headers=headers,json=body).status_code == 404
    assert client.post(f'/api/vehicles/{vid}/service-records',headers=headers,json={**body,'service_type':'Tyres'}).status_code == 422
    assert client.get(f'/api/vehicles/{vid}/service-records',headers=headers).json() == []


def test_foreign_keys_cascade_and_migration(client):
    headers = signup(client)
    vid = vehicle(client,headers)
    fill(client,headers,vid,1000)
    client.post(f'/api/vehicles/{vid}/maintenance-schedules',headers=headers,json={'service_type':'Oil','due_odometer':1000})
    assert client.delete(f'/api/vehicles/{vid}',headers=headers).status_code == 204
    with connect() as db:
        for table in ['vehicles','fuel_logs','maintenance_schedules','notifications']:
            assert db.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0] == 0
        assert db.execute('PRAGMA foreign_key_check').fetchall() == []
    migrate()
    assert client.get('/health').status_code == 200


def test_openapi(client):
    schema = client.get('/openapi.json').json()
    assert '/api/vehicles/{vehicle_id}/efficiency' in schema['paths']
    assert schema['components']['securitySchemes']['HTTPBearer']['scheme'] == 'bearer'


def test_registration_normalization(client):
    headers = signup(client)
    body = {'registration_number':'---','brand':'Honda','model':'City','fuel_type':'petrol','current_odometer':0}
    assert client.post('/api/vehicles',headers=headers,json=body).status_code == 422
    body['registration_number'] = 'ts 04-ab 1234'
    response = client.post('/api/vehicles',headers=headers,json=body)
    assert response.status_code == 201
    assert response.json()['registration_number'] == 'TS04AB1234'
