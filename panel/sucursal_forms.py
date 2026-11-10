"""Formularios BFF. Selecciones anidadas siempre se validan además en SCentralAPI."""
from django import forms
import re
from .forms import BaseForm

class SucursalForm(BaseForm):
    codigo=forms.CharField(label='Código',max_length=20)
    nombre=forms.CharField(label='Nombre',max_length=150)
    tipo=forms.ChoiceField(label='Tipo de ubicación',choices=[('SUCURSAL','Sucursal'),('CENTRAL','Almacén central')])
    estado=forms.ChoiceField(label='Estado',choices=[],required=True)
    municipio=forms.ChoiceField(label='Municipio',choices=[],required=True)
    codigo_postal=forms.ChoiceField(label='Código Postal',choices=[],required=True)
    colonia=forms.ChoiceField(label='Colonia',choices=[],required=True)
    calle=forms.CharField(label='Calle',max_length=150)
    numero_exterior=forms.CharField(label='Número exterior',max_length=20)
    numero_interior=forms.CharField(label='Número interior',max_length=20,required=False)
    domicilio_fiscal=forms.CharField(label='Domicilio Fiscal',widget=forms.Textarea(attrs={'rows':3}))
    rfc=forms.CharField(label='RFC',max_length=13,
                         widget=forms.TextInput(attrs={'style':'text-transform:uppercase','autocapitalize':'characters','placeholder':'RFC de persona física o moral'}))
    correo=forms.EmailField(label='Correo electrónico',max_length=254)
    telefono=forms.RegexField(label='Teléfono',regex=r'^\+?[0-9][0-9() .\-]{6,24}$',max_length=25,
                              error_messages={'invalid':'Introduce un teléfono válido.'})
    activa=forms.TypedChoiceField(label='Estado de la ubicación',choices=[('true','Activa'),('false','Inactiva')],
                                  coerce=lambda v:v=='true',initial='true')
    def __init__(self,*args,catalogs=None,editing=False,**kwargs):
        super().__init__(*args,**kwargs)
        catalogs=catalogs or {}
        for field,items,key,label,placeholder in (
            ('estado',catalogs.get('estados',[]),'clave','nombre','Selecciona estado'),
            ('municipio',catalogs.get('municipios',[]),'uuid','nombre','Selecciona municipio'),
            ('codigo_postal',catalogs.get('codigos',[]),'uuid','codigo','Selecciona código postal'),
            ('colonia',catalogs.get('colonias',[]),'uuid','nombre','Selecciona colonia'),
        ):
            self.fields[field].choices=[('',placeholder)]+[(str(item[key]),str(item[label])) for item in items]
            self.fields[field].widget.attrs['class']='form-select'
        for field in ('tipo','activa'):
            self.fields[field].widget.attrs['class']='form-select'
        if editing:
            self.fields['codigo'].disabled=True
            self.fields['codigo'].required=False
        for field in ('estado','municipio','codigo_postal','colonia'):
            self.fields[field].widget.attrs['data-postal-select']=field
        self.fields['rfc'].widget.attrs['maxlength']='13'

    def clean_rfc(self):
        rfc=self.cleaned_data['rfc'].strip().upper()
        if not re.fullmatch(r'(?:[A-ZÑ&]{3}|[A-ZÑ&]{4})\d{6}[A-Z0-9]{3}',rfc):
            raise forms.ValidationError('Introduce un RFC mexicano de 12 o 13 caracteres.')
        return rfc


class ProveedorForm(BaseForm):
    codigo=forms.CharField(label='Código del proveedor',max_length=30)
    nombre=forms.CharField(label='Nombre del proveedor',max_length=180)

class ProveedorEdicionForm(ProveedorForm):
    activo=forms.TypedChoiceField(
        label='Estado',
        choices=[('true','Activo'),('false','Inactivo')],
        coerce=lambda value: value == 'true',
        required=True,
    )


class VincularProveedorForm(BaseForm):
    proveedor=forms.ChoiceField(
        label='Proveedor', required=False, choices=[],
        help_text='Selecciona un proveedor activo registrado en Catálogos → Proveedor.',
    )
    llave=forms.CharField(
        label='Llave de la sucursal con el proveedor',
        max_length=120, required=False,
        widget=forms.PasswordInput(render_value=False,attrs={'autocomplete':'new-password'}),
        help_text='Se solicita solo al registrar o reemplazar una llave. No se muestra su valor actual.',
    )

    def __init__(self,*args,proveedores=None,**kwargs):
        super().__init__(*args,**kwargs)
        self.fields['proveedor'].choices=[('', 'Sin cambios en proveedores')] + [
            (str(p['uuid']), f"{p.get('codigo','')} · {p.get('nombre','')}")
            for p in (proveedores or []) if p.get('activo',False)
        ]
        self.fields['proveedor'].widget.attrs['class']='form-select'

    def clean(self):
        result=super().clean()
        proveedor=result.get('proveedor')
        llave=result.get('llave')
        if proveedor and not llave:
            self.add_error('llave', 'Introduce la llave que deseas registrar o reemplazar.')
        elif llave and not proveedor:
            self.add_error('proveedor', 'Selecciona el proveedor al que corresponde la llave.')
        return result


class LlaveProveedorForm(BaseForm):
    proveedor=forms.ChoiceField(label='Proveedor',choices=[])
    llave=forms.CharField(label='Llave asignada a esta ubicación',max_length=120,
                          widget=forms.PasswordInput(render_value=False,attrs={'autocomplete':'off'}),
                          help_text='Se guarda en central. El valor completo no se devuelve en consultas.')
    def __init__(self,*args,proveedores=None,**kwargs):
        super().__init__(*args,**kwargs)
        self.fields['proveedor'].choices=[('','Selecciona un proveedor')]+[
            (str(x['uuid']),f"{x['codigo']} · {x['nombre']}") for x in (proveedores or []) if x.get('activo')]
        self.fields['proveedor'].widget.attrs['class']='form-select'
