from test_api import client


def test_all_frontend_routes_serve_same_app(client):
    for route in ['/', '/vehicle', '/fuel', '/maintenance', '/reports', '/notifications']:
        response = client.get(route)
        assert response.status_code == 200
        assert response.headers['content-type'].startswith('text/html')
        assert 'Motorcare' in response.text and '/app.js' in response.text
    assert client.get('/unknown-page').status_code == 404


def test_local_viewer_assets(client):
    for route in ['/app.js','/styles.css','/viewer.js','/assets/cars/bmw-m4.glb',
                  '/assets/favicon.svg','/assets/bmw-m4-preview.png','/vendor/three/three.module.js',
                  '/vendor/three/three.core.min.js','/vendor/three/addons/controls/OrbitControls.js',
                  '/vendor/three/draco/draco_decoder.wasm','/vendor/three/draco/draco_wasm_wrapper.js']:
        response = client.get(route)
        assert response.status_code == 200, route
        assert len(response.content) > 10, route
    assert client.get('/assets/cars/bmw-m4.glb').content[:4] == b'glTF'


def test_frontend_cannot_read_backend_source(client):
    for path in ['/assets/../app/security.py','/vendor/../../app/db.py','/.env','/data/vehicles.sqlite3']:
        assert client.get(path).status_code == 404
