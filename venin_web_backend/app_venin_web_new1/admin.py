from django.contrib import admin
#from django.contrib.auth.models import User
#from django.apps import apps
from .models import Aprobador, Articulos, Empresa , Personal, Sucursal
# Register your models here.
admin.site.register(Empresa) 
admin.site.register(Personal) 
admin.site.register(Aprobador) 
admin.site.register(Sucursal) 