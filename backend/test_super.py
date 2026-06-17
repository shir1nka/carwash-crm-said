import httpx

r = httpx.post('http://localhost:8000/auth/login', json={'email':'admin@demo.com','password':'admin123'})
print('Login:', r.status_code)
token = r.json()['access_token']
headers = {'Authorization': f'Bearer {token}'}

print('=== List organizations ===')
r = httpx.get('http://localhost:8000/super/organizations', headers=headers)
print('Status:', r.status_code)
data = r.json()
for o in data:
    print(f'  {o["id"]}: {o["name"]} ({o["slug"]})')

print()
print('=== Create new org + admin ===')
r = httpx.post('http://localhost:8000/super/organizations', headers=headers, json={
    'name': 'Moyka Chilanzar',
    'slug': 'chilanzar',
    'admin_email': 'boss@chilanzar.uz',
    'admin_password': 'boss123',
    'admin_full_name': 'Alisher'
})
print('Status:', r.status_code)
print('Body:', r.json())

print()
print('=== Login as new admin ===')
r = httpx.post('http://localhost:8000/auth/login', json={'email':'boss@chilanzar.uz','password':'boss123'})
if r.status_code == 200:
    print('Login OK. Role:', r.json()['user']['role'])
    new_headers = {'Authorization': f'Bearer {r.json()["access_token"]}'}
    
    print('=== New admin: create location ===')
    r2 = httpx.post('http://localhost:8000/locations', headers=new_headers, json={'name':'Osnovnaya','address':'Chilanzar 5','post_count':3})
    print('Status:', r2.status_code)
    loc = r2.json()
    print('Location:', loc)
    
    print('=== New admin: create tariff for that location ===')
    r3 = httpx.post(f'http://localhost:8000/tariffs?location_id={loc["id"]}', headers=new_headers, json={'code':'M1','name':'Polnaya','price':40000})
    print('Status:', r3.status_code)
    print('Tariff:', r3.json())
else:
    print('Login failed:', r.status_code, r.text)
