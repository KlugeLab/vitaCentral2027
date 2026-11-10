"""Vistas UI. Todas las escrituras operativas pasan por SCentralAPI."""
from functools import wraps
from django.conf import settings
from django.contrib import messages
from django.http import Http404, JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods, require_POST
from .central_client import CentralClient, CentralAPIError, login_central
from .forms import CONFIG, LoginForm, AsignacionForm, PasswordResetForm, EmpleadoForm, EmpleadoAltaForm, EmpleadoEdicionForm, RolEdicionForm
from .quick_actions import quick_actions_for
from .employee_data import build_employee_directory
from .sucursal_forms import (
    SucursalForm as FormSucursalCompleto, ProveedorForm, ProveedorEdicionForm,
    VincularProveedorForm,
)


def require_central_login(fn):
    @wraps(fn)
    def wrapped(request, *args, **kwargs):
        if not request.session.get('central_sessionid'):
            return redirect('panel:login')
        return fn(request, *args, **kwargs)
    return wrapped


def get_client(request):
    return CentralClient(request.session)


def show_error(request, exc):
    message = str(exc)
    if exc.status == 403:
        message = 'Acceso denegado por SCentralAPI. Comprueba los permisos del usuario administrativo.'
    if exc.status == 401:
        message = 'La sesión administrativa ya no es válida. Inicia sesión nuevamente.'
    messages.error(request, message)


def safe_api_form_errors(form, exc):
    if not exc.fields:
        form.add_error(None, str(exc))
        return
    for field, value in exc.fields.items():
        vals = value if isinstance(value, list) else [value]
        text = ', '.join(str(v) for v in vals)
        form.add_error(field if field in form.fields else None, text)


@require_http_methods(['GET', 'POST'])
def login(request):
    if request.session.get('central_sessionid'):
        return redirect('panel:home')
    form = LoginForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        try:
            credentials = login_central(**form.cleaned_data)
            request.session.cycle_key()
            request.session.update(credentials)
            messages.success(request, 'Sesión administrativa iniciada', extra_tags='sc-auto-hide-60')
            return redirect('panel:home')
        except CentralAPIError as exc:
            form.add_error(None, str(exc))
    style = settings.SCENTRAL_LOGIN_STYLE
    template = 'panel/login_vita.html' if style == 'vita' else 'panel/login.html'
    return render(request, template, {'form': form})


@require_POST
def logout(request):
    request.session.flush()
    return redirect('panel:login')


@require_central_login
def home(request):
    counts = []
    client = get_client(request)
    try:
        client.call('GET', 'health/')
        api_ok = True
    except CentralAPIError:
        api_ok = False
    for slug, name in [('sucursales', 'Sucursales'), ('empleados', 'Empleados'), ('roles', 'Roles'), ('asignaciones', 'Asignaciones')]:
        if not api_ok:
            count, ok = '—', False
        else:
            try:
                count = len(client.list(f'{slug}/'))
                ok = True
            except CentralAPIError:
                count, ok = '—', False
        counts.append({'slug': slug, 'title': name, 'count': count, 'ok': ok, 'icon': CONFIG[slug]['icon']})
    return render(request, 'panel/dashboard.html', {'counts': counts, 'quick_actions': quick_actions_for(request.session.get('central_username', '')), 'api_ok': api_ok})



@require_central_login
@require_http_methods(['GET'])
def profile(request):
    # No inventar datos personales ni roles de otra base: se muestran solo
    # atributos conocidos de la sesión administrativa del BFF.
    return render(request, 'panel/profile.html', {
        'display_username': request.session.get('central_username', ''),
    })


def _config(kind):
    if kind not in CONFIG:
        raise Http404('Módulo no disponible')
    return CONFIG[kind]


def _lookups(client):
    return {'empleado_uuid': {str(x['id']): x.get('username', '') for x in client.list('empleados/')},
            'rol_uuid': {str(x['uuid']): x.get('codigo', '') for x in client.list('roles/')},
            'sucursal_uuid': {str(x['uuid']): x.get('codigo', '') for x in client.list('sucursales/')}}


@require_central_login
@require_http_methods(['GET'])
def resource_list(request, kind):
    c = _config(kind)
    data = []
    try:
        client = get_client(request)
        data = client.list(kind + '/')
        lookups = _lookups(client) if kind == 'asignaciones' else {}
    except CentralAPIError as exc:
        show_error(request, exc)
        lookups = {}
    if kind == 'sucursales':
        return render(request, 'panel/branch_list.html', {'rows': data, 'q': request.GET.get('q', '')[:100]})
    if kind == 'roles':
        # El icono es exclusivamente visual; no es un campo del modelo ni de la API.
        needle = request.GET.get('q', '').strip().casefold()[:100]
        if needle:
            data = [role for role in data if needle in ' '.join(str(role.get(k) or '')
                    for k in ('codigo', 'nombre', 'descripcion')).casefold()]
        role_rows = [{
            'uuid': role.get('uuid'),
            'codigo': role.get('codigo', ''),
            'nombre': role.get('nombre', ''),
            'descripcion': role.get('descripcion') or 'Sin descripción',
            'permisos_count': len(role.get('permisos') or []),
            'activo': bool(role.get('activo', False)),
        } for role in data]
        return render(request, 'panel/role_list.html', {
            'rows': role_rows, 'q': request.GET.get('q', '')[:100],
        })
    if kind == 'empleados':
        try:
            # Relación calculada en frontend, sin SQL de negocio ni suposiciones
            # sobre un rol único (un empleado puede tener varias asignaciones).
            assignments = client.list('asignaciones/')
            roles = client.list('roles/')
            branches = client.list('sucursales/')
            employee_rows = build_employee_directory(data, assignments, roles, branches)
        except CentralAPIError as exc:
            show_error(request, exc)
            employee_rows = []  # No mostrar falsos "Pendiente" sin datos de asignación.
        needle = request.GET.get('q', '').strip().casefold()[:100]
        if needle:
            employee_rows = [row for row in employee_rows if needle in ' '.join([
                row['code'], row['name'], row['username'],
                ' '.join(a['label'] for a in row['assignments'])
            ]).casefold()]
        return render(request, 'panel/employee_list.html', {
            'rows': employee_rows, 'q': request.GET.get('q', '')[:100],
        })
    needle = request.GET.get('q', '').strip().casefold()[:100]
    if needle:
        data = [x for x in data if needle in ' '.join(map(str, x.values())).casefold()]
    rows = []
    for x in data:
        cells = []
        for key, _ in c['fields']:
            v = x.get(key)
            if kind == 'asignaciones' and key in lookups:
                v = lookups[key].get(str(v), str(v or ''))
            if isinstance(v, bool):
                cells.append({'text': 'Activo' if v else 'Inactivo', 'status': 'ok' if v else 'bad'})
            else:
                cells.append({'text': str(v) if v not in (None, '') else '—', 'status': ''})
        rows.append({'id': x.get('uuid') or x.get('id'), 'cells': cells, 'raw': x})
    return render(request, 'panel/resource_list.html', {'cfg': c, 'kind': kind, 'rows': rows,
                                                        'headers': [label for _, label in c['fields']], 'q': request.GET.get('q', '')[:100]})


@require_central_login
@require_http_methods(['GET', 'POST'])
def resource_create(request, kind):
    c = _config(kind)
    client = get_client(request)
    catalogs = {}
    if kind == 'sucursales':
        return sucursal_create(request)
    if kind == 'asignaciones':
        try:
            catalogs = {slug: client.list(slug + '/') for slug in ('empleados', 'roles', 'sucursales')}
        except CentralAPIError as exc:
            show_error(request, exc)
            return redirect('panel:resource_list', kind=kind)
    if kind == 'asignaciones':
        form = AsignacionForm(request.POST or None, catalogs=catalogs)
    elif kind == 'empleados':
        form = EmpleadoAltaForm(request.POST or None)
    else:
        form = c['form'](request.POST or None)
    if request.method == 'POST' and form.is_valid():
        try:
            if kind == 'empleados':
                # El alta central NO acepta sucursal, rol ni estado. La cuenta
                # se crea activa y sin asignación, como pide el contrato Etapa 3.
                payload = {key: form.cleaned_data[key] for key in EmpleadoForm.base_fields}
            else:
                payload = form.cleaned_data
            client.call('POST', kind + '/', payload)
            messages.success(request, 'Empleado creado. Ahora puedes editarlo y asignarle sucursal y rol.' if kind == 'empleados' else c['singular'].capitalize() + ' creada correctamente.')
            return redirect('panel:resource_list', kind=kind)
        except CentralAPIError as exc:
            safe_api_form_errors(form, exc)
    template = ('panel/employee_form.html' if kind == 'empleados' else
                'panel/role_form.html' if kind == 'roles' else 'panel/resource_form.html')
    return render(request, template, {'form': form, 'cfg': c, 'kind': kind, 'editing': False})


@require_central_login
@require_http_methods(['GET', 'POST'])
def role_permissions(request, uid):
    client = get_client(request)
    try:
        role = client.call('GET', f'roles/{uid}/')
        catalog = client.list('permisos/')
    except CentralAPIError as exc:
        show_error(request, exc)
        return redirect('panel:resource_list', kind='roles')
    if request.method == 'POST':
        choices = request.POST.getlist('permisos')
        allowed = {str(x['uuid']) for x in catalog if x.get('activo', True)}
        if not set(choices).issubset(allowed):
            messages.error(request, 'Selección inválida. Recarga el catálogo de permisos.')
        else:
            try:
                client.call('PUT', f'roles/{uid}/permisos/', {'permisos': choices})
                messages.success(request, 'Permisos del rol actualizados y registrados en SCentralAPI.')
                return redirect('panel:role_permissions', uid=uid)
            except CentralAPIError as exc:
                show_error(request, exc)
    selected = set(role.get('permisos', []))
    permissions = [{'uuid': str(x['uuid']), 'label': f"{x.get('app_label')}.{x.get('codename')}",
                    'desc': x.get('descripcion') or x.get('modelo') or '', 'checked': str(x['uuid']) in selected}
                   for x in catalog if x.get('activo', True)]
    return render(request, 'panel/role_permissions.html', {'role': role, 'permissions': permissions})


@require_central_login
@require_POST
def deactivate(request, kind, uid):
    if kind not in ('roles', 'empleados', 'asignaciones'):
        raise Http404('Operación no permitida')
    try:
        get_client(request).call('POST', f'{kind}/{uid}/desactivar/', {})
        messages.success(request, 'Registro desactivado en SCentralAPI.')
    except CentralAPIError as exc:
        show_error(request, exc)
    return redirect('panel:resource_list', kind=kind)


@require_central_login
@require_http_methods(['GET', 'POST'])
def employee_reset(request, uid):
    form = PasswordResetForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        try:
            get_client(request).call('POST', f'empleados/{uid}/restablecer-clave/', form.cleaned_data)
            messages.success(request, 'Contraseña actualizada centralmente. Debe sincronizarse con las sucursales.')
            return redirect('panel:resource_list', kind='empleados')
        except CentralAPIError as exc:
            safe_api_form_errors(form, exc)
    return render(request, 'panel/password_reset.html', {'form': form, 'uid': uid})


@require_central_login
@require_http_methods(['GET'])
def employee_detail(request, uid):
    client = get_client(request)
    try:
        employee = client.call('GET', f'empleados/{uid}/')
        rows = build_employee_directory(
            [employee], client.list('asignaciones/'), client.list('roles/'),
            client.list('sucursales/'), client.list('permisos/')
        )
    except CentralAPIError as exc:
        show_error(request, exc)
        return redirect('panel:resource_list', kind='empleados')
    return render(request, 'panel/employee_detail.html', {'employee': rows[0]})


@require_central_login
@require_http_methods(['GET', 'POST'])
def employee_edit(request, uid):
    client = get_client(request)
    try:
        employee = client.call('GET', f'empleados/{uid}/')
        catalogs = {
            'sucursales': client.list('sucursales/'),
            'roles': client.list('roles/'),
        }
        all_assignments = client.list('asignaciones/')
        current = build_employee_directory(
            [employee], all_assignments, catalogs['roles'], catalogs['sucursales']
        )[0]
    except CentralAPIError as exc:
        show_error(request, exc)
        return redirect('panel:resource_list', kind='empleados')

    initial = {
        'codigo_empleado': employee.get('codigo_empleado', ''),
        'username': employee.get('username', ''),
        'first_name': employee.get('first_name', ''),
        'last_name': employee.get('last_name', ''),
        'email': employee.get('email', ''),
        'estado': 'Activo' if employee.get('is_active') else 'Inactivo',
    }
    form = EmpleadoEdicionForm(request.POST or None, catalogs=catalogs, initial=initial)
    if not employee.get('is_active'):
        form.fields['sucursal_uuid'].disabled = True
        form.fields['rol_uuid'].disabled = True
    if request.method == 'POST' and form.is_valid():
        selected_branch = form.cleaned_data.get('sucursal_uuid') or ''
        selected_role = form.cleaned_data.get('rol_uuid') or ''
        if selected_branch and not employee.get('is_active'):
            form.add_error(None, 'No se pueden crear asignaciones para un empleado inactivo.')
        elif selected_branch and any(
            str(a.get('empleado_uuid')) == str(uid) and a.get('activa')
            and str(a.get('sucursal_uuid')) == selected_branch
            and str(a.get('rol_uuid')) == selected_role
            for a in all_assignments
        ):
            form.add_error(None, 'El empleado ya tiene esa asignación activa.')
        else:
            writable = ('username', 'first_name', 'last_name', 'email')
            changed = {
                key: form.cleaned_data.get(key, '')
                for key in writable
                if form.cleaned_data.get(key, '') != (employee.get(key) or '')
            }
            updated = False
            try:
                if changed:
                    client.call('PATCH', f'empleados/{uid}/', changed)
                    updated = True
                if selected_branch:
                    client.call('POST', 'asignaciones/', {
                        'empleado_uuid': str(uid),
                        'rol_uuid': selected_role,
                        'sucursal_uuid': selected_branch,
                    })
                if changed or selected_branch:
                    messages.success(request, 'Cambios guardados correctamente.')
                else:
                    messages.info(request, 'No se detectaron cambios para guardar.')
                return redirect('panel:employee_detail', uid=uid)
            except CentralAPIError as exc:
                # PATCH y POST son llamadas independientes: nunca prometer
                # atomicidad entre ambos endpoints sin soporte de SCentralAPI.
                if updated:
                    messages.warning(request, 'Los datos personales se actualizaron, pero la asignación no pudo guardarse. Revisa el error y vuelve a intentarlo.')
                safe_api_form_errors(form, exc)
    return render(request, 'panel/employee_form.html', {
        'form': form, 'kind': 'empleados', 'editing': True,
        'uid': uid, 'employee': current,
    })


@require_central_login
@require_http_methods(['GET'])
def role_detail(request, uid):
    client = get_client(request)
    try:
        role = client.call('GET', f'roles/{uid}/')
        # GET roles/{uuid}/ ya incluye permisos por UUID; catalogo para mostrar sus nombres.
        catalog = client.list('permisos/')
    except CentralAPIError as exc:
        show_error(request, exc)
        return redirect('panel:resource_list', kind='roles')
    selected = {str(p) for p in role.get('permisos', [])}
    permissions = [{
        'etiqueta': f"{p.get('app_label', '')}.{p.get('codename', '')}",
        'modelo': p.get('modelo', ''),
        'descripcion': p.get('descripcion', ''),
    } for p in catalog if str(p.get('uuid')) in selected]
    # En caso de catalogo incompleto, mostrar que existe permiso sin inventar descripcion.
    found = {str(p.get('uuid')) for p in catalog}
    for uuid in selected - found:
        permissions.append({'etiqueta': uuid, 'modelo': 'No disponible', 'descripcion': 'Permiso no encontrado en el catálogo consultado'})
    permissions.sort(key=lambda x: x['etiqueta'])
    return render(request, 'panel/role_detail.html', {
        'role': role, 'permissions': permissions,
        'permission_count': len(selected),
    })


@require_central_login
@require_http_methods(['GET', 'POST'])
def role_edit(request, uid):
    client = get_client(request)
    try:
        role = client.call('GET', f'roles/{uid}/')
    except CentralAPIError as exc:
        show_error(request, exc)
        return redirect('panel:resource_list', kind='roles')
    initial = {
        'codigo': role.get('codigo', ''),
        'nombre': role.get('nombre', ''),
        'descripcion': role.get('descripcion', '') or '',
        'activo': 'true' if role.get('activo') else 'false',
    }
    form = RolEdicionForm(request.POST or None, initial=initial)
    if request.method == 'POST' and form.is_valid():
        writable = ('nombre', 'descripcion', 'activo')
        changed = {field: form.cleaned_data[field] for field in writable
                   if form.cleaned_data[field] != (role.get('activo') if field == 'activo' else initial[field])}
        if changed:
            try:
                client.call('PATCH', f'roles/{uid}/', changed)
                messages.success(request, 'Rol actualizado correctamente.')
                return redirect('panel:role_detail', uid=uid)
            except CentralAPIError as exc:
                safe_api_form_errors(form, exc)
        else:
            messages.info(request, 'No se detectaron cambios para guardar.')
            return redirect('panel:role_detail', uid=uid)
    return render(request, 'panel/role_form.html', {
        'form': form, 'editing': True, 'uid': uid,
        'role': role, 'kind': 'roles',
    })


def _catalogos_domicilio(client, valores):
    """Obtiene solo las opciones necesarias; evita enviar el catálogo nacional al navegador."""
    from urllib.parse import quote
    import re
    data={'estados':client.list('ubicaciones/estados/'),
          'municipios':[],'codigos':[],'colonias':[]}
    estado=str(valores.get('estado') or '')
    municipio=str(valores.get('municipio') or '')
    cp=str(valores.get('codigo_postal') or '')
    if re.fullmatch(r'\d{2}',estado):
        data['municipios']=client.list(f'ubicaciones/municipios/?estado={quote(estado)}')
    if re.fullmatch(r'[a-fA-F0-9-]{36}',municipio):
        data['codigos']=client.list(f'ubicaciones/codigos-postales/?municipio={quote(municipio)}')
    if re.fullmatch(r'[a-fA-F0-9-]{36}',cp):
        data['colonias']=client.list(f'ubicaciones/colonias/?codigo_postal={quote(cp)}')
    return data


@require_central_login
@require_http_methods(['GET'])
def ubicaciones_json(request, catalogo):
    """Proxy autenticado y limitado: la sesión/cookie central nunca se entrega al JS."""
    allowed={'estados':('ubicaciones/estados/',''),
             'municipios':('ubicaciones/municipios/','estado'),
             'codigos-postales':('ubicaciones/codigos-postales/','municipio'),
             'colonias':('ubicaciones/colonias/','codigo_postal')}
    if catalogo not in allowed:raise Http404()
    url, param=allowed[catalogo]
    if param:
        import uuid
        value=request.GET.get(param,'')
        if param=='estado':
            if len(value)!=2 or not value.isdigit():return JsonResponse([],safe=False)
        else:
            try:uuid.UUID(value)
            except (ValueError,TypeError):return JsonResponse([],safe=False)
        url+=f'?{param}={value}'
    try:registros=get_client(request).list(url)
    except CentralAPIError as exc:return JsonResponse({'detail':str(exc)},status=exc.status or 502)
    return JsonResponse(registros,safe=False)


@require_central_login
@require_http_methods(['GET','POST'])
def sucursal_create(request):
    client=get_client(request)
    try:catalogs=_catalogos_domicilio(client,request.POST if request.method=='POST' else {})
    except CentralAPIError as exc:
        show_error(request,exc);return redirect('panel:resource_list',kind='sucursales')
    form=FormSucursalCompleto(request.POST or None,catalogs=catalogs)
    if request.method=='POST' and form.is_valid():
        try:
            client.call('POST','sucursales/',form.cleaned_data)
            messages.success(request,'Sucursal o almacén registrado correctamente.')
            return redirect('panel:resource_list',kind='sucursales')
        except CentralAPIError as exc:safe_api_form_errors(form,exc)
    return render(request,'panel/branch_form.html',{'form':form,'editing':False})


@require_central_login
@require_http_methods(['GET','POST'])
def sucursal_edit(request, uid):
    client = get_client(request)
    try:
        sucursal = client.call('GET', f'sucursales/{uid}/')
        proveedores = client.list('proveedores/')
        claves = client.list(f'llaves-proveedor/?sucursal={uid}')
    except CentralAPIError as exc:
        show_error(request, exc)
        return redirect('panel:resource_list', kind='sucursales')

    inicial = dict(sucursal)
    inicial['activa'] = 'true' if sucursal.get('activa') else 'false'
    valores = request.POST if request.method == 'POST' else inicial
    try:
        catalogs = _catalogos_domicilio(client, valores)
    except CentralAPIError as exc:
        show_error(request, exc)
        return redirect('panel:resource_list', kind='sucursales')

    form = FormSucursalCompleto(request.POST or None, catalogs=catalogs, editing=True, initial=inicial)
    vinculo_form = VincularProveedorForm(
        request.POST or None, prefix='vinculo', proveedores=proveedores,
    )

    nombres_proveedor = {str(p['uuid']): p for p in proveedores}
    claves_presentacion = []
    for item in claves:
        datos = nombres_proveedor.get(str(item.get('proveedor')), {})
        claves_presentacion.append({
            'proveedor': datos.get('nombre', 'Proveedor no disponible'),
            'codigo': datos.get('codigo', ''),
            'llave_mascara': item.get('llave_mascara', '—'),
            'activa': bool(item.get('activa', False)),
        })

    if request.method == 'POST':
        # Validamos ambos formularios ANTES de escribir cualquier modificación.
        valid_sucursal = form.is_valid()
        valid_vinculo = vinculo_form.is_valid()
        if valid_sucursal and valid_vinculo:
            originales = {key: inicial.get(key) for key in form.cleaned_data}
            changed = {
                key: value for key, value in form.cleaned_data.items()
                if key != 'codigo' and str(value).lower() != str(originales.get(key)).lower()
            }
            proveedor_uuid = vinculo_form.cleaned_data.get('proveedor')
            llave = vinculo_form.cleaned_data.get('llave')
            changed_sucursal = False
            try:
                if changed:
                    client.call('PATCH', f'sucursales/{uid}/', changed)
                    changed_sucursal = True
                if proveedor_uuid:
                    vinculada = next(
                        (item for item in claves if str(item.get('proveedor')) == str(proveedor_uuid)),
                        None,
                    )
                    if vinculada:
                        client.call('PATCH', f"llaves-proveedor/{vinculada['uuid']}/", {
                            'llave': llave, 'activa': True,
                        })
                    else:
                        client.call('POST', 'llaves-proveedor/', {
                            'sucursal': str(uid), 'proveedor': proveedor_uuid,
                            'llave': llave,
                        })
                if changed or proveedor_uuid:
                    messages.success(request, 'Sucursal y vinculación de proveedor guardadas correctamente.' if proveedor_uuid else 'Información de sucursal actualizada correctamente.')
                else:
                    messages.info(request, 'No se detectaron cambios.')
                return redirect('panel:sucursal_detail', uid=uid)
            except CentralAPIError as exc:
                # Son endpoints distintos: no se garantiza atomicidad de la edición
                # de sucursal y la vinculación. Informar el resultado parcial.
                if changed_sucursal:
                    messages.warning(request, 'Los datos de sucursal se actualizaron, pero la llave de proveedor no pudo guardarse.')
                if proveedor_uuid:
                    safe_api_form_errors(vinculo_form, exc)
                else:
                    safe_api_form_errors(form, exc)

    return render(request, 'panel/branch_form.html', {
        'form': form, 'vinculo_form': vinculo_form,
        'claves_presentacion': claves_presentacion,
        'editing': True, 'uid': uid, 'sucursal': sucursal,
    })


@require_central_login
@require_http_methods(['GET'])
def sucursal_detail(request,uid):
    client=get_client(request)
    try:
        sucursal=client.call('GET',f'sucursales/{uid}/')
    except CentralAPIError as exc:
        show_error(request,exc);return redirect('panel:resource_list',kind='sucursales')
    try:
        proveedores=client.list('proveedores/')
        claves=client.list(f'llaves-proveedor/?sucursal={uid}')
    except CentralAPIError as exc:
        show_error(request,exc)
        proveedores=[]
        claves=[]
    proidx={str(p['uuid']):p for p in proveedores}
    for clave in claves:
        prov=proidx.get(str(clave.get('proveedor')),{})
        clave['proveedor_nombre']=prov.get('nombre','Proveedor no disponible')
        clave['proveedor_codigo']=prov.get('codigo','')
    return render(request,'panel/branch_detail.html',{'sucursal':sucursal,'claves':claves})


@require_central_login
@require_http_methods(['GET'])
def proveedor_list(request):
    try:
        proveedores = get_client(request).list('proveedores/')
    except CentralAPIError as exc:
        show_error(request, exc)
        proveedores = []
    filtro = request.GET.get('q', '').strip().casefold()[:100]
    if filtro:
        proveedores = [p for p in proveedores if filtro in ' '.join(
            str(p.get(c) or '') for c in ('codigo', 'nombre')
        ).casefold()]
    return render(request, 'panel/proveedor_list.html', {
        'rows': proveedores, 'q': request.GET.get('q', '')[:100],
    })


@require_central_login
@require_http_methods(['GET','POST'])
def proveedor_create(request):
    form = ProveedorForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        try:
            nuevo = get_client(request).call('POST', 'proveedores/', form.cleaned_data)
            messages.success(request, 'Proveedor registrado correctamente.')
            if nuevo.get('uuid'):
                return redirect('panel:proveedor_detail', uid=nuevo['uuid'])
            return redirect('panel:proveedor_list')
        except CentralAPIError as exc:
            safe_api_form_errors(form, exc)
    return render(request, 'panel/proveedor_form.html', {
        'form': form, 'editing': False,
    })


@require_central_login
@require_http_methods(['GET'])
def proveedor_detail(request, uid):
    client = get_client(request)
    try:
        proveedor = client.call('GET', f'proveedores/{uid}/')
    except CentralAPIError as exc:
        show_error(request, exc)
        return redirect('panel:proveedor_list')
    # El listado filtrado por proveedor se obtiene en el frontend para mantener
    # compatibilidad con SCentralAPI v5 sin modificar su contrato actual.
    vinculaciones = []
    vinculaciones_disponibles = True
    try:
        llaves = client.list('llaves-proveedor/')
        propias = [l for l in llaves if str(l.get('proveedor')) == str(uid)]
        if propias:
            sucursales = client.list('sucursales/')
            nombres = {str(s['uuid']): s for s in sucursales}
            vinculaciones = [{
                'codigo': nombres.get(str(l.get('sucursal')), {}).get('codigo', '—'),
                'nombre': nombres.get(str(l.get('sucursal')), {}).get('nombre', 'Sucursal no disponible'),
                'llave_mascara': l.get('llave_mascara', '—'),
                'activa': bool(l.get('activa', False)),
            } for l in propias]
    except CentralAPIError:
        # Falta de permiso para llaves NO bloquea la consulta del proveedor;
        # tampoco debe presentarse como si el proveedor no tuviera vínculos.
        vinculaciones_disponibles = False
    return render(request, 'panel/proveedor_detail.html', {
        'proveedor': proveedor, 'vinculaciones': vinculaciones,
        'vinculaciones_disponibles': vinculaciones_disponibles,
    })


@require_central_login
@require_http_methods(['GET','POST'])
def proveedor_edit(request, uid):
    try:
        proveedor = get_client(request).call('GET', f'proveedores/{uid}/')
    except CentralAPIError as exc:
        show_error(request, exc)
        return redirect('panel:proveedor_list')
    initial = {
        'codigo': proveedor.get('codigo', ''),
        'nombre': proveedor.get('nombre', ''),
        'activo': 'true' if proveedor.get('activo', False) else 'false',
    }
    form = ProveedorEdicionForm(request.POST or None, initial=initial)
    if request.method == 'POST' and form.is_valid():
        changed = {key: form.cleaned_data[key] for key in ('codigo', 'nombre', 'activo')
                   if form.cleaned_data[key] != (proveedor.get('activo') if key == 'activo' else initial[key])}
        if changed:
            try:
                get_client(request).call('PATCH', f'proveedores/{uid}/', changed)
                messages.success(request, 'Proveedor actualizado correctamente.')
                return redirect('panel:proveedor_detail', uid=uid)
            except CentralAPIError as exc:
                safe_api_form_errors(form, exc)
        else:
            messages.info(request, 'No se detectaron cambios.')
            return redirect('panel:proveedor_detail', uid=uid)
    return render(request, 'panel/proveedor_form.html', {
        'form': form, 'editing': True, 'uid': uid, 'proveedor': proveedor,
    })


@require_central_login
@require_POST
def proveedor_deactivate(request, uid):
    try:
        proveedor = get_client(request).call('GET', f'proveedores/{uid}/')
        if proveedor.get('activo', False):
            get_client(request).call('PATCH', f'proveedores/{uid}/', {'activo': False})
            messages.success(request, 'Proveedor desactivado. El historial de llaves se conserva.')
        else:
            messages.info(request, 'El proveedor ya está inactivo.')
    except CentralAPIError as exc:
        show_error(request, exc)
    return redirect('panel:proveedor_list')


@require_central_login
@require_http_methods(['GET'])
def llave_create(request, uid):
    # Ruta antigua conservada por compatibilidad con marcadores; el alta
    # y cambio de llaves ahora solo aparecen en Editar sucursal.
    return redirect('panel:sucursal_edit', uid=uid)
