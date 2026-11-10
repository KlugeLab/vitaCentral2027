"""Proyecciones de lectura para empleados; no accede a las tablas de negocio."""
from collections import defaultdict
from datetime import datetime
from django.utils import timezone
from django.utils.dateparse import parse_datetime


def _vigente(assignment, instant=None):
    if not assignment.get('activa', False):
        return False
    instant = instant or timezone.now()
    for key, lower_bound in [('vigente_desde', True), ('vigente_hasta', False)]:
        raw = assignment.get(key)
        if not raw:
            continue
        try:
            boundary = parse_datetime(raw) if isinstance(raw, str) else raw
            if boundary is None:
                return False
            if timezone.is_naive(boundary):
                boundary = timezone.make_aware(boundary, timezone.get_default_timezone())
            if (lower_bound and instant < boundary) or (not lower_bound and instant >= boundary):
                return False
        except (ValueError, TypeError, OverflowError):
            return False
    return True


def build_employee_directory(employees, assignments, roles, branches, permissions=None):
    """Devuelve una vista enriquecida; los UUID de API son la fuente de verdad.

    `permissions=None` indica que el catálogo lógico no fue consultado (listado).
    El detalle identifica permisos lógicos y no presupone que todos existan en
    los modelos de Django de cada sucursal.
    """
    roles_by_id = {str(r.get('uuid')): r for r in roles}
    branches_by_id = {str(s.get('uuid')): s for s in branches}
    permissions_by_id = {str(p.get('uuid')): p for p in permissions or []}
    assignments_by_employee = defaultdict(list)
    instant = timezone.now()
    for assignment in assignments:
        if not _vigente(assignment, instant):
            continue
        employee_id = str(assignment.get('empleado_uuid'))
        role = roles_by_id.get(str(assignment.get('rol_uuid')))
        branch = branches_by_id.get(str(assignment.get('sucursal_uuid')))
        if not role or not branch:
            continue
        name_role = role.get('nombre') or role.get('codigo') or 'Rol sin nombre'
        name_branch = branch.get('nombre') or branch.get('codigo') or 'Sucursal sin nombre'
        label = f"{branch.get('codigo') or name_branch} · {role.get('codigo') or name_role}"
        role_permissions = []
        if permissions is not None and role.get('activo', True) and branch.get('activa', True):
            for pid in role.get('permisos') or []:
                p = permissions_by_id.get(str(pid))
                if p and p.get('activo', True):
                    role_permissions.append({
                        'label': f"{p.get('app_label', '')}.{p.get('codename', '')}",
                        'description': p.get('descripcion') or p.get('modelo') or '',
                    })
        assignments_by_employee[employee_id].append({
            'uuid': str(assignment.get('uuid')),
            'branch_code': branch.get('codigo') or '',
            'branch_name': name_branch,
            'role_code': role.get('codigo') or '',
            'role_name': name_role,
            'label': label,
            'role_permissions': role_permissions,
            'is_authorized': bool(role.get('activo', True) and branch.get('activa', True)),
        })
    result = []
    for employee in employees:
        employee_id = str(employee.get('id') or employee.get('uuid'))
        first = (employee.get('first_name') or '').strip()
        last = (employee.get('last_name') or '').strip()
        name = ' '.join(s for s in [first, last] if s) or employee.get('username') or '—'
        active_assignments = sorted(assignments_by_employee.get(employee_id, []), key=lambda a:(a['branch_code'], a['role_code']))
        result.append({
            'id': employee_id,
            'code': employee.get('codigo_empleado') or '—',
            'name': name,
            'username': employee.get('username') or '—',
            'email': employee.get('email') or '',
            'active': bool(employee.get('is_active')),
            'assignments': active_assignments,
            'raw': employee,
        })
    return result
