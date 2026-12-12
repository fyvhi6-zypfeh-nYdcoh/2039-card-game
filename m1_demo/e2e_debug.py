import json, sys, uuid, os
from pathlib import Path

BASE = Path(__file__).parent
os.chdir(BASE)
sys.path.insert(0, str(BASE))

import app as flask_app
APP = flask_app.app

client = APP.test_client()
username = "demo_" + uuid.uuid4().hex[:8]
user_id  = abs(hash(username)) % 1_000_000

# Login
rv = client.post("/api/login", data=json.dumps({"username": username}).encode(),
                 headers={"Content-Type": "application/json"})
print(f"Login status: {rv.status_code}")
print(f"Set-Cookie header: {rv.headers.get('Set-Cookie', 'NONE')}")

# Try to get cards with same client
rv2 = client.get("/api/cards")
print(f"Cards status: {rv2.status_code}")
body = rv2.data.decode("utf-8", errors="replace")[:200]
print(f"Cards body: {body}")