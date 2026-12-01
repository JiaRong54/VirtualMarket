import hashlib
import tempfile
import time
import unittest
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient
from backend.UserProfile.accounts import connection, install_accounts


class ProfileFieldTests(unittest.TestCase):
    def test_username_validation_and_icon_reservation(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'users.db'
            app = FastAPI()
            install_accounts(app, path)
            with TestClient(app, base_url='https://testserver', headers={'X-VirtualMarket': '1'}) as client:
                credentials = {'email': 'profile@example.com', 'password': 'test-password-123'}
                for username in ['', '  ', 'ab', 'x' * 33, '<script>', 'hello world']:
                    self.assertEqual(client.post('/api/auth/register', json={**credentials, 'username': username}).status_code, 422)
                self.assertEqual(client.post('/api/auth/register', json={**credentials, 'username': ' Jerome_54 ', 'icon': 'untrusted.png'}).status_code, 201)
                self.assertEqual(client.post('/api/auth/login', json=credentials).status_code, 200)
                user = client.get('/api/me').json()
                self.assertEqual(user['username'], 'Jerome_54')
                self.assertIsNone(user['icon'])
                self.assertEqual(client.get('/api/watchlist').json()['user'], user)
                self.assertNotIn('password_hash', user)

    def test_existing_schema_upgrade_preserves_account_session_and_watchlist(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'users.db'
            schema = Path('backend/UserProfile/schema.sql').read_text(encoding='utf-8')
            old_schema = '\n'.join(line for line in schema.splitlines()
                                   if not line.strip().startswith(('username TEXT', 'icon TEXT')))
            salt = '11' * 16
            password = 'migration-password-123'
            password_hash = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1).hex()
            token = 'migration-test-token'
            with connection(path) as db:
                db.executescript(old_schema)
                db.execute('INSERT INTO users VALUES(?,?,?,?,?)', (7, 'old@example.com', password_hash, salt, 100))
                db.execute('INSERT INTO sessions VALUES(?,?,?)', (hashlib.sha256(token.encode()).hexdigest(), 7, int(time.time()) + 3600))
                db.execute('INSERT INTO watchlist_items VALUES(?,?,?,?,?)', (7, 'cs2', 'Saved item', '2026-11-01T00:00:00Z', 1234))
            for _ in range(2):
                app = FastAPI()
                install_accounts(app, path)
                with TestClient(app, base_url='https://testserver', headers={'X-VirtualMarket': '1'}) as client:
                    self.assertEqual(client.post('/api/auth/login', json={'email': 'old@example.com', 'password': password}).status_code, 200)
                    client.cookies.clear()
                    client.cookies.set('vm_session', token)
                    result = client.get('/api/watchlist')
                    self.assertEqual(result.status_code, 200)
                    self.assertEqual(result.json()['user']['username'], 'User7')
                    self.assertIsNone(result.json()['user']['icon'])
                    self.assertEqual(result.json()['items'][0]['added_price_minor'], 1234)
                with connection(path) as db:
                    self.assertEqual(db.execute('SELECT password_hash,salt,created_at FROM users').fetchone()[:], (password_hash, salt, 100))
            with connection(path) as db:
                db.execute("UPDATE users SET username='Renamed',icon='avatars/7.png'")
            install_accounts(FastAPI(), path)
            with connection(path) as db:
                self.assertEqual(db.execute('SELECT username,icon FROM users').fetchone()[:], ('Renamed', 'avatars/7.png'))


if __name__ == '__main__':
    unittest.main()
