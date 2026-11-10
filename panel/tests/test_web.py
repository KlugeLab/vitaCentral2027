"""Pruebas sin conexión externa; no alteran SCentralAPI."""
from unittest.mock import patch
from django.test import TestCase, override_settings
from django.urls import reverse
from panel.central_client import CentralClient, CentralAPIError, _CSRFParser


class BrowserTests(TestCase):
    def setUp(self):
        session = self.client.session
        session['central_sessionid'] = 'una-cookie-ficticia-de-prueba'
        session['central_csrf'] = 'token-ficticio'
        session['central_username'] = 'tony'
        session.save()

    @patch.object(CentralClient, 'list')
    def test_lista_sucursales_no_consulta_db_local(self, mock_list):
        mock_list.return_value = [{'uuid': '00000000-0000-4000-8000-000000000001',
                                   'codigo': 'SUC-001', 'nombre': 'Lindavista', 'activa': True}]
        r = self.client.get(reverse('panel:resource_list', args=['sucursales']))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Lindavista')
        mock_list.assert_called_once_with('sucursales/')

    @patch.object(CentralClient, 'list')
    @patch.object(CentralClient, 'call')
    def test_creacion_sucursal_usa_api(self, mock_call, mock_list):
        estado={'clave':'31','nombre':'Yucatán'}
        municipio={'uuid':'00000000-0000-4000-8000-000000000011','nombre':'Mérida'}
        cp={'uuid':'00000000-0000-4000-8000-000000000012','codigo':'97000'}
        colonia={'uuid':'00000000-0000-4000-8000-000000000013','nombre':'Centro'}
        def dataset(url):
            if url=='ubicaciones/estados/': return [estado]
            if 'municipios/' in url:return [municipio]
            if 'codigos-postales/' in url:return [cp]
            if 'colonias/' in url:return [colonia]
            return []
        mock_list.side_effect=dataset
        mock_call.return_value={'uuid':'00000000-0000-4000-8000-000000000001'}
        data={'codigo':'SUC-001','nombre':'Lindavista','tipo':'SUCURSAL','activa':'true',
              'estado':'31','municipio':municipio['uuid'],'codigo_postal':cp['uuid'],
              'colonia':colonia['uuid'],'calle':'Calle 1','numero_exterior':'100',
              'numero_interior':'','domicilio_fiscal':'Calle 1 #100, Mérida, Yucatán',
              'rfc':'ABCD800101AA1','correo':'ejemplo@dominio.mx','telefono':'9991234567'}
        r=self.client.post(reverse('panel:resource_create',args=['sucursales']),data)
        self.assertEqual(r.status_code,302)
        payload=mock_call.call_args.args[2]
        self.assertEqual(mock_call.call_args.args[:2],('POST','sucursales/'))
        self.assertEqual(payload['codigo'],'SUC-001')
        self.assertEqual(payload['estado'],'31')
        self.assertTrue(payload['activa'])

    @patch.object(CentralClient, 'call')
    def test_accion_desactivar_solo_post(self, mock_call):
        url = reverse('panel:deactivate', args=['empleados', '00000000-0000-4000-8000-000000000001'])
        self.assertEqual(self.client.get(url).status_code, 405)
        self.assertEqual(self.client.post(url).status_code, 302)
        mock_call.assert_called_once()

    def test_logout_elimina_sesion(self):
        self.assertEqual(self.client.post(reverse('panel:logout')).status_code, 302)
        self.assertNotIn('central_sessionid', self.client.session)


class LoginTests(TestCase):
    @patch('panel.views.login_central')
    def test_login_no_guarda_clave(self, mock_login):
        mock_login.return_value = {'central_sessionid': 'remoto-123', 'central_csrf': 'csrf', 'central_username': 'tony'}
        r = self.client.post(reverse('panel:login'), {'username': 'tony', 'password': 'contraseña-ficticia'})
        self.assertEqual(r.status_code, 302)
        self.assertNotIn('password', self.client.session)
        self.assertIn('central_sessionid', self.client.session)

    def test_csrftoken_formulario_admin(self):
        p = _CSRFParser()
        p.feed('<form><input type="hidden" name="csrfmiddlewaretoken" value="abc123"></form>')
        self.assertEqual(p.value, 'abc123')


class ClientTests(TestCase):
    @patch('panel.central_client._request')
    def test_error_403_no_simula_exito(self, fake):
        fake.return_value.status_code = 403
        fake.return_value.json.return_value = {'detail': 'No dispone de permiso.'}
        with self.assertRaises(CentralAPIError) as ctx:
            CentralClient({'central_sessionid': 'abc', 'central_csrf': 'xyz'}).call('GET', 'roles/')
        self.assertEqual(ctx.exception.status, 403)
