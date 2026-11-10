"""Adaptador BFF de desarrollo: reusa la sesión administrativa actual de SCentralAPI.

No guarda contraseñas y nunca expone la cookie de sesión de la API al navegador.
TODO producción: sustituir /admin/login/ por un endpoint formal de autenticación
administrativa u OIDC, con rotación/revocación y controles de sesión.
"""
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit
import requests
from django.conf import settings


class CentralAPIError(Exception):
    def __init__(self, message, status=None, fields=None):
        self.status = status
        self.fields = fields or {}
        super().__init__(message)


class _CSRFParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.value = ''

    def handle_starttag(self, tag, attrs):
        if tag != 'input':
            return
        attrs = dict(attrs)
        if attrs.get('name') == 'csrfmiddlewaretoken':
            self.value = attrs.get('value', '')


def _session():
    client = requests.Session()
    client.trust_env = False
    client.headers.update({'User-Agent': 'VitaSuite-SCentralWeb/0.1', 'Accept': 'application/json'})
    return client


def _verify():
    return settings.SCENTRAL_CA_BUNDLE or True


def _url(path):
    # Sólo rutas relativas, nunca URLs introducidas por el usuario.
    if path.startswith('/') or '://' in path or '..' in path:
        raise ValueError('Ruta de API no permitida')
    return urljoin(settings.SCENTRAL_API_URL, path)


def _request(client, method, path, **kwargs):
    try:
        return client.request(method, _url(path), timeout=settings.SCENTRAL_REQUEST_TIMEOUT,
                              allow_redirects=False, verify=_verify(), **kwargs)
    except requests.RequestException as exc:
        raise CentralAPIError('No se pudo establecer comunicación con SCentralAPI.') from exc


def login_central(username, password):
    """Inicia sesión en el Django Admin EXISTENTE (sin cambiar la API).

    Es un puente temporal específico del laboratorio: si /admin/login/
    cambia o se añade MFA, sustituir por un contrato de autenticación oficial.
    """
    s = _session()
    response = _request(s, 'GET', 'admin/login/?next=/admin/')
    if response.status_code != 200:
        raise CentralAPIError('No fue posible abrir el formulario de autenticación de SCentralAPI.', response.status_code)
    parser = _CSRFParser()
    parser.feed(response.text)
    csrf = s.cookies.get(settings.SCENTRAL_CSRF_COOKIE_NAME)
    token = parser.value or csrf
    if not csrf or not token:
        raise CentralAPIError('SCentralAPI no proporcionó la protección CSRF requerida.')
    response = _request(s, 'POST', 'admin/login/?next=/admin/',
                        data={'username': username, 'password': password,
                              'csrfmiddlewaretoken': token, 'next': '/admin/'},
                        headers={'Referer': _url('admin/login/?next=/admin/')})
    location = response.headers.get('Location', '')
    if response.status_code not in (301, 302, 303) or '/admin/login/' in location or not s.cookies.get(settings.SCENTRAL_SESSION_COOKIE_NAME):
        raise CentralAPIError('Usuario, contraseña o acceso administrativo no válidos.', 401)
    # No seguimos redirecciones a URLs controladas por el servidor remoto.
    return {'central_sessionid': s.cookies.get(settings.SCENTRAL_SESSION_COOKIE_NAME),
            'central_csrf': s.cookies.get(settings.SCENTRAL_CSRF_COOKIE_NAME, csrf),
            'central_username': username}


class CentralClient:
    def __init__(self, session):
        self.web_session = session
        self.client = _session()
        origin = urlsplit(settings.SCENTRAL_API_URL)
        self.client.cookies.set(settings.SCENTRAL_SESSION_COOKIE_NAME, session.get('central_sessionid', ''), path='/', domain=origin.hostname)
        self.client.cookies.set(settings.SCENTRAL_CSRF_COOKIE_NAME, session.get('central_csrf', ''), path='/', domain=origin.hostname)

    def call(self, method, resource, payload=None):
        if not self.web_session.get('central_sessionid'):
            raise CentralAPIError('Debes iniciar sesión.', 401)
        headers = {'Referer': settings.SCENTRAL_API_URL}
        if method.upper() not in ('GET', 'HEAD', 'OPTIONS'):
            headers['X-CSRFToken'] = self.web_session.get('central_csrf', '')
        kw = {'headers': headers}
        if payload is not None:
            kw['json'] = payload
        resp = _request(self.client, method, 'api/v1/' + resource.lstrip('/'), **kw)
        if resp.status_code in (301, 302, 303):
            raise CentralAPIError('La API respondió con una redirección inesperada.', resp.status_code)
        try:
            body = resp.json()
        except ValueError:
            body = {}
        if not (200 <= resp.status_code < 300):
            # No revelar detalles internos de error 5xx al usuario final.
            if resp.status_code >= 500:
                raise CentralAPIError('SCentralAPI produjo un error interno.', resp.status_code)
            if isinstance(body, dict):
                detail = body.get('detail', '')
                if isinstance(detail, list):
                    detail = '; '.join(map(str, detail))
                fields = {str(k): v for k, v in body.items() if k != 'detail'}
                message = str(detail or 'SCentralAPI rechazó la solicitud.')
                raise CentralAPIError(message, resp.status_code, fields)
            raise CentralAPIError('La operación fue rechazada por SCentralAPI.', resp.status_code)
        # Conserva CSRF rotado si la API lo actualiza.
        csrf = self.client.cookies.get(settings.SCENTRAL_CSRF_COOKIE_NAME)
        if csrf:
            self.web_session['central_csrf'] = csrf
        return body

    def list(self, resource):
        data = self.call('GET', resource)
        if isinstance(data, list):
            return data
        if isinstance(data, dict) and isinstance(data.get('results'), list):
            return data['results']
        raise CentralAPIError('Formato de listado inesperado de SCentralAPI.')
