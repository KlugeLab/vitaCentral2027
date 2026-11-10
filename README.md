# SCentral — Administración Django · Vita Suite

Versión inicial de interfaz **server-rendered Django + AdminLTE 4.1 + Bootstrap 5**, a partir del diseño del proyecto `vita 9_11_2026.zip`, sin utilizar sus modelos ni su base de datos para los datos de negocio.

## 1. Alcance realmente implementado

- Inicio de sesión administrativo mediante la **sesión actual de Django Admin de SCentralAPI** (adaptador de laboratorio).
- Panel de conteos obtenidos de SCentralAPI.
- Listas, búsquedas simples y creación de **sucursales, empleados, roles, permisos y asignaciones**.
- Edición del conjunto completo de permisos de un rol.
- Desactivación de empleados, roles y asignaciones; restablecimiento central de contraseña.
- Mensajes de error devueltos por SCentralAPI; no duplica reglas ni tablas del negocio.
- Navegación con módulos de catálogo, almacén central y traspasos **claramente marcados como próximos**, no operativos.

La aplicación está diseñada como una tercera unidad independiente:

| Servicio | Puerto en Windows | Base de datos |
|---|---:|---|
| SCentral (frontend) | 8000 | SQLite **solo para sesiones web** |
| SCentralAPI | 8001 | PostgreSQL `vita_central` |
| SSucursalAPI | 8002 | PostgreSQL `vita_sucursal_001` |

**No** hay consultas ORM a PostgreSQL en SCentral. No se importan modelos de SCentralAPI ni se comparten migraciones. El frontend llama al API mediante `requests` desde el servidor Django, y el navegador solo se comunica con SCentral.

## 2. Instalación en Windows (CMD)

Se recomienda colocar la nueva aplicación como proyecto independiente, por ejemplo:

`D:\Proyectos\2610 Proyecto Emerita 2027\SCentral\vitaWeb2027\`

No extraigas el ZIP dentro de `SCentralAPI` ni de `SSucursalAPI`.

```bat
cd /d "D:\Proyectos\2610 Proyecto Emerita 2027\SCentral\vitaWeb2027"
python -m venv venv
call venv\Scripts\activate.bat
python -m pip install -r requirements.txt
copy .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Copia la clave generada dentro de `.env` como `SECRET_KEY`, reemplazando el marcador. Esta clave **debe ser diferente de la clave de SCentralAPI**.

`.env` de desarrollo:

```dotenv
SECRET_KEY=CLAVE_EXCLUSIVA_GENERADA_LOCALMENTE
DEBUG=True
ALLOWED_HOSTS=127.0.0.1,localhost
SCENTRAL_API_URL=http://127.0.0.1:8001/
SCENTRAL_ALLOW_HTTP_LOOPBACK_DEV=True
SCENTRAL_REQUEST_TIMEOUT=8
SCENTRAL_CA_BUNDLE=
```

Ahora:

```bat
python manage.py check
python manage.py migrate
python manage.py runserver 127.0.0.1:8000
```

En otra consola inicia SCentralAPI en `127.0.0.1:8001` y asegúrate de tener un **administrador `is_staff` con permisos Django** para cada operación. Abre `http://127.0.0.1:8000/`. En la pantalla de acceso usa la cuenta administrativa que funciona en `/admin/` de SCentralAPI (por ejemplo, `tony`).

> `migrate` en este frontend crea **tablas de sesiones y metadatos de Django**, NO crea ni modifica tablas de empleados, roles, inventarios o sucursales. Nunca ejecutes `makemigrations` copiando modelos de la API.

## 3. Autenticación y restricciones de seguridad

**Limitación explícita de este primer prototipo:** SCentralAPI Etapas 3–4 solo expone `SessionAuthentication` en los endpoints administrativos y no dispone de endpoint formal de login/token para un frontend independiente. Para integrar con **los endpoints ya existentes sin modificar SCentralAPI**, el adaptador `panel/central_client.py` obtiene una sesión con el login existente `/admin/login/` y la almacena en la sesión **del servidor SCentral**. No se guarda la contraseña, no se envía el `sessionid` remoto al navegador y no se hace una llamada autenticada directamente desde JavaScript.

- El navegador recibe cookie `scweb_sessionid`, **diferente** del `sessionid` usado por SCentralAPI en el mismo hostname y distinto puerto.
- El frontend protege sus formularios con CSRF propio `scweb_csrftoken`; los POST hacia SCentralAPI presentan su cookie de sesión remota y su CSRF remoto.
- `SCENTRAL_API_URL` debe usar HTTPS; solo se admite HTTP con `DEBUG=True`, `SCENTRAL_ALLOW_HTTP_LOOPBACK_DEV=True` y hostname `127.0.0.1`, `localhost` o `::1`.
- Cerrar sesión borra la sesión web local. La invalidación de la sesión remota en la API es una **mejora pendiente**. No usar esta integración temporal en producción.
- Antes de producción crear en SCentralAPI un contrato de autenticación específico para SCentral, preferiblemente OIDC/SSO o una sesión web BFF formal con revocación, expiración, auditoría y rotación; aplicar TLS, almacenamiento seguro de sesiones y control granular de privilegios.
- Los datos de las pantallas se obtienen del API, pero el frontend es un **prototipo**: no se ha probado en la base PostgreSQL real del usuario. Debe validarse contra su instalación actual.

## 4. Endpoints existentes utilizados

| UI | GET/POST de SCentralAPI |
|---|---|
| Sucursales | `/api/v1/sucursales/` |
| Empleados | `/api/v1/empleados/` |
| Roles | `/api/v1/roles/` |
| Permisos | `/api/v1/permisos/` |
| Asignaciones | `/api/v1/asignaciones/` |
| Permisos de rol | `PUT /api/v1/roles/<uuid>/permisos/` |
| Desactivar | `POST /api/v1/{roles,empleados,asignaciones}/<uuid>/desactivar/` |
| Contraseña | `POST /api/v1/empleados/<uuid>/restablecer-clave/` |

El endpoint `PUT` de permisos **reemplaza** el conjunto completo; no agrega incrementalmente.

## 5. Pruebas en el nuevo frontend

```bat
python manage.py check
python manage.py test panel.tests
```

Pruebas manuales propuestas: autenticarse con usuario administrativo; consultar sucursales; registrar una sucursal de **prueba**; crear un rol; gestionar permisos; crear un empleado y asignarlo a una sucursal; verificar que SCentralAPI registra el evento; verificar desde SSucursalAPI que el cambio llega después de `publicar_eventos` y `sincronizar_identidad`. Las últimas requieren los tres servidores/procesos en funcionamiento.

## 6. Evolución propuesta

1. Sustituir el puente `/admin/login/` por autenticación empresarial apropiada para un frontend independiente.
2. Editar empleados/roles existentes con los endpoints PATCH; agregar filtros y paginación remotos.
3. Control visual de habilitación por permisos del usuario: las validaciones definitivas permanecen en SCentralAPI.
4. Catálogo, inventario del almacén principal y traspasos al completar las pruebas del API de Etapa 5.
5. Componentes para registrar operaciones de almacén y tableros consolidados.

## 7. Procedencia visual y limpieza del ZIP fuente

Se recuperaron únicamente **imágenes de marca, CSS institucional y el CSS/JS minificado de AdminLTE 4.1.0** presentes en el ZIP de referencia. No se incorporaron su `.env`, Git, SQLite, migraciones, modelos, ni tipografías. AdminLTE 4.1 se distribuye bajo licencia MIT; Bootstrap Icons y Bootstrap JS de esta primera versión se cargan desde CDN y requerirán estrategia de distribución local si las estaciones no tienen acceso a Internet.

Incluye `static/brand/styles/scweb.css` con ajustes nuevos para esta interfaz. No sustituye la aplicación antigua `vita` ni altera los repositorios de las APIs.
