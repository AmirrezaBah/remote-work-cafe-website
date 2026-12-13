import re
import unittest

from werkzeug.security import generate_password_hash
from main import create_app, db, User, Cafe, safe_url


def details(name='Test café', location='Central', url='https://example.com/map'):
    return dict(name=name, map_url=url, img_url='https://example.com/photo.jpg',
                location=location, has_socket='Yes', has_toilet='No', has_wifi='Yes',
                can_take_calls='No', seats='20–30', coffee_price='3 EUR')


class CafeTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app(dict(TESTING=True, SECRET_KEY='test-only',
                                   SQLALCHEMY_DATABASE_URI='sqlite:///:memory:',
                                   ADMIN_USER_ID=None, WTF_CSRF_ENABLED=False))
        self.client = self.app.test_client()
        with self.app.app_context():
            users = [User(username=name, password=generate_password_hash('password123'))
                     for name in ('owner', 'other', 'admin')]
            db.session.add_all(users)
            db.session.flush()
            self.owner, self.other, self.admin = [user.id for user in users]
            db.session.commit()

    def login(self, name):
        response = self.client.post('/login', data=dict(username=name, password='password123'))
        self.assertEqual(response.status_code, 302)

    def add(self):
        self.login('owner')
        response = self.client.post('/add-new-cafe', data=details())
        self.assertEqual(response.status_code, 302)
        with self.app.app_context():
            return db.session.scalar(db.select(Cafe)).id

    def switch(self, name):
        self.client.post('/logout')
        self.login(name)

    def test_public_and_empty_directory(self):
        for path in ('/', '/see-all-cafés', '/search-cafe', '/login', '/signup'):
            self.assertEqual(self.client.get(path).status_code, 200)
        self.assertEqual(self.client.get('/find-random-cafe').status_code, 404)
        self.assertEqual(self.client.get('/add-new-cafe').status_code, 302)

    def test_signup(self):
        response = self.client.post('/signup', data=dict(username='newuser',
                                    password='password123', confirm_password='password123'))
        self.assertEqual(response.status_code, 302)
        with self.app.app_context():
            user = db.session.scalar(db.select(User).where(User.username == 'newuser'))
            self.assertTrue(user.password.startswith('scrypt:'))

    def test_duplicate_signup_and_bad_login(self):
        self.assertEqual(self.client.post('/signup', data=dict(username='owner',
                         password='password123', confirm_password='password123')).status_code, 200)
        self.assertIn(b'Invalid username or password', self.client.post('/login',
                      data=dict(username='owner', password='wrong')).data)

    def test_legacy_password_upgrade(self):
        with self.app.app_context():
            user = db.session.get(User, self.owner)
            user.password = generate_password_hash('password123', method='pbkdf2:sha1:1000')
            db.session.commit()
        self.login('owner')
        with self.app.app_context():
            self.assertTrue(db.session.get(User, self.owner).password.startswith('scrypt:'))

    def test_add_and_search(self):
        cafe_id = self.add()
        result = self.client.post('/search-cafe', data={'location': ' central '}).get_json()
        self.assertEqual(result['cafes']['Test café']['id'], cafe_id)
        self.assertNotIn('user_id', result['cafes']['Test café'])
        self.assertEqual(self.client.get('/find-random-cafe').get_json()['cafe']['id'], cafe_id)
        self.assertIn('Test café', self.client.get('/see-all-cafés').get_data(as_text=True))

    def test_duplicate_and_invalid_cafe(self):
        self.add()
        self.assertIn(b'already exists', self.client.post('/add-new-cafe', data=details()).data)
        invalid = details('Another', url='javascript:alert(1)')
        self.assertEqual(self.client.post('/add-new-cafe', data=invalid).status_code, 200)
        with self.app.app_context():
            self.assertEqual(db.session.scalar(db.select(db.func.count(Cafe.id))), 1)

    def test_permissions_and_owner_preserved(self):
        cafe_id = self.add()
        path = f'/update-cafe/{cafe_id}'
        self.assertEqual(self.client.get(path).status_code, 200)
        self.assertEqual(self.client.post(path, data=details('Updated')).status_code, 302)
        self.assertEqual(self.client.post(f'/delete-cafe/{cafe_id}').status_code, 403)
        self.switch('other')
        self.assertEqual(self.client.get(path).status_code, 403)
        self.assertEqual(self.client.post(path, data=details('Stolen')).status_code, 403)
        self.assertEqual(self.client.post(f'/delete-cafe/{cafe_id}').status_code, 403)
        self.app.config['ADMIN_USER_ID'] = self.admin
        self.switch('admin')
        self.assertEqual(self.client.post(path, data=details('Admin edit')).status_code, 302)
        with self.app.app_context():
            cafe = db.session.get(Cafe, cafe_id)
            self.assertEqual((cafe.name, cafe.user_id), ('Admin edit', self.owner))
        self.assertEqual(self.client.get(f'/delete-cafe/{cafe_id}').status_code, 405)
        self.assertEqual(self.client.post(f'/delete-cafe/{cafe_id}').status_code, 302)
        self.assertEqual(self.client.get('/find-random-cafe').status_code, 404)

    def test_missing_cafe_and_logout(self):
        self.login('owner')
        self.assertEqual(self.client.get('/update-cafe/999').status_code, 404)
        self.assertEqual(self.client.get('/logout').status_code, 405)
        self.assertEqual(self.client.post('/logout').status_code, 302)
        self.assertEqual(self.client.get('/add-new-cafe').status_code, 302)

    def test_csrf(self):
        self.app.config['WTF_CSRF_ENABLED'] = True
        self.assertEqual(self.client.post('/login', data=dict(username='owner', password='password123')).status_code, 400)
        page = self.client.get('/login').get_data(as_text=True)
        token = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', page).group(1)
        self.assertEqual(self.client.post('/login', data=dict(username='owner',
                         password='password123', csrf_token=token)).status_code, 302)
        self.assertEqual(self.client.post('/logout').status_code, 400)
        self.assertEqual(self.client.post('/add-new-cafe', data=details()).status_code, 400)

    def test_admin_must_exist(self):
        with self.assertRaisesRegex(RuntimeError, 'existing account'):
            create_app(dict(TESTING=True, SECRET_KEY='test-only',
                            SQLALCHEMY_DATABASE_URI='sqlite:///:memory:',
                            ADMIN_USER_ID=1))

    def test_safe_urls(self):
        for url in ('https://example.com/path', 'http://example.org'):
            self.assertTrue(safe_url(url))
        for url in ('javascript:alert(1)', '//example.com', 'https://', 'https://user:pass@example.com',
                    'https://exa mple.com', 'https://[broken', None):
            self.assertFalse(safe_url(url))


if __name__ == '__main__':
    unittest.main()
