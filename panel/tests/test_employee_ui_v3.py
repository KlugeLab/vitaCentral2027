"""Contrato UI ↔ SCentralAPI (sin llamadas reales ni cambios a PostgreSQL)."""
from unittest.mock import patch
from django.test import TestCase
from django.urls import reverse
from panel.central_client import CentralAPIError, CentralClient

EMP = '00000000-0000-4000-8000-000000000011'
ROL = '00000000-0000-4000-8000-000000000022'
SUC = '00000000-0000-4000-8000-000000000033'
ASS = '00000000-0000-4000-8000-000000000044'
PER = '00000000-0000-4000-8000-000000000055'
EMPLOYEE = {'id': EMP, 'codigo_empleado':'EMP-001', 'username':'jperez', 'first_name':'Juan',
            'last_name':'Pérez', 'email':'juan@ejemplo.local', 'is_active':True}
ROLE = {'uuid':ROL,'codigo':'CAJERO','nombre':'Cajero','activo':True,'permisos':[PER]}
BRANCH = {'uuid':SUC,'codigo':'SUC-001','nombre':'Lindavista','activa':True}
ASSIGNMENT = {'uuid':ASS, 'empleado_uuid':EMP,'rol_uuid':ROL,'sucursal_uuid':SUC,
              'activa':True,'vigente_desde':None,'vigente_hasta':None}
PERMISSION = {'uuid':PER,'app_label':'organizacion','codename':'view_sucursal',
              'modelo':'sucursal','descripcion':'Puede consultar sucursales','activo':True}


def fake_list(resource):
    return {
        'empleados/': [EMPLOYEE],
        'roles/': [ROLE],
        'sucursales/': [BRANCH],
        'asignaciones/': [ASSIGNMENT],
        'permisos/': [PERMISSION],
    }[resource]


class EmployeeUITests(TestCase):
    def setUp(self):
        s=self.client.session
        s['central_sessionid']='session-test'
        s['central_csrf']='csrf-test'
        s['central_username']='admin'
        s.save()

    @patch.object(CentralClient,'list',side_effect=fake_list)
    def test_lista_concatenacion_y_asignacion(self, _):
        r=self.client.get(reverse('panel:resource_list',args=['empleados']))
        self.assertContains(r,'Juan Pérez')
        self.assertContains(r,'SUC-001 · CAJERO')
        for header in ('Código','Nombre','Usuario','Sucursal - Rol','Estado','Acciones'):
            self.assertContains(r,header)
        self.assertContains(r,'bi-person-plus-fill')
        self.assertContains(r,'Nuevo Empleado')
        self.assertContains(r,reverse('panel:employee_detail',args=[EMP]))
        self.assertContains(r,reverse('panel:employee_edit',args=[EMP]))

    @patch.object(CentralClient,'list')
    def test_lista_muestra_pendiente_cuando_no_existe_asignacion(self, mock_list):
        mock_list.side_effect=lambda slug: [] if slug=='asignaciones/' else fake_list(slug)
        r=self.client.get(reverse('panel:resource_list',args=['empleados']))
        self.assertContains(r,'Pendiente')

    @patch.object(CentralClient,'list',side_effect=fake_list)
    @patch.object(CentralClient,'call')
    def test_detalle_muestra_permisos_por_rol_y_sucursal(self, mock_call, _):
        mock_call.return_value=EMPLOYEE
        r=self.client.get(reverse('panel:employee_detail',args=[EMP]))
        self.assertContains(r,'Juan Pérez')
        self.assertContains(r,'Lindavista')
        self.assertContains(r,'Cajero')
        self.assertContains(r,'organizacion.view_sucursal')
        mock_call.assert_called_once_with('GET',f'empleados/{EMP}/')

    @patch.object(CentralClient,'call')
    def test_crear_no_intenta_asignar_sucursal_ni_rol(self, mock_call):
        mock_call.return_value={'id':EMP}
        url=reverse('panel:resource_create',args=['empleados'])
        r=self.client.get(url)
        self.assertContains(r,'Nuevo Empleado')
        self.assertContains(r,'Registra los datos de acceso')
        self.assertContains(r,'Acceso y permisos')
        self.assertContains(r,'name="sucursal_uuid"')
        self.assertContains(r,'name="rol_uuid"')
        self.assertContains(r,'disabled')
        r=self.client.post(url,{'codigo_empleado':'EMP-001','username':'jperez',
                                'first_name':'Juan','last_name':'Pérez','email':'',
                                'password':'Contraseña-de-prueba-1234',
                                'sucursal_uuid':SUC, 'rol_uuid':ROL})
        self.assertEqual(r.status_code,302)
        mock_call.assert_called_once()
        args=mock_call.call_args.args
        self.assertEqual(args[:2],('POST','empleados/'))
        self.assertNotIn('rol_uuid',args[2])
        self.assertNotIn('sucursal_uuid',args[2])
        self.assertNotIn('estado',args[2])

    @patch.object(CentralClient,'list',side_effect=fake_list)
    @patch.object(CentralClient,'call')
    def test_edicion_patch_y_asignacion_post(self,mock_call,_):
        mock_call.side_effect=lambda method,*rest: EMPLOYEE if method=='GET' else {}
        url=reverse('panel:employee_edit',args=[EMP])
        r=self.client.get(url)
        self.assertContains(r,'Editar Empleado')
        self.assertContains(r,'SUC-001')
        self.assertNotContains(r,'name="rol_uuid" disabled')
        payload={'username':'jperez','first_name':'Juan Carlos','last_name':'Pérez',
                 'email':'juan@ejemplo.local', 'rol_uuid':ROL,'sucursal_uuid':SUC}
        r=self.client.post(url,payload)
        self.assertEqual(r.status_code,200)  # Ya tenía esa misma asignación; se rechaza duplicar.
        self.assertContains(r,'ya tiene esa asignación activa')
        self.assertEqual([x.args[0] for x in mock_call.call_args_list],['GET','GET'])

    @patch.object(CentralClient,'list')
    @patch.object(CentralClient,'call')
    def test_editar_sin_asignacion_permite_crearla(self,mock_call,mock_list):
        mock_list.side_effect=lambda slug: [] if slug=='asignaciones/' else fake_list(slug)
        mock_call.side_effect=lambda method,*rest: EMPLOYEE if method=='GET' else {}
        url=reverse('panel:employee_edit',args=[EMP])
        r=self.client.post(url,{'username':'jperez','first_name':'Juan Carlos','last_name':'Pérez',
                                'email':'juan@ejemplo.local', 'rol_uuid':ROL,'sucursal_uuid':SUC})
        self.assertEqual(r.status_code,302)
        calls=[c.args for c in mock_call.call_args_list]
        self.assertIn(('PATCH',f'empleados/{EMP}/',{'first_name':'Juan Carlos'}),calls)
        self.assertIn(('POST','asignaciones/',{'empleado_uuid':EMP,'rol_uuid':ROL,'sucursal_uuid':SUC}),calls)

    @patch.object(CentralClient,'list')
    @patch.object(CentralClient,'call')
    def test_edicion_requiere_sucursal_y_rol_juntos(self,mock_call,mock_list):
        mock_list.side_effect=lambda slug: [] if slug=='asignaciones/' else fake_list(slug)
        mock_call.side_effect=lambda method,*rest: EMPLOYEE if method=='GET' else {}
        r=self.client.post(reverse('panel:employee_edit',args=[EMP]),{
            'username':'jperez','first_name':'Juan','last_name':'Pérez',
            'email':'juan@ejemplo.local','sucursal_uuid':SUC,'rol_uuid':''})
        self.assertContains(r,'Selecciona tanto la sucursal como el rol')
        self.assertEqual([c.args[0] for c in mock_call.call_args_list],['GET'])

    @patch.object(CentralClient,'list')
    @patch.object(CentralClient,'call')
    def test_error_post_asignacion_no_promete_atomicidad(self,mock_call,mock_list):
        mock_list.side_effect=lambda slug: [] if slug=='asignaciones/' else fake_list(slug)
        def call(method,*rest):
            if method=='GET': return EMPLOYEE
            if method=='POST': raise CentralAPIError('No se pudo asignar.',400)
            return {}
        mock_call.side_effect=call
        url=reverse('panel:employee_edit',args=[EMP])
        r=self.client.post(url,{'username':'jperez','first_name':'Juan Carlos','last_name':'Pérez',
                                'email':'juan@ejemplo.local','sucursal_uuid':SUC,'rol_uuid':ROL},follow=True)
        self.assertContains(r,'No se pudo asignar.')
        self.assertContains(r,'Los datos personales se actualizaron, pero la asignación no pudo guardarse.')
