from fastapi.testclient import TestClient
import os
import json

from app import app

client = TestClient(app)


def test_whoami_and_append():
    # ensure login as admin works
    r = client.post('/api/auth/login', json={'type': 'AS Login', 'code': os.environ.get('EMAT_ADMIN_CODE', 'H73JJ1')})
    assert r.status_code == 200
    # cookie should be set
    assert 'emat_session' in r.cookies

    # whoami should reflect admin
    r = client.get('/api/auth/whoami', cookies=r.cookies)
    assert r.status_code == 200
    body = r.json()
    assert body.get('ok') is True
    assert body.get('role') == 'admin'

    # create a terminal
    r = client.post('/api/terminals', json={'name':'Test T','location':'Dallas'})
    assert r.status_code == 201
    term = r.json()
    tid = term['id']

    # create a truck and assign by terminal_id
    r = client.post('/api/vehicles', json={'type':'truck','location':'Dallas','name':'Unit X','plate':'PX','terminal_id': tid})
    assert r.status_code in (200, 201)
    v = r.json()
    assert v['name'] == 'Unit X'

    # fetch terminal and confirm truck appended
    r = client.get(f'/api/terminals/{tid}')
    assert r.status_code == 200
    t = r.json()
    assert 'Unit X' in t['trucks']
