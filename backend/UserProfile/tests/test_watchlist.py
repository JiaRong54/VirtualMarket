import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from backend.UserProfile.accounts import connection, install_accounts


class WatchlistTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.path = Path(self.folder.name) / 'users.db'
        env = patch.dict(os.environ, {'COOKIE_SECURE': 'true'})
        env.start()
        self.addCleanup(env.stop)
        self.a = self.client()
        self.b = self.client()
        self.item = {'game': 'cs2', 'item_name': 'StatTrak™ AK-47 | Redline (Field-Tested)', 'added_price_minor': 1500}
        for client, email in [(self.a, 'a@example.com'), (self.b, 'b@example.com')]:
            credentials = {'email': email, 'password': 'long-password-123'}
            self.assertEqual(client.post('/api/auth/register', json=credentials).status_code, 201)
            self.assertEqual(client.post('/api/auth/login', json=credentials).status_code, 200)

    def client(self):
        app = FastAPI()
        install_accounts(app, self.path)
        client = TestClient(app, base_url='https://testserver', headers={'X-VirtualMarket': '1'})
        self.addCleanup(client.close)
        return client

    def test_restore_duplicate_and_account_isolation(self):
        saved = self.a.post('/api/watchlist', json=self.item)
        self.assertEqual(saved.status_code, 200)
        original = saved.json()
        self.assertEqual(self.a.post('/api/watchlist', json={**self.item, 'added_price_minor': 9999}).json(), original)
        self.assertEqual(self.b.get('/api/watchlist').json()['items'], [])
        self.assertEqual(self.b.post('/api/watchlist', json=self.item).status_code, 200)
        self.a.post('/api/auth/logout')
        self.assertEqual(self.a.get('/api/watchlist').status_code, 401)
        self.a.post('/api/auth/login', json={'email': 'a@example.com', 'password': 'long-password-123'})
        restarted = self.client()
        restarted.cookies.set('vm_session', self.a.cookies.get('vm_session'))
        response = restarted.get('/api/watchlist')
        self.assertEqual(response.json()['items'], [original])
        self.assertEqual(response.headers['cache-control'], 'no-store')
        key = {k: self.item[k] for k in ('game', 'item_name')}
        for _ in range(2):
            self.assertEqual(restarted.request('DELETE', '/api/watchlist', json=key).status_code, 200)
        self.assertEqual(self.a.get('/api/watchlist').json()['items'], [])
        self.assertEqual(len(self.b.get('/api/watchlist').json()['items']), 1)

    def test_validation_and_session_protection(self):
        for changes in [{'game': 'other'}, {'item_name': '  '}, {'added_price_minor': -1},
                        {'added_price_minor': 1.5}, {'added_price_minor': True},
                        {'added_price_minor': 9007199254740992}, {'user_id': 2}, {'added_at': 'forged'}]:
            self.assertEqual(self.a.post('/api/watchlist', json={**self.item, **changes}).status_code, 422)
        self.assertEqual(self.a.post('/api/watchlist', json={**self.item, 'added_price_minor': None}).status_code, 200)
        other_id = self.b.get('/api/me').json()['id']
        self.assertEqual(self.a.post('/api/watchlist', json=self.item, headers={'X-VirtualMarket-User': str(other_id)}).status_code, 409)
        self.a.headers.pop('X-VirtualMarket')
        self.assertEqual(self.a.post('/api/watchlist', json=self.item).status_code, 403)
        self.a.headers['X-VirtualMarket'] = '1'
        with connection(self.path) as db:
            db.execute('UPDATE sessions SET expires_at=0')
        key = {k: self.item[k] for k in ('game', 'item_name')}
        self.assertEqual(self.a.get('/api/watchlist').status_code, 401)
        self.assertEqual(self.a.post('/api/watchlist', json=self.item).status_code, 401)
        self.assertEqual(self.a.request('DELETE', '/api/watchlist', json=key).status_code, 401)


if __name__ == '__main__':
    unittest.main()
