"""Pruebas BFF, sin conexión a SCentralAPI real."""
from unittest.mock import patch
from django.test import TestCase
from django.urls import reverse
from panel.central_client import CentralClient

ROLE_ID='00000000-0000-4000-8000-000000000022'
SUC_ID='00000000-0000-4000-8000-000000000001'
MUN_ID='00000000-0000-4000-8000-000000000011'
CP_ID='00000000-0000-4000-8000-000000000012'
COL_ID='00000000-0000-4000-8000-000000000013'

class PruebasV5(TestCase):
    def setUp(self):
        sesion=self.client.session
        sesion.update({'central_sessionid':'test-no-real','central_csrf':'csrf','central_username':'admin'})
        sesion.save()

    @patch.object(CentralClient,'call')
    def test_activar_rol_por_patch(self,call):
        call.side_effect=lambda method,*args: {'uuid':ROLE_ID,'codigo':'CAJERO','nombre':'Cajero',
                             'descripcion':'Caja','activo':False} if method=='GET' else {'activo':True}
        resp=self.client.post(reverse('panel:role_edit',args=[ROLE_ID]),{
            'nombre':'Cajero','descripcion':'Caja','activo':'true'})
        self.assertEqual(resp.status_code,302)
        call.assert_any_call('PATCH',f'roles/{ROLE_ID}/',{'activo':True})

    @patch.object(CentralClient,'call')
    def test_desactivar_rol_por_patch(self,call):
        call.side_effect=lambda method,*args: {'uuid':ROLE_ID,'codigo':'CAJERO','nombre':'Cajero',
                             'descripcion':'Caja','activo':True} if method=='GET' else {'activo':False}
        resp=self.client.post(reverse('panel:role_edit',args=[ROLE_ID]),{
            'nombre':'Cajero','descripcion':'Caja','activo':'false'})
        self.assertEqual(resp.status_code,302)
        call.assert_any_call('PATCH',f'roles/{ROLE_ID}/',{'activo':False})

    @patch.object(CentralClient,'list')
    def test_ubicaciones_requiere_sesion(self,lst):
        lst.return_value=[{'clave':'31','nombre':'Yucatán'}]
        r=self.client.get(reverse('panel:ubicaciones_json',args=['estados']))
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.json()[0]['nombre'],'Yucatán')
        self.client.session.flush()
        self.assertEqual(self.client.get(reverse('panel:ubicaciones_json',args=['estados'])).status_code,302)

    @patch.object(CentralClient,'list')
    def test_ubicaciones_invalido_no_consulta_API(self,lst):
        r=self.client.get(reverse('panel:ubicaciones_json',args=['municipios'])+'?estado=INVALIDO')
        self.assertEqual(r.json(),[])
        lst.assert_not_called()

    @patch.object(CentralClient,'call')
    @patch.object(CentralClient,'list')
    def test_editar_sucursal_cambia_estado_sin_dejarlo_sin_direccion(self,lst,call):
        suc={'uuid':SUC_ID,'codigo':'SUC-001','nombre':'Lindavista','tipo':'SUCURSAL',
             'activa':True,'estado':'31','municipio':MUN_ID,'codigo_postal':CP_ID,'colonia':COL_ID,
             'calle':'Calle 1','numero_exterior':'100','numero_interior':'',
             'domicilio_fiscal':'Calle 1 #100','rfc':'ABCD800101AA1','correo':'ejemplo@dominio.mx','telefono':'9991234567'}
        call.side_effect=lambda method,*args:{**suc,'activa':False} if method=='PATCH' else suc
        def lookup(path):
            if 'estados' in path:return [{'clave':'31','nombre':'Yucatán'}]
            if 'municipios' in path:return [{'uuid':MUN_ID,'nombre':'Mérida'}]
            if 'codigos-postales' in path:return [{'uuid':CP_ID,'codigo':'97000'}]
            if 'colonias' in path:return [{'uuid':COL_ID,'nombre':'Centro'}]
            return []
        lst.side_effect=lookup
        resp=self.client.post(reverse('panel:sucursal_edit',args=[SUC_ID]),{
            'codigo':'SUC-001','nombre':'Lindavista','tipo':'SUCURSAL','activa':'false',
            'estado':'31','municipio':MUN_ID,'codigo_postal':CP_ID,'colonia':COL_ID,
            'calle':'Calle 1','numero_exterior':'100','numero_interior':'',
            'domicilio_fiscal':'Calle 1 #100','rfc':'ABCD800101AA1','correo':'ejemplo@dominio.mx','telefono':'9991234567'})
        self.assertEqual(resp.status_code,302)
        call.assert_any_call('PATCH',f'sucursales/{SUC_ID}/',{'activa':False})

    @patch.object(CentralClient,'call')
    @patch.object(CentralClient,'list')
    def test_detalle_sucursal_muestra_llave_oculta(self,lst,call):
        call.return_value={'uuid':SUC_ID,'codigo':'SUC-001','nombre':'Lindavista','activa':True,'tipo':'SUCURSAL'}
        lst.side_effect=lambda path:([{'uuid':'P01','codigo':'PR','nombre':'Mayorista'}] if path=='proveedores/'
              else [{'proveedor':'P01','llave_mascara':'••••4455','activa':True}])
        resp=self.client.get(reverse('panel:sucursal_detail',args=[SUC_ID]))
        self.assertEqual(resp.status_code,200)
        self.assertContains(resp,'Mayorista')
        self.assertContains(resp,'4455')
