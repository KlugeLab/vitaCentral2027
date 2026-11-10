from django import forms


class BaseForm(forms.Form):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            if not isinstance(field.widget, (forms.CheckboxInput, forms.CheckboxSelectMultiple)):
                field.widget.attrs.setdefault('class', 'form-control')


class LoginForm(BaseForm):
    username = forms.CharField(label='Usuario', max_length=150, widget=forms.TextInput(attrs={'autocomplete': 'username'}))
    password = forms.CharField(label='Contraseña', widget=forms.PasswordInput(attrs={'autocomplete': 'current-password'}))


class SucursalForm(BaseForm):
    codigo = forms.CharField(label='Código', max_length=30)
    nombre = forms.CharField(label='Nombre de sucursal', max_length=150)


class RolForm(BaseForm):
    codigo = forms.CharField(label='Código', max_length=50)
    nombre = forms.CharField(label='Nombre del rol', max_length=150)
    descripcion = forms.CharField(label='Descripción', required=False, widget=forms.Textarea(attrs={'rows': 3}))


class RolEdicionForm(BaseForm):
    # La API solo permite PATCH de nombre y descripcion; el codigo es inmutable.
    codigo = forms.CharField(label='Código', max_length=50, disabled=True, required=False)
    nombre = forms.CharField(label='Nombre del rol', max_length=150)
    descripcion = forms.CharField(label='Descripción', required=False, widget=forms.Textarea(attrs={'rows': 4}))
    activo = forms.TypedChoiceField(label='Estado', choices=[('true','Activo'),('false','Inactivo')], coerce=lambda x:x=='true', required=True)


class PermisoForm(BaseForm):
    app_label = forms.CharField(label='Aplicación', max_length=100, help_text='Ejemplo: organizacion')
    modelo = forms.CharField(label='Modelo', max_length=100, help_text='Ejemplo: sucursal')
    codename = forms.CharField(label='Codename', max_length=100, help_text='Ejemplo: view_sucursal')
    descripcion = forms.CharField(label='Descripción', required=False, widget=forms.Textarea(attrs={'rows': 3}))


class EmpleadoForm(BaseForm):
    codigo_empleado = forms.CharField(label='Código de empleado', max_length=30)
    username = forms.CharField(label='Usuario', max_length=150)
    first_name = forms.CharField(label='Nombre(s)', max_length=150, required=False)
    last_name = forms.CharField(label='Apellidos', max_length=150, required=False)
    email = forms.EmailField(label='Correo', required=False)
    password = forms.CharField(label='Contraseña inicial', widget=forms.PasswordInput(render_value=False), min_length=12)


class EmpleadoAltaForm(EmpleadoForm):
    sucursal_uuid = forms.ChoiceField(label='Sucursal', choices=[('', 'Disponible al editar')], required=False,
                                      disabled=True, help_text='La sucursal se asigna después de guardar el empleado.')
    rol_uuid = forms.ChoiceField(label='Rol', choices=[('', 'Disponible al editar')], required=False,
                                 disabled=True, help_text='El rol se asigna desde Editar empleado.')
    estado = forms.CharField(label='Estado', initial='Activo', disabled=True, required=False)


class EmpleadoEdicionForm(BaseForm):
    codigo_empleado = forms.CharField(label='Código de empleado', disabled=True, required=False)
    username = forms.CharField(label='Usuario', max_length=150)
    first_name = forms.CharField(label='Nombre(s)', required=False, max_length=150)
    last_name = forms.CharField(label='Apellidos', required=False, max_length=150)
    email = forms.EmailField(label='Correo electrónico', required=False)
    estado = forms.CharField(label='Estado', disabled=True, required=False)
    sucursal_uuid = forms.ChoiceField(label='Sucursal', required=False, choices=[('', 'Sin nueva asignación')])
    rol_uuid = forms.ChoiceField(label='Rol', required=False, choices=[('', 'Sin nuevo rol')])

    def __init__(self, *args, catalogs=None, **kwargs):
        super().__init__(*args, **kwargs)
        catalogs = catalogs or {}
        self.fields['sucursal_uuid'].choices += [
            (str(x['uuid']), f"{x.get('codigo', '')} · {x.get('nombre', '')}")
            for x in catalogs.get('sucursales', []) if x.get('activa', True)
        ]
        self.fields['rol_uuid'].choices += [
            (str(x['uuid']), f"{x.get('codigo', '')} · {x.get('nombre', '')}")
            for x in catalogs.get('roles', []) if x.get('activo', True)
        ]

    def clean(self):
        data = super().clean()
        if bool(data.get('sucursal_uuid')) != bool(data.get('rol_uuid')):
            raise forms.ValidationError('Selecciona tanto la sucursal como el rol para agregar una asignación.')
        return data


class AsignacionForm(BaseForm):
    empleado_uuid = forms.ChoiceField(label='Empleado', choices=())
    rol_uuid = forms.ChoiceField(label='Rol', choices=())
    sucursal_uuid = forms.ChoiceField(label='Sucursal', choices=())

    def __init__(self, *args, catalogs=None, **kwargs):
        super().__init__(*args, **kwargs)
        catalogs = catalogs or {}
        self.fields['empleado_uuid'].choices = [('', 'Seleccionar empleado')] + [
            (x['id'], f"{x.get('codigo_empleado', '')} · {x.get('username', '')}")
            for x in catalogs.get('empleados', []) if x.get('is_active', True)]
        self.fields['rol_uuid'].choices = [('', 'Seleccionar rol')] + [
            (x['uuid'], f"{x.get('codigo', '')} · {x.get('nombre', '')}")
            for x in catalogs.get('roles', []) if x.get('activo', True)]
        self.fields['sucursal_uuid'].choices = [('', 'Seleccionar sucursal')] + [
            (x['uuid'], f"{x.get('codigo', '')} · {x.get('nombre', '')}")
            for x in catalogs.get('sucursales', []) if x.get('activa', True)]


class PasswordResetForm(BaseForm):
    password = forms.CharField(label='Nueva contraseña', min_length=12, widget=forms.PasswordInput(render_value=False))


CONFIG = {
    'sucursales': {'title': 'Sucursales', 'singular': 'sucursal', 'form': SucursalForm,
                   'fields': [('codigo', 'Código'), ('nombre', 'Nombre'), ('activa', 'Estado')],
                   'icon': 'bi-shop-window'},
    'roles': {'title': 'Roles', 'singular': 'rol', 'form': RolForm,
              'fields': [('codigo', 'Código'), ('nombre', 'Nombre'), ('descripcion', 'Descripción'), ('activo', 'Estado')],
              'icon': 'bi-shield-check'},
    'permisos': {'title': 'Permisos lógicos', 'singular': 'permiso', 'form': PermisoForm,
                 'fields': [('app_label', 'Aplicación'), ('modelo', 'Modelo'), ('codename', 'Permiso'), ('activo', 'Estado')],
                 'icon': 'bi-key'},
    'empleados': {'title': 'Empleados', 'singular': 'empleado', 'form': EmpleadoForm,
                  'fields': [('codigo_empleado', 'Código'), ('username', 'Usuario'), ('first_name', 'Nombre'), ('last_name', 'Apellido'), ('is_active', 'Estado')],
                  'icon': 'bi-people'},
    'asignaciones': {'title': 'Asignaciones', 'singular': 'asignación', 'form': AsignacionForm,
                     'fields': [('empleado_uuid', 'Empleado'), ('rol_uuid', 'Rol'), ('sucursal_uuid', 'Sucursal'), ('activa', 'Estado')],
                     'icon': 'bi-diagram-3'},
}
