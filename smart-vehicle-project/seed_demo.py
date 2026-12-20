"""Create a separate local demo account without replacing existing users/data."""
from app.db import connect, migrate
from app.demo import DEMO_EMAIL, DEMO_PASSWORD, seed_garage
from app.security import password_hash
from app.services import refresh_reminders


def ensure_demo():
    migrate()
    with connect(write=True) as db:
        user = db.execute('SELECT user_id FROM users WHERE email=?', (DEMO_EMAIL,)).fetchone()
        if user is None:
            user_id = db.execute('INSERT INTO users(name,email,password_hash) VALUES(?,?,?)',
                                 ('Demo Garage', DEMO_EMAIL, password_hash(DEMO_PASSWORD))).lastrowid
        else:
            user_id = user['user_id']
        created = seed_garage(db, user_id)
    refresh_reminders(user_id)
    return created


if __name__ == '__main__':
    print(f'Added {ensure_demo()} sample vehicles. Demo login: {DEMO_EMAIL} / {DEMO_PASSWORD}')
