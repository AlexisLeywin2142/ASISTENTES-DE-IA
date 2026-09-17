import django_filters

from django.db.models import Q
from .models import *

class ArticuloFilter(django_filters.FilterSet):
    clase = django_filters.NumberFilter(field_name="idclase", lookup_expr="exact")
    subclase = django_filters.NumberFilter(field_name="idsubcla", lookup_expr="exact")
    subgrupo = django_filters.NumberFilter(field_name="clase3", lookup_expr="exact")
    codigo = django_filters.CharFilter(field_name="codigo", lookup_expr="icontains")
    nombre = django_filters.CharFilter(method='filter_nombre')  

    class Meta:
        model = Articulos
        fields = ["clase", "subclase", "subgrupo", "codigo", "nombre"]

    def filter_nombre(self, queryset, name, value):
        palabras = value.strip().split()
        for palabra in palabras:
            queryset = queryset.filter(
                Q(nombre__icontains=palabra) |
                Q(codigo__icontains=palabra)
            )
        return queryset

class EstrategiaFilter(django_filters.FilterSet):
    
    nombre = django_filters.CharFilter(field_name="nombre", lookup_expr="icontains")

    class Meta:
        model = EstrategiaLiberacion
        fields = ["nombre"]


class CaracteristicaFilter(django_filters.FilterSet):
    
    nombre = django_filters.CharFilter(field_name="nombre", lookup_expr="icontains")

    class Meta:
        model = Caracteristica
        fields = ["nombre"]


class AprobacionFilter(django_filters.FilterSet):
    
    nombre = django_filters.CharFilter(field_name="nombre", lookup_expr="icontains")

    class Meta:
        model = Aprobacion
        fields = ["nombre"]

class PrecioFilter(django_filters.FilterSet):
    nombre = django_filters.CharFilter(method='filter_nombre')  
    clase = django_filters.NumberFilter(field_name="idproduct__idclase", lookup_expr="exact")

    class Meta:
        model = Precios
        fields = []

    def filter_nombre(self, queryset, name, value):
        palabras = value.strip().split()
        for palabra in palabras:
            queryset = queryset.filter(
                Q(idproduct__nombre__icontains=palabra) |
                Q(idproduct__codigo__icontains=palabra)
            )
        return queryset


class UbigeoFilter(django_filters.FilterSet):
    descrip_ubigeo = django_filters.CharFilter(field_name="descrip_ubigeo", lookup_expr="icontains")

    class Meta:
        model = Ubigeo
        fields = ["descrip_ubigeo","descrip_prov","descrip_dep"]


class CotizacionFilter(django_filters.FilterSet):
    class Meta:
        model = Cotizacion
        fields = ["idsucursal", "serie", "numero", "idcliente", "estado"]
