"""Configuración de acciones rápidas de SCentral: preferencias de UI, no autorización.

SCentralAPI comprueba SIEMPRE los permisos al procesar cada operación.
"""
import json
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

ACTIONS = {
    'crear_sucursal': {'kind': 'sucursales', 'title': 'Registrar sucursal', 'icon': 'bi-shop-window'},
    'crear_empleado': {'kind': 'empleados', 'title': 'Crear empleado', 'icon': 'bi-person-plus'},
    'crear_rol': {'kind': 'roles', 'title': 'Definir rol', 'icon': 'bi-shield-plus'},
    'crear_permiso': {'kind': 'permisos', 'title': 'Registrar permiso', 'icon': 'bi-key'},
    'crear_asignacion': {'kind': 'asignaciones', 'title': 'Asignar empleado a sucursal', 'icon': 'bi-diagram-3'},
}


def quick_actions_for(username):
    raw = settings.SCENTRAL_QUICK_ACTIONS_BY_USER
    try:
        preferences = json.loads(raw) if isinstance(raw, str) else raw
    except (ValueError, TypeError) as exc:
        raise ImproperlyConfigured('SCENTRAL_QUICK_ACTIONS_BY_USER requiere JSON válido.') from exc
    if not isinstance(preferences, dict):
        raise ImproperlyConfigured('SCENTRAL_QUICK_ACTIONS_BY_USER debe ser un objeto JSON.')
    names = preferences.get(username, preferences.get('*', []))
    if not isinstance(names, list) or not all(isinstance(name, str) for name in names):
        raise ImproperlyConfigured('Cada usuario debe tener una lista de identificadores de acción.')
    return [ACTIONS[name] for name in dict.fromkeys(names) if name in ACTIONS]
