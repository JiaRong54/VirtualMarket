import os
import sqlite3
import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from fastapi import FastAPI
from fastapi.testclient import TestClient
from backend.UserProfile.accounts import install_accounts, connection

class AccountTests(unittest.TestCase):
    def test_account_lifecycle_and_isolation(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {"COOKIE_SECURE": "true"}):
            app = FastAPI()
            install_accounts(app, Path(folder) / "users.db")
            headers = {"X-VirtualMarket": "1"}
            with TestClient(app, base_url="https://testserver", headers=headers) as a, TestClient(app, base_url="https://testserver", headers=headers) as b:
                self.assertEqual(a.get("/api/me").status_code, 401)
                for client, email in [(a,"a@example.com"),(b,"b@example.com")]:
                    payload = {"email":email,"password":"long-password-123"}
                    self.assertEqual(client.post("/api/auth/register",json=payload).status_code,201)
                    self.assertEqual(client.post("/api/auth/register",json=payload).status_code,409)
                    login = client.post("/api/auth/login",json=payload)
                    self.assertEqual(login.status_code,200)
                    self.assertIn("HttpOnly",login.headers["set-cookie"])
                    self.assertIn("Secure",login.headers["set-cookie"])
                self.assertNotIn("password_hash",a.get("/api/me").json())
                self.assertEqual(a.get("/api/me").json()['email'], 'a@example.com')
                self.assertEqual(b.get("/api/me").json()['email'], 'b@example.com')
                self.assertEqual(a.patch("/api/me",json={"display_name":"Jerome"}).status_code,405)
                self.assertNotIn('steam_id', a.get('/api/me').json())
                self.assertEqual(a.get("/api/watchlist").json()['items'], [])
                token=a.cookies.get("vm_session")
                self.assertEqual(a.post("/api/auth/logout").status_code,200)
                a.cookies.set("vm_session",token)
                self.assertEqual(a.get("/api/me").status_code,401)
                for _ in range(5):
                    self.assertEqual(a.post("/api/auth/login",json={"email":"a@example.com","password":"wrong-password-123"}).status_code,401)
                self.assertEqual(a.post("/api/auth/login",json={"email":"a@example.com","password":"wrong-password-123"}).status_code,429)
                a.headers.pop("X-VirtualMarket")
                self.assertEqual(a.post("/api/auth/logout").status_code,403)

    def test_persistence_hashing_expiration_and_validation(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {"COOKIE_SECURE": "true"}):
            path = Path(folder) / 'users.db'
            def application():
                app = FastAPI()
                install_accounts(app, path)
                return app
            headers = {'X-VirtualMarket': '1'}
            credentials = {'email': ' Persist@Example.com ', 'password': 'local-password-123'}
            with TestClient(application(), base_url='https://testserver', headers=headers) as client:
                self.assertEqual(client.post('/api/auth/register', json={**credentials, 'email':'invalid'}).status_code, 422)
                self.assertEqual(client.post('/api/auth/register', json={**credentials, 'password':'short'}).status_code, 422)
                self.assertEqual(client.post('/api/auth/register', json=credentials).status_code, 201)
                self.assertEqual(client.post('/api/auth/register', json={**credentials, 'email':'persist@example.com'}).status_code, 409)
                self.assertEqual(client.post('/api/auth/login', json=credentials).status_code, 200)
                token = client.cookies.get('vm_session')
                with connection(path) as db:
                    stored = db.execute('SELECT email,password_hash,salt FROM users').fetchone()
                    self.assertEqual(stored[0], 'persist@example.com')
                    self.assertNotEqual(stored[1], credentials['password'])
                    self.assertEqual(len(stored[2]), 32)
                    self.assertEqual(db.execute('SELECT token_hash FROM sessions').fetchone()[0], hashlib.sha256(token.encode()).hexdigest())
            # A fresh application instance uses the same persisted account and session.
            with TestClient(application(), base_url='https://testserver', headers=headers) as restarted:
                restarted.cookies.set('vm_session', token)
                response = restarted.get('/api/me')
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.headers['cache-control'], 'no-store')
                with connection(path) as db:
                    db.execute('UPDATE sessions SET expires_at=0')
                self.assertEqual(restarted.get('/api/me').status_code, 401)
                self.assertEqual(restarted.post('/api/auth/login', json=credentials).status_code, 200)

    def test_registration_password_boundaries(self):
        with tempfile.TemporaryDirectory() as folder:
            app = FastAPI()
            install_accounts(app, Path(folder) / 'users.db')
            with TestClient(app, base_url='https://testserver', headers={'X-VirtualMarket': '1'}) as client:
                for length, expected in [(9, 422), (10, 201), (20, 201), (21, 422)]:
                    payload = {'email': f'length{length}@example.com', 'password': 'a' * length}
                    self.assertEqual(client.post('/api/auth/register', json=payload).status_code, expected)
                    if expected == 201:
                        self.assertEqual(client.post('/api/auth/login', json=payload).status_code, 200)

    def test_legacy_schema_is_not_silently_overwritten(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'old.db'
            with connection(path) as db:
                db.execute('CREATE TABLE users(id INTEGER PRIMARY KEY, display_name TEXT)')
                db.execute("INSERT INTO users VALUES(1, 'Existing')")
            with self.assertRaisesRegex(RuntimeError, 'Unsupported users schema'):
                install_accounts(FastAPI(), path)
            with connection(path) as db:
                self.assertEqual(db.execute('SELECT display_name FROM users').fetchone()[0], 'Existing')

if __name__ == "__main__":
    unittest.main()
