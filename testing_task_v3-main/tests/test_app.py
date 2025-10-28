# test_app.py
import os
import tempfile
import importlib

# ---------------------------
# Helpers
# ---------------------------
def make_client():
    """
    Loob ajutise DB, seab DB_PATH ja tagastab (app, client).
    """
    db = tempfile.NamedTemporaryFile(delete=False)
    db_path = db.name
    db.close()
    os.environ['DB_PATH'] = db_path

    app_module = importlib.import_module('app')
    importlib.reload(app_module)
    app = app_module.app
    app_module.init_db()
    app.testing = True
    client = app.test_client()
    return app, client

def register(client, username, password):
    return client.post('/api/register', json={'username': username, 'password': password})

def login(client, username, password):
    return client.post('/api/login', json={'username': username, 'password': password})

def logout(client):
    return client.post('/api/logout')

def get_todos(client, **params):
    return client.get('/api/todos', query_string=params)

def create_todo(client, **data):
    payload = {'title': 'Test task', 'description': '', 'priority': 'medium', 'tags': ''}
    payload.update(data)
    return client.post('/api/todos', json=payload)

def update_todo(client, todo_id, **data):
    return client.put(f'/api/todos/{todo_id}', json=data)

def delete_todo(client, todo_id):
    return client.delete(f'/api/todos/{todo_id}')

def bulk_action(client, action, ids):
    return client.post('/api/todos/bulk', json={'action': action, 'ids': ids})

# ---------------------------
# Tests
# ---------------------------

def test_register_and_login_flow():
    app, client = make_client()

    # register
    r = register(client, 'fstez', '123123')
    assert r.status_code == 200
    assert r.get_json()['success'] is True

    # login fail (absent user)
    a = login(client, 'robin', 'qwerty')
    assert a.status_code == 200
    assert a.get_json()['success'] is False

    # login ok
    b = login(client, 'fstez', '123123')
    assert b.status_code == 200
    assert b.get_json()['success'] is True


def test_register_duplicate_username():
    app, client = make_client()

    r1 = register(client, 'dupe', '123123')
    assert r1.get_json()['success'] is True

    r2 = register(client, 'dupe', 'another')
    assert r2.get_json()['success'] is False
    assert 'juba' in r2.get_json()['message'].lower() or 'kasutusel' in r2.get_json()['message'].lower()


def test_change_password_flow():
    app, client = make_client()

    assert register(client, 'user1', '111111').get_json()['success'] is True
    assert login(client, 'user1', '111111').get_json()['success'] is True

    # change
    cp = client.post('/api/change-password', json={'old_password': '111111', 'new_password': '222222'})
    assert cp.status_code == 200
    assert cp.get_json()['success'] is True

    # old pw fails
    logout(client)
    bad = login(client, 'user1', '111111')
    assert bad.get_json()['success'] is False

    # new pw ok
    ok = login(client, 'user1', '222222')
    assert ok.get_json()['success'] is True


def test_create_and_delete_todo():
    app, client = make_client()

    register(client, 'u', 'p')
    login(client, 'u', 'p')

    # create
    create = create_todo(client, title='Buy milk', priority='high', tags='shopping,urgent')
    assert create.status_code == 200 and create.get_json()['success'] is True

    # find
    lst = get_todos(client, q='Buy milk')
    data = lst.get_json()
    todos = data['todos']
    our = next(t for t in todos if t['title'] == 'Buy milk')
    todo_id = our['id']

    # delete
    d = delete_todo(client, todo_id)
    assert d.status_code == 200 and d.get_json()['success'] is True

    # ensure gone
    lst2 = get_todos(client, q='Buy milk')
    assert all(t['id'] != todo_id for t in lst2.get_json()['todos'])


def test_update_todo_fields():
    app, client = make_client()

    register(client, 'u', 'p'); login(client, 'u', 'p')
    create = create_todo(client, title='Original', description='desc', priority='low', tags='x')
    assert create.get_json()['success'] is True

    # grab id
    lst = get_todos(client, q='Original')
    todo = next(t for t in lst.get_json()['todos'] if t['title'] == 'Original')
    tid = todo['id']

    # update
    upd = update_todo(client, tid, title='Changed', description='new', priority='high', completed=True, tags='a,b')
    assert upd.status_code == 200 and upd.get_json()['success'] is True

    # verify
    lst2 = get_todos(client, q='Changed')
    got = next(t for t in lst2.get_json()['todos'] if t['id'] == tid)
    assert got['title'] == 'Changed'
    assert got['description'] == 'new'
    assert got['priority'] == 'high'
    assert got['completed'] is True
    assert got['tags'] == 'a,b'


def test_get_todos_filters_and_sort():
    app, client = make_client()

    register(client, 'u', 'p'); login(client, 'u', 'p')

    create_todo(client, title='A First', priority='low', tags='alpha')
    create_todo(client, title='B Second', priority='medium', tags='beta')
    create_todo(client, title='C Third', priority='high', tags='alpha,beta')

    # filter by q
    res_q = get_todos(client, q='Second')
    items_q = res_q.get_json()['todos']
    assert len(items_q) == 1 and items_q[0]['title'] == 'B Second'

    # filter by tag
    res_tag = get_todos(client, tag='alpha')
    items_tag = res_tag.get_json()['todos']
    assert all('alpha' in (t['tags'] or '') for t in items_tag)

    # sort by title asc
    res_sort = get_todos(client, sort_by='title', sort_dir='asc')
    titles = [t['title'] for t in res_sort.get_json()['todos']]
    assert titles == sorted(titles)


def test_bulk_complete_and_delete():
    app, client = make_client()

    register(client, 'u', 'p'); login(client, 'u', 'p')
    ids = []
    for t in ['t1', 't2', 't3']:
        create = create_todo(client, title=t)
        assert create.get_json()['success'] is True
    lst = get_todos(client)
    # возьмём все текущие
    ids = [t['id'] for t in lst.get_json()['todos']]

    # complete
    r1 = bulk_action(client, 'complete', ids)
    assert r1.status_code == 200 and r1.get_json()['success'] is True
    lst2 = get_todos(client)
    assert all(t['completed'] for t in lst2.get_json()['todos'])

    # delete
    r2 = bulk_action(client, 'delete', ids)
    assert r2.status_code == 200 and r2.get_json()['success'] is True
    lst3 = get_todos(client)
    assert lst3.get_json()['todos'] == []


def test_profile_username_change_and_conflict():
    app, client = make_client()

    # create two users
    assert register(client, 'oldname', 'p').get_json()['success'] is True
    assert register(client, 'taken', 'p').get_json()['success'] is True

    # login as oldname
    assert login(client, 'oldname', 'p').get_json()['success'] is True

    # change to free
    ok = client.post('/api/user/profile', json={'username': 'newname'})
    assert ok.status_code == 200 and ok.get_json()['success'] is True

    # change to already taken
    bad = client.post('/api/user/profile', json={'username': 'taken'})
    assert bad.status_code == 200 and bad.get_json()['success'] is False


def test_export_and_import_roundtrip():
    app, client = make_client()

    register(client, 'u', 'p'); login(client, 'u', 'p')
    create_todo(client, title='One', priority='low', tags='x')
    create_todo(client, title='Two', priority='high', tags='y')

    # export
    exp = client.get('/api/export')
    assert exp.status_code == 200
    payload = exp.get_json()
    assert payload['success'] is True
    items = payload['items']
    assert any(i['title'] == 'One' for i in items)

    # wipe account todos by deleting account (and re-register)
    client.post('/api/user', json={'_': 'noop'})  # will 405, ignore
    # аккуратнее: используем bulk delete
    lst = get_todos(client)
    ids = [t['id'] for t in lst.get_json()['todos']]
    if ids:
        bulk_action(client, 'delete', ids)

    # import
    imp = client.post('/api/import', json={'items': items})
    assert imp.status_code == 200 and imp.get_json()['success'] is True

    lst2 = get_todos(client)
    titles = [t['title'] for t in lst2.get_json()['todos']]
    assert 'One' in titles and 'Two' in titles


def test_auth_required_guards():
    app, client = make_client()

    # Without login
    res1 = client.get('/api/todos')
    assert res1.status_code == 200 and res1.get_json()['success'] is False

    res2 = client.post('/api/todos', json={'title': 'x'})
    assert res2.status_code == 200 and res2.get_json()['success'] is False

    res3 = client.post('/api/change-password', json={'old_password': 'a', 'new_password': 'b'})
    assert res3.status_code == 200 and res3.get_json()['success'] is False

    # Now login and ensure allowed
    register(client, 'u', 'p'); login(client, 'u', 'p')
    res_ok = client.get('/api/todos')
    assert res_ok.status_code == 200 and res_ok.get_json()['success'] is True
