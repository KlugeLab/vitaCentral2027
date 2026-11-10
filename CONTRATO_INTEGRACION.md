# Contrato y decisiones — SCentral vs. SCentralAPI

## Inventario de endpoints confirmado a partir del código de Etapa 3

| Recurso | Rutas | Permisos centralizados |
|---|---|---|
| Empleados | GET/POST `/api/v1/empleados/` | `identidad.view_empleado`, `identidad.add_empleado` |
| Roles | GET/POST `/api/v1/roles/` | `identidad.view_rol`, `identidad.add_rol` |
| Permisos | GET/POST `/api/v1/permisos/` | `identidad.view_catalogopermiso`, `identidad.add_catalogopermiso` |
| Sucursales | GET/POST `/api/v1/sucursales/` | `organizacion.view_sucursal`, `organizacion.add_sucursal` |
| Asignaciones | GET/POST `/api/v1/asignaciones/` | `identidad.view_asignacionsucursal`, `identidad.add_asignacionsucursal` |
| Edición permisos de rol | PUT `/api/v1/roles/{uuid}/permisos/` | `identidad.change_rol` |
| Bajas | POST `/{uuid}/desactivar/` | Permiso `change_*` correspondiente |

Todos requieren `request.user.is_staff`, sesión autenticada y `has_perm` según acción, tal como indica `PuedeAdministrarIdentidad`. El frontend no debe reemplazar esos controles.

## Formatos especiales

- Empleado: la clave primaria se llama `id`, no `uuid` en `EmpleadoSerializer`.
- Sucursal, Rol, Permiso y Asignación: claves `uuid`.
- Asignación: el POST usa `empleado_uuid`, `rol_uuid`, `sucursal_uuid`.
- Rol: `nombre` viene del `group.name`; el listado de permisos del rol se llama `permisos` (lista de UUID).
- El login DRF **no** admite BasicAuthentication en la versión revisada. El puente de sesión actual es temporal.
- La fuente `vita 9_11_2026.zip` incluye modelos propios `empleado`, `rol` y `catalogo`. No reutilizarlos para evitar conflictos con la autoridad de SCentralAPI.

## Incertidumbres a validar en la instalación del usuario

- Cambios particulares después de los paquetes Etapas 3 y 4.
- Eventuales endpoints adicionales de autenticación administrativa.
- Políticas de acceso para administradores `is_staff` no superusuarios.
- Estructura final de módulos operativos de Etapa 5.

## Protección de secretos

La carpeta de referencia contenía un `.env` y una base SQLite; estos archivos NO se incluyen en el nuevo frontend. No cargar ni registrar el contenido del `.env` original en Git. Rotar secretos si el ZIP fue compartido fuera de un ámbito confiable.
