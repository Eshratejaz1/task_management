import bcrypt
import jwt
import datetime
from functools import wraps
from flask import request, jsonify

from website.config import JWT_SECRET

def hash_password(password):
    hashed = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt())
    return hashed.decode('utf-8')


def check_password(password, hashed):
    if isinstance(hashed, memoryview):
        hashed_bytes = hashed.tobytes()
    elif isinstance(hashed, str):
        hashed_bytes = hashed.encode('utf-8')
    elif isinstance(hashed, bytes):
        hashed_bytes = hashed
    else:
        hashed_bytes = str(hashed).encode('utf-8')

    return bcrypt.checkpw(password.encode('utf-8'), hashed_bytes)


def generate_token(user_id):
    payload = {
        'id': user_id,
        'exp': datetime.datetime.now(datetime.UTC) + datetime.timedelta(hours=1),
    }
    token = jwt.encode(payload, JWT_SECRET, algorithm=['HS256'])
    print(f"TOKEN GENERATED: {token}")  # Debug
    return token


def decode_token(token):
    try:
        return jwt.decode(token, JWT_SECRET, algorithms=['HS256'])
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None



def token_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        token = request.headers.get('Authorization')
        print(f"TOKEN RECEIVED: {token}")  # Debug

        if not token:
            return jsonify({'error': 'Token is missing'}), 401

        # Remove "Bearer " prefix if present
        if token.startswith('Bearer '):
            token = token[7:]
            print(f"TOKEN AFTER REMOVING BEARER: {token}")  # Debug

        data = decode_token(token)
        if not data:
            return jsonify({'error': 'Invalid or expired token'}), 401

        print(f"TOKEN VALID FOR USER: {data['id']}")  # Debug
        return f(data['id'], *args, **kwargs)

    return decorated