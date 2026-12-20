import asyncio
import logging
import os
import sqlite3
import time
from contextlib import asynccontextmanager, suppress
from typing import Annotated
from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from .db import connect, migrate
from .models import Appearance, Credentials, Fuel, OdometerUpdate, Register, Schedule, Service, Vehicle
from .catalog import CATALOG
from .demo import seed_garage
from .security import bearer, current_user, issue_session, password_hash, token_hash, verify_password
from .services import (calculate_efficiency, cents, fuel_view, maintenance_state, money,
                       owned_vehicle, refresh_reminders, service_view)

logger = logging.getLogger(__name__)

async def reminder_worker():
    while True:
        try:
            await asyncio.to_thread(refresh_reminders)
        except Exception:
            logger.exception('Reminder refresh failed; retrying next cycle')
        await asyncio.sleep(60)

@asynccontextmanager
async def lifespan(app):
    migrate()
    worker = asyncio.create_task(reminder_worker())
    yield
    worker.cancel()
    with suppress(asyncio.CancelledError):
        await worker

app = FastAPI(title='Smart Vehicle Maintenance & Fuel Efficiency API', version='1.0.0', lifespan=lifespan)
origins = [x.strip() for x in os.getenv('CORS_ORIGINS','http://localhost:3000,http://localhost:5173').split(',') if x.strip()]
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_credentials=False,
                   allow_methods=['GET','POST','PATCH','PUT','DELETE'], allow_headers=['Authorization','Content-Type'])
User = Annotated[dict, Depends(current_user)]
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]

@app.middleware('http')
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['Cache-Control'] = 'no-store'
    return response

@app.exception_handler(sqlite3.IntegrityError)
async def integrity_error(request, exc):
    return JSONResponse(status_code=409, content={'detail':'Duplicate record or database constraint conflict'})

@app.exception_handler(sqlite3.OperationalError)
async def database_error(request, exc):
    logger.error('Database operation failed', exc_info=exc)
    return JSONResponse(status_code=503, content={'detail':'Database temporarily unavailable'})

@app.get('/health', tags=['System'])
def health():
    with connect() as db:
        db.execute('SELECT 1')
    return {'status':'ok'}

@app.post('/api/auth/register', status_code=201, tags=['Authentication'])
def register(body: Register):
    saved = password_hash(body.password)
    with connect(write=True) as db:
        cursor = db.execute('INSERT INTO users(name,email,password_hash) VALUES(?,?,?)',
                            (body.name,body.email,saved))
        return {'user':{'user_id':cursor.lastrowid,'name':body.name,'email':body.email},
                **issue_session(db,cursor.lastrowid)}

@app.post('/api/auth/login', tags=['Authentication'])
def login(body: Credentials):
    now = int(time.time())
    # Persist failed attempts before raising: raising inside a transaction would roll them back.
    with connect(write=True) as db:
        attempt = db.execute('SELECT * FROM login_attempts WHERE email=?',(body.email,)).fetchone()
        blocked = attempt is not None and now-attempt['window_start'] < 900 and attempt['failures'] >= 5
        if blocked:
            result = None
        else:
            row = db.execute('SELECT * FROM users WHERE email=?',(body.email,)).fetchone()
            # Perform equivalent hashing even for unknown users.
            valid = verify_password(body.password,row['password_hash']) if row else bool(password_hash(body.password)) and False
            if valid:
                db.execute('DELETE FROM login_attempts WHERE email=?',(body.email,))
                result = issue_session(db,row['user_id'])
            else:
                failures = attempt['failures']+1 if attempt and now-attempt['window_start'] < 900 else 1
                start = attempt['window_start'] if attempt and now-attempt['window_start'] < 900 else now
                db.execute('INSERT OR REPLACE INTO login_attempts VALUES(?,?,?)',(body.email,failures,start))
                result = None
    if blocked:
        raise HTTPException(429,'Too many failed attempts. Try again in 15 minutes.',headers={'Retry-After':'900'})
    if result is None:
        raise HTTPException(401,'Invalid email or password')
    return result

@app.get('/api/auth/me', tags=['Authentication'])
def me(user: User):
    return user

@app.post('/api/auth/logout', status_code=204, tags=['Authentication'])
def logout(user: User, credentials=Depends(bearer)):
    with connect(write=True) as db:
        db.execute('DELETE FROM sessions WHERE token_hash=?',(token_hash(credentials.credentials),))

@app.post('/api/vehicles', status_code=201, tags=['Vehicles'])
def create_vehicle(body: Vehicle, user: User):
    with connect(write=True) as db:
        cursor = db.execute('INSERT INTO vehicles(user_id,registration_number,brand,model,fuel_type,current_odometer,color,viewer_model) '
                            'VALUES(?,?,?,?,?,?,?,?)',(user['user_id'],body.registration_number,body.brand,body.model,
                                                body.fuel_type,body.current_odometer,body.color,body.viewer_model))
        return owned_vehicle(db,cursor.lastrowid,user['user_id'])

@app.get('/api/catalog', tags=['Vehicles'])
def catalog():
    return CATALOG

@app.post('/api/demo/seed', tags=['Vehicles'])
def load_demo(user: User):
    with connect(write=True) as db:
        count = seed_garage(db, user['user_id'])
    refresh_reminders(user['user_id'])
    return {'created': count, 'message': 'Synthetic sample garage loaded'}

@app.patch('/api/vehicles/{vehicle_id}/appearance', tags=['Vehicles'])
def vehicle_appearance(vehicle_id: int, body: Appearance, user: User):
    with connect(write=True) as db:
        owned_vehicle(db, vehicle_id, user['user_id'])
        db.execute('UPDATE vehicles SET color=? WHERE vehicle_id=?', (body.color.lower(), vehicle_id))
        return owned_vehicle(db, vehicle_id, user['user_id'])

@app.get('/api/vehicles', tags=['Vehicles'])
def vehicles(user: User, limit: Limit=50, offset: Offset=0):
    with connect() as db:
        return [dict(x) for x in db.execute('SELECT * FROM vehicles WHERE user_id=? ORDER BY vehicle_id LIMIT ? OFFSET ?',
                                            (user['user_id'],limit,offset))]

@app.get('/api/vehicles/{vehicle_id}', tags=['Vehicles'])
def vehicle(vehicle_id: int, user: User):
    with connect() as db:
        return owned_vehicle(db,vehicle_id,user['user_id'])

@app.patch('/api/vehicles/{vehicle_id}/odometer', tags=['Vehicles'])
def update_odometer(vehicle_id: int, body: OdometerUpdate, user: User):
    with connect(write=True) as db:
        v = owned_vehicle(db,vehicle_id,user['user_id'])
        if body.current_odometer < v['current_odometer']:
            raise HTTPException(409,'Odometer cannot decrease')
        db.execute('UPDATE vehicles SET current_odometer=? WHERE vehicle_id=?',(body.current_odometer,vehicle_id))
        result = owned_vehicle(db,vehicle_id,user['user_id'])
    refresh_reminders(user['user_id'])
    return result

@app.delete('/api/vehicles/{vehicle_id}', status_code=204, tags=['Vehicles'])
def delete_vehicle(vehicle_id: int, user: User):
    with connect(write=True) as db:
        owned_vehicle(db,vehicle_id,user['user_id'])
        db.execute('DELETE FROM vehicles WHERE vehicle_id=?',(vehicle_id,))

@app.post('/api/vehicles/{vehicle_id}/fuel-logs', status_code=201, tags=['Fuel'])
def add_fuel(vehicle_id: int, body: Fuel, user: User):
    with connect(write=True) as db:
        v = owned_vehicle(db,vehicle_id,user['user_id'])
        previous = db.execute('SELECT * FROM fuel_logs WHERE vehicle_id=? ORDER BY odometer DESC LIMIT 1',(vehicle_id,)).fetchone()
        if body.odometer < v['current_odometer'] or (previous and body.odometer <= previous['odometer']):
            raise HTTPException(409,'Fuel logs must have increasing odometers and be at or above the current odometer')
        if previous and body.date.isoformat() < previous['date']:
            raise HTTPException(409,'Fuel logs must be entered in date order')
        cursor = db.execute('INSERT INTO fuel_logs(vehicle_id,date,odometer,litres_ml,price_per_litre_cents,total_cost_cents,is_full_tank) '
                            'VALUES(?,?,?,?,?,?,?)',(vehicle_id,body.date.isoformat(),body.odometer,int(body.litres*1000),
                                                    cents(body.price_per_litre),cents(body.litres*body.price_per_litre),int(body.is_full_tank)))
        db.execute('UPDATE vehicles SET current_odometer=? WHERE vehicle_id=?',(body.odometer,vehicle_id))
        result = fuel_view(db.execute('SELECT * FROM fuel_logs WHERE log_id=?',(cursor.lastrowid,)).fetchone())
    refresh_reminders(user['user_id'])
    return result

@app.get('/api/vehicles/{vehicle_id}/fuel-logs', tags=['Fuel'])
def fuel_logs(vehicle_id: int, user: User, limit: Limit=50, offset: Offset=0):
    with connect() as db:
        owned_vehicle(db,vehicle_id,user['user_id'])
        return [fuel_view(x) for x in db.execute('SELECT * FROM fuel_logs WHERE vehicle_id=? ORDER BY odometer DESC LIMIT ? OFFSET ?',
                                               (vehicle_id,limit,offset))]

@app.get('/api/vehicles/{vehicle_id}/efficiency', tags=['Fuel'])
def efficiency(vehicle_id: int, user: User):
    with connect() as db:
        owned_vehicle(db,vehicle_id,user['user_id'])
        rows = db.execute('SELECT * FROM fuel_logs WHERE vehicle_id=? ORDER BY odometer',(vehicle_id,)).fetchall()
        return calculate_efficiency(rows)

@app.post('/api/vehicles/{vehicle_id}/service-records', status_code=201, tags=['Maintenance'])
def add_service(vehicle_id: int, body: Service, user: User):
    with connect(write=True) as db:
        v = owned_vehicle(db,vehicle_id,user['user_id'])
        # Historical services are accepted only if they are consistent with fuel history.
        earlier = db.execute('SELECT MAX(odometer) FROM fuel_logs WHERE vehicle_id=? AND date<?',
                              (vehicle_id,body.date.isoformat())).fetchone()[0]
        later = db.execute('SELECT MIN(odometer) FROM fuel_logs WHERE vehicle_id=? AND date>?',
                            (vehicle_id,body.date.isoformat())).fetchone()[0]
        if (earlier is not None and body.odometer < earlier) or (later is not None and body.odometer > later):
            raise HTTPException(409,'Service odometer conflicts with fuel history')
        if body.schedule_id is not None:
            schedule = db.execute('SELECT * FROM maintenance_schedules WHERE schedule_id=? AND vehicle_id=?',
                                   (body.schedule_id,vehicle_id)).fetchone()
            if schedule is None:
                raise HTTPException(404,'Schedule not found')
            if schedule['status'] != 'pending':
                raise HTTPException(409,'Schedule already completed')
            if schedule['service_type'].casefold() != body.service_type.casefold():
                raise HTTPException(422,'Service type must match the schedule')
        cursor = db.execute('INSERT INTO service_records(vehicle_id,service_type,date,odometer,cost_cents,notes) VALUES(?,?,?,?,?,?)',
                            (vehicle_id,body.service_type,body.date.isoformat(),body.odometer,cents(body.cost),body.notes))
        db.execute('UPDATE vehicles SET current_odometer=MAX(current_odometer,?) WHERE vehicle_id=?',(body.odometer,vehicle_id))
        if body.schedule_id is not None:
            db.execute("UPDATE maintenance_schedules SET status='completed',completed_service_id=? WHERE schedule_id=?",
                       (cursor.lastrowid,body.schedule_id))
            db.execute('UPDATE notifications SET is_read=1 WHERE schedule_id=?',(body.schedule_id,))
        result = service_view(db.execute('SELECT * FROM service_records WHERE service_id=?',(cursor.lastrowid,)).fetchone())
    refresh_reminders(user['user_id'])
    return result

@app.get('/api/vehicles/{vehicle_id}/service-records', tags=['Maintenance'])
def services(vehicle_id: int, user: User, limit: Limit=50, offset: Offset=0):
    with connect() as db:
        owned_vehicle(db,vehicle_id,user['user_id'])
        return [service_view(x) for x in db.execute('SELECT * FROM service_records WHERE vehicle_id=? ORDER BY date DESC,service_id DESC LIMIT ? OFFSET ?',
                                                   (vehicle_id,limit,offset))]

@app.post('/api/vehicles/{vehicle_id}/maintenance-schedules', status_code=201, tags=['Maintenance'])
def add_schedule(vehicle_id: int, body: Schedule, user: User):
    with connect(write=True) as db:
        owned_vehicle(db,vehicle_id,user['user_id'])
        cursor = db.execute('INSERT INTO maintenance_schedules(vehicle_id,service_type,due_date,due_odometer) VALUES(?,?,?,?)',
                            (vehicle_id,body.service_type,body.due_date.isoformat() if body.due_date else None,body.due_odometer))
        result = dict(db.execute('SELECT * FROM maintenance_schedules WHERE schedule_id=?',(cursor.lastrowid,)).fetchone())
    refresh_reminders(user['user_id'])
    return result

@app.get('/api/vehicles/{vehicle_id}/maintenance-schedules', tags=['Maintenance'])
def schedules(vehicle_id: int, user: User, limit: Limit=50, offset: Offset=0):
    refresh_reminders(user['user_id'])
    with connect() as db:
        v = owned_vehicle(db,vehicle_id,user['user_id'])
        return [{**dict(x),'computed_status':maintenance_state(x,v['current_odometer'])}
                for x in db.execute('SELECT * FROM maintenance_schedules WHERE vehicle_id=? ORDER BY schedule_id DESC LIMIT ? OFFSET ?',
                                    (vehicle_id,limit,offset))]

@app.put('/api/vehicles/{vehicle_id}/maintenance-schedules/{schedule_id}', tags=['Maintenance'])
def update_schedule(vehicle_id: int, schedule_id: int, body: Schedule, user: User):
    with connect(write=True) as db:
        owned_vehicle(db,vehicle_id,user['user_id'])
        row = db.execute('SELECT * FROM maintenance_schedules WHERE schedule_id=? AND vehicle_id=?',(schedule_id,vehicle_id)).fetchone()
        if row is None:
            raise HTTPException(404,'Schedule not found')
        if row['status'] == 'completed':
            raise HTTPException(409,'Create a new schedule for the next service')
        db.execute('UPDATE maintenance_schedules SET service_type=?,due_date=?,due_odometer=? WHERE schedule_id=?',
                   (body.service_type,body.due_date.isoformat() if body.due_date else None,body.due_odometer,schedule_id))
        # An edited trigger gets fresh notifications rather than stale alerts.
        db.execute('DELETE FROM notifications WHERE schedule_id=?',(schedule_id,))
        result = dict(db.execute('SELECT * FROM maintenance_schedules WHERE schedule_id=?',(schedule_id,)).fetchone())
    refresh_reminders(user['user_id'])
    return result

@app.delete('/api/vehicles/{vehicle_id}/maintenance-schedules/{schedule_id}', status_code=204, tags=['Maintenance'])
def delete_schedule(vehicle_id: int, schedule_id: int, user: User):
    with connect(write=True) as db:
        owned_vehicle(db,vehicle_id,user['user_id'])
        if not db.execute('DELETE FROM maintenance_schedules WHERE schedule_id=? AND vehicle_id=?',(schedule_id,vehicle_id)).rowcount:
            raise HTTPException(404,'Schedule not found')

@app.get('/api/notifications', tags=['Notifications'])
def notifications(user: User, limit: Limit=50, offset: Offset=0):
    refresh_reminders(user['user_id'])
    with connect() as db:
        return [{**dict(x),'is_read':bool(x['is_read'])} for x in db.execute('SELECT * FROM notifications WHERE user_id=? '
                        'ORDER BY notification_id DESC LIMIT ? OFFSET ?',(user['user_id'],limit,offset))]

@app.patch('/api/notifications/{notification_id}/read', tags=['Notifications'])
def read_notification(notification_id: int, user: User):
    with connect(write=True) as db:
        if not db.execute('UPDATE notifications SET is_read=1 WHERE notification_id=? AND user_id=?',
                           (notification_id,user['user_id'])).rowcount:
            raise HTTPException(404,'Notification not found')
    return {'notification_id':notification_id,'is_read':True}

@app.get('/api/vehicles/{vehicle_id}/summary', tags=['Reports'])
def summary(vehicle_id: int, user: User):
    refresh_reminders(user['user_id'])
    with connect() as db:
        v = owned_vehicle(db,vehicle_id,user['user_id'])
        rows = db.execute('SELECT * FROM fuel_logs WHERE vehicle_id=? ORDER BY odometer',(vehicle_id,)).fetchall()
        service_cost = db.execute('SELECT COALESCE(SUM(cost_cents),0) FROM service_records WHERE vehicle_id=?',(vehicle_id,)).fetchone()[0]
        fuel_cost = sum(x['total_cost_cents'] for x in rows)
        states = [maintenance_state(x,v['current_odometer']) for x in db.execute('SELECT * FROM maintenance_schedules WHERE vehicle_id=?',(vehicle_id,))]
        return {'vehicle':v,'efficiency':calculate_efficiency(rows),'service_cost':money(service_cost),
                'total_recorded_cost':money(service_cost+fuel_cost),'due_services':states.count('due'),
                'upcoming_services':states.count('upcoming'),'currency':os.getenv('CURRENCY','INR')}

# Core-project analysis endpoints.
from .core import monthly_expenses, vehicle_insights
from datetime import date

@app.get('/api/vehicles/{vehicle_id}/insights', tags=['Core analysis'])
def insights(vehicle_id: int, user: User):
    with connect() as db:
        v = owned_vehicle(db,vehicle_id,user['user_id'])
        fuel = db.execute('SELECT * FROM fuel_logs WHERE vehicle_id=? ORDER BY odometer',(vehicle_id,)).fetchall()
        maintenance = db.execute('SELECT * FROM maintenance_schedules WHERE vehicle_id=? ORDER BY schedule_id',(vehicle_id,)).fetchall()
        return vehicle_insights(v,fuel,maintenance)

@app.get('/api/vehicles/{vehicle_id}/expenses', tags=['Core analysis'])
def expenses(vehicle_id: int, user: User, year: Annotated[int | None, Query(ge=1900,le=9999)]=None):
    year = year or date.today().year
    with connect() as db:
        owned_vehicle(db,vehicle_id,user['user_id'])
        fuel = db.execute('SELECT * FROM fuel_logs WHERE vehicle_id=? AND date>=? AND date<=? ORDER BY date',
                           (vehicle_id,f'{year}-01-01',f'{year}-12-31')).fetchall()
        services = db.execute('SELECT * FROM service_records WHERE vehicle_id=? AND date>=? AND date<=? ORDER BY date',
                               (vehicle_id,f'{year}-01-01',f'{year}-12-31')).fetchall()
        return {**monthly_expenses(fuel,services,year),'vehicle_id':vehicle_id,'currency':os.getenv('CURRENCY','INR')}


# Serve the frontend and API together: one origin, one startup command.
from pathlib import Path
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

FRONTEND = Path(__file__).resolve().parent.parent / 'frontend'
app.mount('/assets', StaticFiles(directory=FRONTEND / 'assets'), name='frontend-assets')
app.mount('/vendor', StaticFiles(directory=FRONTEND / 'vendor'), name='frontend-vendor')

@app.get('/styles.css', include_in_schema=False)
def frontend_styles():
    return FileResponse(FRONTEND / 'styles.css', media_type='text/css')

@app.get('/app.js', include_in_schema=False)
def frontend_script():
    return FileResponse(FRONTEND / 'app.js', media_type='text/javascript')

@app.get('/viewer.js', include_in_schema=False)
def frontend_viewer():
    return FileResponse(FRONTEND / 'viewer.js', media_type='text/javascript')

@app.get('/', include_in_schema=False)
@app.get('/vehicle', include_in_schema=False)
@app.get('/fuel', include_in_schema=False)
@app.get('/maintenance', include_in_schema=False)
@app.get('/reports', include_in_schema=False)
@app.get('/notifications', include_in_schema=False)
def frontend_page():
    return FileResponse(FRONTEND / 'index.html', media_type='text/html')
