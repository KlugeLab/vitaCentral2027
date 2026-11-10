from unittest.mock import patch
from requests import Response
from django.test import SimpleTestCase, override_settings
from panel.central_client import login_central, CentralClient


@override_settings(
    SCENTRAL_API_URL='http://127.0.0.1:8001/',
    SCENTRAL_SESSION_COOKIE_NAME='vita_central_session',
    SCENTRAL_CSRF_COOKIE_NAME='vita_central_csrf',
)
class CookieNamesTests(SimpleTestCase):
    def test_login_recoge_cookies_reales_de_scentralapi(self):
        def fake_request(session, method, path, **kwargs):
            resp = Response()
            if method == 'GET':
                resp.status_code = 200
                resp._content = (
                    '<form><input type="hidden" name="csrfmiddlewaretoken" value="csrf-del-form"></form>'
                ).encode('utf-8')
                session.cookies.set('vita_central_csrf', 'csrf-inicial')
            else:
                self.assertEqual(kwargs['data']['csrfmiddlewaretoken'], 'csrf-del-form')
                resp.status_code = 302
                resp.headers['Location'] = '/admin/'
                session.cookies.set('vita_central_session', 'sesion-valida-de-prueba')
                session.cookies.set('vita_central_csrf', 'csrf-rotado')
            return resp

        with patch('panel.central_client._request', side_effect=fake_request):
            credentials = login_central('admin', 'clave-ficticia')
        self.assertEqual(credentials['central_sessionid'], 'sesion-valida-de-prueba')
        self.assertEqual(credentials['central_csrf'], 'csrf-rotado')

    def test_cliente_reenvia_cookies_reales(self):
        client = CentralClient({'central_sessionid': 'sesion-valida', 'central_csrf': 'csrf-valido'})
        self.assertEqual(client.client.cookies.get('vita_central_session'), 'sesion-valida')
        self.assertEqual(client.client.cookies.get('vita_central_csrf'), 'csrf-valido')
        self.assertIsNone(client.client.cookies.get('sessionid'))
        self.assertIsNone(client.client.cookies.get('csrftoken'))
