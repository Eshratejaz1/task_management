from flask import Blueprint, request, jsonify
import bcrypt
import jwt
import datetime
import psycopg2
import os
from dotenv import load_dotenv
from website.config import JWT_SECRET
from website.routes.tasks import send_welcome_email

load_dotenv()

simple_auth = Blueprint('simple_auth', __name__)
def get_db():
    return psycopg2.connect(
        host=os.getenv("DB_HOST", "localhost"),
        database=os.getenv("DB_NAME", "postgres"),
        user=os.getenv("DB_USER", "postgres"),
        password=os.getenv("DB_PASSWORD", "11223344"),
        port=os.getenv("DB_PORT", "5432")
    )


@simple_auth.route('/simple-register', methods=['POST'])
def simple_register():
    conn = None
    cur = None
    try:
        data = request.get_json()
        user_email = data.get('email')
        name = data.get('name')
        email = data.get('email')
        password = data.get('password')

        if not all([name, email, password]):
            return jsonify({'error': 'All fields required'}), 400

        # Simple password hashing
        hashed = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

        conn = get_db()
        cur = conn.cursor()

        # Check if user exists
        cur.execute("SELECT id FROM users WHERE email = %s", (email,))
        if cur.fetchone():
            return jsonify({'error': 'Email exists'}), 400

        # Insert user
        cur.execute(
            "INSERT INTO users (name, email, password_hash) VALUES (%s, %s, %s) RETURNING id",
            (name, email, hashed)
        )
        user_id = cur.fetchone()[0]
        conn.commit()
        send_welcome_email.delay(user_email)

        return jsonify({'message': 'User registered', 'user_id': user_id}), 201

    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        if cur:
            cur.close()
        if conn:
            conn.close()


@simple_auth.route('/simple-login', methods=['POST'])
def simple_login():
    conn = None
    cur = None
    try:
        data = request.get_json()
        email = data.get('email')
        password = data.get('password')

        if not email or not password:
            return jsonify({'error': 'Email and password required'}), 400

        conn = get_db()
        cur = conn.cursor()
        cur.execute("SELECT id, name, password_hash FROM users WHERE email = %s", (email,))
        user = cur.fetchone()

        if not user:
            return jsonify({'error': 'User not found'}), 401

        user_id, name, db_hash = user

        # SUPER SIMPLE password check
        # Convert hash to string no matter what
        if isinstance(db_hash, memoryview):
            hash_str = db_hash.tobytes().decode('utf-8')
        elif isinstance(db_hash, bytes):
            hash_str = db_hash.decode('utf-8')
        else:
            hash_str = str(db_hash)

        # Check password
        if bcrypt.checkpw(password.encode('utf-8'), hash_str.encode('utf-8')):
            # Generate token
            token = jwt.encode({
                'id': user_id,
                'exp': datetime.datetime.now() + datetime.timedelta(hours=1)
            }, JWT_SECRET, algorithm='HS256')

            return jsonify({
                'message': 'Login successful',
                'token': token,
                'user': {'id': user_id, 'name': name, 'email': email}
            }), 200
        else:
            return jsonify({'error': 'Wrong password'}), 401

    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        if cur:
            cur.close()
        if conn:
            conn.close()

@simple_auth.route('/debug-token', methods=['POST'])
def debug_token():
    token = request.headers.get('Authorization', '')
    return jsonify({
        'token_received': token[:50] + '...' if len(token) > 50 else token,
        'token_length': len(token),
        'has_spaces': ' ' in token,
        'parts_count': len(token.split('.')) if token else 0
    })


# Add a token verification endpoint
@simple_auth.route('/verify-token', methods=['POST'])
def verify_token():
    try:
        token = request.headers.get('Authorization')
        if not token:
            return jsonify({'error': 'No token provided'}), 401

        decoded = jwt.decode(token, JWT_SECRET, algorithms=['HS256'])
        return jsonify({
            'valid': True,
            'user_id': decoded['id'],
            'expires_at': decoded['exp']
        }), 200
    except jwt.ExpiredSignatureError:
        return jsonify({'error': 'Token expired'}), 401
    except jwt.InvalidTokenError:
        return jsonify({'error': 'Invalid token'}), 401
    except Exception as e:
        return jsonify({'error': str(e)}), 500