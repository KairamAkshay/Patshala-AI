from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)
try:
    response = client.get('/api/courses/', headers={'Authorization': 'Bearer mock'})
    print('STATUS:', response.status_code)
    print('BODY:', response.text)
except Exception as e:
    import traceback
    traceback.print_exc()
