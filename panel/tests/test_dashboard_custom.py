from unittest.mock import patch
from django.test import TestCase, override_settings
from django.urls import reverse
from panel.central_client import CentralClient
from panel.quick_actions import quick_actions_for


class DashboardCustomizationTests(TestCase):
    def setUp(self):
        session = self.client.session
        session['central_sessionid'] = 'solo-prueba'
        session['central_csrf'] = 'solo-prueba'
        session['central_username'] = 'gerente'
        session.save()

    @override_settings(SCENTRAL_QUICK_ACTIONS_BY_USER='{"*": ["crear_sucursal"], "gerente": ["crear_empleado", "crear_rol"], "auditor": []}')
    def test_acciones_usuario(self):
        self.assertEqual([x['kind'] for x in quick_actions_for('gerente')], ['empleados', 'roles'])
        self.assertEqual([x['kind'] for x in quick_actions_for('auditor')], [])
        self.assertEqual([x['kind'] for x in quick_actions_for('otro')], ['sucursales'])

    @patch.object(CentralClient, 'list')
    @patch.object(CentralClient, 'call')
    @override_settings(SCENTRAL_QUICK_ACTIONS_BY_USER='{"*": [], "gerente": ["crear_empleado"]}')
    def test_panel_tema_menu_y_atajos(self, mock_call, mock_list):
        mock_call.return_value = {'status': 'ok'}
        mock_list.return_value = []
        r = self.client.get(reverse('panel:home'))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Resumen General')
        self.assertContains(r, 'Configuración')
        self.assertContains(r, 'Mayoristas')
        self.assertContains(r, 'data-bs-theme-value="dark"')
        self.assertContains(r, 'data-lte-toggle="fullscreen"')
        self.assertContains(r, 'Crear empleado')
        self.assertNotContains(r, 'Registrar sucursal')
        self.assertNotContains(r, 'Estado de integración')

    def test_profile_sesion(self):
        r = self.client.get(reverse('panel:profile'))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'gerente')
        self.assertContains(r, 'Cuenta de acceso')

    @patch('panel.views.login_central')
    def test_login_nuevo_mensaje_temporal(self, mock_login):
        self.client.post(reverse('panel:logout'))
        mock_login.return_value = {'central_sessionid': 'remota', 'central_csrf': 'csrf', 'central_username': 'admin'}
        r = self.client.post(reverse('panel:login'), {'username': 'admin', 'password': 'no-real'}, follow=True)
        self.assertContains(r, 'Sesión administrativa iniciada')
        self.assertContains(r, 'data-dismiss-ms="60000"')
        self.assertNotContains(r, 'Sesión administrativa iniciada en SCentralAPI.')

    @override_settings(SCENTRAL_LOGIN_STYLE='vitaweb2027')
    def test_login_por_defecto(self):
        self.client.post(reverse('panel:logout'))
        r = self.client.get(reverse('panel:login'))
        self.assertTemplateUsed(r, 'panel/login.html')
        self.assertContains(r, 'Conección segura')
        self.assertContains(r, 'Ingresa con tu cuenta administrativa')

    @override_settings(SCENTRAL_LOGIN_STYLE='vita')
    def test_login_alternativo(self):
        self.client.post(reverse('panel:logout'))
        r = self.client.get(reverse('panel:login'))
        self.assertTemplateUsed(r, 'panel/login_vita.html')
        self.assertContains(r, 'Ingresa con tu cuenta administrativa')
