"""Cobertura del módulo Catálogos → Proveedor e incorporación de llaves en Editar sucursal.
Usa mocks: nunca contacta a SCentralAPI ni requiere contraseñas reales.
"""
from unittest.mock import patch
from django.test import TestCase
from django.urls import reverse
from panel.central_client import CentralClient, CentralAPIError

PRV_ID='00000000-0000-4000-8000-000000000042'
KEY_ID='00000000-0000-4000-8000-000000000043'
SUC_ID='00000000-0000-4000-8000-000000000001'
MUN_ID='00000000-0000-4000-8000-000000000011'
CP_ID='00000000-0000-4000-8000-000000000012'
COL_ID='00000000-0000-4000-8000-000000000013'

SUC={'uuid':SUC_ID,'codigo':'SUC-001','nombre':'Lindavista','tipo':'SUCURSAL',
     'activa':True,'estado':'31','municipio':MUN_ID,'codigo_postal':CP_ID,'colonia':COL_ID,
     'calle':'Calle 1','numero_exterior':'100','numero_interior':'',
     'domicilio_fiscal':'Calle 1 #100','rfc':'ABCD800101AA1',
     'correo':'ejemplo@dominio.mx','telefono':'9991234567'}
PROVEEDOR={'uuid':PRV_ID,'codigo':'PROV-001','nombre':'Mayorista Prueba','activo':True}
KEY={'uuid':KEY_ID,'sucursal':SUC_ID,'proveedor':PRV_ID,
     'llave_mascara':'••••4455','activa':True}


def lista_api(path, keys=None):
    if path == 'proveedores/': return [PROVEEDOR]
    if path.startswith('llaves-proveedor/'):
        return keys or []
    if 'ubicaciones/estados/' in path:return [{'clave':'31','nombre':'Yucatán'}]
    if 'ubicaciones/municipios/' in path:return [{'uuid':MUN_ID,'nombre':'Mérida'}]
    if 'ubicaciones/codigos-postales/' in path:return [{'uuid':CP_ID,'codigo':'97000'}]
    if 'ubicaciones/colonias/' in path:return [{'uuid':COL_ID,'nombre':'Centro'}]
    if path == 'sucursales/': return [SUC]
    return []


def post_sucursal(**extras):
    return {
        'codigo':'SUC-001','nombre':'Lindavista','tipo':'SUCURSAL','activa':'true',
        'estado':'31','municipio':MUN_ID,'codigo_postal':CP_ID,'colonia':COL_ID,
        'calle':'Calle 1','numero_exterior':'100','numero_interior':'',
        'domicilio_fiscal':'Calle 1 #100','rfc':'ABCD800101AA1',
        'correo':'ejemplo@dominio.mx','telefono':'9991234567',
        **extras,
    }


class ProveedoresUITests(TestCase):
    def setUp(self):
        s=self.client.session
        s.update({'central_sessionid':'test-cookie','central_csrf':'csrf','central_username':'admin'})
        s.save()

    def test_menu_catalogos_habilitado_y_submenu(self):
        with patch.object(CentralClient,'call',return_value={}):
            with patch.object(CentralClient,'list',return_value=[]):
                response=self.client.get(reverse('panel:proveedor_list'))
        self.assertEqual(response.status_code,200)
        self.assertContains(response,'Catálogos')
        self.assertContains(response,'Proveedor')
        self.assertNotContains(response,'Catálogos <span class="sc-soon">Próximo</span>')
        self.assertContains(response,'Consulta y Administración de Proveedores')

    def test_proveedores_exige_sesion(self):
        self.client.session.flush()
        response=self.client.get(reverse('panel:proveedor_list'))
        self.assertEqual(response.status_code,302)
        self.assertIn('/login/',response.url)

    @patch.object(CentralClient,'list',return_value=[PROVEEDOR])
    def test_listado_y_acciones(self, mock_list):
        response=self.client.get(reverse('panel:proveedor_list'))
        self.assertEqual(response.status_code,200)
        self.assertContains(response,'Mayorista Prueba')
        self.assertContains(response,'Nuevo Proveedor')
        self.assertContains(response,reverse('panel:proveedor_detail',args=[PRV_ID]))
        self.assertContains(response,reverse('panel:proveedor_edit',args=[PRV_ID]))
        self.assertContains(response,reverse('panel:proveedor_deactivate',args=[PRV_ID]))
        mock_list.assert_called_once_with('proveedores/')

    @patch.object(CentralClient,'list',return_value=[PROVEEDOR])
    def test_busqueda_por_codigo_no_inventa_registros(self, mock_list):
        response=self.client.get(reverse('panel:proveedor_list')+'?q=INEXISTENTE')
        self.assertContains(response,'No se encontraron proveedores')
        self.assertNotContains(response,'Mayorista Prueba')

    @patch.object(CentralClient,'call',return_value=PROVEEDOR)
    def test_alta_envia_post_y_redirige_a_detalle(self, call):
        response=self.client.post(reverse('panel:proveedor_create'),{
            'codigo':'PROV-001', 'nombre':'Mayorista Prueba',
        })
        self.assertRedirects(response,reverse('panel:proveedor_detail',args=[PRV_ID]),fetch_redirect_response=False)
        call.assert_called_once_with('POST','proveedores/',{'codigo':'PROV-001','nombre':'Mayorista Prueba'})

    @patch.object(CentralClient,'call')
    def test_edit_envia_patch_sin_recrear(self, call):
        call.side_effect=lambda method,*args: PROVEEDOR if method=='GET' else {'activo':False}
        response=self.client.post(reverse('panel:proveedor_edit',args=[PRV_ID]),{
            'codigo':'PROV-001','nombre':'Mayorista Actualizado','activo':'false'
        })
        self.assertEqual(response.status_code,302)
        call.assert_any_call('PATCH',f'proveedores/{PRV_ID}/',{'nombre':'Mayorista Actualizado','activo':False})

    @patch.object(CentralClient,'call')
    def test_baja_logica_post_patch(self, call):
        call.side_effect=lambda method,*args: PROVEEDOR if method=='GET' else {'activo':False}
        url=reverse('panel:proveedor_deactivate',args=[PRV_ID])
        self.assertEqual(self.client.get(url).status_code,405)
        response=self.client.post(url)
        self.assertEqual(response.status_code,302)
        call.assert_any_call('PATCH',f'proveedores/{PRV_ID}/',{'activo':False})

    @patch.object(CentralClient,'list')
    @patch.object(CentralClient,'call',return_value=PROVEEDOR)
    def test_detalle_muestra_llaves_mascara(self, call, mock_list):
        mock_list.side_effect=lambda path:lista_api(path,keys=[KEY])
        response=self.client.get(reverse('panel:proveedor_detail',args=[PRV_ID]))
        self.assertEqual(response.status_code,200)
        self.assertContains(response,'4455')
        self.assertContains(response,'Lindavista')
        self.assertNotContains(response,'Llave en claro')

    @patch.object(CentralClient,'list')
    @patch.object(CentralClient,'call')
    def test_sucursal_editar_muestra_seleccion_y_ningun_nuevo_proveedor(self, call, mock_list):
        call.return_value=SUC
        mock_list.side_effect=lambda path:lista_api(path,keys=[KEY])
        response=self.client.get(reverse('panel:sucursal_edit',args=[SUC_ID]))
        self.assertContains(response,'vinculo-proveedor')
        self.assertContains(response,'vinculo-llave')
        self.assertContains(response,'Mayorista Prueba')
        self.assertContains(response,'4455')
        self.assertNotContains(response,'Nuevo Proveedor')
        self.assertNotContains(response,'Crear proveedor')
        self.assertNotContains(response,'Guardar llave')

    @patch.object(CentralClient,'list')
    @patch.object(CentralClient,'call',return_value=SUC)
    def test_listado_sucursales_sin_boton_nuevo_proveedor(self, call, mock_list):
        mock_list.return_value=[SUC]
        response=self.client.get(reverse('panel:resource_list',args=['sucursales']))
        self.assertNotContains(response,'Nuevo Proveedor')
        self.assertContains(response,'Nueva Sucursal')

    @patch.object(CentralClient,'list')
    @patch.object(CentralClient,'call')
    def test_registrar_nueva_llave_desde_editar_sucursal(self, call, mock_list):
        call.side_effect=lambda method,*args:SUC if method=='GET' else {}
        mock_list.side_effect=lambda path:lista_api(path,keys=[])
        data=post_sucursal(**{'vinculo-proveedor':PRV_ID,'vinculo-llave':'KEY-ONLY-TEST-123'})
        response=self.client.post(reverse('panel:sucursal_edit',args=[SUC_ID]),data)
        self.assertEqual(response.status_code,302,response.content.decode()[:600])
        call.assert_any_call('POST','llaves-proveedor/',{
            'sucursal':SUC_ID,'proveedor':PRV_ID,'llave':'KEY-ONLY-TEST-123',
        })
        self.assertEqual([x for x in call.call_args_list if x.args[0]=='PATCH'],[])

    @patch.object(CentralClient,'list')
    @patch.object(CentralClient,'call')
    def test_reemplazar_llave_existente_no_crea_duplicado(self, call, mock_list):
        call.side_effect=lambda method,*args:SUC if method=='GET' else {}
        mock_list.side_effect=lambda path:lista_api(path,keys=[KEY])
        data=post_sucursal(**{'vinculo-proveedor':PRV_ID,'vinculo-llave':'KEY-NUEVA-TEST'})
        response=self.client.post(reverse('panel:sucursal_edit',args=[SUC_ID]),data)
        self.assertEqual(response.status_code,302,response.content.decode()[:600])
        call.assert_any_call('PATCH',f'llaves-proveedor/{KEY_ID}/',{
            'llave':'KEY-NUEVA-TEST','activa':True,
        })
        self.assertFalse(any(x.args[0]=='POST' for x in call.call_args_list))

    @patch.object(CentralClient,'list')
    @patch.object(CentralClient,'call')
    def test_sin_proveedor_no_permite_capturar_llave(self, call, mock_list):
        call.side_effect=lambda method,*args:SUC if method=='GET' else {}
        mock_list.side_effect=lambda path:lista_api(path)
        response=self.client.post(reverse('panel:sucursal_edit',args=[SUC_ID]),
            post_sucursal(**{'vinculo-llave':'KEY-ONLY-TEST'}))
        self.assertEqual(response.status_code,200)
        self.assertContains(response,'Selecciona el proveedor')
        self.assertEqual(len([x for x in call.call_args_list if x.args[0]!='GET']),0)

    @patch.object(CentralClient,'list')
    @patch.object(CentralClient,'call')
    def test_proveedor_sin_llave_no_modifica_datos_sucursal(self, call, mock_list):
        call.side_effect=lambda method,*args:SUC if method=='GET' else {}
        mock_list.side_effect=lambda path:lista_api(path)
        response=self.client.post(reverse('panel:sucursal_edit',args=[SUC_ID]),
            post_sucursal(nombre='Cambio que no debe guardarse',**{'vinculo-proveedor':PRV_ID}))
        self.assertEqual(response.status_code,200)
        self.assertContains(response,'Introduce la llave')
        self.assertEqual(len([x for x in call.call_args_list if x.args[0]!='GET']),0)

    def test_antigua_ruta_de_llave_redirige_a_editar(self):
        response=self.client.get(reverse('panel:llave_create',args=[SUC_ID]))
        self.assertRedirects(response,reverse('panel:sucursal_edit',args=[SUC_ID]),fetch_redirect_response=False)
