from django.urls import path
from . import views

app_name = 'panel'
urlpatterns = [
    path('', views.home, name='home'),
    path('login/', views.login, name='login'),
    path('logout/', views.logout, name='logout'),
    path('mi-perfil/', views.profile, name='profile'),
    path('gestion/<slug:kind>/', views.resource_list, name='resource_list'),
    path('gestion/<slug:kind>/nuevo/', views.resource_create, name='resource_create'),
    path('ubicaciones/<slug:catalogo>/', views.ubicaciones_json, name='ubicaciones_json'),
    path('sucursales/<uuid:uid>/detalle/', views.sucursal_detail, name='sucursal_detail'),
    path('sucursales/<uuid:uid>/editar/', views.sucursal_edit, name='sucursal_edit'),
    path('sucursales/<uuid:uid>/llaves/nueva/', views.llave_create, name='llave_create'),
    path('proveedores/', views.proveedor_list, name='proveedor_list'),
    path('proveedores/nuevo/', views.proveedor_create, name='proveedor_create'),
    path('proveedores/<uuid:uid>/detalle/', views.proveedor_detail, name='proveedor_detail'),
    path('proveedores/<uuid:uid>/editar/', views.proveedor_edit, name='proveedor_edit'),
    path('proveedores/<uuid:uid>/desactivar/', views.proveedor_deactivate, name='proveedor_deactivate'),
    path('roles/<uuid:uid>/detalle/', views.role_detail, name='role_detail'),
    path('roles/<uuid:uid>/editar/', views.role_edit, name='role_edit'),
    path('roles/<uuid:uid>/permisos/', views.role_permissions, name='role_permissions'),
    path('empleados/<uuid:uid>/detalle/', views.employee_detail, name='employee_detail'),
    path('empleados/<uuid:uid>/editar/', views.employee_edit, name='employee_edit'),
    path('gestion/<slug:kind>/<uuid:uid>/desactivar/', views.deactivate, name='deactivate'),
    path('empleados/<uuid:uid>/restablecer-clave/', views.employee_reset, name='employee_reset'),
]
