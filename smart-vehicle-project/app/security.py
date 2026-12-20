import hashlib
import hmac
import secrets
import time
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from .db import connect

bearer = HTTPBearer(auto_error=False)
SESSION_SECONDS = 3600


def password_hash(password):
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=16384, r=8, p=1, dklen=32)
    return f'scrypt${salt.hex()}${digest.hex()}'


def verify_password(password, saved):
    _, salt, expected = saved.split('$')
    actual = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1, dklen=32)
    return hmac.compare_digest(actual, bytes.fromhex(expected))


def token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def issue_session(db, user_id):
    token = secrets.token_urlsafe(32)
    db.execute('DELETE FROM sessions WHERE expires_at <= ?', (int(time.time()),))
    db.execute('INSERT INTO sessions VALUES(?,?,?)',
               (token_hash(token), user_id, int(time.time()) + SESSION_SECONDS))
    return {'access_token': token, 'token_type': 'bearer', 'expires_in': SESSION_SECONDS}


def current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
    if credentials is None:
        raise HTTPException(401, 'Authentication required', headers={'WWW-Authenticate':'Bearer'})
    with connect() as db:
        row = db.execute('SELECT u.user_id,u.name,u.email FROM users u JOIN sessions s ON s.user_id=u.user_id '
                         'WHERE s.token_hash=? AND s.expires_at>?',
                         (token_hash(credentials.credentials), int(time.time()))).fetchone()
    if row is None:
        raise HTTPException(401, 'Invalid or expired session', headers={'WWW-Authenticate':'Bearer'})
    return dict(row)
