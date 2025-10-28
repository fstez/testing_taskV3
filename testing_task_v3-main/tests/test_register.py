import os
import tempfile
import importlib

def test_login():
    '''
    Teeme ajutise andmebaasi faili
    '''
    db = tempfile.NamedTemporaryFile(delete=False)
    db_path = db.name
    db.close
    os.environ['DB_PATH'] = db_path
    
    '''
    impordime enda rakenduse ja teeme andmebaas
    '''
    app_module = importlib.import_module('app')
    importlib.reload(app_module)
    app = app_module.app
    app_module.init_db()
    app.testing = True
    client = app.test_client()

    # Register user 'fstez'
    r = client.post('/api/register', json={'username': 'fstez', 'password': '123123'})
    print("Register response:", r.get_json())  
    assert r.get_json()['success'] is True

    # Try to login with an unregistered user 'robin'
    a = client.post('/api/login', json={'username': 'robin', 'password': 'qwerty'})
    print("Login response for robin:", a.get_json())  
    assert a.get_json()['success'] is False

    # Try to login with the registered user 'fstez'
    b = client.post('/api/login', json={'username': 'fstez', 'password': '123123'})
    print("Login response for fstez:", b.get_json())  
    assert b.get_json()['success'] is True
