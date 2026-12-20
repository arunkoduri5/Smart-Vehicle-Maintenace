import json
import struct
from pathlib import Path
from test_api import client, signup
from app.db import connect


def test_demo_garage_has_independent_history_and_is_idempotent(client):
    headers = signup(client)
    assert client.post('/api/demo/seed').status_code == 401
    assert client.post('/api/demo/seed', headers=headers).json()['created'] == 15
    vehicles = client.get('/api/vehicles', headers=headers).json()
    assert len(vehicles) == 15
    assert len({v['registration_number'] for v in vehicles}) == 15
    assert len({v['viewer_model'] for v in vehicles}) == 5
    assert len({v['color'] for v in vehicles}) == 3
    for v in vehicles:
        base = f"/api/vehicles/{v['vehicle_id']}"
        logs = client.get(base+'/fuel-logs', headers=headers).json()
        assert len(logs) == 6
        assert max(log['odometer'] for log in logs) == v['current_odometer']
        assert len(client.get(base+'/service-records', headers=headers).json()) == 2
        assert len(client.get(base+'/maintenance-schedules', headers=headers).json()) == 4
        efficiency = client.get(base+'/efficiency', headers=headers).json()
        assert efficiency['status'] == 'available'
    assert len(client.get('/api/notifications?limit=100', headers=headers).json()) == 30
    assert client.post('/api/demo/seed', headers=headers).json()['created'] == 0
    assert len(client.get('/api/vehicles', headers=headers).json()) == 15


def test_demo_seed_preserves_existing_records_and_is_owner_scoped(client):
    owner = signup(client)
    custom = client.post('/api/vehicles', headers=owner, json=dict(registration_number='OWN123', brand='Honda', model='City', fuel_type='petrol', current_odometer=100)).json()
    client.post('/api/demo/seed', headers=owner)
    assert client.get(f"/api/vehicles/{custom['vehicle_id']}", headers=owner).json()['current_odometer'] == 100
    other = signup(client, email='other@example.com')
    assert client.post('/api/demo/seed', headers=other).json()['created'] == 15
    a = client.get('/api/vehicles', headers=owner).json()
    b = client.get('/api/vehicles', headers=other).json()
    assert len(a) == 16 and len(b) == 15
    assert not {v['registration_number'] for v in a} & {v['registration_number'] for v in b}
    assert client.patch(f"/api/vehicles/{a[0]['vehicle_id']}/appearance", headers=other, json={'color':'#ffffff'}).status_code == 404


def test_color_persistence_and_model_validation(client):
    headers = signup(client)
    body = dict(registration_number='BMW123', brand='BMW', model='M4 Competition', fuel_type='petrol', current_odometer=100, color='#aa1122')
    v = client.post('/api/vehicles', headers=headers, json=body).json()
    assert v['viewer_model'] == 'bmw-m4' and v['color'] == '#aa1122'
    url = f"/api/vehicles/{v['vehicle_id']}/appearance"
    assert client.patch(url, headers=headers, json={'color':'#ABCDEF'}).json()['color'] == '#abcdef'
    assert client.get(f"/api/vehicles/{v['vehicle_id']}", headers=headers).json()['color'] == '#abcdef'
    assert client.patch(url, headers=headers, json={'color':'red; background:url(x)'}).status_code == 422
    body.update(registration_number='BAD123', viewer_model='toyota-supra')
    assert client.post('/api/vehicles', headers=headers, json=body).status_code == 422


def test_every_catalog_asset_has_the_declared_paint_and_license(client):
    catalog = client.get('/api/catalog').json()
    assert len(catalog) == 5
    for model in catalog:
        raw = client.get(model['asset']).content
        assert raw[:4] == b'glTF'
        n = struct.unpack_from('<I', raw, 12)[0]
        gltf = json.loads(raw[20:20+n])
        names = {m['name'] for m in gltf['materials']}
        assert set(model['paint_materials']) <= names
        assert set(model['glass_materials']) <= names
        assert gltf['asset']['extras']['license'] == model['license']
