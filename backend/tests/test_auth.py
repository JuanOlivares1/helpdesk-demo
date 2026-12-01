import json
from datetime import timedelta

import pytest
from flask_jwt_extended import create_refresh_token, decode_token

from app import create_app
from app.extensions import db, limiter


@pytest.fixture
def app():
    app = create_app({
        'TESTING': True,
        'SQLALCHEMY_DATABASE_URI': 'sqlite:///:memory:',
        'JWT_SECRET_KEY': 'test-jwt-secret-32chars-long-key'
    })

    with app.app_context():
        db.create_all()
        yield app
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


def _login(client, email='test@example.com', password='password123'):
    client.post('/api/auth/register', json={
        'email': email,
        'password': password,
    })
    response = client.post('/api/auth/login', json={
        'email': email,
        'password': password,
    })
    return json.loads(response.data)


def _refresh_csrf(client):
    return client.get_cookie('csrf_refresh_token').value


def _rate_limited_app():
    app = create_app({
        'TESTING': True,
        'SQLALCHEMY_DATABASE_URI': 'sqlite:///:memory:',
        'JWT_SECRET_KEY': 'test-jwt-secret-32chars-long-key',
        'RATELIMIT_ENABLED': True,
    })

    with app.app_context():
        limiter.reset()

    return app


def test_register_and_login(client):
    response = client.post('/api/auth/register', json={
        'email': 'test@example.com',
        'password': 'password123'
    })
    assert response.status_code == 201
    data = json.loads(response.data)
    assert data['user']['email'] == 'test@example.com'
    assert data['user']['role'] == 'client'

    response = client.post('/api/auth/login', json={
        'email': 'test@example.com',
        'password': 'password123'
    })
    assert response.status_code == 200
    data = json.loads(response.data)
    assert 'access_token' in data
    token = data['access_token']

    response = client.get('/api/auth/me', headers={
        'Authorization': f'Bearer {token}'
    })
    assert response.status_code == 200
    data = json.loads(response.data)
    assert data['user']['email'] == 'test@example.com'


def test_login_keeps_refresh_token_out_of_the_json_body(client):
    data = _login(client)

    assert 'access_token' in data
    assert 'refresh_token' not in data
    assert client.get_cookie('refresh_token_cookie', path='/api/auth') is not None
    assert client.get_cookie('csrf_refresh_token') is not None


def test_login_sets_an_http_only_refresh_cookie(client):
    client.post('/api/auth/register', json={
        'email': 'cookie@example.com',
        'password': 'password123',
    })
    response = client.post('/api/auth/login', json={
        'email': 'cookie@example.com',
        'password': 'password123',
    })

    cookies = response.headers.getlist('Set-Cookie')
    refresh_cookie = next(
        cookie for cookie in cookies if cookie.startswith('refresh_token_cookie=')
    )
    assert 'HttpOnly' in refresh_cookie
    assert 'SameSite=Strict' in refresh_cookie
    assert 'Path=/api/auth' in refresh_cookie


def test_refresh_returns_a_usable_access_token(client):
    _login(client)

    response = client.post('/api/auth/refresh', headers={
        'X-CSRF-TOKEN': _refresh_csrf(client),
    })

    assert response.status_code == 200
    data = json.loads(response.data)
    assert 'access_token' in data
    assert 'refresh_token' not in data

    response = client.get('/api/auth/me', headers={
        'Authorization': f"Bearer {data['access_token']}",
    })
    assert response.status_code == 200


def test_refresh_requires_the_csrf_header(client):
    _login(client)

    response = client.post('/api/auth/refresh')

    assert response.status_code == 401


def test_refresh_rejects_an_access_token_cookie(client, app):
    data = _login(client)
    access_token = data['access_token']

    with app.app_context():
        csrf = decode_token(access_token)['csrf']

    client.set_cookie('refresh_token_cookie', access_token, path='/api/auth')
    response = client.post('/api/auth/refresh', headers={'X-CSRF-TOKEN': csrf})

    assert response.status_code == 401


def test_refresh_rejects_an_expired_token(client, app):
    _login(client)

    with app.app_context():
        expired = create_refresh_token(
            identity='1',
            expires_delta=timedelta(minutes=-5),
        )
        csrf = decode_token(expired, allow_expired=True)['csrf']

    client.set_cookie('refresh_token_cookie', expired, path='/api/auth')
    response = client.post('/api/auth/refresh', headers={'X-CSRF-TOKEN': csrf})

    assert response.status_code == 401
    assert json.loads(response.data)['error'] == 'token has expired'


def test_logout_clears_the_session_cookies(client):
    _login(client)

    response = client.post('/api/auth/logout')

    assert response.status_code == 200
    assert client.get_cookie('refresh_token_cookie', path='/api/auth') is None
    assert client.get_cookie('csrf_refresh_token') is None
    assert client.post('/api/auth/refresh').status_code == 401


def test_login_is_rate_limited_per_client():
    app = _rate_limited_app()
    client = app.test_client()
    payload = {'email': 'nobody@example.com', 'password': 'password123'}

    for _ in range(10):
        assert client.post('/api/auth/login', json=payload).status_code == 401

    response = client.post('/api/auth/login', json=payload)

    assert response.status_code == 429
    assert json.loads(response.data) == {'error': 'too many requests'}
    assert response.headers['Retry-After'].isdigit()

    with app.app_context():
        db.drop_all()


def test_register_is_rate_limited_per_client():
    app = _rate_limited_app()
    client = app.test_client()

    for index in range(5):
        response = client.post('/api/auth/register', json={
            'email': f'limited{index}@example.com',
            'password': 'password123',
        })
        assert response.status_code == 201

    response = client.post('/api/auth/register', json={
        'email': 'limited5@example.com',
        'password': 'password123',
    })

    assert response.status_code == 429
    assert json.loads(response.data) == {'error': 'too many requests'}

    with app.app_context():
        db.drop_all()
