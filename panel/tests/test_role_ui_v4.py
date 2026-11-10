"""Roles en SCentral v4. Simula SCentralAPI; nunca modifica la base central."""
from unittest.mock import patch
from django.test import TestCase
from django.urls import reverse
from panel.central_client import CentralClient, CentralAPIError

ROLE_UUID = '00000000-0000-4000-8000-000000000022'
PERM_UUID = '00000000-0000-4000-8000-000000000055'
ROLE = {
    'uuid': ROLE_UUID, 'codigo': 'CAJERO', 'nombre': 'Cajero',
    'descripcion': 'Operación de caja', 'activo': True, 'version': 2,
    'permisos': [PERM_UUID],
}
PERM = {
    'uuid': PERM_UUID, 'app_label': 'organizacion', 'modelo': 'sucursal',
    'codename': 'view_sucursal', 'descripcion': 'Consultar sucursales', 'activo': True,
}

class RolesUITests(TestCase):
    def setUp(self):
        session = self.client.session
        session['central_sessionid'] = 'session-pruebas'
        session['central_csrf'] = 'csrf-pruebas'
        session['central_username'] = 'administrador'
        session.save()

    @patch.object(CentralClient, 'list', return_value=[ROLE])
    def test_listado_icono_boton_y_acciones(self, mock_list):
        response = self.client.get(reverse('panel:resource_list', args=['roles']))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Consulta y Administración de Roles')
        self.assertNotContains(response, 'Listado administrativo sincronizado con SCentralAPI')
        self.assertContains(response, 'Nuevo Rol')
        self.assertContains(response, 'bi-person-badge')
        self.assertContains(response, 'Cajero')
        self.assertContains(response, '1 permiso')
        self.assertContains(response, reverse('panel:role_detail', args=[ROLE_UUID]))
        self.assertContains(response, reverse('panel:role_edit', args=[ROLE_UUID]))
        self.assertContains(response, reverse('panel:role_permissions', args=[ROLE_UUID]))
        mock_list.assert_called_once_with('roles/')

    @patch.object(CentralClient, 'list', return_value=[ROLE])
    def test_busqueda_roles(self, _):
        response = self.client.get(reverse('panel:resource_list', args=['roles']) + '?q=cajero')
        self.assertContains(response, 'Cajero')
        response = self.client.get(reverse('panel:resource_list', args=['roles']) + '?q=inexistente')
        self.assertContains(response, 'No se encontraron roles')

    @patch.object(CentralClient, 'list', return_value=[PERM])
    @patch.object(CentralClient, 'call', return_value=ROLE)
    def test_detalle_describe_rol_y_permisos(self, mock_call, mock_list):
        response = self.client.get(reverse('panel:role_detail', args=[ROLE_UUID]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Detalle del Rol')
        self.assertContains(response, 'organizacion.view_sucursal')
        self.assertContains(response, 'Consultar sucursales')
        self.assertContains(response, 'Permisos asignados')
        mock_call.assert_called_once_with('GET', f'roles/{ROLE_UUID}/')
        mock_list.assert_called_once_with('permisos/')

    @patch.object(CentralClient, 'call', return_value=ROLE)
    def test_formulario_edicion_codigo_inmutable(self, mock_call):
        response = self.client.get(reverse('panel:role_edit', args=[ROLE_UUID]))
        self.assertContains(response, 'Editar Rol')
        self.assertContains(response, 'name="codigo"')
        self.assertContains(response, 'disabled')
        self.assertContains(response, 'CAJERO')
        mock_call.assert_called_once_with('GET', f'roles/{ROLE_UUID}/')

    @patch.object(CentralClient, 'call')
    def test_editar_nombre_descripcion_usa_patch_sin_codigo(self, mock_call):
        mock_call.side_effect = lambda method, *_: ROLE if method == 'GET' else ROLE
        response = self.client.post(reverse('panel:role_edit', args=[ROLE_UUID]), {
            'codigo': 'ADMIN',  # Campo deshabilitado, no debe enviarse al API.
            'nombre': 'Cajero Principal', 'descripcion': 'Nuevo alcance',
            'activo': 'true',
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response['Location'], reverse('panel:role_detail', args=[ROLE_UUID]))
        mock_call.assert_any_call('PATCH', f'roles/{ROLE_UUID}/', {
            'nombre': 'Cajero Principal', 'descripcion': 'Nuevo alcance',
        })
        self.assertEqual(mock_call.call_count, 2)

    @patch.object(CentralClient, 'call', return_value=ROLE)
    def test_editar_sin_cambios_no_genera_evento(self, mock_call):
        response = self.client.post(reverse('panel:role_edit', args=[ROLE_UUID]), {
            'nombre': 'Cajero', 'descripcion': 'Operación de caja', 'activo': 'true',
        })
        self.assertEqual(response.status_code, 302)
        mock_call.assert_called_once_with('GET', f'roles/{ROLE_UUID}/')

    @patch.object(CentralClient, 'call')
    def test_error_api_patch_se_muestra_sin_simular_exito(self, mock_call):
        def simulate(method, *_):
            if method == 'GET': return ROLE
            raise CentralAPIError('Actualización no autorizada.', 403)
        mock_call.side_effect = simulate
        response = self.client.post(reverse('panel:role_edit', args=[ROLE_UUID]), {
            'nombre': 'Otro', 'descripcion': 'Otro', 'activo': 'false',
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Actualización no autorizada.')

    @patch.object(CentralClient, 'call', return_value={'uuid': ROLE_UUID})
    def test_alta_rol_usa_endpoint_existente(self, mock_call):
        url = reverse('panel:resource_create', args=['roles'])
        self.assertContains(self.client.get(url), 'Nuevo Rol')
        response = self.client.post(url, {
            'codigo': 'CAJERO', 'nombre': 'Cajero', 'descripcion': 'Operación de caja', 'activo': 'true',
        })
        self.assertEqual(response.status_code, 302)
        mock_call.assert_called_once_with('POST', 'roles/', {
            'codigo': 'CAJERO', 'nombre': 'Cajero', 'descripcion': 'Operación de caja',
        })

    def test_sin_sesion_redirige_login(self):
        self.client.session.flush()
        self.assertEqual(self.client.get(reverse('panel:role_detail', args=[ROLE_UUID])).status_code, 302)
        self.assertEqual(self.client.get(reverse('panel:role_edit', args=[ROLE_UUID])).status_code, 302)
