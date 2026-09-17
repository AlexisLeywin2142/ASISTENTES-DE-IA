
import os
import sys
import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext
from datetime import datetime,time
from django.forms import ValidationError
from django.shortcuts import get_object_or_404
from django.apps import apps
from django.core.exceptions import FieldDoesNotExist
from datetime import date
from django.db import connection
from rest_framework import generics
from rest_framework.response import Response
from rest_framework.views import APIView 
from rest_framework import status
from rest_framework.request import Request
from rest_framework.decorators import api_view
from rest_framework.parsers import MultiPartParser, FormParser
from django.core.mail import send_mail, EmailMessage
from django.conf import settings
from collections import OrderedDict
from django.core.exceptions import ObjectDoesNotExist, MultipleObjectsReturned
from django.db.models.functions import Coalesce, TruncMonth
from django.http import Http404, HttpResponse, HttpResponseServerError, JsonResponse
from django.contrib.auth import authenticate, login, logout
from django.utils.timezone import now
from django.db.models import Sum, F, ExpressionWrapper, DecimalField, Avg
from django.db.models import ProtectedError , Case, When, F , Sum , Q, Prefetch,  Value, DecimalField, Sum, Case, When, OuterRef, ExpressionWrapper
from django.db.models.fields import DecimalField
from app_venin_web_new1.filters import *
from app_venin_web_new1.views.base.base_search_view import BaseSearchView
from venin_web_new1.settings import MEDIA_ROOT , EMAIL_HOST_USER
from app_venin_web_new1.serializers import *
from app_venin_web_new1.models import *
from app_venin_web_new1.services import *
from app_venin_web_new1.utils import *
import tempfile
import xlsxwriter

from django.http import HttpResponse


#usuarios
class LoginView(APIView):
    def post(self, request):
        # Recuperamos las credenciales y autenticamos al usuario
        print(request)
        username = request.data.get('username', None)
        password = request.data.get('password', None)
        user = authenticate(username=username, password=password)

        if user:
            login(request, user)
            return Response({"message":"Inicio de sesion exitoso.",
                             "data":UserSerializer(user).data,
                             "status":"success"},status=status.HTTP_200_OK)
        return Response({"message":"usuario no encontrado.",
                         "status":"fail"},
                        status=status.HTTP_404_NOT_FOUND)


class LogoutView(APIView):
    def post(self, request):
        logout(request)

        return Response(status=status.HTTP_200_OK)


#Search endpoint
@api_view(['POST'])
def Search(request,clase):
    data=request.data
    top=int(data['top'])
    opcion=data['opcion']
    scale='-'+opcion if data['scale']=='DESC' else opcion
    linea={'idclase':data['clase']}
    subclase={'idsubcla':data['subclase']}
    subgrupo={'clase3':data['subgrupo']}
    dictquery = {}
    if not data['clase']==0 and not data['clase']=='0':
        dictquery.update(linea)
    if not data['subclase']==0 and not data['subclase']=='0':
        dictquery.update(subclase)
    if not data['subgrupo']==0 and not data['subgrupo']=='0':
        dictquery.update(subgrupo)
    if not data['codigo']=="":
        dictquery.update({'codpro__icontains':data['codigo']})
    if not data['nombre']=="":
        dictquery.update({'nombre__icontains':data['nombre']})
    
    print(dictquery)
    Clase = getattr(sys.modules[__name__], clase)
    Serializer = getattr(sys.modules[__name__], clase+'Serializer')
    try:
        if not len(data) > 0:
            raise Exception
        else:
            queryset = Clase.objects.filter(**dictquery).order_by(scale)[:top]
            
            serializer = Serializer(queryset,many=True)
            return Response(serializer.data)
        
    except Exception as e:
        raise e
    


@api_view(["POST"])
def search_articulos(request):
    data = request.data

    # Validar si 'top' y 'opcion' están en el request
    try:
        top = int(data.get("top", 10))  # Si no se envía, por defecto 10
        opcion = data.get("opcion", "id")  # Por defecto ordena por ID
        scale = "-" + opcion if data.get("scale") == "DESC" else opcion
    except ValueError:
        raise ValueError("El parámetro 'top' debe ser un número.")

    # Aplicar filtros usando django-filters
    queryset = ArticuloFilter(data, queryset=Articulos.objects.all()).qs

    if queryset is None:
        raise ValueError("Error en el filtrado de artículos.")

    if not queryset.exists():
        return Response({"message": "No se encontraron artículos.", "status": "warning"}, 
                        status=status.HTTP_404_NOT_FOUND)

    queryset = queryset.order_by(scale)[:top]

    serializer = ArticulosSerializer(queryset, many=True, context={'request': request})
    return Response({"message": "success", "data": serializer.data}, status=status.HTTP_200_OK)


@api_view(["POST"])
def search_precios(request):
    data = request.data

    try:
        top = int(data.get("top", 10))  
        opcion = data.get("opcion", "id")  
        scale = "-" + opcion if data.get("scale") == "DESC" else opcion
    except ValueError:
        return Response({"message": "El parámetro 'top' debe ser un número.", "status": "error"}, 
                        status=status.HTTP_400_BAD_REQUEST)

    # Aplicar filtros usando django-filters
    queryset = PrecioFilter(data, queryset=Precios.objects.all()).qs

    if queryset is None:
        return Response({"message": "Error en el filtrado de precios.", "status": "error"}, 
                        status=status.HTTP_400_BAD_REQUEST)

    if not queryset.exists():
        return Response({"message": "No se encontraron precios.", "status": "warning"}, 
                        status=status.HTTP_404_NOT_FOUND)

    # Aplicar orden y limitar resultados
    queryset = queryset.order_by(scale)[:top]

    # Serializar y devolver la respuesta
    serializer = PreciosSerializer(queryset, many=True, context={'request': request})
    return Response({"message": "success", "data": serializer.data}, status=status.HTTP_200_OK)


@api_view(["POST"])
def search_estrategias(request):
    data = request.data

    try:
        top = int(data.get("top", 10))  # Si no se envía, por defecto 10
        opcion = data.get("opcion", "idestrategia")  # Por defecto ordena por ID
        scale = "-" + opcion if data.get("scale") == "DESC" else opcion
    except ValueError:
        raise ValueError("El parámetro 'top' debe ser un número.")

    # Aplicar filtros usando django-filters
    queryset = EstrategiaFilter(data, queryset=EstrategiaLiberacion.objects.all()).qs

    if queryset is None:
        raise ValueError("Error en el filtrado de artículos.")

    if not queryset.exists():
        return Response({"message": "No se encontraron artículos.", "status": "warning"}, 
                        status=status.HTTP_404_NOT_FOUND)

    # Aplicar orden y limitar resultados
    queryset = queryset.order_by(scale)[:top]

    # Serializar y devolver la respuesta
    serializer = EstrategiaLiberacionReadSerializer(queryset, many=True)
    return Response({"message": "success", "data": serializer.data}, status=status.HTTP_200_OK)



@api_view(["POST"])
def search_caracteristicas(request):
    data = request.data

    # Validar si 'top' y 'opcion' están en el request
    try:
        top = int(data.get("top", 10))  # Si no se envía, por defecto 10
        opcion = data.get("opcion", "idcaracteristica")  # Por defecto ordena por ID
        scale = "-" + opcion if data.get("scale") == "DESC" else opcion
    except ValueError:
        raise ValueError("El parámetro 'top' debe ser un número.")

    # Aplicar filtros usando django-filters
    queryset = CaracteristicaFilter(data, queryset=Caracteristica.objects.all()).qs

    if queryset is None:
        raise ValueError("Error en el filtrado de artículos.")

    if not queryset.exists():
        return Response({"message": "No se encontraron artículos.", "status": "warning"}, 
                        status=status.HTTP_404_NOT_FOUND)

    # Aplicar orden y limitar resultados
    queryset = queryset.order_by(scale)[:top]

    # Serializar y devolver la respuesta
    serializer = CaracteristicaSerializer(queryset, many=True)
    return Response({"message": "success", "data": serializer.data}, status=status.HTTP_200_OK)



class SearchPersonalView(BaseSearchView):
    model = Personal
    serializer_class = PersonalSerializer
    ordering_field = "nombre"

    def get_queryset(self, request):
        text = request.data.get("text", "").strip()
        queryset = self.model.objects.all()
        if text:
            queryset = queryset.filter(nombre__icontains=text)
        return queryset


#getarray
class FiltrarDocList(APIView):
    def get_object(self, clase, dictquery):
        try:
            if not clase:
                raise Exception
            else:
                Clase = getattr(sys.modules[__name__], clase)
                Serializer = getattr(sys.modules[__name__], clase+'Serializer')
                queryset = Clase.objects.filter(**dictquery)
                serializer = Serializer(queryset,many=True)
                return serializer.data
        except Exception as e:
                raise e
        
    def post(self, request, clase, format=None):
        data = request.data
        filter_params = {key: value for key, value in data.items() if key not in ['fecini', 'fecfin', 'tipofecha'] and value not in [None, '', 0]}
        
        if 'fecini' in data and 'fecfin' in data and data['fecini'] and data['fecfin'] and 'tipofecha' in data and data['tipofecha']:
            tipofecha = data['tipofecha']
            filter_params[tipofecha+'__range'] = (data['fecini'], data['fecfin'])
                
        query = self.get_object(clase, filter_params)
        if not query:
            return Response({"status":"error","message":"No existen coincidencias."})
        return Response({"status":"success","data":query})
    
    

class FiltrarFacturaList(APIView):
    def post(self, request, format=None):
        data = request.data
        q_objects = Q()

        # Manejo de fechas si se especifica
        if data.get('fecini') and data.get('fecfin') and data.get('tipofecha'):
            fecha_campo = data['tipofecha']
            q_objects &= Q(**{f"{fecha_campo}__range": (data['fecini'], data['fecfin'])})

        for key, value in data.items():
            if key in ['fecini', 'fecfin', 'tipofecha']:
                continue

            if isinstance(value, str):
                # Filtro de tipo icontains
                if value.startswith('__icontains:'):
                    real_value = value.replace('__icontains:', '', 1)
                    q_objects &= Q(**{f"{key}__icontains": real_value})
                # Filtro de null
                elif value == "__ISNULL__":
                    q_objects &= Q(**{f"{key}__isnull": True})
                # Filtro de null o vacío
                elif value == "__EMPTY_OR_NULL__":
                    q_objects &= (Q(**{f"{key}__isnull": True}) | Q(**{key: ''}))
                # Filtro exacto
                else:
                    q_objects &= Q(**{key: value})
            else:
                q_objects &= Q(**{key: value})

        facturas = Factura.objects.filter(q_objects).exclude(documen="NCR")
        if not facturas.exists():
            return Response({"status": "error", "message": "No existen coincidencias."})

        serializer = FacturaSerializer(facturas, many=True)
        return Response({"status": "success", "data": serializer.data})


class FiltrarNotaCreditoList(APIView):
    def post(self, request, format=None):
        data = request.data
        q_objects = Q()

        # Manejo de fechas si se especifica
        if data.get('fecini') and data.get('fecfin') and data.get('tipofecha'):
            fecha_campo = data['tipofecha']
            q_objects &= Q(**{f"{fecha_campo}__range": (data['fecini'], data['fecfin'])})

        for key, value in data.items():
            if key in ['fecini', 'fecfin', 'tipofecha']:
                continue

            if isinstance(value, str):
                # Filtro de tipo icontains
                if value.startswith('__icontains:'):
                    real_value = value.replace('__icontains:', '', 1)
                    q_objects &= Q(**{f"{key}__icontains": real_value})
                # Filtro de null
                elif value == "__ISNULL__":
                    q_objects &= Q(**{f"{key}__isnull": True})
                # Filtro de null o vacío
                elif value == "__EMPTY_OR_NULL__":
                    q_objects &= (Q(**{f"{key}__isnull": True}) | Q(**{key: ''}))
                # Filtro exacto
                else:
                    q_objects &= Q(**{key: value})
            else:
                q_objects &= Q(**{key: value})

        facturas = Factura.objects.filter(q_objects, documen__in=["NCR", "NDB"])
        if not facturas.exists():
            return Response({"status": "error", "message": "No existen coincidencias."})

        serializer = FacturaSerializer(facturas, many=True)
        return Response({"status": "success", "data": serializer.data})



#getobj
class FiltrarDoc(APIView):
    def get_object(self, clase, dictquery):
        try:
            if not clase:
                raise Exception
            else:
                Clase = getattr(sys.modules[__name__], clase)
                Serializer = getattr(sys.modules[__name__], clase+'Serializer')
                queryset = Clase.objects.get(**dictquery)
                serializer = Serializer(queryset)
                return serializer.data
        except Exception as e:
                raise e
        
    def post(self, request, clase, format=None):
        data = request.data
        filter_params = {key: value for key, value in data.items() if key not in ['fecini', 'fecfin', 'tipofecha'] and value not in [None, '', 0]}
        
        if 'fecini' in data and 'fecfin' in data and data['fecini'] and data['fecfin'] and 'tipofecha' in data and data['tipofecha']:
            tipofecha = data['tipofecha']
            filter_params[tipofecha+'__range'] = (data['fecini'], data['fecfin'])
                
        query = self.get_object(clase, filter_params)
        if not query:
            return Response({"status":"error","message":"No existen coincidencias."})
        return Response({"status":"success","data":query})


class SearchFactura(APIView):
    def get_object(self, dictquery):
        try:
            factura = Factura.objects.exclude(documen='NCR').get(**dictquery)
            serializer = FacturaSerializer(factura)
            return serializer.data
        except ObjectDoesNotExist:
            return None
        except MultipleObjectsReturned:
            raise Exception("Se encontraron múltiples facturas con los mismos criterios.")
        except Exception as e:
            raise e

    def post(self, request, format=None):
        data = request.data
        filter_params = {
            key: value for key, value in data.items()
            if key not in ['fecini', 'fecfin', 'tipofecha'] and value not in [None, '', 0]
        }

        if (
            'fecini' in data and data['fecini']
            and 'fecfin' in data and data['fecfin']
            and 'tipofecha' in data and data['tipofecha']
        ):
            tipofecha = data['tipofecha']
            filter_params[tipofecha + '__range'] = (data['fecini'], data['fecfin'])

        result = self.get_object(filter_params)
        if not result:
            return Response({"status": "error", "message": "No existen coincidencias."})
        return Response({"status": "success", "data": result})
  


class EliminarPDFView(APIView):
    def get(self, request,filename, *args, **kwargs):
        #file_path = request.data.get('file_path')
        full_path = os.path.join(settings.MEDIA_ROOT, filename)

        if os.path.exists(full_path):
            os.remove(full_path)
            return JsonResponse({'status': 'Archivo eliminado'})
        else:
            return JsonResponse({'status': 'Archivo no encontrado'}, status=404)



#email endpoints
class EnviarEstadoCuenta(APIView):
    
    def post(self, request, cliente_id):
        try:
            cliente = Clientes.objects.get(idcliente=cliente_id)
            empresa = Empresa.objects.get(idempresa=1)
            facturas = Factura.objects.filter(estado='EMI', clasepago='CRE',idcliente=cliente)
            saldo_total = sum(factura.saldo for factura in facturas)
            
            if not cliente.email:
                return Response({"message": "El cliente no tiene un email registrado."}, status=status.HTTP_400_BAD_REQUEST)
            # Cuerpo del correo
            pdf_file = request.FILES.get('pdf')
            if not pdf_file:
                return Response({"message": "No se adjuntó un archivo PDF."}, status=status.HTTP_400_BAD_REQUEST)
            subject = 'Estado de Cuenta'
            message = f'Buen dia estimado cliente: {cliente.nombre},\n\nLe informamos que su saldo pendiente actual asciende a S/ {saldo_total}.\n\nPara cualquier consulta o asistencia adicional, no dude en ponerse en contacto con nosotros.\n\nAtentamente,\n\n{empresa.razonsocial}'
            recipient_list = [cliente.email]
            from_email = EMAIL_HOST_USER
            # Crear el correo con el archivo adjunto
            email = EmailMessage(subject, message, from_email, recipient_list)
            email.attach(pdf_file.name, pdf_file.read(), 'application/pdf')
            email.send()
            return Response({"message": f"Correo enviado a {recipient_list} exitosamente."}, status=status.HTTP_200_OK)
        
        except Clientes.DoesNotExist:
            return Response({"error": "Cliente no encontrado."}, status=status.HTTP_404_NOT_FOUND)
        

class EnviarEstadoCuentaATodos(APIView):

    def get(self, request):
        clientes_sin_email = []
        clientes_notificados = []
        clientes_con_email = Clientes.objects.exclude(email__isnull=True).exclude(email__exact='')
        
        for cliente in clientes_con_email:
            # Calcular el saldo total del cliente sumando los saldos de sus facturas
            facturas = Factura.objects.filter(estado='EMI', clasepago='CRE',idcliente=cliente)
            
            if facturas.exists():  # Solo si el cliente tiene facturas que cumplen los filtros
                saldo_total = sum(factura.saldo for factura in facturas)
                
                # Cuerpo del correo
                subject = 'Estado de Cuenta'
                message = f'Hola {cliente.nombre},\n\nTu saldo total es de: S./ {saldo_total}.\n\nGracias por tu preferencia.'
                recipient_list = [cliente.email]
                from_email = EMAIL_HOST_USER
                
                # Enviar el correo
                send_mail(subject, message, from_email, recipient_list)
                
                # Añadir el cliente a la lista de notificados
                clientes_notificados.append({
                    'nombre': cliente.nombre,
                    'email': cliente.email,
                    'saldo_total': saldo_total,
                })
        # Buscar clientes que no tienen email
        #clientes_sin_email = Clientes.objects.filter(email__isnull=True) | Clientes.objects.filter(email__exact='')
        
        # Crear lista de nombres o IDs de clientes sin email
        #clientes_sin_email_list = [cliente.nombre for cliente in clientes_sin_email]
        
        

        return Response({
            "message": "Correos enviados exitosamente.",
            "clientes_notificados": clientes_notificados
        }, status=status.HTTP_200_OK)


#print endpoints
@api_view(['POST'])
def informe_factura(request):
    data=request.data
    if 'nombre' in data:
        cliente=data['nombre']
    else:
        cliente=None
    inicio=data['fecini']
    fin=data['fecfin']
    try:
        if not len(data) > 0:
            raise Exception
        else:
            qs = Factura.objects.filter(fecha__range=(inicio, fin)).exclude(
                motivo__in=['03', '04', '05', '08', '09', '13']
            )
            if cliente:
                qs = qs.filter(apellidos=cliente)

            serializer = FacturaSerializer(qs, many=True)
            lista = serializer.data


            return Response(lista)
    except Exception as e:
        raise e


@api_view(['POST'])
def informe_factura_det(request):
    data=request.data
    if 'nombre' in data:
        cliente=data['nombre']
    else:
        cliente=None
    inicio=data['fecini']
    fin=data['fecfin']
    try:
        if not len(data) > 0:
            raise Exception
        else:
            if not cliente:
                queryset=Detfactu.objects.filter(idfactura__fecha__range=(inicio,fin)).exclude(
                idfactura__motivo__in=['03', '04', '05', '08', '09', '13']
            )
            else:
                queryset=Detfactu.objects.filter(idfactura__fecha__range=(inicio,fin),idfactura__apellidos=cliente).exclude(
                idfactura__motivo__in=['03', '04', '05', '08', '09', '13']
            )
            serializer = DetfactuSerializer(queryset,many=True)
            return Response(serializer.data)
    except Exception as e:
        raise e


@api_view(['POST'])
def informe_compra(request):
    data=request.data
    if 'nombre' in data:
        proveedor=data['nombre']
    else:
        proveedor=None
    inicio=data['fecini']
    fin=data['fecfin']
    try:
        if not len(data) > 0:
            raise Exception
        else:
            if not proveedor:
                queryset=Compras.objects.filter(fectra__range=(inicio,fin))
            else:
                queryset=Compras.objects.filter(fectra__range=(inicio,fin),idprovee__razonsocial=proveedor)
            serializer = ComprasSerializer(queryset,many=True)
            return Response(serializer.data)
    except Exception as e:
        raise e


@api_view(['POST'])
def informe_detcompra(request):
    data=request.data
    if 'nombre' in data:
        proveedor=data['nombre']
    else:
        proveedor=None
    inicio=data['fecini']
    fin=data['fecfin']
    try:
        if not len(data) > 0:
            raise Exception
        else:
            if not proveedor:
                queryset=Detcompra.objects.filter(idcompra__fectra__range=(inicio,fin))
            else:
                queryset=Detcompra.objects.filter(idcompra__fectra__range=(inicio,fin),idcompra__idprovee__razonsocial=proveedor)
            serializer = DetcompraInfSerializer(queryset,many=True)
            return Response(serializer.data)
    except Exception as e:
        raise e


@api_view(['POST'])
def informe_estadocuenta(request):
    data = request.data
    idcliente = data['idcliente'] if 'idcliente' in data else None
    
    try:
        if not idcliente:
            clientes = Clientes.objects.prefetch_related(
                Prefetch(
                    'factura_set',
                    queryset=Factura.objects.filter(estado='EMI', clasepago='CRE'),
                    to_attr='filtered_facturas'
                )
            )
            data = []
            for cliente in clientes:
                data.append({
                    'idcliente': cliente.idcliente,
                    'nombre': cliente.nombre,
                    'contacto': cliente.contacto,
                    'ubicacion': cliente.nomubigeo,
                    'direccion': cliente.direccion,
                    'telefono': cliente.telefono,
                    'email': cliente.email,
                    'documento': cliente.documento,
                    'facturas': EstadoCuentaSerializer(cliente.filtered_facturas, many=True).data
                })
            
        else:
            cliente = Clientes.objects.prefetch_related(
                Prefetch(
                    'factura_set',
                    queryset=Factura.objects.filter(estado='EMI', clasepago='CRE', idcliente = idcliente),
                    to_attr='filtered_facturas'
                )
            ).get(pk=idcliente)
            data = {
                'idcliente': cliente.idcliente,
                'nombre': cliente.nombre,
                'contacto': cliente.contacto,
                'ubicacion': cliente.nomubigeo,
                'direccion': cliente.direccion,
                'telefono': cliente.telefono,
                'email': cliente.email,
                'documento': cliente.documento,
                'facturas': EstadoCuentaSerializer(cliente.filtered_facturas, many=True).data
            }
        return Response(data)
            
    except Exception as e:
        raise e


#PrintGuia
class PrintGuiaView(APIView):
    def get(self, request, pk):
        guia = Guiarem.objects.get(pk=pk)
        empresa = Empresa.objects.get(idempresa=1)
        # Convertir el objeto Guia a un diccionario con __dict__
        guia_serializer = GuiaremSerializer(guia)
        guia_data = guia_serializer.data
        # Eliminar la clave innecesaria _state que viene con __dict__
        #guia_data.pop('_state', None)

        motivo_codigo = guia.motivo
        ubigeo_partida = guia.ptopt_ubig
        ubigeo_llegada = guia.ptollg_ubig
        
        motivo = GuiaMotivo.objects.filter(codigo=motivo_codigo).first()
        motivo_nombre = motivo.descrip if motivo else ""

        ubi_part = Ubigeo.objects.filter(id_ubi=ubigeo_partida).first()
        ubigeopar = f"{ubi_part.descrip_dep.strip()} - {ubi_part.descrip_prov.strip()} - {ubi_part.descrip_ubigeo.strip()}" if ubi_part else ""

        ubi_lleg = Ubigeo.objects.filter(id_ubi=ubigeo_llegada).first()
        ubigeolleg = f"{ubi_lleg.descrip_dep.strip()} - {ubi_lleg.descrip_prov.strip()} - {ubi_lleg.descrip_ubigeo.strip()}" if ubi_lleg else ""


        guia_data['motivo'] = motivo_nombre
        guia_data['tipo_trans'] = "PÚBLICO" if guia.tipo_trans == "01" else "PRIVADO"
        guia_data['ubigeopart'] = ubigeopar
        guia_data['ubigeolleg'] = ubigeolleg
        #datos empresa
        guia_data['nombre_empresa'] = empresa.razonsocial
        guia_data['ruc_empresa'] = empresa.ruc
        guia_data['direccion_empresa'] = empresa.direccion
        guia_data['telef_empresa'] = empresa.telefono
        
        
        return Response(guia_data)

@api_view(['POST'])
def creditosacobrar(request):
    try:
        queryset=Factura.objects.filter(estado='EMI', clasepago='CRE')
        serializer = CreditosCobrarSerializer(queryset, many=True)
        return Response(serializer.data)
    except Exception as e:
        raise e


@api_view(['POST'])
def listaprecios_excel(request):
    try:
        clase = request.data.get('clase', None)
        subclase = request.data.get('subclase', None)
        subgrupo = request.data.get('subgrupo', None)
        filters = {}
        if clase is not None:
            filters['idproduct__idclase'] = clase
        if subclase is not None:
            filters['idproduct__idsubcla'] = subclase
        if subgrupo is not None:
            filters['idproduct__clase3'] = subgrupo

        # Aplicamos el filtro dinámico
        queryset = Precios.objects.filter(**filters)
        # Create temporary file and workbook
        with tempfile.NamedTemporaryFile(suffix='.xlsx',dir=MEDIA_ROOT,delete=False) as temp_file:
            
            temp_path = temp_file.name
            
            workbook = xlsxwriter.Workbook(temp_path)
            worksheet = workbook.add_worksheet()
            worksheet.write_row(0, 0, ['Codigo','Cod. Barras','Nombre','Marca','Modelo','Color','U/M','Moneda','Precio'])
            for row_num, obj in enumerate(queryset, start=1):  # Empieza desde la fila 1 porque la 0 son las cabeceras
                data = [
                    obj.idproduct.codigo,       # Asegúrate de usar los nombres correctos de los campos del modelo
                    obj.idproduct.codpro,
                    obj.idproduct.nombre,
                    obj.idproduct.marca,
                    obj.idproduct.modelo,
                    obj.idproduct.color,
                    obj.unidad.unidad,
                    obj.moneda.simbolo,
                    obj.preventa,
                ]
                worksheet.write_row(row_num, 0, data)
        
            # Cerrar el workbook
            workbook.close()

        url = f'/{os.path.basename(temp_path)}'  
        # Return JSON response with download URL
        response = JsonResponse({'download_url': url})
        
        return response
    except Exception as e:
        raise e

class SaldosArticulosExcelAPIView(APIView):
    """
    POST: Recibe filtros + { idsucursal, top, opcion, scale } y devuelve
    un .xlsx con las columnas:
      Código, Nombre, Unidad, Marca, Modelo, Color, Saldo, Tipo
    """

    def post(self, request):
        data = request.data
        idsucursal = data.get('idsucursal')

        # 1) Validar sucursal
        if not idsucursal:
            return Response(
                {'error': 'Falta parámetro: idsucursal'},
                status=status.HTTP_400_BAD_REQUEST
            )
        try:
            idx = int(idsucursal)
            if idx < 1 or idx > 7:
                raise ValueError
        except (ValueError, TypeError):
            return Response(
                {'error': 'idsucursal inválido. Debe ser entre 1 y 7'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # 2) Parámetros de paginación/orden
        try:
            top = int(data.get('top', 10))
        except ValueError:
            return Response(
                {'error': "El parámetro 'top' debe ser un número."},
                status=status.HTTP_400_BAD_REQUEST
            )

        opcion = data.get('opcion', 'id')
        scale = '-' + opcion if data.get('scale') == 'DESC' else opcion

        # 3) Filtrar queryset
        try:
            qs = ArticuloFilter(data, queryset=Articulos.objects.all()).qs
        except Exception as e:
            return Response(
                {'error': f'Error en el filtrado de artículos: {e}'},
                status=status.HTTP_400_BAD_REQUEST
            )

        if not qs.exists():
            return Response(
                {'message': 'No se encontraron artículos.', 'status': 'warning'},
                status=status.HTTP_404_NOT_FOUND
            )

        qs = qs.order_by(scale)[:top]

        # 4) Preparar Excel
        with tempfile.NamedTemporaryFile(
            suffix='.xlsx',
            dir=settings.MEDIA_ROOT,
            delete=False
        ) as tmp:
            path = tmp.name

        wb = xlsxwriter.Workbook(path)
        header_fmt = wb.add_format({'bold': True, 'bg_color': '#D3D3D3'})
        ws = wb.add_worksheet('Saldos')

        # Encabezados
        headers = [
            'Código', 'Nombre', 'Unidad',
            'Marca', 'Modelo', 'Color',
            'Saldo', 'Tipo'
        ]
        ws.write_row(0, 0, headers, header_fmt)

        # Campo dinámico de saldo
        saldo_field = f"saldo{idx:05d}"

        # 5) Llenar filas con el queryset limitado
        for row_idx, art in enumerate(qs, start=1):
            codigo = getattr(art, 'codigo', '')
            nombre = getattr(art, 'nombre', '')
            unidad = art.unidad.unidad if art.unidad else ''
            marca  = getattr(art, 'marca', '')
            modelo = getattr(art, 'modelo', '')
            color  = getattr(art, 'color', '')
            saldo  = float(getattr(art, saldo_field, 0) or 0)
            tipo   = getattr(art, 'tipo', '')

            row = [
                codigo,
                nombre,
                unidad,
                marca,
                modelo,
                color,
                saldo,
                tipo
            ]
            ws.write_row(row_idx, 0, row)

        wb.close()

        download_url = f'/{os.path.basename(path)}'  

        return JsonResponse({'download_url': download_url})


@api_view(['POST'])
def creditosacobrar_excel(request):
    try:
        queryset=Factura.objects.filter(estado='EMI', clasepago='CRE')
        with tempfile.NamedTemporaryFile(suffix='.xlsx',dir=MEDIA_ROOT,delete=False) as temp_file:
            
            temp_path = temp_file.name
            
            workbook = xlsxwriter.Workbook(temp_path)
            worksheet = workbook.add_worksheet()
            worksheet.write_row(0, 0, ['Cliente','Fecha','Tipo Doc','Serie','Numero','Fecha Vcto','Dias Vencidos','Moneda','Saldo Pendiente','Producto','Cantidad','Unidad'])
            row_num = 0  # Start writing from row 2 (assuming headers are in row 1)
            for i, obj in enumerate(queryset, start=1):
                primer_detalle = obj.detfactu_set.first()
                worksheet.write_row(i, 0, [obj.apellidos,obj.fecha.strftime('%Y-%m-%d'),obj.documen, obj.serie, obj.numero,obj.fvcto.strftime('%Y-%m-%d'),(date.today() - obj.fvcto).days, obj.moneda,obj.saldo,
                primer_detalle.idproduct.nombre,primer_detalle.cantidad,primer_detalle.idproduct.unidad.unidad])
            
            workbook.close()

        url = f'/{os.path.basename(temp_path)}'  
        response = JsonResponse({'download_url': url})
        
        return response
    except Exception as e:
        raise e


@api_view(['GET'])
def Print(request,idfactu):
    try:
        factura = Factura.objects.get(pk=idfactu)

        sucursal = factura.idsucursal
        print(sucursal)
        # Obtener la información de la empresa
        
        empresa = Empresa.objects.get(idempresa=factura.idsucursal.empresa.idempresa)

        # Obtener la información del personal
        personal = Personal.objects.get(pk=factura.idvende.idpersonal)

        metodopago = TarjetaCre.objects.filter(codigo=factura.tarjeta).first()
        creditos = []
        listacreditos = DocCredito.objects.filter(idfactura=factura.idfactura).order_by('nrocuota')
        creditos = [
            {
            'cuota_fechapgo': cuota.fechapgo,
            'cuota_total': cuota.total,
            'cuota_nrocuota': cuota.nrocuota,
            }
            for cuota in listacreditos
        ]

        guias = []
        listaguias = Docrelaci.objects.filter(idfactura=factura.idfactura).order_by('numero')
        guias = [
            {
            'guia_serie': guia.serie,
            'guia_numero': guia.numero,
            }
            for guia in listaguias
        ]
        #formato fecha y hora
        hora = factura.hora.replace(tzinfo=None)
        motivo = ""
        
        
        if factura.documen == 'NCR':
            motivo = Catalogo10.objects.get(codigo=factura.motivo)
            
        fac_tipdoc = Tbl2Tipdoc.objects.filter(codigo=factura.tip_iden).values_list('nombre', flat=True).first() or ''

        datafactura = {
            'idfactura': factura.idfactura,
            'fac_personal': personal.nombre,
            'serie': factura.serie,
            'numero': factura.numero,
            'fac_referencia': factura.referencia,
            'fac_placa': factura.placa,
            'fac_empresa': empresa.razonsocial,
            'fac_nombrecom': empresa.nombrecomercial,
            'fac_refran': empresa.refran,
            'fac_direccion': sucursal.direccion,
            'fac_ruc': empresa.ruc,
            'fac_cuenta': empresa.cuenta,
            'fac_cci': empresa.cci,
            'fac_tipdoc_str': fac_tipdoc,
            'fac_tipdoc': factura.tip_iden,
            'fac_mon': factura.moneda,
            'fac_tipo_ope': factura.clasepago,
            'fac_fecha': factura.fecha,
            'fac_email': sucursal.email,
            'fac_telefono': sucursal.telefono,
            'fac_fax': sucursal.fax,
            'fac_fvcto': factura.fvcto,
            'fac_hora': hora.time(),
            'fac_total': factura.total,
            'fac_total_str': numero_a_letras_con_centavos(factura.total),
            'fac_igvt': factura.igvt,
            'fac_valorvta': factura.valorvta,
            'fac_exonerado': factura.impnogrv,
            'fac_inafecto': factura.impinafec,
            'fac_efectivo': factura.efectivo,
            'fac_tarjeta': factura.tarjeta,
            'fac_banco': factura.banco,
            'fac_tcambio': factura.tcambio,
            'fac_cuotas':creditos, 
            'fac_guias':guias, 
            'fac_ordcompra':factura.pedido, 
            'fac_dtrc_tipo': factura.dtr_cod_bien if factura.dtr_cod_bien else None,
            'fac_dtrc_total': float(factura.dtr_monto) if factura.dtr_monto else None,
            'fac_dtrc_porcentaje': float(factura.dtr_porcien) if factura.dtr_porcien else None,
            'medio_de_pago_dtrc': factura.dtr_mediopago if factura.dtr_mediopago else None,
            'retencion_porcien': factura.retporcien if factura.retporcien else None,
            'retencion_total': factura.tot_reten if factura.tot_reten else None,
            'motivo': motivo.descripcion if factura.documen == 'NCR' else None,
            'serie_relaci': factura.cserie if factura.documen == 'NCR' else None,
            'num_relaci': factura.cnumero if factura.documen == 'NCR' else None,
            'fac_metodo_pago': metodopago.nombre if metodopago else None,
            
            'cli_nombre': factura.apellidos,
            'cli_direccion': factura.direccion,
            'cli_ruc': factura.ruc,
        }

        detalles = Detfactu.objects.filter(idfactura=idfactu)
        datadetalle = [
            {
            'det_cantidad': det.cantidad,
            'det_preuni': det.preuni,
            'det_valuni': det.valorunit,
            'det_impneto': det.impneto,
            'det_impnetoct': det.impnetoct,
            'det_descripcion': art.nombre,
            'det_moneda': art.moneda,
            'det_unidad': det.unidad,
            'det_codigo': det.idproduct.codigo,
            }
            for det in detalles
            for art in Articulos.objects.filter(pk=det.idproduct.pk)
        ]
        return Response({"cabezera":datafactura,"detalle":datadetalle,"status":"success"})
    except Exception as e:
        return Response({"Error":str(e),"status":"fail"})



#NubefactEndpoint
@api_view(['GET'])
def sendNubefact(request,idfactu):
    print("Entro a este metodo 1234")
    try:
        factura = Factura.objects.get(pk=idfactu)
        tipo_comprobante = gettipodoc(factura.documen)
        tipo_moneda = gettipomoneda(factura.moneda)
        print(f"mostrando tipo moneda: {tipo_moneda}")
        tipo_doc_mod = gettipodocmod(factura.cdoc)
        # Obtener la información del personal
        personal = Personal.objects.get(pk=factura.idvende.idpersonal)
        #sucursal = Sucursal.objects.get(pk=personal.idsucursal)
        metodo_pago = TarjetaCre.objects.get(codigo=factura.tarjeta)
        dataitems = Detfactu.objects.filter(idfactura=idfactu)
        dataguias = Docrelaci.objects.filter(idfactura=idfactu)
        
        dataventas_cred = DocCredito.objects.filter(idfactura=idfactu)
        

        items = [
            {
            'unidad_de_medida':"NIU",
            'codigo':det.idproduct.codigo,
            'descripcion':det.idproduct.nombre,
            'cantidad':float(det.cantidad),
            'valor_unitario':float(det.valorunit),
            'precio_unitario':float(det.preuni),
            'descuento':float(det.totdscto) if det.totdscto else None,
            'subtotal':abs(float(det.impneto)) if det.impneto else 0 ,
            'tipo_de_igv':det.afectoigv,
            'igv':abs(float(det.igvi)) if det.igvi else 0 ,
            'total':abs(float(det.impnetoct)) if det.impnetoct else 0 ,
            'anticipo_regularizacion':det.anticipo,
            'anticipo_documento_serie':det.anticipo_serie if det.anticipo_serie else "" ,
            'anticipo_documento_numero':det.anticipo_numero if det.anticipo_numero else "" ,
            'codigo_producto_sunat':"",
            'tipo_de_isc':"",
            'isc':"",
            }
            for det in dataitems
        ]

        guias = [
            {
            'guia_tipo':gettipoguia(getfirst(guia.serie)),
            'guia_serie_numero':guia.serie+'-'+guia.numero
            }
            for guia in dataguias
        ]

        ventas_credito = [
            {
            'cuota':doc.nrocuota,
            'fecha_de_pago':str(doc.fechapgo.strftime('%d-%m-%Y')),
            'importe':float(doc.total)
            }
            for doc in dataventas_cred
        ]

        datafactura = {
        "operacion": "generar_comprobante",
        "tipo_de_comprobante": tipo_comprobante,
        "serie": factura.serie,
        "numero": factura.numero,
        "sunat_transaction": factura.tipo_ope,
        "cliente_tipo_de_documento": factura.tip_iden,
        "cliente_numero_de_documento": factura.ruc,
        "cliente_denominacion": factura.apellidos,
        "cliente_direccion": factura.direccion,
        "cliente_email": factura.idcliente.email,
        "cliente_email_1": factura.idcliente.email1,
        "cliente_email_2": factura.idcliente.email2,
        "fecha_de_emision": str(factura.fecha.strftime('%d-%m-%Y')),
        "fecha_de_vencimiento": str(factura.fvcto.strftime('%d-%m-%Y')) if factura.fvcto else None,
        "moneda": 1 if factura.moneda == "PEN" else 2,
        "tipo_de_cambio": float(factura.tcambio) if factura.tcambio else None,
        "porcentaje_de_igv": float(factura.igv),
        "descuento_global": float(factura.descuadi) if factura.descuadi else None,
        "total_descuento": float(factura.totaldscto) if factura.totaldscto else None,
        "total_anticipo": abs(float(factura.total_anticipo)) if factura.total_anticipo else None,
        "total_gravada": float(factura.valorvta) if factura.valorvta else None,
        "total_inafecta": float(factura.impinafec) if factura.impinafec else None,
        "total_exonerada": float(factura.impnogrv) if factura.impnogrv else None,
        "total_igv": float(factura.igvt) if factura.igvt else None,
        "total_gratuita": float(factura.totgratui) if factura.totgratui else None,
        "total_otros_cargos": float(factura.gastosfin) if factura.gastosfin else None,
        "total": float(factura.total) if factura.total else None,
        "percepcion_tipo": None,
        "retencion_tipo": float(factura.retporcien) if factura.retporcien and gettiporetencion(factura.retporcien) else None,
        "retencion_base_imponible": float(factura.total) if factura.total and gettiporetencion(factura.retporcien) else None,
        "total_retencion": float(factura.tot_reten) if factura.tot_reten and gettiporetencion(factura.retporcien) else None,
        "observaciones": factura.referencia,
        "documento_que_se_modifica_tipo": tipo_doc_mod,
        "documento_que_se_modifica_serie": factura.cserie,
        "documento_que_se_modifica_numero": factura.cnumero,
        "tipo_de_nota_de_credito": factura.motivo if factura.motivo and tipo_comprobante==3 else None,
        "tipo_de_nota_de_debito": factura.motivo if factura.motivo and tipo_comprobante==4 else None,
        "enviar_automaticamente_a_la_sunat": True,
        "enviar_automaticamente_al_cliente": True,
        "codigo_unico": factura.idfactura,
        "condiciones_de_pago": factura.clasepago,
        "medio_de_pago": metodo_pago.nombre,
        "placa_vehiculo": factura.placa if factura.placa else "",
        "orden_compra_servicio": factura.pedido,
        "detraccion": True if factura.dtr_monto else False,
        "detraccion_tipo": factura.dtr_cod_bien if factura.dtr_cod_bien else 0,
        "detraccion_total": float(factura.dtr_monto) if factura.dtr_monto else 0,
        "detraccion_porcentaje": float(factura.dtr_porcien) if factura.dtr_porcien else 0,
        "medio_de_pago_detraccion": factura.dtr_mediopago if factura.dtr_mediopago else 0,
        
        "formato_de_pdf": "A4",
        "generado_por_contingencia": True if getfirst(factura.serie)=="0" else False,
        'items':items,
        'guias':guias,
        'venta_al_credito':ventas_credito
        }
        
        headers = {
            'Content-Type': 'application/json',
            'Authorization': factura.idsucursal.token,  
            'X-URL-Adicional': factura.idsucursal.ruta  
        }

        print(f"Mostrando data enviada: {datafactura}")
        
        
        result = sendPOST('https://apivenin.veninmaster.com/api/generar_documento', datafactura, headers)
        
        if result.get('error'):
            resp = result.get('content')
            factura.respuesta = resp
            factura.save()
            return Response(data=result.get('content'), status=result.get('status_code', status.HTTP_400_BAD_REQUEST))
        
        factura.respuesta = result
        factura.texto = datafactura
        factura.save()

        return Response(data=result, status=status.HTTP_200_OK)
    except Exception as e:
        raise e


#anular nubefact
@api_view(['GET'])
def anularNubefact(request,idfactu):

    try:
        factura = BajaDocumento.objects.get(idfactura=idfactu)
        objfac = Factura.objects.get(idfactura=idfactu)
        personal = Personal.objects.get(pk=objfac.idvende.idpersonal)
        
        anula = {
            "operacion": "generar_anulacion",
            "tipo_de_comprobante": factura.tipodoc,
            "serie": factura.serie,
            "numero": factura.numerodoc,
            "motivo": factura.texto,
            "codigo_unico": ""
            }
            
        headers = {
                'Content-Type': 'application/json',
                'Authorization': objfac.idsucursal.token,  
                'X-URL-Adicional': objfac.idsucursal.ruta  
            }
        
        print(anula)

        result = sendPOST('http://apivenin.veninmaster.com/api/anular_documento',anula,headers)
        if result.get('error'):
            return Response(data=result.get('content'), status=result.get('status_code', status.HTTP_400_BAD_REQUEST))
        
        return Response(data=result, status=status.HTTP_200_OK)
    except Exception as e:
        raise e    


#EnviarGuiaNubefact
@api_view(['GET'])
def sendGuiaNubefact(request,idguia):
    try:
        guia = Guiarem.objects.get(pk=idguia)
        personal = Personal.objects.get(pk=guia.idvende)
        dataitems = Detguia.objects.filter(idguiar=idguia)
        docsrelaci = DocGuiaRelaci.objects.filter(idguiar=idguia)
        #dataventas_cred = DocCredito.objects.filter(idfactura=idfactu)
        print(f"Mostrando datos: {guia} - {dataitems} - {docsrelaci}")

        # Construir la consulta
        guiaitems = [
            {
            'unidad_de_medida':det.idproduct.unidad.codigo,
            'codigo':det.idproduct.codigo,
            'descripcion':det.idproduct.nombre,
            'cantidad':float(det.cantidad),
            }
            for det in dataitems
        ]

        doc_relaci = [
            {
            'tipo':doc.tipo,
            'serie':doc.serie,
            'numero':doc.numero,
            }
            for doc in docsrelaci
        ]


        dataguia = {
        	"operacion": "generar_guia",
        	"tipo_de_comprobante": 7,
        	"serie": guia.serie,
        	"numero": guia.numero,
        	"cliente_tipo_de_documento": guia.idcliente.tipodocide,
        	"cliente_numero_de_documento": guia.idcliente.documento,
        	"cliente_denominacion": guia.idcliente.nombre,
        	"cliente_direccion": guia.idcliente.direccion,
        	"cliente_email": guia.idcliente.email,
        	"cliente_email_1": "",
        	"cliente_email_2": "",
        	"fecha_de_emision": str(guia.fecha.strftime('%d-%m-%Y')),
        	"observaciones": guia.observa if guia.observa else "",
        	"motivo_de_traslado": guia.motivo,
        	"peso_bruto_total": float(guia.pesobruto),
        	"peso_bruto_unidad_de_medida": guia.unidad,
        	"numero_de_bultos": int(guia.num_bulto) if guia.num_bulto else 0,
        	"tipo_de_transporte": guia.tipo_trans,
        	"fecha_de_inicio_de_traslado": str(guia.fectras.strftime('%d-%m-%Y')),
            "fecha_de_entrega_al_transportista": str(guia.fecha_de_entrega_al_transportista.strftime('%d-%m-%Y')) if guia.fecha_de_entrega_al_transportista else "",
        	"transportista_documento_tipo": guia.idtrans.tipo_doc,
        	"transportista_documento_numero": guia.idtrans.ruc,
        	"transportista_denominacion": guia.idtrans.razonsocial,
        	"transportista_placa_numero": guia.tra_pla,
        	"conductor_documento_tipo": guia.conduct_td if guia.conduct_td != '' else None,
        	"conductor_documento_numero": guia.conduct_nr,
        	"conductor_nombre": guia.cond_nombre,
        	"conductor_apellidos": guia.cond_apellido,
        	"conductor_numero_licencia": guia.licencia,
        	"punto_de_partida_ubigeo": guia.ptopt_ubig,
        	"punto_de_partida_direccion": guia.dirptopar,
        	"punto_de_partida_codigo_establecimiento_sunat": guia.cod_est_pto_par,
        	"punto_de_llegada_ubigeo": guia.ptollg_ubig,
        	"punto_de_llegada_direccion": guia.dirllegada,
        	"punto_de_llegada_codigo_establecimiento_sunat": guia.cod_est_pto_lle,
        	"enviar_automaticamente_al_cliente": "false",
        	"destinatario_documento_tipo": guia.destinatario_tipo,
        	"destinatario_documento_numero": guia.destinatario_numero,
        	"destinatario_denominacion": guia.destinatario_denom,
        	"formato_de_pdf": "",
        	"items": guiaitems,
            "documento_relacionado": doc_relaci
        }
        headers = {
            'Content-Type': 'application/json',
            'Authorization': guia.idsucursal.token,  
            'X-URL-Adicional': guia.idsucursal.ruta  
        }
        
        guia.text = dataguia
        guia.save()
        result = sendPOST('http://apivenin.veninmaster.com/api/generar_guia',dataguia,headers)
        
        if result.get('error'):
            # Retornar el mensaje de error exacto de la API externa
            resp = result.get('content')
            guia.respuesta = resp
            guia.save()
            return Response(data=result.get('content'), status=result.get('status_code', status.HTTP_400_BAD_REQUEST))
        
        guia.respuesta = result
        
        dataconsulta  = {
        	"operacion": "consultar_guia",
        	"tipo_de_comprobante": 7,
        	"serie": guia.serie,
        	"numero": guia.numero,
        	}
        	
        result2 = sendPOST('http://apivenin.veninmaster.com/api/consultar_documento',dataconsulta,headers)
        if result2.get('error'):
            # Retornar el mensaje de error exacto de la API externa
            resp2 = result2.get('content')
            guia.respuesta = resp2
            guia.save()
            return Response(data=result2.get('content'), status=result2.get('status_code', status.HTTP_400_BAD_REQUEST))
            
        guia.enlace_qr = result2.get('cadena_para_codigo_qr')
        print(result2.get('content'))
        guia.save()
        
        # Si no hubo error, retornar el resultado normalmente
        return Response(data=result, status=status.HTTP_200_OK)
        #return Response(dataguia)
    except Exception as e:
        raise e



#test endpoint
@api_view(['GET'])
def GetTipoCambio(request,fecha):
    result = sendGET('https://api.apis.net.pe/v1/tipo-cambio-sunat?'+fecha)
    if result.get('error'):
        # Retornar el mensaje de error exacto de la API externa
        return Response(data=result.get('content'), status=result.get('status_code', status.HTTP_400_BAD_REQUEST))
    
    # Si no hubo error, retornar el resultado normalmente
    return Response(data=result, status=status.HTTP_200_OK)


@api_view(['GET'])
def getQrGuiaNubefact(request,idguia):
    try:
        guia = Guiarem.objects.get(pk=idguia)
        headers = {
            'Content-Type': 'application/json',
            'Authorization': guia.idsucursal.token,  
            'X-URL-Adicional': guia.idsucursal.ruta  
        }

        dataconsulta  = {
        	"operacion": "consultar_guia",
        	"tipo_de_comprobante": 7,
        	"serie": guia.serie,
        	"numero": guia.numero,
        	}
        	
        result2 = sendPOST('http://apivenin.veninmaster.com/api/consultar_documento',dataconsulta,headers)
        if result2.get('error'):
            # Retornar el mensaje de error exacto de la API externa
            resp2 = result2.get('content')
            guia.respuesta = resp2
            guia.save()
            return Response(data=result2.get('content'), status=result2.get('status_code', status.HTTP_400_BAD_REQUEST))
            
        guia.enlace_qr = result2.get('cadena_para_codigo_qr')
        print(result2.get('content'))
        guia.save()
    except Exception as e:
        raise e

#excel endpoints
#excel Ventas
@api_view(['POST'])
def factura_excel(request):

    data    = request.data
    cliente = data.get('nombre', None)
    inicio  = data['fecini']
    fin     = data['fecfin']

    # 1) Filtrar facturas
    qs = Factura.objects.filter(fecha__range=(inicio, fin)).exclude(
        motivo__in=['03', '04', '05' ,'08' ,'09' ,'13']
    )
    if cliente:
        qs = qs.filter(apellidos=cliente)

    # 2) Cargar métodos de pago
    formapagos = list(TarjetaCre.objects.all())

    # 3) Inicializar acumuladores
    tot_valorvta_soles    = 0
    tot_impinafec_soles   = 0
    tot_impnogrv_soles    = 0
    tot_igv_soles         = 0
    tot_total_soles       = 0

    tot_valorvta_usd      = 0
    tot_impinafec_usd     = 0
    tot_impnogrv_usd      = 0
    tot_igv_usd           = 0
    tot_total_usd         = 0

    # 3b) Inicializar totales por forma de pago y moneda
    tot_por_pago = {
        fp.codigo: {'PEN': 0, 'USD': 0}
        for fp in formapagos
    }

    # 4) Crear fichero temporal “suelto” y cerrarlo
    tmp = tempfile.NamedTemporaryFile(
        suffix='.xlsx',
        dir=MEDIA_ROOT,
        delete=False
    )
    tmp_path = tmp.name
    tmp.close()

    # 5) Generar el Excel
    wb = xlsxwriter.Workbook(tmp_path)
    ws = wb.add_worksheet()

    # 5.1) Encabezados
    headers = [
        'Fecha','Tipo Doc','Serie','Número','Razón Social',
        'Estado','Mon','Tipo de cambio',
        'Gravado','Inafecto','No gravado','IGV','Total',
    ] + [
        (fp.nombre[:20] + '…') if len(fp.nombre) > 10 else fp.nombre
        for fp in formapagos
    ]
    ws.write_row(0, 0, headers)

    # 5.2) Filas de datos
    for row_idx, fac in enumerate(qs, start=1):
            # --- valores base ---
            if fac.estado == 'ANU':
                valorvta = impina = impnog = igv = total = 0
            else:
                # --- 1) Valores base normales ---
                valorvta = fac.valorvta
                impina   = fac.impinafec
                impnog   = fac.impnogrv
                igv      = fac.igvt
                total    = fac.total

                # --- 2) Si es NCR, invertir signo ---
                if fac.documen == 'NCR':
                    valorvta = -valorvta
                    impina   = -impina
                    impnog   = -impnog
                    igv      = -igv
                    total    = -total

            # --- 3) Sumar a totales generales según moneda ---
            if fac.moneda == 'PEN':
                tot_valorvta_soles  += valorvta
                tot_impinafec_soles += impina
                tot_impnogrv_soles  += impnog
                tot_igv_soles       += igv
                tot_total_soles     += total
            else:
                tot_valorvta_usd    += valorvta
                tot_impinafec_usd   += impina
                tot_impnogrv_usd    += impnog
                tot_igv_usd         += igv
                tot_total_usd       += total

            # --- totales por forma de pago ---
            if fac.tarjeta:
                amt = fac.efectivo if fac.tarjeta == '10' else fac.tarjetachq

                if fac.estado == 'ANU':
                    amt = 0

                if fac.documen == 'NCR':
                    amt = -amt
                tot_por_pago[fac.tarjeta][fac.moneda] += amt

            # --- montar la fila completa ---
            pagos_row = []
            for fp in formapagos:
                if fp.codigo == fac.tarjeta:
                    pagos_row.append(
                        fac.efectivo if fp.codigo == '10' else fac.tarjetachq
                    )
                else:
                    pagos_row.append(0)
            
            row = [
                fac.fecha.strftime('%Y-%m-%d'),
                fac.documen,
                fac.serie,
                fac.numero,
                fac.apellidos,
                fac.estado,
                fac.moneda,
                fac.tcambio,
                valorvta,
                impina,
                impnog,
                igv,
                total,
            ] + pagos_row

            ws.write_row(row_idx, 0, row)

    # 6) Fila de totales (general y por moneda y pagos)
    last = qs.count() + 2
    fmt  = wb.add_format({'align': 'right', 'bold': True})

    # 6.1) TOTAL SOLES
    row_soles = [''] * 8 + [
        tot_valorvta_soles,
        tot_impinafec_soles,
        tot_impnogrv_soles,
        tot_igv_soles,
        tot_total_soles,
    ]
    row_soles += [tot_por_pago[fp.codigo]['PEN'] for fp in formapagos]
    ws.write_row(last + 1, 0, ['TOTAL SOLES'] + row_soles[1:], fmt)

    # 6.2) TOTAL DÓLARES
    row_usd = [''] * 8 + [
        tot_valorvta_usd,
        tot_impinafec_usd,
        tot_impnogrv_usd,
        tot_igv_usd,
        tot_total_usd,
    ]
    row_usd += [tot_por_pago[fp.codigo]['USD'] for fp in formapagos]
    ws.write_row(last + 2, 0, ['TOTAL DÓLARES'] + row_usd[1:], fmt)

    wb.close()

    url = f'/{os.path.basename(tmp_path)}'  
    # Return JSON response with download URL
    response = JsonResponse({'download_url': url})
    
    return response
            

@api_view(['POST'])
def detfactu_excel(request):
    data = request.data
    cliente = data.get('nombre', None)
    inicio = data['fecini']
    fin = data['fecfin']
    try:
        if not len(data) > 0:
            raise Exception
        else:
            qs = Detfactu.objects.filter(idfactura__fecha__range=(inicio, fin)).exclude(
                idfactura__motivo__in=['03', '04', '05', '08', '09', '13']
            )
            if cliente:
                qs = qs.filter(idfactura__apellidos=cliente)
            
            total_soles = 0
            total_usd = 0
            
            with tempfile.NamedTemporaryFile(suffix='.xlsx', dir=MEDIA_ROOT, delete=False) as temp_file:
                temp_path = temp_file.name
                wb = xlsxwriter.Workbook(temp_path)
                ws = wb.add_worksheet()
                
                # Headers con la columna Referencia agregada
                headers = [
                    'Fecha', 'Tipo Doc', 'Serie', 'Numero', 'Estado',
                    'Código', 'Producto', 'Unidad', 'Cantidad', 'Precio',
                    'Moneda', 'Total', 'Referencia'
                ]
                ws.write_row(0, 0, headers)
                
                for idx, obj in enumerate(qs, start=1):
                    factura = obj.idfactura
                    imp_net = obj.impnetoct
                    
                    if factura.documen == 'NCR':
                        imp_net = -imp_net
                    if factura.estado == 'ANU':
                        imp_net = 0
                    
                    if factura.moneda == 'PEN':
                        total_soles += imp_net
                    else:
                        total_usd += imp_net
                    
                    # Código del artículo
                    codigo = obj.idproduct.codigo
                    # Referencia de la factura
                    referencia = factura.referencia if factura.referencia else ''
                    
                    row = [
                        factura.fecha.strftime('%Y-%m-%d'),
                        factura.documen,
                        factura.serie,
                        factura.numero,
                        factura.estado,
                        codigo,
                        obj.idproduct.nombre,
                        obj.unidad,
                        obj.cantidad,
                        obj.preuni,
                        factura.moneda,
                        imp_net,
                        referencia,
                    ]
                    ws.write_row(idx, 0, row)
                
                fmt_bold = wb.add_format({'bold': True})
                fila_soles = qs.count() + 2
                ws.write(fila_soles, 0, 'TOTAL SOLES', fmt_bold)
                ws.write(fila_soles, 11, total_soles, fmt_bold)
                
                fila_usd = fila_soles + 1
                ws.write(fila_usd, 0, 'TOTAL DÓLARES', fmt_bold)
                ws.write(fila_usd, 11, total_usd, fmt_bold)
                
                wb.close()
            
            url = f'/{os.path.basename(temp_path)}'
            response = JsonResponse({'download_url': url})
            return response
            
    except Exception as e:
        raise e


@api_view(['POST'])
def compra_excel(request):

    data=request.data
    proveedor=data.get('nombre', None)
    inicio=data['fecini']
    fin=data['fecfin']

    try:
        if not len(data) > 0:
            raise Exception
        else:

            queryset=Compras.objects.filter(fectra__range=(inicio,fin))
            if proveedor:
                queryset=Compras.objects.filter(fectra__range=(inicio,fin),idprovee__razonsocial=proveedor)

            # Create temporary file and workbook
            with tempfile.NamedTemporaryFile(suffix='.xlsx',dir=MEDIA_ROOT,delete=False) as temp_file:
                
                temp_path = temp_file.name
                
                workbook = xlsxwriter.Workbook(temp_path)
                worksheet = workbook.add_worksheet()
                worksheet.write_row(0, 0, ['Fecha','Tipo Doc','Serie','Numero','Estado','Moneda','Base Imponible','IGV','Total','Tipo cambio','Total Soles'])
                row_num = 0  # Start writing from row 2 (assuming headers are in row 1)
                for i, obj in enumerate(queryset, start=1):
                    fecha = obj.fecemi.strftime('%Y-%m-%d')
                    worksheet.write_row(i, 0, [fecha, obj.documento, obj.serie,obj.numero, obj.estado,obj.moneda,obj.valorcom,obj.igv,obj.total,obj.tcambio,(obj.total * obj.tcambio) if obj.total else 0])
                
                workbook.close()

            url = f'/{os.path.basename(temp_path)}'  
            # Return JSON response with download URL
            response = JsonResponse({'download_url': url})
            
            return response
            
    except Exception as e:
        raise e
    

@api_view(['POST'])
def detcompra_excel(request):

    data=request.data
    proveedor=data.get('nombre', None)
    inicio=data['fecini']
    fin=data['fecfin']

    try:
        if not len(data) > 0:
            raise Exception
        else:
            queryset=Detcompra.objects.filter(idcompra__fectra__range=(inicio,fin))
            if proveedor:
                queryset=Detcompra.objects.filter(idcompra__fectra__range=(inicio,fin),idcompra__idprovee__razonsocial=proveedor)
            

            # Create temporary file and workbook
            with tempfile.NamedTemporaryFile(suffix='.xlsx',dir=MEDIA_ROOT,delete=False) as temp_file:
                
                temp_path = temp_file.name
                
                workbook = xlsxwriter.Workbook(temp_path)
                worksheet = workbook.add_worksheet()
                worksheet.write_row(0, 0, ['Fecha','Tipo Doc','Serie','Numero','Estado','Producto','Unidad','Cantidad','Precio','Moneda','Total'])
                row_num = 0  # Start writing from row 2 (assuming headers are in row 1)
                for i, obj in enumerate(queryset, start=1):
                    fecha = obj.idcompra.fecemi.strftime('%Y-%m-%d')
                    worksheet.write_row(i, 0, [fecha, obj.idcompra.documento, obj.idcompra.serie,obj.idcompra.numero,obj.idcompra.estado
                                               ,obj.idproduct.nombre,obj.idcompra.motivo,obj.cantidad,obj.precio,obj.idproduct.moneda,obj.subtotal1])
                
                workbook.close()

            url = f'/{os.path.basename(temp_path)}'  
            # Return JSON response with download URL
            response = JsonResponse({'download_url': url})
            
            return response
            
    except Exception as e:
        raise e
        
        
def eliminar_excel(request,filename):
    # Calcula el momento en el que se debe eliminar el archivo
    try:
        file_path = os.path.join(MEDIA_ROOT, filename)
        os.remove(file_path)
        print(f'Archivo "{file_path}" eliminado después de ser descargado.')
    except Exception as e:
        print(f'Error al eliminar el archivo: {e}')
    return JsonResponse({'mensaje': 'Archivo eliminado con éxito'})


@api_view(['GET'])
def download_excel_view(request, filename):
    try:
        file_path = os.path.join(MEDIA_ROOT, filename)

        print(f"Buscando archivo en: {file_path}")  # ← AGREGAR ESTO
        print(f"¿Existe?: {os.path.exists(file_path)}")  # ← Y ESTO

        if os.path.exists(file_path):
            with open(file_path, 'rb') as f:
                response = HttpResponse(f.read(), content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
                response['Content-Disposition'] = f'attachment; filename={filename}'
                return response
        
        else:
            raise FileNotFoundError(f'File not found: {filename}')
    except Exception as e:
        print(f'Error downloading file: {e}')
        return HttpResponseServerError()


#Models' Endpoints
#Unidad
class UnidadesListView(generics.ListCreateAPIView):
    queryset = Unidades.objects.all()
    serializer_class = UnidadesSerializer
    name = "Unidades List View"

    def post(self, request, format=None):
        serializer = UnidadesSerializerP(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({"message":"Unidad creada exitosamente.",
                             "data":serializer.data,
                             "status":"success"}, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class UnidadesDetails(APIView):

    def get_object(self, pk):
        try:
            return Unidades.objects.get(pk=pk)
        except Unidades.DoesNotExist:
            raise Http404
    def get(self, request, pk, format=None):
        query = self.get_object(pk)
        serializer = UnidadesSerializer(query)
        return Response(serializer.data)
    def put(self, request, pk, format=None):
        query = self.get_object(pk)
        serializer = UnidadesSerializer(query, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({"message":"Datos actualizados exitosamente.",
                             "data":serializer.data,
                             "status":"success"})
        else:
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    def delete(self, request, pk, format=None):
        query = self.get_object(pk)
        query.delete()
        return Response({"message":"Elemento eliminado exitosamente.",
                        "status":"success"},status=status.HTTP_200_OK) 

#Articulos

class ArticulosLV(APIView):
    def get(self, request, format=None):
        queryset = Articulos.objects.all()
        serializer = ArticulosSerializer(queryset, many=True)
        return Response(serializer.data)

    def post(self, request, format=None):
        serializer = ArticulosSerializerP(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({"message":"success",
                             "data":serializer.data}, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class ArticulosDetails(APIView):

    def get_object(self, opt, pk):
        try:
            if not opt:
                return Articulos.objects.get(pk=pk)
            else:
                dictquery = {opt+'__icontains':pk}
                return Articulos.objects.filter(**dictquery)
        except Articulos.DoesNotExist:
            raise Http404
        
    def get(self, request,option=None, pk=None, format=None):
        query = self.get_object(option,pk)
        serializer = ArticulosSerializer(query,many=True if option else False)
        return Response(serializer.data)
    def put(self, request, pk, format=None):
        query = self.get_object(None,pk)
        serializer = ArticulosSerializerP(query, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({"message":"Datos actualizados exitosamente.",
                             "data":serializer.data,
                             "status":"success"})
        else:
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    def delete(self, request, pk, format=None):
        query = self.get_object(None,pk)
        try:
            query.delete()
            res = Response({"message":"Elemento eliminado exitosamente.",
                            "status":"success"},status=status.HTTP_200_OK) 
        except ProtectedError:
            res = Response({'message': 'No se puede eliminar este artículo porque está referenciado por otros registros.',
                            "status":"error"}, status=status.HTTP_400_BAD_REQUEST)
        return res
#Ajuste
class AjusteView(generics.ListCreateAPIView):
    queryset = Ajuste.objects.all()
    serializer_class = AjusteSerializerP
    name = "Articulos List View"

class AjusteDetails(APIView):

    def get_object(self, pk):
        try:
            return Ajuste.objects.get(pk=pk)
        except Ajuste.DoesNotExist:
            raise Http404
    def get(self, request, pk, format=None):
        query = self.get_object(pk)
        serializer = AjusteSerializer(query)
        return Response(serializer.data)
    def put(self, request, pk, format=None):
        query = self.get_object(pk)
        estado_anterior = query.estado
        serializer = AjusteSerializerP(query, data=request.data)
        if serializer.is_valid():
            serializer.save()
            #Comentado por uso de trigger en Ajuste que engloba anulacion y cambio de tipo de operacion sunat
            #ajuste_actualizado = serializer.save()
            #revertir_ajuste_si_corresponde(ajuste_actualizado, estado_anterior)
            return Response({"message":"Datos actualizados exitosamente.",
                             "data":serializer.data,
                             "status":"success"})
        else:
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    def patch(self, request, pk, format=None):
        query = self.get_object(pk)
        serializer = AjusteSerializerP(query, data=request.data, partial=True)  # Actualización parcial
        if serializer.is_valid():
            serializer.save()
            return Response({
                "message": "Datos actualizados exitosamente.",
                "data": serializer.data,
                "status": "success"
            })
        else:
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    def delete(self, request, pk, format=None):
        query = self.get_object(pk)
        query.delete()
        return Response({"message":"Elemento eliminado exitosamente.",
                        "status":"success"},status=status.HTTP_200_OK) 

#Detajuste
class DetajusteView(generics.ListCreateAPIView):
    queryset = Detajuste.objects.all()
    serializer_class = DetajusteSerializerP
    name = "Articulos List View"
    
    

class DetajusteDetails(APIView):

    def get_object(self, pk):
        try:
            return Detajuste.objects.get(pk=pk)
        except Detajuste.DoesNotExist:
            raise Http404
    def get(self, request, pk, format=None):
        query = self.get_object(pk)
        serializer = DetajusteSerializer(query)
        return Response(serializer.data)
    def put(self, request, pk, format=None):
        query = self.get_object(pk)
        serializer = DetajusteSerializer(query, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({"message":"Datos actualizados exitosamente.",
                             "data":serializer.data,
                             "status":"success"})
        else:
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    def delete(self, request, pk, format=None):
        query = self.get_object(pk)
        query.delete()
        return Response({"message":"Elemento eliminado exitosamente.",
                        "status":"success"},status=status.HTTP_200_OK) 


#factura
class FacturaView(generics.ListCreateAPIView):
    queryset = Factura.objects.all()
    serializer_class = FacturaSerializerP
    name = "Factura List View"

        
class FacturaDetails(APIView):
    
    def get_object(self, opt, pk):
        try:
            if not opt:
                # Retorna una sola instancia
                return Factura.objects.get(pk=pk)
            else:
                if opt != 'like':
                    dictquery = {opt:pk}
                    # Retorna un QuerySet (lista)
                    return Factura.objects.filter(**dictquery)
                else:
                    # Retorna un QuerySet (lista)
                    return Factura.objects.filter(fecha__icontains=pk)
        except Factura.DoesNotExist:
            raise Http404
    
    # CAMBIO 1: 'pk' primero (porque siempre viene), 'option=None' después
    def get(self, request, pk, option=None, format=None):
        query = self.get_object(option, pk)
        
        # CAMBIO 2: Si no hay option, es una sola factura, many=False. 
        # Si hay option, es una búsqueda (filtro), many=True.
        if option is None:
            serializer = FacturaSerializer(query, many=False)
        else:
            serializer = FacturaSerializer(query, many=True)
            
        return Response(serializer.data)

    def put(self, request, pk, format=None):
        query = self.get_object(None, pk)
        estado_anterior = query.estado  
        serializer = FacturaSerializerP(query, data=request.data)
        if serializer.is_valid():
            factura_actualizada = serializer.save()

            # Lógica tipo trigger (llamada después de guardar)
            print("Actualizando kardex")
            anular_factura_si_corresponde(factura_actualizada, estado_anterior)

            return Response({
                "message": "Datos actualizados exitosamente.",
                "data": serializer.data,
                "status": "success"
            })
        else:
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, pk, format=None):
        query = self.get_object(None, pk)
        query.delete()
        return Response(
            {"message":"Elemento eliminado exitosamente.",
            "status":"success"},status=status.HTTP_200_OK)
        
#Detfactu
class DetfactuemView(generics.ListCreateAPIView):
    queryset = Detfactu.objects.all()
    serializer_class = DetfactuSerializer
    name = "Factura List View"
    def get(self, request, format=None):
        queryset = Detfactu.objects.all()
        serializer = DetfactuSerializer(queryset, many=True)
        return Response(serializer.data)

    def post(self, request, format=None):
        serializer = DetfactuSerializerP(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({"message":"success",
                             "data":serializer.data}, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class DetfactuDetails(APIView):

    def get_object(self,opt, pk):
        try:
            if not opt:
                return Detfactu.objects.get(pk=pk)
            else:
                if opt != 'like':
                    dictquery = {opt:pk}
                    return Detfactu.objects.filter(**dictquery)
                else:
                    return Detfactu.objects.filter(nombre__icontains=pk)
        except Detfactu.DoesNotExist:
            raise Http404
        
    def get(self, request, option, pk, format=None):
        query = self.get_object(option, pk)
        serializer = DetfactuSerializer(query, many=True)
        return Response(serializer.data)
    def put(self, request, pk, format=None):
        query = self.get_object(None,pk)
        serializer = DetfactuSerializer(query, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({"message":"Datos actualizados exitosamente.",
                            "data":serializer.data,
                            "status":"success"})
        else:
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    def delete(self, request, pk, format=None):
        query = self.get_object(None,pk)
        query.delete()
        return Response({
            "message":"Elemento eliminado exitosamente.",
            "status":"success"},status=status.HTTP_200_OK) 

### Vista Atomica para evitar crear facturas sin detalle factura o detalles sin factura, se puede usar esta vista para crear ambos a la vez y evitar errores de integridad referencial.
class CrearFacturaCompleta(APIView):
    @transaction.atomic
    def post(self, request, format=None):
        detalles_data = request.data.pop('detalles', [])

        # 1. Validar y crear cabecera (asigna numero)
        serializer = FacturaSerializerP(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        factura = serializer.save()

        # 2. Validar y crear detalles — si falla, rollback de todo (incluyendo el numero)
        for det in detalles_data:
            det['idfactura'] = factura.idfactura
            det_serializer = DetfactuSerializerP(data=det)
            if not det_serializer.is_valid():
                raise Exception(f"Detalle inválido: {det_serializer.errors}")
            det_serializer.save()

        return Response({
            "message": "success",
            "idfactura": factura.idfactura,
            "numero": factura.numero
        }, status=status.HTTP_201_CREATED)



#bajadocumento
class BajaDocumentoView(generics.ListCreateAPIView):
    queryset = BajaDocumento.objects.all()
    serializer_class = BajaDocumentoSerializer
    name = "BajaDocumento List View"
        
class BajaDocumentoDetails(APIView):
    
    def get_object(self,opt, pk):
        try:
            if not opt:
                return BajaDocumento.objects.get(pk=pk)
            else:
                if opt != 'like':
                    dictquery = {opt:pk}
                    return BajaDocumento.objects.filter(**dictquery)
                else:
                    return BajaDocumento.objects.filter(fecha__icontains=pk)
        except BajaDocumento.DoesNotExist:
            raise Http404
    
    def get(self, request, option, pk, format=None):
        query = self.get_object(option,pk)
        serializer = BajaDocumentoSerializer(query, many=True)
        return Response(serializer.data)
    def put(self, request, pk, format=None):
        query = self.get_object(None,pk)
        serializer = BajaDocumentoSerializer(query, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({"message":"Datos actualizados exitosamente.",
                             "data":serializer.data,
                             "status":"success"})
        else:
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    def delete(self, request, pk, format=None):
        query = self.get_object(None,pk)
        query.delete()
        return Response({"message":"Elemento eliminado exitosamente.",
                        "status":"success"},status=status.HTTP_200_OK) 

#Guiarem
class GuiaremView(generics.ListCreateAPIView):
    queryset = Guiarem.objects.all()
    serializer_class = GuiaremSerializerP
    name = "Factura List View"
        
class GuiaremDetails(APIView):

    def get_object(self, pk):
        try:
            return Guiarem.objects.get(pk=pk)
        except Guiarem.DoesNotExist:
            raise Http404
        
    def get(self, request, pk, format=None):
        query = self.get_object(pk)
        serializer = GuiaremSerializer(query)
        return Response(serializer.data)
    def put(self, request, pk, format=None):
        # 1. Obtenemos la instancia y guardamos su estado anterior
        guia = self.get_object(pk)
        estado_anterior = guia.estado

        # 2. Serializamos y guardamos los cambios
        serializer = GuiaremSerializerP(guia, data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        guia_actualizada = serializer.save()  # aquí se actualiza guia.estado

        # 3. Procesamos el cambio de estado para ajustar stock
        procesar_cambio_estado_guia(guia_actualizada, estado_anterior)

        # 4. Respondemos
        return Response({
            "message": "Datos actualizados exitosamente.",
            "data": serializer.data,
            "status": "success"
        }, status=status.HTTP_200_OK)
    
    def delete(self, request, pk, format=None):
        query = self.get_object(pk)
        query.delete()
        return Response({"message":"Elemento eliminado exitosamente.",
                        "status":"success"},status=status.HTTP_200_OK) 

#Detguia
class DetguiaView(generics.ListCreateAPIView):
    queryset = Detguia.objects.all()
    serializer_class = DetguiaSerializerP
    name = "Factura List View"
        
class DetguiaDetails(APIView):

    def get_object(self, pk):
        try:
            return Detguia.objects.get(pk=pk)
        except Detguia.DoesNotExist:
            raise Http404
        
    def get(self, request, pk, format=None):
        query = self.get_object(pk)
        serializer = DetguiaSerializer(query)
        return Response(serializer.data)
    def put(self, request, pk, format=None):
        query = self.get_object(pk)
        serializer = DetguiaSerializerP(query, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({"message":"Datos actualizados exitosamente.",
                             "data":serializer.data,
                             "status":"success"})
        else:
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    def delete(self, request, pk, format=None):
        detalle = self.get_object(pk)
        guia = detalle.idguiar

        # Ejecutamos en transacción para mantener consistencia
        with transaction.atomic():
            actualizar_stock_producto(
                producto=detalle.idproduct,
                sucursal_origen_id=guia.idsucursal.idsucursal,
                sucursal_destino_id=guia.idsucursal_destino.idsucursal if guia.idsucursal_destino else None,
                cantidad=detalle.cantidad,
                motivo=guia.motivo,
                operacion_tipo='delete'
            )
            detalle.delete()
        return Response({"message":"Elemento eliminado exitosamente.",
                        "status":"success"},status=status.HTTP_200_OK) 

#Clientes
class ClientesView(generics.ListCreateAPIView):
    queryset = Clientes.objects.all()
    serializer_class = ClientesSerializer
    name = "Factura List View"
        
class ClientesDetails(APIView):

    def get_object(self,opt, pk):
        try:
            if not opt:
                return Clientes.objects.get(pk=pk)
            else:
                if opt != 'like':
                    dictquery = {opt:pk}
                    return Clientes.objects.filter(**dictquery)
                else:
                    return Clientes.objects.filter(Q(nombre__icontains=pk) | Q(documento__icontains=pk))
        except Clientes.DoesNotExist:
            raise Http404
        
    def get(self, request,option=None, pk=None, format=None):
        query = self.get_object(option, pk)
        serializer = ClientesReadSerializer(query, many=True if option else False)  
        return Response(serializer.data)
    def put(self, request, pk, format=None):
        query = self.get_object(None,pk)
        serializer = ClientesSerializer(query, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({"message":"Datos actualizados exitosamente.",
                             "data":serializer.data,
                             "status":"success"})
        else:
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    def delete(self, request, pk, format=None):
        query = self.get_object(None,pk)
        query.delete()
        return Response({"message":"Elemento eliminado exitosamente.",
                        "status":"success"},status=status.HTTP_200_OK) 

#Docrelaci
class DocrelaciView(generics.ListCreateAPIView):
    queryset = Docrelaci.objects.all()
    serializer_class = DocrelaciSerializerP
    name = "Factura List View"
        
class DocrelaciDetails(APIView):

    def get_object(self, pk):
        try:
            return Docrelaci.objects.get(pk=pk)
        except Docrelaci.DoesNotExist:
            raise Http404
        
    def get(self, request, pk, format=None):
        query = self.get_object(pk)
        serializer = DocrelaciSerializer(query)
        return Response(serializer.data)
    def put(self, request, pk, format=None):
        query = self.get_object(pk)
        serializer = DocrelaciSerializer(query, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({"message":"Datos actualizados exitosamente.",
                             "data":serializer.data,
                             "status":"success"})
        else:
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    def delete(self, request, pk, format=None):
        query = self.get_object(pk)
        query.delete()
        return Response({"message":"Elemento eliminado exitosamente.",
                        "status":"success"},status=status.HTTP_200_OK) 

#DocCredito
class DocCreditoView(generics.ListCreateAPIView):
    queryset = DocCredito.objects.all()
    serializer_class = DocCreditoSerializerP
    name = "Factura List View"
        
class DocCreditoDetails(APIView):

    def get_object(self, pk):
        try:
            return DocCredito.objects.get(pk=pk)
        except DocCredito.DoesNotExist:
            raise Http404
        
    def get(self, request, pk, format=None):
        query = self.get_object(pk)
        serializer = DocCreditoSerializer(query)
        return Response(serializer.data)
    def put(self, request, pk, format=None):
        query = self.get_object(pk)
        serializer = DocCreditoSerializerP(query, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({"message":"Datos actualizados exitosamente.",
                             "data":serializer.data,
                             "status":"success"})
        else:
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    def delete(self, request, pk, format=None):
        query = self.get_object(pk)
        query.delete()
        return Response({"message":"Elemento eliminado exitosamente.",
                        "status":"success"},status=status.HTTP_200_OK) 

#Precios
class PreciosView(APIView):
    def get(self, request, format=None):
        queryset = Precios.objects.all()
        serializer = PreciosSerializer(queryset, many=True, context={'request': request})
        return Response(serializer.data)

    def post(self, request, format=None):
        serializer = PreciosSerializerP(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
class PreciosDetails(APIView):

    def get_object(self, opt, pk):
        try:
            if not opt:
                return Precios.objects.get(pk=pk)
            else:
                dictquery = {opt:pk}
                return Precios.objects.filter(**dictquery)
        except Precios.DoesNotExist:
            raise Http404
        
    def get(self, request, pk, option, format=None):
        query = self.get_object(option,pk)
        serializer = PreciosSerializer(query,many=True)
        return Response(serializer.data)
    def put(self, request, pk, format=None):
        query = self.get_object(None,pk)
        serializer = PreciosSerializer(query, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({"message":"Datos actualizados exitosamente.",
                             "data":serializer.data,
                             "status":"success"})
        else:
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    def delete(self, request, pk, format=None):
        query = self.get_object(None,pk)
        query.delete()
        return Response({"message":"Elemento eliminado exitosamente.",
                        "status":"success"},status=status.HTTP_200_OK) 
                        
#nuevo             
class PreciosByBarcodeView(APIView):
    
    def get(self, request, codbar, format=None):
        try:
            # Ajusta el campo 'codigo_barras' según tu modelo
            query = Precios.objects.get(codbar=codbar)
            serializer = PreciosSerializer(query)
            return Response(serializer.data, status=status.HTTP_200_OK)
        except Precios.DoesNotExist:
            return Response(
                {"message": "No se encontró el producto con el código de barras proporcionado."},
                status=status.HTTP_404_NOT_FOUND
            )


#Clases
class LineasView(generics.ListCreateAPIView):
    queryset = Lineas.objects.all()
    serializer_class = LineasSerializer
    name = "Factura List View"
    def post(self, request, format=None):
        serializer = LineasSerializerP(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({"message":"Clase creada exitosamente.",
                             "data":serializer.data,
                             "status":"success"}, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
        
class LineasDetails(APIView):

    def get_object(self,opt, pk):
        try:
            if not opt:
                return Lineas.objects.get(pk=pk)
            else:
                if opt != 'like':
                    dictquery = {opt:pk}
                    return Lineas.objects.filter(**dictquery)
                else:
                    return Lineas.objects.filter(nombre__icontains=pk)
        except Lineas.DoesNotExist:
            raise Http404
        
    def get(self, request, option=None,  pk=1, format=None):
        query = self.get_object(option,pk)
        serializer = LineasSerializer(query,many=True)
        return Response(serializer.data)
    def put(self, request, pk, format=None):
        query = self.get_object(None,pk)
        serializer = LineasSerializer(query, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({"message":"Datos actualizados exitosamente.",
                             "data":serializer.data,
                             "status":"success"})
        else:
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    def delete(self, request, pk, format=None):
        query = self.get_object(None,pk)
        query.delete()
        return Response({"message":"Elemento eliminado exitosamente.",
                        "status":"success"},status=status.HTTP_200_OK) 

#Subclase
class SubclaseView(generics.ListCreateAPIView):
    queryset = Subclase.objects.all()
    serializer_class = SubclaseSerializer
    name = "Subclase List View"
    def post(self, request, format=None):
        serializer = SubclaseSerializerP(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({"message":"Subclase creada exitosamente.",
                             "data":serializer.data,
                             "status":"success"}, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
        
class SubclaseDetails(APIView):

    def get_object(self, opt, pk):
        try:
            if not opt:
                return Subclase.objects.get(pk=pk)
            else:
                if opt != 'like':
                    dictquery = {opt:pk}
                    return Subclase.objects.filter(**dictquery)
                else:
                    return Subclase.objects.filter(nombre__icontains=pk)
        except Subclase.DoesNotExist:
            raise Http404
        
    def get(self, request, option, pk, format=None):
        query = self.get_object(option,pk)
        serializer = SubclaseSerializer(query,many=True)
        return Response(serializer.data)
    def put(self, request, pk, format=None):
        query = self.get_object(None,pk)
        serializer = SubclaseSerializer(query, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({"message":"Datos actualizados exitosamente.",
                             "data":serializer.data,
                             "status":"success"})
        else:
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    def delete(self, request, pk, format=None):
        query = self.get_object(None,pk)
        query.delete()
        return Response({"message":"Elemento eliminado exitosamente.",
                        "status":"success"},status=status.HTTP_200_OK) 

#Ssgrupo
class SsgrupoView(generics.ListCreateAPIView):
    queryset = Ssgrupo.objects.all()
    serializer_class = SsgrupoSerializer
    name = "Factura List View"

    def post(self, request, format=None):
        serializer = SsgrupoSerializerP(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({"message":"Subgrupo creado exitosamente.",
                             "data":serializer.data,
                             "status":"success"}, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
class SsgrupoDetails(APIView):

    def get_object(self, opt, pk):
        try:
            if not opt:
                return Ssgrupo.objects.get(pk=pk)
            else:
                if opt != 'like':
                    dictquery = {opt:pk}
                    return Ssgrupo.objects.filter(**dictquery)
                else:
                    return Ssgrupo.objects.filter(nombre__icontains=pk)
        except Ssgrupo.DoesNotExist:
                raise Http404
        
    def get(self, request, option, pk, format=None):
        query = self.get_object(option,pk)
        serializer = SsgrupoSerializer(query,many=True)
        return Response(serializer.data)
    def put(self, request, pk, format=None):
        query = self.get_object(None,pk)
        serializer = SsgrupoSerializerP(query, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({"message":"Datos actualizados exitosamente.",
                             "data":serializer.data,
                             "status":"success"})
        else:
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    def delete(self, request, option, pk, format=None):
        query = self.get_object(None,pk)
        
        try:
            query.delete()
            return Response({"message":"Elemento eliminado exitosamente.","status":"success"},status=status.HTTP_200_OK) 
        except ProtectedError as e:
            return Response({"message":"No se puede eliminar, relacion existente","status":"error"})
        except Exception as e:
            return Response({"message":str(e),"status":"error"},status=status.HTTP_400_BAD_REQUEST)
        
        
        

#Compras
class ComprasView(generics.ListCreateAPIView):
    queryset = Compras.objects.all()
    serializer_class = ComprasSerializerP
    name = "Factura List View"
        
class ComprasDetails(APIView):

    def get_object(self, pk):
        try:
            return Compras.objects.select_related('idprovee').prefetch_related(
                    'detalles',         
                    'docs_detalles'        
                ).get(pk=pk)
        except Compras.DoesNotExist:
            raise Http404
        
    def get(self, request, pk, format=None):
        query = self.get_object(pk)
        serializer = ComprasDetailSerializer(query)
        return Response(serializer.data)
    def put(self, request, pk, format=None):
        query = self.get_object(pk)
        serializer = ComprasSerializerP(query, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({"message":"Datos actualizados exitosamente.",
                             "data":serializer.data,
                             "status":"success"})
        else:
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    def patch(self, request, pk, format=None):
        query = self.get_object(pk)
        serializer = ComprasSerializerP(query, data=request.data, partial=True)  # Actualización parcial
        if serializer.is_valid():
            serializer.save()
            return Response({
                "message": "Datos actualizados exitosamente.",
                "data": serializer.data,
                "status": "success"
            })
        else:
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
    def delete(self, request, pk, format=None):
        query = self.get_object(pk)
        query.delete()
        return Response({"message":"Elemento eliminado exitosamente.",
                        "status":"success"},status=status.HTTP_200_OK) 

#Detcompra
class DetcompraView(generics.ListCreateAPIView):
    queryset = Detcompra.objects.all()
    serializer_class = DetcompraSerializerP
    name = "Factura List View"

    def get(self, request, format=None):
        queryset = Detcompra.objects.all()
        serializer = DetcompraSerializer(queryset, many=True)
        return Response(serializer.data)
        
class DetcompraDetails(APIView):

    def get_object(self, opt, pk):
        try:
            if not opt:
                return Detcompra.objects.get(pk=pk)
            else:
                if opt != 'like':
                    dictquery = {opt:pk}
                    return Detcompra.objects.filter(**dictquery)
                else:
                    return Detcompra.objects.filter(texto__icontains=pk)
        except Detcompra.DoesNotExist:
                raise Http404
        
    def get(self, request, option, pk, format=None):
        query = self.get_object(option,pk)
        serializer = DetcompraSerializer(query,many=True)
        return Response(serializer.data)
    
    def put(self, request, pk, format=None):
        query = self.get_object(None,pk)
        serializer = DetcompraSerializerP(query, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({"message":"Datos actualizados exitosamente.",
                             "data":serializer.data,
                             "status":"success"})
        else:
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    def delete(self, request, pk, format=None):
        query = self.get_object(None,pk)
        query.delete()
        return Response({"message":"Elemento eliminado exitosamente.",
                        "status":"success"},status=status.HTTP_200_OK)

class DetCompraDocListCreateAPIView(APIView):
    def get(self, request):
        docs = DetCompraDoc.objects.all()
        serializer = DetCompraDocSerializer(docs, many=True)
        return Response(serializer.data)

    def post(self, request):
        serializer = DetCompraDocSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class DetCompraDocDetailAPIView(APIView):
    def get_object(self, pk):
        try:
            return DetCompraDoc.objects.get(pk=pk)
        except DetCompraDoc.DoesNotExist:
            return None

    def get(self, request, pk):
        doc = self.get_object(pk)
        if not doc:
            return Response({'detail': 'No encontrado'}, status=status.HTTP_404_NOT_FOUND)
        serializer = DetCompraDocSerializer(doc)
        return Response(serializer.data)

    def put(self, request, pk):
        doc = self.get_object(pk)
        if not doc:
            return Response({'detail': 'No encontrado'}, status=status.HTTP_404_NOT_FOUND)
        serializer = DetCompraDocSerializer(doc, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, pk):
        doc = self.get_object(pk)
        if not doc:
            return Response({'detail': 'No encontrado'}, status=status.HTTP_404_NOT_FOUND)
        doc.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

#Zonas
class ZonasView(generics.ListCreateAPIView):
    queryset = Zonas.objects.all()
    serializer_class = ZonasSerializer
    name = "Factura List View"
        
class ZonasDetails(APIView):

    def get_object(self, pk):
        try:
            return Zonas.objects.get(pk=pk)
        except Zonas.DoesNotExist:
            raise Http404
        
    def get(self, request, pk, format=None):
        query = self.get_object(pk)
        serializer = ZonasSerializer(query)
        return Response(serializer.data)
    def put(self, request, pk, format=None):
        query = self.get_object(pk)
        serializer = ZonasSerializer(query, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({"message":"Datos actualizados exitosamente.",
                             "data":serializer.data,
                             "status":"success"})
        else:
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    def delete(self, request, pk, format=None):
        query = self.get_object(pk)
        query.delete()
        return Response({"message":"Elemento eliminado exitosamente.",
                        "status":"success"},status=status.HTTP_200_OK)


#Monedas
class MonedasView(generics.ListCreateAPIView):
    queryset = Monedas.objects.all()
    serializer_class = MonedasSerializer
    name = "Factura List View"
        
class MonedasDetails(APIView):

    def get_object(self, pk):
        try:
            return Monedas.objects.get(pk=pk)
        except Monedas.DoesNotExist:
            raise Http404
        
    def get(self, request, pk, format=None):
        query = self.get_object(pk)
        serializer = MonedasSerializer(query)
        return Response(serializer.data)
    def put(self, request, pk, format=None):
        query = self.get_object(pk)
        serializer = MonedasSerializer(query, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({"message":"Datos actualizados exitosamente.",
                             "data":serializer.data,
                             "status":"success"})
        else:
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    def delete(self, request, pk, format=None):
        query = self.get_object(pk)
        query.delete()
        return Response({"message":"Elemento eliminado exitosamente.",
                        "status":"success"},status=status.HTTP_200_OK)


#OtrasTasas
class OtrasTasasView(generics.ListCreateAPIView):
    queryset = OtrasTasas.objects.all()
    serializer_class = OtrasTasasSerializer
    name = "Factura List View"
        
class OtrasTasasDetails(APIView):

    def get_object(self, pk):
        try:
            return OtrasTasas.objects.get(pk=pk)
        except OtrasTasas.DoesNotExist:
            raise Http404
        
    def get(self, request, pk, format=None):
        query = self.get_object(pk)
        serializer = OtrasTasasSerializer(query)
        return Response(serializer.data)
    def put(self, request, pk, format=None):
        query = self.get_object(pk)
        serializer = OtrasTasasSerializer(query, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({"message":"Datos actualizados exitosamente.",
                             "data":serializer.data,
                             "status":"success"})
        else:
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    def delete(self, request, pk, format=None):
        query = self.get_object(pk)
        query.delete()
        return Response({"message":"Elemento eliminado exitosamente.",
                        "status":"success"},status=status.HTTP_200_OK)


#Catalogo03
class Catalogo03View(generics.ListCreateAPIView):
    queryset = Catalogo03.objects.all()
    serializer_class = Catalogo03Serializer
    name = "Catalogo03 List View"


#Catalogo10
class Catalogo10View(generics.ListCreateAPIView):
    queryset = Catalogo10.objects.all()
    serializer_class = Catalogo10Serializer
    name = "Catalogo10  List View"



#Catalogo07
class Catalogo07View(generics.ListCreateAPIView):
    queryset = Catalogo07.objects.all()
    serializer_class = Catalogo07Serializer
    name = "Factura List View"
        
class Catalogo07Details(APIView):

    def get_object(self, pk):
        try:
            return Catalogo07.objects.get(pk=pk)
        except Catalogo07.DoesNotExist:
            raise Http404
        
    def get(self, request, pk, format=None):
        query = self.get_object(pk)
        serializer = Catalogo07Serializer(query)
        return Response(serializer.data)
    def put(self, request, pk, format=None):
        query = self.get_object(pk)
        serializer = Catalogo07Serializer(query, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({"message":"Datos actualizados exitosamente.",
                             "data":serializer.data,
                             "status":"success"})
        else:
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    def delete(self, request, pk, format=None):
        query = self.get_object(pk)
        query.delete()
        return Response({"message":"Elemento eliminado exitosamente.",
                        "status":"success"},status=status.HTTP_200_OK)

#Catalogo54
class Catalogo54View(generics.ListCreateAPIView):
    queryset = Catalogo54.objects.all()
    serializer_class = Catalogo54Serializer
    name = "Catalogo54 List View"


#Catalogo17
class Catalogo17View(generics.ListCreateAPIView):
    queryset = Catalogo17.objects.all()
    serializer_class = Catalogo17Serializer
    name = "Catalogo17 List View"


#CatalogProduct
class CatalogProductView(generics.ListCreateAPIView):
    queryset = CatalogProduct.objects.all()[:1000]
    serializer_class = CatalogProductSerializer
    name = "Factura List View"
        
class CatalogProductDetails(APIView):

    def get_object(self, pk):
        try:
            return CatalogProduct.objects.get(pk=pk)
        except CatalogProduct.DoesNotExist:
            raise Http404
        
    def get_object(self, opt, pk):
        try:
            if not opt:
                return CatalogProduct.objects.get(pk=pk)
            else:
                if opt != 'like':
                    dictquery = {opt:pk}
                    return CatalogProduct.objects.filter(**dictquery)
                else:
                    return CatalogProduct.objects.filter(nombre__icontains=pk)
        except Subclase.DoesNotExist:
            raise Http404
        
    def get(self, request,option, pk, format=None):
        query = self.get_object(option,pk)
        serializer = CatalogProductSerializer(query,many=True)
        return Response(serializer.data)
    def put(self, request, pk, format=None):
        query = self.get_object(None,pk)
        serializer = CatalogProductSerializer(query, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({"message":"Datos actualizados exitosamente.",
                             "data":serializer.data,
                             "status":"success"})
        else:
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    def delete(self, request, pk, format=None):
        query = self.get_object(None,pk)
        query.delete()
        return Response({"message":"Elemento eliminado exitosamente.",
                        "status":"success"},status=status.HTTP_200_OK)



#Tbl1_tipoope
class Tbl1_tipoopeView(generics.ListCreateAPIView):
    queryset = Tbl1_tipoope.objects.all()
    serializer_class = Tbl1_tipoopeSerializer
    name = "Catalogo54 List View"
    
    
#Tip_exitbl05
class Tip_exitbl05View(generics.ListCreateAPIView):
    queryset = Tip_exitbl05.objects.all()
    serializer_class = Tip_exitbl05Serializer
    name = "Factura List View"
        
class Tip_exitbl05Details(APIView):

    def get_object(self, pk):
        try:
            return Tip_exitbl05.objects.get(pk=pk)
        except Tip_exitbl05.DoesNotExist:
            raise Http404
        
    def get(self, request, pk, format=None):
        query = self.get_object(pk)
        serializer = Tip_exitbl05Serializer(query)
        return Response(serializer.data)
    def put(self, request, pk, format=None):
        query = self.get_object(pk)
        serializer = Tip_exitbl05Serializer(query, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({"message":"Datos actualizados exitosamente.",
                            "data":serializer.data,
                            "status":"success"})
        else:
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    def delete(self, request, pk, format=None):
        query = self.get_object(pk)
        query.delete()
        return Response({"message":"Elemento eliminado exitosamente.",
                        "status":"success"},status=status.HTTP_200_OK)

#personal
class PersonalView(generics.ListCreateAPIView):
    queryset = Personal.objects.all()
    serializer_class = PersonalSerializer
    name = "Factura List View"
        
class PersonalDetails(APIView):

    def get_object(self, opt, pk):
        try:
            if not opt:
                return Personal.objects.get(pk=pk)
            else:
                if opt != 'like':
                    dictquery = {opt:pk}
                    return Personal.objects.filter(**dictquery)
                else:
                    return Personal.objects.filter(nombre__icontains=pk)
        except Personal.DoesNotExist:
                raise Http404
        
    def get(self, request, option=None, pk=None, format=None):
        query = self.get_object(option,pk)
        serializer = PersonalSerializer(query,many=True if option else False)
        return Response(serializer.data)
    def put(self, request, pk, format=None):
        query = self.get_object(None,pk)
        serializer = PersonalSerializer(query, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({"message":"Datos actualizados exitosamente.",
                             "data":serializer.data,
                             "status":"success"})
        else:
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    def delete(self, request, pk, format=None):
        query = self.get_object(None,pk)
        query.delete()
        return Response({"message":"Elemento eliminado exitosamente.",
                        "status":"success"},status=status.HTTP_200_OK)


#Proveedor
class ProveedorView(generics.ListCreateAPIView):
    queryset = Proveedor.objects.all()
    serializer_class = ProveedorSerializer
    name = "Factura List View"
    
class ProveedorDetails(APIView):

    def get_object(self, opt, pk):
        try:
            if not opt:
                return Proveedor.objects.get(pk=pk)
            else:
                if opt != 'like':
                    dictquery = {opt:pk}
                    return Proveedor.objects.filter(**dictquery)
                else:
                    return Proveedor.objects.filter(razonsocial__icontains=pk)
        except Proveedor.DoesNotExist:
                raise Http404
        
    def get(self, request, option=None, pk=None, format=None):
        query = self.get_object(option,pk)
        serializer = ProveedorSerializer(query,many=True if option else False)
        return Response(serializer.data)
    def put(self, request, pk, format=None):
        query = self.get_object(None,pk)
        serializer = ProveedorSerializer(query, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({"message":"Datos actualizados exitosamente.",
                             "data":serializer.data,
                             "status":"success"})
        else:
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    def delete(self, request,option=None, pk=None, format=None):
        query = self.get_object(None,pk)
        query.delete()
        return Response({"message":"Elemento eliminado exitosamente.",
                        "status":"success"},status=status.HTTP_200_OK)



#Tip_opetbl12
class Tip_opetbl12View(generics.ListCreateAPIView):
    queryset = Tip_opetbl12.objects.all()
    serializer_class = Tip_opetbl12Serializer
    name = "Factura List View"
    
class Tip_opetbl12Details(APIView):

    def get_object(self, opt, pk):
        try:
            if not opt:
                return Tip_opetbl12.objects.get(pk=pk)
            else:
                if opt != 'like':
                    dictquery = {opt:pk}
                    return Tip_opetbl12.objects.filter(**dictquery)
                else:
                    return Tip_opetbl12.objects.filter(razonsocial__icontains=pk)
        except Tip_opetbl12.DoesNotExist:
                raise Http404
        
    def get(self, request, option, pk, format=None):
        query = self.get_object(option,pk)
        serializer = Tip_opetbl12Serializer(query,many=True)
        return Response(serializer.data)
    def put(self, request, pk, format=None):
        query = self.get_object(None,pk)
        serializer = Tip_opetbl12Serializer(query, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({"message":"Datos actualizados exitosamente.",
                             "data":serializer.data,
                             "status":"success"})
        else:
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    def delete(self, request, pk, format=None):
        query = self.get_object(None,pk)
        query.delete()
        return Response({"message":"Elemento eliminado exitosamente.",
                        "status":"success"},status=status.HTTP_200_OK)

#Motivo
class MotivoView(generics.ListCreateAPIView):
    queryset = Motivo.objects.all()
    serializer_class = MotivoSerializer
    name = "Factura List View"
    
class MotivoDetails(APIView):

    def get_object(self, opt, pk):
        try:
            if not opt:
                return Motivo.objects.get(pk=pk)
            else:
                if opt != 'like':
                    dictquery = {opt:pk}
                    return Motivo.objects.filter(**dictquery)
                else:
                    return Motivo.objects.filter(razonsocial__icontains=pk)
        except Motivo.DoesNotExist:
                raise Http404
        
    def get(self, request, option, pk, format=None):
        query = self.get_object(option,pk)
        serializer = MotivoSerializer(query,many=True)
        return Response(serializer.data)
    def put(self, request, pk, format=None):
        query = self.get_object(None,pk)
        serializer = MotivoSerializer(query, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({"message":"Datos actualizados exitosamente.",
                             "data":serializer.data,
                             "status":"success"})
        else:
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    def delete(self, request, pk, format=None):
        query = self.get_object(None,pk)
        query.delete()
        return Response({"message":"Elemento eliminado exitosamente.",
                        "status":"success"},status=status.HTTP_200_OK)

#Ingreso
class IngresoView(generics.ListCreateAPIView):
    queryset = Ingreso.objects.all()
    serializer_class = IngresoSerializerP
    name = "Ingreso List View"
    
class IngresoDetails(APIView):

    def get_object(self, opt, pk):
        try:
            if not opt:
                return Ingreso.objects.get(pk=pk)
            else:
                if opt != 'like':
                    dictquery = {opt:pk}
                    return Ingreso.objects.filter(**dictquery)
                else:
                    return Ingreso.objects.filter(razonsocial__icontains=pk)
        except Ingreso.DoesNotExist:
                raise Http404
        
    def get(self, request, option, pk, format=None):
        query = self.get_object(option,pk)
        serializer = IngresoSerializer(query,many=True)
        return Response(serializer.data)
    def put(self, request, pk, format=None):
        query = self.get_object(None,pk)
        serializer = IngresoSerializerP(query, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({"message":"Datos actualizados exitosamente.",
                             "data":serializer.data,
                             "status":"success"})
        else:
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    def delete(self, request, pk, format=None):
        query = self.get_object(None,pk)
        query.delete()
        return Response({"message":"Elemento eliminado exitosamente.",
                        "status":"success"},status=status.HTTP_200_OK)


#DetCajaIng
class DetCajaIngView(generics.ListCreateAPIView):
    queryset = DetCajaIng.objects.all()
    serializer_class = DetCajaIngSerializerP
    name = "DetCajaIng List View"
    
class DetCajaIngDetails(APIView):

    def get_object(self, opt, pk):
        try:
            if not opt:
                return DetCajaIng.objects.get(pk=pk)
            else:
                if opt != 'like':
                    dictquery = {opt:pk}
                    return DetCajaIng.objects.filter(**dictquery)
                else:
                    return DetCajaIng.objects.filter(razonsocial__icontains=pk)
        except DetCajaIng.DoesNotExist:
                raise Http404
        
    def get(self, request, option, pk, format=None):
        query = self.get_object(option,pk)
        serializer = DetCajaIngSerializer(query,many=True)
        return Response(serializer.data)
    def put(self, request, pk, format=None):
        query = self.get_object(None,pk)
        serializer = DetCajaIngSerializerP(query, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({"message":"Datos actualizados exitosamente.",
                             "data":serializer.data,
                             "status":"success"})
        else:
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    def delete(self, request, pk, format=None):
        query = self.get_object(None,pk)
        query.delete()
        return Response({"message":"Elemento eliminado exitosamente.",
                        "status":"success"},status=status.HTTP_200_OK)


#Salida
class SalidaView(APIView):
    name = "Salida View"

    # GET /salidas/
    def get(self, request, format=None):
        salidas = Salida.objects.all()
        serializer = SalidaSerializer(salidas, many=True)
        return Response(serializer.data)

    # POST /salidas/
    def post(self, request, format=None):
        serializer = SalidaWriteSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
class SalidaDetails(APIView):

    def get_object(self, opt, pk):
        try:
            if not opt:
                return Salida.objects.get(pk=pk)
            else:
                if opt != 'like':
                    dictquery = {opt:pk}
                    return Salida.objects.filter(**dictquery)
                else:
                    return Salida.objects.filter(concepto__icontains=pk)
        except Salida.DoesNotExist:
                raise Http404
        
    def get(self, request, option, pk, format=None):
        query = self.get_object(option,pk)
        serializer = SalidaSerializer(query,many=True)
        return Response(serializer.data)
    def put(self, request, pk, format=None):
        query = self.get_object(None,pk)
        serializer = SalidaWriteSerializer(query, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({"message":"Datos actualizados exitosamente.",
                             "data":serializer.data,
                             "status":"success"})
        else:
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    def delete(self, request, pk, format=None):
        query = self.get_object(None,pk)
        query.delete()
        return Response({"message":"Elemento eliminado exitosamente.",
                        "status":"success"},status=status.HTTP_200_OK)


#Vehiculo
class VehiculoView(generics.ListCreateAPIView):
    queryset = Vehiculo.objects.all()
    serializer_class = VehiculoSerializerP
    name = "Vehiculo List View"
    
class VehiculoDetails(APIView):

    def get_object(self, opt, pk):
        try:
            if not opt:
                return Vehiculo.objects.get(pk=pk)
            else:
                if opt != 'like':
                    dictquery = {opt:pk}
                    return Vehiculo.objects.filter(**dictquery)
                else:
                    return Vehiculo.objects.filter(placa__icontains=pk)
        except Vehiculo.DoesNotExist:
                raise Http404
        
    def get(self, request, option, pk, format=None):
        query = self.get_object(option,pk)
        serializer = VehiculoSerializer(query,many=True)
        return Response(serializer.data)
    def put(self, request, pk, format=None):
        query = self.get_object(None,pk)
        serializer = VehiculoSerializerP(query, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({"message":"Datos actualizados exitosamente.",
                             "data":serializer.data,
                             "status":"success"})
        else:
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    def delete(self, request, pk, format=None):
        query = self.get_object(None,pk)
        query.delete()
        return Response({"message":"Elemento eliminado exitosamente.",
                        "status":"success"},status=status.HTTP_200_OK)


#Chofer
class ChoferView(generics.ListCreateAPIView):
    queryset = Chofer.objects.all()
    serializer_class = ChoferSerializerP
    name = "Chofer List View"
    
    def get(self, request, format=None):
        queryset = Chofer.objects.all()
        serializer = ChoferSerializer(queryset, many=True)
        return Response(serializer.data)
    
class ChoferDetails(APIView):

    def get_object(self, opt, pk):
        try:
            if not opt:
                return Chofer.objects.get(pk=pk)
            else:
                if opt != 'like':
                    dictquery = {opt:pk}
                    return Chofer.objects.filter(**dictquery)
                else:
                    return Chofer.objects.filter(Q(nombre__icontains=pk) | Q(dni__icontains=pk))
        except Chofer.DoesNotExist:
                raise Http404
        
    def get(self, request, option, pk, format=None):
        query = self.get_object(option,pk)
        serializer = ChoferSerializer(query,many=True)
        return Response(serializer.data)
    def put(self, request, pk, format=None):
        query = self.get_object(None,pk)
        serializer = ChoferSerializerP(query, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({"message":"Datos actualizados exitosamente.",
                             "data":serializer.data,
                             "status":"success"})
        else:
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    def delete(self, request, pk, format=None):
        query = self.get_object(None,pk)
        query.delete()
        return Response({"message":"Elemento eliminado exitosamente.",
                        "status":"success"},status=status.HTTP_200_OK)


#Transporte
class TransporteView(generics.ListCreateAPIView):
    queryset = Transporte.objects.all()
    serializer_class = TransporteSerializerP
    name = "Transporte List View"
    
class TransporteDetails(APIView):

    def get_object(self, opt, pk):
        try:
            if not opt:
                return Transporte.objects.get(pk=pk)
            else:
                if opt != 'like':
                    dictquery = {opt:pk}
                    return Transporte.objects.filter(**dictquery)
                else:
                    return Transporte.objects.filter(razonsocial__icontains=pk)
        except Transporte.DoesNotExist:
                raise Http404
        
    def get(self, request, option=None, pk=None, format=None):
        query = self.get_object(option,pk)
        serializer = TransporteSerializer(query,many=True)
        return Response(serializer.data)
    def put(self, request, pk, format=None):
        query = self.get_object(None,pk)
        serializer = TransporteSerializerP(query, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({"message":"Datos actualizados exitosamente.",
                             "data":serializer.data,
                             "status":"success"})
        else:
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    def delete(self, request, pk, format=None):
        query = self.get_object(None,pk)
        query.delete()
        return Response({"message":"Elemento eliminado exitosamente.",
                        "status":"success"},status=status.HTTP_200_OK)


#Ubigeo
class UbigeoView(generics.ListCreateAPIView):
    queryset = Ubigeo.objects.all()
    serializer_class = UbigeoSerializer
    name = "Ubigeo List View"

class UbigeoSearch(APIView):
    def post(self, request, format=None):
        data = request.data
        queryset = UbigeoFilter(data, queryset=Ubigeo.objects.all()).qs

        if queryset is None:
            raise ValueError("Error en el filtrado de artículos.")

        if not queryset.exists():
            return Response({"message": "No se encontraron artículos.", "status": "warning"}, 
                            status=status.HTTP_404_NOT_FOUND)

        # Aplicar orden y limitar resultados
        queryset = queryset.order_by('descrip_ubigeo')[:1000]

        # Serializar y devolver la respuesta
        serializer = UbigeoSerializer(queryset, many=True)
        return Response({"message": "success", "data": serializer.data}, status=status.HTTP_200_OK)
    
    
#GuiaMotivo
class GuiaMotivoView(generics.ListCreateAPIView):
    queryset = GuiaMotivo.objects.all()
    serializer_class = GuiaMotivoSerializer
    name = "GuiaMotivo List View"
    
    
#Tbl2Tipdoc
class Tbl2TipdocView(generics.ListCreateAPIView):
    queryset = Tbl2Tipdoc.objects.all()
    serializer_class = Tbl2TipdocSerializer
    name = "Empresa List View"


#Empresa
class EmpresaView(generics.ListCreateAPIView):
    queryset = Empresa.objects.all()
    serializer_class = EmpresaReadSerializer
    name = "Empresa List View"

class EmpresaDetails(APIView):
    parser_classes = [MultiPartParser, FormParser]

    def get_object(self, pk):
        try:
            return Empresa.objects.get(pk=pk)
        except Empresa.DoesNotExist:
            raise Http404

    def get(self, request, pk, format=None):
        empresa = self.get_object(pk)
        serializer = EmpresaReadSerializer(empresa, context={'request': request})
        return Response(serializer.data)

    def put(self, request, pk, format=None):
        empresa = self.get_object(pk)
        serializer = EmpresaWriteSerializer(
            empresa, 
            data=request.data, 
            partial=True
        )
        
        if serializer.is_valid():
            serializer.save()
            # Devuelve los datos con el serializer de lectura
            read_serializer = EmpresaReadSerializer(empresa, context={'request': request})
            return Response({
                "status": "success",
                "data": read_serializer.data
            })
        return Response(serializer.errors, status=400)
    

#Sucursal
class SucursalView(generics.ListCreateAPIView):
    queryset = Sucursal.objects.all()
    serializer_class = SucursalSerializer
    name = "Sucursal List View"
    
    
class SucursalDetail(APIView):
    def get_object(self, pk):
        try:
            return Sucursal.objects.get(pk=pk)
        except Sucursal.DoesNotExist:
            raise Http404
        
    def get(self, request, pk, format=None):
        query = self.get_object(pk)
        serializer = SucursalSerializer(query)
        return Response(serializer.data)


#TarjetaCre
class TarjetaCreView(generics.ListCreateAPIView):
    queryset = TarjetaCre.objects.all()
    serializer_class = TarjetaCreSerializer
    name = "TarjetaCre List View"


#Banco
class BancoView(generics.ListCreateAPIView):
    queryset = Banco.objects.all()
    serializer_class = BancoSerializer
    name = "Banco List View"
    
    
#Numero
class NumeroView(generics.ListCreateAPIView):
    queryset = Numero.objects.all()
    serializer_class = NumeroSerializer
    name = "Numero List View"
    
class NumeroDetails(APIView):

    def get_object(self, opt, pk):
        try:
            if not opt:
                return Numero.objects.get(pk=pk)
            else:
                if opt != 'like':
                    dictquery = {opt:pk}
                    return Numero.objects.filter(**dictquery)
                else:
                    return Numero.objects.filter(serie__icontains=pk)
        except Numero.DoesNotExist:
                raise Http404
        
    def get(self, request, option, pk, format=None):
        query = self.get_object(option,pk)
        serializer = NumeroSerializer(query,many=True)
        return Response(serializer.data)
    def put(self, request, pk, format=None):
        query = self.get_object(None,pk)
        serializer = NumeroSerializer(query, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({"message":"Datos actualizados exitosamente.",
                             "data":serializer.data,
                             "status":"success"})
        else:
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    def delete(self, request, pk, format=None):
        query = self.get_object(None,pk)
        query.delete()
        return Response({"message":"Elemento eliminado exitosamente.",
                        "status":"success"},status=status.HTTP_200_OK)
                        
                        
#GuiaCompra
class GuiaCompraView(generics.ListCreateAPIView):
    queryset = GuiaCompra.objects.all()
    serializer_class = GuiaCompraSerializer
    name = "GuiaCompra List View"
    
class GuiaCompraDetails(APIView):

    def get_object(self, opt, pk):
        try:
            if not opt:
                return GuiaCompra.objects.get(pk=pk)
            else:
                if opt != 'like':
                    dictquery = {opt:pk}
                    return GuiaCompra.objects.filter(**dictquery)
                else:
                    return GuiaCompra.objects.filter(serie__icontains=pk)
        except GuiaCompra.DoesNotExist:
                raise Http404
        
    def get(self, request, option, pk, format=None):
        query = self.get_object(option,pk)
        serializer = GuiaCompraSerializer(query,many=True)
        return Response(serializer.data)
    def put(self, request, pk, format=None):
        query = self.get_object(None,pk)
        serializer = GuiaCompraSerializer(query, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({"message":"Datos actualizados exitosamente.",
                             "data":serializer.data,
                             "status":"success"})
        else:
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    def delete(self, request, pk, format=None):
        query = self.get_object(None,pk)
        query.delete()
        return Response({"message":"Elemento eliminado exitosamente.",
                        "status":"success"},status=status.HTTP_200_OK)
                        
                        
@api_view(['POST'])
def numeroSearch(request):
    try:
        serie = request.data['serie']    
        tipodoc = request.data['clasedoc']
        query = Numero.objects.get(serie=serie,clasedoc=tipodoc)   
        serializer = NumeroSerializer(query)
        return Response(serializer.data)
        
    except Exception as e:
        return Response({"message":"Dato no encontrado."},status=status.HTTP_400_BAD_REQUEST)
    
        
class KardexAPIView(APIView):
    def post(self, request):
        idarticulo   = request.data.get('id')
        fecha_inicio = request.data.get('fecini')
        fecha_fin    = request.data.get('fecfin')
        idsucursal   = request.data.get('idsucursal')

        # 1. Validar parámetros
        if not (idarticulo and fecha_inicio and fecha_fin and idsucursal):
            return Response(
                {'error': 'Se requieren id, fecha de inicio, fecha de fin e idsucursal'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            articulo = Articulos.objects.get(idproduct=idarticulo)
        except Articulos.DoesNotExist:
            return Response(
                {'error': f'No se encontró el artículo con id {idarticulo}'},
                status=status.HTTP_404_NOT_FOUND
            )

        # 2. Validar idsucursal
        try:
            idx = int(idsucursal)
            if not (1 <= idx <= 9):
                raise ValueError
        except (ValueError, TypeError):
            return Response(
                {'error': 'idsucursal inválido. Debe ser un entero entre 1 y 9.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # 3. Movimientos anteriores a la fecha de inicio (filtrados por sucursal)
        compras_antes = Detcompra.objects.filter(
            idproduct=idarticulo,
            idcompra__fecemi__lt=fecha_inicio,
            idcompra__idsucursal=idx
        ).exclude(idcompra__estado='ANU')
        ventas_antes = Detfactu.objects.filter(
            idproduct=idarticulo,
            idfactura__fecha__lt=fecha_inicio,
            idfactura__idsucursal=idx
        ).exclude(
            Q(idfactura__estado='ANU') |
            Q(idfactura__documen='NCR')
        )
        ncr_antes = Detfactu.objects.filter(
            idproduct=idarticulo,
            idfactura__fecha__lt=fecha_inicio,
            idfactura__idsucursal=idx,
            idfactura__documen='NCR'
        ).exclude(
            Q(idfactura__motivo__in=['03', '04', '05' ,'08' ,'09' ,'13']) |
            Q(idfactura__estado='ANU')
        )
        ajustes_antes = Detajuste.objects.filter(
            idproduct=idarticulo,
            idajuste__fecha__lt=fecha_inicio,
            idajuste__idsucursal=idx
        ).exclude(idajuste__estado='ANU')
        guias_antes = Detguia.objects.filter(
            idproduct=idarticulo,
            idguiar__fecha__lt=fecha_inicio,
            idguiar__idsucursal=idx
        ).exclude(
            Q(idguiar__motivo__in=['01','14']) |
            Q(idguiar__estado='ANU')
        )
        guias_antes_dest = Detguia.objects.filter(
            idproduct=idarticulo,
            idguiar__fecha__lt=fecha_inicio,
            idguiar__idsucursal_destino=idx
        ).exclude(idguiar__estado='ANU')
        op_ingresos_antes = DetOrdenProdIngreso.objects.filter(
            idproduct=idarticulo,
            fecha__lt=fecha_inicio,
            idorden__idsucursal=idx
        )
        op_salidas_antes = DetOrdenProdSalida.objects.filter(
            idproduct=idarticulo,
            idorden__fecha__lt=fecha_inicio,
            idorden__idsucursal=idx
        )

        # 4. Calcular saldo inicial
        saldo_inicial = 0

        total_compras_antes = sum(c.cantidad or 0 for c in compras_antes)
        saldo_inicial += total_compras_antes

        total_ventas_antes = sum(v.cantidad or 0 for v in ventas_antes)
        saldo_inicial -= total_ventas_antes

        total_ncr_antes = sum(n.cantidad or 0 for n in ncr_antes)
        saldo_inicial += total_ncr_antes 

        for ajuste in ajustes_antes:
            monto = ajuste.cantidad or 0
            if ajuste.idajuste.tipo_ope in ['02','05', '16', '17']:
                saldo_inicial += monto
            else:
                saldo_inicial -= monto

        total_guias_antes = sum(g.cantidad or 0 for g in guias_antes)
        saldo_inicial -= total_guias_antes

        total_guias_antes_dest = sum(g.cantidad or 0 for g in guias_antes_dest)
        saldo_inicial += total_guias_antes_dest

        total_op_ing_antes = sum(opi.produccion or 0 for opi in op_ingresos_antes)
        saldo_inicial += total_op_ing_antes

        total_op_sal_antes = sum(ops.cantidad or 0 for ops in op_salidas_antes)
        saldo_inicial -= total_op_sal_antes

        # 5. Movimientos dentro del rango de fechas
        compras = Detcompra.objects.filter(
            idproduct=idarticulo,
            idcompra__fecemi__range=[fecha_inicio, fecha_fin],
            idcompra__idsucursal=idx
        ).exclude(idcompra__estado='ANU')
        ventas = Detfactu.objects.filter(
            idproduct=idarticulo,
            idfactura__fecha__range=[fecha_inicio, fecha_fin],
            idfactura__idsucursal=idx
        ).exclude(
            Q(idfactura__estado='ANU') |
            Q(idfactura__documen='NCR')
        )
        ncr = Detfactu.objects.filter(
            idproduct=idarticulo,
            idfactura__fecha__range=[fecha_inicio, fecha_fin],
            idfactura__idsucursal=idx,
            idfactura__documen='NCR'
        ).exclude(
            Q(idfactura__motivo__in=['03', '04', '05' ,'08' ,'09' ,'13']) |
            Q(idfactura__estado='ANU')
        )
        ajustes = Detajuste.objects.filter(
            idproduct=idarticulo,
            idajuste__fecha__range=[fecha_inicio, fecha_fin],
            idajuste__idsucursal=idx
        ).exclude(idajuste__estado='ANU')
        guias = Detguia.objects.filter(
            idproduct=idarticulo,
            idguiar__fecha__range=[fecha_inicio, fecha_fin],
            idguiar__idsucursal=idx
        ).exclude(
            Q(idguiar__estado='ANU') |
            Q(idguiar__motivo__in=['01','14'])
        )
        guias_dest = Detguia.objects.filter(
            idproduct=idarticulo,
            idguiar__fecha__range=[fecha_inicio, fecha_fin],
            idguiar__idsucursal_destino=idx
        ).exclude(idguiar__estado='ANU')
        op_ingresos = DetOrdenProdIngreso.objects.filter(
            idproduct=idarticulo,
            fecha__range=[fecha_inicio, fecha_fin],
            idorden__idsucursal=idx
        )
        op_salidas = DetOrdenProdSalida.objects.filter(
            idproduct=idarticulo,
            idorden__fecha__range=[fecha_inicio, fecha_fin],
            idorden__idsucursal=idx
        )

        # 6. MAPA DE PRIORIDADES (actualizado según KardexAPIPreVal)
        tipo_prioridad = {
            'ajuste': 0,           # Máxima prioridad
            'compra': 1,
            'guia_destino': 2,     # Entradas por traslado
            'op_ingreso': 2,       # Productos terminados (misma prioridad que guía destino)
            'nota_credito': 3,
            'guia_origen': 4,      # Salidas por traslado
            'op_salida': 4,        # Materia prima (misma prioridad que guía origen)
            'venta': 5             # Última prioridad
        }

        # 6. Construir lista de transacciones
        transacciones = []

        # 6.a Ajustes
        for ajuste in ajustes:
            cantidad_ajuste = ajuste.cantidad or 0
            transacciones.append({
                'fecha':      ajuste.idajuste.fecha,
                'hora':       ajuste.idajuste.hora if hasattr(ajuste.idajuste, 'hora') else time(0, 0),
                'documento':  ajuste.idajuste.motivo or '',
                'serie':      '',  
                'numero':     ajuste.idajuste.idajuste,
                'referencia': getattr(ajuste.idajuste, 'referencia', '') or '',
                'cantidad':   cantidad_ajuste,  # Mantener el signo original
                'tipo':       'ajuste',
                'tipo_ope':   ajuste.idajuste.tipo_ope,
                'prioridad':  tipo_prioridad['ajuste']
            })

        # 6.b Compras
        for compra in compras:
            transacciones.append({
                'fecha':      compra.idcompra.fecemi,
                'hora':       compra.idcompra.hora if hasattr(compra.idcompra, 'hora') else time(0, 0),
                'documento':  compra.idcompra.documento or '',
                'serie':      compra.idcompra.serie or '',
                'numero':     compra.idcompra.numero or '',
                'referencia': compra.idcompra.referencia or '',
                'cantidad':   compra.cantidad or 0,
                'tipo':       'compra',
                'tipo_ope':   compra.idcompra.tipo_ope,
                'prioridad':  tipo_prioridad['compra']
            })

        # 6.c Ventas
        for venta in ventas:
            transacciones.append({
                'fecha':      venta.idfactura.fecha,
                'hora':       venta.idfactura.hora if hasattr(venta.idfactura, 'hora') else time(0, 0),
                'documento':  venta.idfactura.documen or '',
                'serie':      venta.idfactura.serie or '',
                'numero':     venta.idfactura.numero or '',
                'referencia': venta.idfactura.referencia or '',
                'cantidad':   -(venta.cantidad or 0),
                'tipo':       'venta',
                'tipo_ope':   venta.idfactura.tipo_ope,
                'prioridad':  tipo_prioridad['venta']
            })

        # 6.d Notas de Crédito
        for nc in ncr:
            transacciones.append({
                'fecha':      nc.idfactura.fecha,
                'hora':       nc.idfactura.hora if getattr(nc.idfactura, 'hora', None) else time(0, 0),
                'documento':  nc.idfactura.documen or '',
                'serie':      nc.idfactura.serie or '',
                'numero':     nc.idfactura.numero or '',
                'referencia': nc.idfactura.referencia or '',
                'cantidad':   (nc.cantidad or 0),
                'tipo':       'nota_credito',
                'tipo_ope':   nc.idfactura.tipo_ope,
                'prioridad':  tipo_prioridad['nota_credito']
            })

        # 6.e Guías Origen (SALIDAS)
        for guia in guias:
            transacciones.append({
                'fecha':      guia.idguiar.fecha,
                'hora':       guia.idguiar.hora if hasattr(guia.idguiar, 'hora') else time(0, 0),
                'documento':  guia.idguiar.docum or '',
                'serie':      guia.idguiar.serie or '',
                'numero':     guia.idguiar.numero or '',
                'referencia': guia.texto or '',
                'cantidad':   -(guia.cantidad or 0),
                'tipo':       'guia_origen',
                'tipo_ope':   guia.idguiar.tipo_ope,
                'prioridad':  tipo_prioridad['guia_origen']
            })

        # 6.f Guías Destino (ENTRADAS)
        for guia in guias_dest:
            transacciones.append({
                'fecha':      guia.idguiar.fecha,
                'hora':       getattr(guia.idguiar, 'hora', time(0, 0)),
                'documento':  guia.idguiar.docum or '',
                'serie':      guia.idguiar.serie or '',
                'numero':     guia.idguiar.numero or '',
                'referencia': guia.texto or '',
                'cantidad':   guia.cantidad or 0,
                'tipo':       'guia_destino',
                'tipo_ope':   guia.idguiar.tipo_ope,
                'prioridad':  tipo_prioridad['guia_destino']
            })

        # 6.g Orden Producción: Ingresos (producto terminado)
        for ingreso in op_ingresos:
            transacciones.append({
                'fecha':      ingreso.fecha,
                'hora':       ingreso.idorden.hora if ingreso.idorden.hora else time(0, 0),
                'documento':  'ORDPROD',
                'serie':      '',
                'numero':     ingreso.idorden.idorden,
                'referencia': ingreso.idorden.referencia or '',
                'cantidad':   ingreso.produccion or 0,
                'tipo':       'op_ingreso',
                'tipo_ope':   'op_ingreso',
                'prioridad':  tipo_prioridad['op_ingreso']
            })

        # 6.h Orden Producción: Salidas (materia prima)
        for salida in op_salidas:
            transacciones.append({
                'fecha':      salida.idorden.fecha,
                'hora':       salida.idorden.hora if salida.idorden.hora else time(0, 0),
                'documento':  'ORDPROD',
                'serie':      '',
                'numero':     salida.idorden.idorden,
                'referencia': salida.idorden.referencia or '',
                'cantidad':   -(salida.cantidad or 0),
                'tipo':       'op_salida',
                'tipo_ope':   'op_salida',
                'prioridad':  tipo_prioridad['op_salida']
            })

        # 7. ORDENAR TRANSACCIONES (criterio actualizado)
        # Orden: fecha → prioridad → entrada antes que salida → hora
        transacciones.sort(
            key=lambda x: (
                x['fecha'],
                x['prioridad'],
                0 if x['cantidad'] >= 0 else 1,  # Entradas antes que salidas
                x['hora'] or time(0, 0)
            )
        )

        # 8. Construir kardex_data partiendo del saldo inicial
        inventory_balance = saldo_inicial
        kardex_data = []

        # Solo agregar "Saldo inicial" si existe
        if saldo_inicial != 0:
            kardex_data.append({
                'fecha':           fecha_inicio,
                'hora':            None,
                'documento':       '',
                'serie':           '',
                'numero':          '',
                'referencia':      'Saldo inicial',
                'tipomovimiento':  '',
                'cantidad':        0,
                'saldoinventario': inventory_balance,
                'tipo':            99,
            })

        # Mapa para el serializer (mantener compatibilidad)
        tipo_map = {
            'ajuste': 0,
            'compra': 1,
            'venta': 2,
            'guia_origen': 3,
            'guia_destino': 3,
            'op_ingreso': 4,
            'op_salida': 4,
            'nota_credito': 5,
        }

        for trans in transacciones:
            mov_tipo = trans['tipo']
            cantidad = trans['cantidad']

            # Determinar tipomovimiento y ajustar saldo
            if mov_tipo == 'ajuste':
                if trans.get('tipo_ope') in ['02','05', '16', '17']:
                    # Para tipo 17, respetar el signo de la cantidad
                    if trans.get('tipo_ope') == '17':
                        if cantidad >= 0:
                            inventory_balance += cantidad
                            tipomovimiento = 'ENTRADA'
                        else:
                            inventory_balance += cantidad  # cantidad ya es negativa
                            tipomovimiento = 'SALIDA'
                    else:
                        # Para 05 y 16, siempre ENTRADA
                        inventory_balance += abs(cantidad)
                        tipomovimiento = 'ENTRADA'
                else:
                    inventory_balance -= abs(cantidad)
                    tipomovimiento = 'SALIDA'
            elif mov_tipo == 'compra':
                inventory_balance += cantidad
                tipomovimiento = 'ENTRADA'
            elif mov_tipo == 'venta':
                inventory_balance += cantidad  # cantidad ya es negativa
                tipomovimiento = 'SALIDA'
            elif mov_tipo == 'nota_credito':
                inventory_balance += cantidad
                tipomovimiento = 'ENTRADA'
            elif mov_tipo == 'guia_destino':
                inventory_balance += cantidad
                tipomovimiento = 'ENTRADA'
            elif mov_tipo == 'guia_origen':
                inventory_balance += cantidad  # cantidad negativa
                tipomovimiento = 'SALIDA'
            elif mov_tipo == 'op_ingreso':
                inventory_balance += cantidad
                tipomovimiento = 'ENTRADA'
            elif mov_tipo == 'op_salida':
                inventory_balance += cantidad  # cantidad negativa
                tipomovimiento = 'SALIDA'
            else:
                # Fallback
                inventory_balance += cantidad
                tipomovimiento = 'ENTRADA' if cantidad >= 0 else 'SALIDA'

            kardex_data.append({
                'fecha':           trans['fecha'],
                'hora':            trans.get('hora'),
                'documento':       trans['documento'],
                'serie':           trans['serie'],
                'numero':          trans['numero'],
                'referencia':      trans['referencia'],
                'tipomovimiento':  tipomovimiento,
                'cantidad':        abs(cantidad),
                'saldoinventario': inventory_balance,
                'tipo':            tipo_map.get(mov_tipo, 99),
            })

        # 9. Serializar y devolver respuesta
        serializer = KardexSerializer(kardex_data, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)


class KardexExcelAPIView(APIView):
    def post(self, request):
        idarticulo   = request.data.get('id')
        fecha_inicio = request.data.get('fecini')
        fecha_fin    = request.data.get('fecfin')
        idsucursal   = request.data.get('idsucursal')

        # 1. Validar parámetros
        if not (idarticulo and fecha_inicio and fecha_fin and idsucursal):
            return Response(
                {'error': 'Se requieren id, fecha de inicio, fecha de fin e idsucursal'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            articulo = Articulos.objects.get(idproduct=idarticulo)
        except Articulos.DoesNotExist:
            return Response(
                {'error': f'No se encontró el artículo con id {idarticulo}'},
                status=status.HTTP_404_NOT_FOUND
            )

        # 2. Validar idsucursal
        try:
            idx = int(idsucursal)
            if not (1 <= idx <= 9):
                raise ValueError
        except (ValueError, TypeError):
            return Response(
                {'error': 'idsucursal inválido. Debe ser un entero entre 1 y 9.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # 3. Movimientos anteriores a la fecha de inicio
        compras_antes = Detcompra.objects.filter(
            idproduct=idarticulo,
            idcompra__fecemi__lt=fecha_inicio,
            idcompra__idsucursal=idx
        ).exclude(idcompra__estado='ANU')
        ventas_antes = Detfactu.objects.filter(
            idproduct=idarticulo,
            idfactura__fecha__lt=fecha_inicio,
            idfactura__idsucursal=idx
        ).exclude(
            Q(idfactura__estado='ANU') |
            Q(idfactura__documen='NCR')
        )
        ncr_antes = Detfactu.objects.filter(
            idproduct=idarticulo,
            idfactura__fecha__lt=fecha_inicio,
            idfactura__idsucursal=idx,
            idfactura__documen='NCR'
        ).exclude(
            Q(idfactura__motivo__in=['03', '04', '05' ,'08' ,'09' ,'13']) |
            Q(idfactura__estado='ANU')
        )
        ajustes_antes = Detajuste.objects.filter(
            idproduct=idarticulo,
            idajuste__fecha__lt=fecha_inicio,
            idajuste__idsucursal=idx
        ).exclude(idajuste__estado='ANU')
        guias_antes = Detguia.objects.filter(
            idproduct=idarticulo,
            idguiar__fecha__lt=fecha_inicio,
            idguiar__idsucursal=idx
        ).exclude(
            Q(idguiar__motivo__in=['01','14']) |
            Q(idguiar__estado='ANU')
        )
        guias_antes_dest = Detguia.objects.filter(
            idproduct=idarticulo,
            idguiar__fecha__lt=fecha_inicio,
            idguiar__idsucursal_destino=idx
        ).exclude(idguiar__estado='ANU')
        op_ingresos_antes = DetOrdenProdIngreso.objects.filter(
            idproduct=idarticulo,
            fecha__lt=fecha_inicio,
            idorden__idsucursal=idx
        )
        op_salidas_antes = DetOrdenProdSalida.objects.filter(
            idproduct=idarticulo,
            idorden__fecha__lt=fecha_inicio,
            idorden__idsucursal=idx
        )

        # 4. Calcular saldo inicial
        saldo_inicial = 0

        total_compras_antes = sum(c.cantidad or 0 for c in compras_antes)
        saldo_inicial += total_compras_antes

        total_ventas_antes = sum(v.cantidad or 0 for v in ventas_antes)
        saldo_inicial -= total_ventas_antes

        total_ncr_antes = sum(n.cantidad or 0 for n in ncr_antes)
        saldo_inicial += total_ncr_antes 

        for ajuste in ajustes_antes:
            monto = ajuste.cantidad or 0
            if ajuste.idajuste.tipo_ope in ['05', '16']:
                saldo_inicial += monto
            elif ajuste.idajuste.tipo_ope == '17':
                # Conversiones: respetar el signo
                saldo_inicial += monto  # Ya viene con su signo correcto
            else:
                saldo_inicial -= monto

        total_guias_antes = sum(g.cantidad or 0 for g in guias_antes)
        saldo_inicial -= total_guias_antes

        total_guias_antes_dest = sum(g.cantidad or 0 for g in guias_antes_dest)
        saldo_inicial += total_guias_antes_dest

        total_op_ing_antes = sum(opi.produccion or 0 for opi in op_ingresos_antes)
        saldo_inicial += total_op_ing_antes

        total_op_sal_antes = sum(ops.cantidad or 0 for ops in op_salidas_antes)
        saldo_inicial -= total_op_sal_antes

        # 5. Movimientos dentro del rango de fechas
        compras = Detcompra.objects.filter(
            idproduct=idarticulo,
            idcompra__fecemi__range=[fecha_inicio, fecha_fin],
            idcompra__idsucursal=idx
        ).exclude(idcompra__estado='ANU')
        ventas = Detfactu.objects.filter(
            idproduct=idarticulo,
            idfactura__fecha__range=[fecha_inicio, fecha_fin],
            idfactura__idsucursal=idx
        ).exclude(
            Q(idfactura__estado='ANU') |
            Q(idfactura__documen='NCR')
        )
        ncr = Detfactu.objects.filter(
            idproduct=idarticulo,
            idfactura__fecha__range=[fecha_inicio, fecha_fin],
            idfactura__idsucursal=idx,
            idfactura__documen='NCR'
        ).exclude(
            Q(idfactura__motivo__in=['03', '04', '05' ,'08' ,'09' ,'13']) |
            Q(idfactura__estado='ANU')
        )
        ajustes = Detajuste.objects.filter(
            idproduct=idarticulo,
            idajuste__fecha__range=[fecha_inicio, fecha_fin],
            idajuste__idsucursal=idx
        ).exclude(idajuste__estado='ANU')
        guias = Detguia.objects.filter(
            idproduct=idarticulo,
            idguiar__fecha__range=[fecha_inicio, fecha_fin],
            idguiar__idsucursal=idx
        ).exclude(
            Q(idguiar__estado='ANU') |
            Q(idguiar__motivo__in=['01','14'])
        )
        guias_dest = Detguia.objects.filter(
            idproduct=idarticulo,
            idguiar__fecha__range=[fecha_inicio, fecha_fin],
            idguiar__idsucursal_destino=idx
        ).exclude(idguiar__estado='ANU')
        op_ingresos = DetOrdenProdIngreso.objects.filter(
            idproduct=idarticulo,
            fecha__range=[fecha_inicio, fecha_fin],
            idorden__idsucursal=idx
        )
        op_salidas = DetOrdenProdSalida.objects.filter(
            idproduct=idarticulo,
            idorden__fecha__range=[fecha_inicio, fecha_fin],
            idorden__idsucursal=idx
        )

        # 6. MAPA DE PRIORIDADES (actualizado)
        tipo_prioridad = {
            'ajuste': 0,
            'compra': 1,
            'guia_destino': 2,
            'op_ingreso': 2,
            'nota_credito': 3,
            'guia_origen': 4,
            'op_salida': 4,
            'venta': 5
        }

        # 6. Construir lista de transacciones
        transacciones = []

        # 6.a Ajustes
        for ajuste in ajustes:
            cantidad_ajuste = ajuste.cantidad or 0
            transacciones.append({
                'fecha':      ajuste.idajuste.fecha,
                'hora':       ajuste.idajuste.hora if hasattr(ajuste.idajuste, 'hora') else time(0, 0),
                'documento':  ajuste.idajuste.motivo or '',
                'serie':      '',  
                'numero':     ajuste.idajuste.idajuste,
                'referencia': getattr(ajuste.idajuste, 'referencia', '') or '',
                'cantidad':   cantidad_ajuste,  # Mantener el signo original
                'tipo':       'ajuste',
                'tipo_ope':   ajuste.idajuste.tipo_ope,
                'prioridad':  tipo_prioridad['ajuste']
            })

        # 6.b Compras
        for compra in compras:
            transacciones.append({
                'fecha':      compra.idcompra.fecemi,
                'hora':       compra.idcompra.hora if hasattr(compra.idcompra, 'hora') else time(0, 0),
                'documento':  compra.idcompra.documento,
                'serie':      compra.idcompra.serie or '',
                'numero':     compra.idcompra.numero or '',
                'referencia': compra.idcompra.referencia or '',
                'cantidad':   compra.cantidad or 0,
                'tipo':       'compra',
                'prioridad':  tipo_prioridad['compra']
            })

        # 6.c Ventas
        for venta in ventas:
            transacciones.append({
                'fecha':      venta.idfactura.fecha,
                'hora':       venta.idfactura.hora if hasattr(venta.idfactura, 'hora') else time(0, 0),
                'documento':  venta.idfactura.documen or '',
                'serie':      venta.idfactura.serie or '',
                'numero':     venta.idfactura.numero or '',
                'referencia': venta.idfactura.referencia or '',
                'cantidad':   -(venta.cantidad or 0),
                'tipo':       'venta',
                'prioridad':  tipo_prioridad['venta']
            })

        # 6.d Notas de Crédito
        for nc in ncr:
            transacciones.append({
                'fecha':      nc.idfactura.fecha,
                'hora':       nc.idfactura.hora if getattr(nc.idfactura, 'hora', None) else time(0, 0),
                'documento':  nc.idfactura.documen or '',
                'serie':      nc.idfactura.serie or '',
                'numero':     nc.idfactura.numero or '',
                'referencia': nc.idfactura.referencia or '',
                'cantidad':   (nc.cantidad or 0),
                'tipo':       'nota_credito',
                'prioridad':  tipo_prioridad['nota_credito']
            })

        # 6.e Guías Origen (SALIDAS)
        for guia in guias:
            transacciones.append({
                'fecha':      guia.idguiar.fecha,
                'hora':       guia.idguiar.hora if hasattr(guia.idguiar, 'hora') else time(0, 0),
                'documento':  guia.idguiar.docum or '',
                'serie':      guia.idguiar.serie or '',
                'numero':     guia.idguiar.numero or '',
                'referencia': guia.texto or '',
                'cantidad':   -(guia.cantidad or 0),
                'tipo':       'guia_origen',
                'prioridad':  tipo_prioridad['guia_origen']
            })

        # 6.f Guías Destino (ENTRADAS)
        for guia in guias_dest:
            transacciones.append({
                'fecha':      guia.idguiar.fecha,
                'hora':       getattr(guia.idguiar, 'hora', time(0, 0)),
                'documento':  guia.idguiar.docum or '',
                'serie':      guia.idguiar.serie or '',
                'numero':     guia.idguiar.numero or '',
                'referencia': guia.texto or '',
                'cantidad':   guia.cantidad or 0,
                'tipo':       'guia_destino',
                'prioridad':  tipo_prioridad['guia_destino']
            })

        # 6.g Orden Producción: Ingresos
        for ingreso in op_ingresos:
            transacciones.append({
                'fecha':      ingreso.fecha,
                'hora':       ingreso.idorden.hora if ingreso.idorden.hora else time(0, 0),
                'documento':  'ORDPROD',
                'serie':      '',
                'numero':     ingreso.idorden.idorden,
                'referencia': ingreso.idorden.referencia or '',
                'cantidad':   ingreso.produccion or 0,
                'tipo':       'op_ingreso',
                'prioridad':  tipo_prioridad['op_ingreso']
            })

        # 6.h Orden Producción: Salidas
        for salida in op_salidas:
            transacciones.append({
                'fecha':      salida.idorden.fecha,
                'hora':       salida.idorden.hora if salida.idorden.hora else time(0, 0),
                'documento':  'ORDPROD',
                'serie':      '',
                'numero':     salida.idorden.idorden,
                'referencia': salida.idorden.referencia or '',
                'cantidad':   -(salida.cantidad or 0),
                'tipo':       'op_salida',
                'prioridad':  tipo_prioridad['op_salida']
            })

        # 7. ORDENAR TRANSACCIONES (criterio actualizado)
        transacciones.sort(
            key=lambda x: (
                x['fecha'],
                x['prioridad'],
                0 if x['cantidad'] >= 0 else 1,
                x['hora'] or time(0, 0)
            )
        )

        # 8. Construir kardex_data
        inventory_balance = saldo_inicial
        kardex_data = []

        if saldo_inicial != 0:
            kardex_data.append({
                'fecha':           fecha_inicio,
                'hora':            None,
                'documento':       '',
                'serie':           '',
                'numero':          '',
                'referencia':      'Saldo inicial',
                'tipomovimiento':  '',
                'cantidad':        0,
                'saldoinventario': inventory_balance,
                'tipo':            99,
            })

        tipo_map = {
            'ajuste': 0,
            'compra': 1,
            'venta': 2,
            'guia_origen': 3,
            'guia_destino': 3,
            'op_ingreso': 4,
            'op_salida': 4,
            'nota_credito': 5,
        }

        for trans in transacciones:
            mov_tipo = trans['tipo']
            cantidad = trans['cantidad']

            # Determinar tipomovimiento y ajustar saldo
            if mov_tipo == 'ajuste':
                if trans.get('tipo_ope') in ['05', '16']:
                    # Tipos 05 y 16 siempre son ENTRADA
                    inventory_balance += abs(cantidad)
                    tipomovimiento = 'ENTRADA'
                elif trans.get('tipo_ope') == '17':
                    # Tipo 17: respetar el signo de la cantidad
                    if cantidad >= 0:
                        inventory_balance += cantidad
                        tipomovimiento = 'ENTRADA'
                    else:
                        inventory_balance += cantidad  # cantidad ya es negativa
                        tipomovimiento = 'SALIDA'
                else:
                    # Otros tipos son SALIDA
                    inventory_balance -= abs(cantidad)
                    tipomovimiento = 'SALIDA'
            elif mov_tipo == 'compra':
                inventory_balance += cantidad
                tipomovimiento = 'ENTRADA'
            elif mov_tipo == 'venta':
                inventory_balance += cantidad
                tipomovimiento = 'SALIDA'
            elif mov_tipo == 'nota_credito':
                inventory_balance += cantidad
                tipomovimiento = 'ENTRADA'
            elif mov_tipo == 'guia_destino':
                inventory_balance += cantidad
                tipomovimiento = 'ENTRADA'
            elif mov_tipo == 'guia_origen':
                inventory_balance += cantidad
                tipomovimiento = 'SALIDA'
            elif mov_tipo == 'op_ingreso':
                inventory_balance += cantidad
                tipomovimiento = 'ENTRADA'
            elif mov_tipo == 'op_salida':
                inventory_balance += cantidad
                tipomovimiento = 'SALIDA'
            else:
                inventory_balance += cantidad
                tipomovimiento = 'ENTRADA' if cantidad >= 0 else 'SALIDA'

            kardex_data.append({
                'fecha':           trans['fecha'],
                'hora':            trans.get('hora'),
                'documento':       trans['documento'],
                'serie':           trans['serie'],
                'numero':          trans['numero'],
                'referencia':      trans['referencia'],
                'tipomovimiento':  tipomovimiento,
                'cantidad':        abs(cantidad),
                'saldoinventario': inventory_balance,
                'tipo':            tipo_map.get(mov_tipo, 99),
            })

        # 9. Generar Excel
        with tempfile.NamedTemporaryFile(suffix='.xlsx', dir=settings.MEDIA_ROOT, delete=False) as temp_file:
            temp_path = temp_file.name

        workbook = xlsxwriter.Workbook(temp_path)
        worksheet = workbook.add_worksheet('Kardex')

        # Cabeceras
        headers = [
            'Código', 'Nombre', 'Unidad', 'Marca', 'Modelo',
            'Fecha', 'Hora', 'Documento', 'Serie', 'Número', 'Referencia',
            'Entradas', 'Salidas', 'Saldo Inventario'
        ]
        worksheet.write_row(0, 0, headers)

        # Escribir datos
        for row_num, row in enumerate(kardex_data, start=1):
            codigo = articulo.codigo
            nombre = articulo.nombre
            unidad = articulo.unidad.unidad
            marca  = articulo.marca
            modelo = articulo.modelo

            entrada = row['cantidad'] if row['tipomovimiento'] == 'ENTRADA' else ''
            salida  = row['cantidad'] if row['tipomovimiento'] == 'SALIDA'  else ''

            worksheet.write_row(row_num, 0, [
                codigo,
                nombre,
                unidad,
                marca,
                modelo,
                datetime.strptime(row['fecha'], '%Y-%m-%d').strftime('%d-%m-%Y') if isinstance(row['fecha'], str) else row['fecha'].strftime('%d-%m-%Y'),
                row['hora'].strftime('%H:%M:%S') if row.get('hora') else '',
                row['documento'],
                row['serie'],
                row['numero'],
                row['referencia'],
                entrada,
                salida,
                row['saldoinventario'],
            ])

        workbook.close()

        download_url = f'/{os.path.basename(temp_path)}'  
        return JsonResponse({'download_url': download_url})
    

class KardexValoradoExcelAPIView(APIView):
    """
    Versión actualizada usando el servicio
    """

    def post(self, request):
        idart = request.data.get('id')
        fecini = request.data.get('fecini')
        fecfin = request.data.get('fecfin')
        idsuc = request.data.get('idsucursal')

        if not (idart and fecini and fecfin and idsuc):
            return Response(
                {'error': 'Faltan parámetros: id, fecini, fecfin, idsucursal'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Usar el servicio
        excel_data = KardexExcelService.generar_excel_kardex_valorado(
            idarticulo=idart,
            fecha_inicio=fecini,
            fecha_fin=fecfin,
            idsucursal=idsuc
        )

        if not excel_data:
            return Response(
                {'error': 'No se encontraron datos para el artículo'},
                status=status.HTTP_404_NOT_FOUND
            )

        # Crear archivo temporal
        with tempfile.NamedTemporaryFile(
            suffix='.xlsx',
            dir=settings.MEDIA_ROOT,
            delete=False
        ) as tmp:
            path = tmp.name

        # Generar Excel
        KardexExcelService.crear_archivo_excel_kardex_valorado(excel_data, path)

        download_url = f'/{os.path.basename(path)}'  
        return JsonResponse({'download_url': download_url})


class KardexGeneralExcelAPIView(APIView):
    """
    Versión actualizada usando el servicio
    """

    def post(self, request):
        fecini = request.data.get('fecini')
        fecfin = request.data.get('fecfin')
        idsucursal = request.data.get('idsucursal')

        if not (fecini and fecfin and idsucursal):
            return Response(
                {'error': 'Faltan parámetros: fecini, fecfin, idsucursal'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Usar el servicio
        excel_data = KardexExcelService.generar_excel_kardex_general(
            fecha_inicio=fecini,
            fecha_fin=fecfin,
            idsucursal=idsucursal
        )

        # Crear archivo temporal
        with tempfile.NamedTemporaryFile(
            suffix='.xlsx',
            dir=settings.MEDIA_ROOT,
            delete=False
        ) as tmp:
            path = tmp.name

        # Generar Excel
        KardexExcelService.crear_archivo_excel_kardex_general(excel_data, path)

        download_url = f'/{os.path.basename(path)}'  
        return JsonResponse({'download_url': download_url})


class KardexGeneralExcelSinCabeceraAPIView(APIView):
    """
    Versión actualizada usando el servicio
    """

    def post(self, request):
        fecini = request.data.get('fecini')
        fecfin = request.data.get('fecfin')
        idsucursal = request.data.get('idsucursal')

        if not (fecini and fecfin and idsucursal):
            return Response(
                {'error': 'Faltan parámetros: fecini, fecfin, idsucursal'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Usar el servicio
        excel_data = KardexExcelService.generar_excel_kardex_general(
            fecha_inicio=fecini,
            fecha_fin=fecfin,
            idsucursal=idsucursal
        )

        # print(f"DATA RECIBIDA: {excel_data}")
        # Crear archivo temporal
        with tempfile.NamedTemporaryFile(
            suffix='.xlsx',
            dir=settings.MEDIA_ROOT,
            delete=False
        ) as tmp:
            path = tmp.name

        # Generar Excel
        KardexExcelService.crear_archivo_excel_kardex_general_con_tabla(excel_data, path)

        download_url = f'/{os.path.basename(path)}'  
        return JsonResponse({'download_url': download_url})


class KardexAPIPreVal(APIView):
    """
    Version corregida para cálculo preciso del saldo previo valorado
    """

    def post(self, request):
        def to_decimal_safe(value):
            if value is None or value == '':
                return Decimal('0')
            if isinstance(value, Decimal):
                return value
            try:
                return Decimal(str(value))
            except (InvalidOperation, TypeError, ValueError):
                return Decimal('0')

        # 1. Validaciones básicas
        idarticulo = request.data.get('id')
        fecha_inicio = request.data.get('fecini')
        fecha_fin = request.data.get('fecfin')
        idsucursal = request.data.get('idsucursal')

        if not all([idarticulo, fecha_inicio, fecha_fin, idsucursal]):
            return Response(
                {'error': 'Se requieren id, fecha de inicio, fecha de fin e idsucursal'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            articulo = Articulos.objects.get(idproduct=idarticulo)
        except Articulos.DoesNotExist:
            return Response(
                {'error': f'No se encontró el artículo con id {idarticulo}'},
                status=status.HTTP_404_NOT_FOUND
            )

        # Validar sucursal
        try:
            idx = int(idsucursal)
            if not (1 <= idx <= 9):
                raise ValueError
        except (ValueError, TypeError):
            return Response(
                {'error': 'idsucursal inválido. Debe ser un entero entre 1 y 9.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # 2. MAPA DE PRIORIDADES
        
        tipo_prioridad_map = {
            'ajuste_entrada': 0,      # ENTRADA: Prioridad más alta
            'compra': 1,
            'guia_destino': 2,
            'op_ingreso': 2,
            'nota_credito': 3,
            'ajuste_salida': 4,       # SALIDA: Después de todas las entradas
            'guia_origen': 5,
            'op_salida': 5,
            'venta': 6
        }

        # **VALORIZAR ÓRDENES DE PRODUCCIÓN DEL PERIODO**
        self._valorizar_ordenes_produccion_periodo(
            idarticulo, fecha_inicio, fecha_fin, idx, tipo_prioridad_map, to_decimal_safe
        )

        # OBTENER MOVIMIENTOS PREVIOS
        movimientos_prev = self._obtener_movimientos_previos(
            idarticulo, fecha_inicio, idx, tipo_prioridad_map, to_decimal_safe
        )
        
        # CALCULAR SALDO INICIAL
        resultado_saldo = self._calcular_saldo_inicial_valorado(
            movimientos_prev, fecha_inicio, fecha_fin, idarticulo, idx, 
            tipo_prioridad_map, to_decimal_safe
        )
        
        saldo_inicial = resultado_saldo['saldo_fisico']
        saldo_valorado_prev = resultado_saldo['saldo_valorado']
        costopro_inicial = resultado_saldo['costo_promedio']

        # OBTENER MOVIMIENTOS DEL PERIODO
        transacciones_periodo = self._obtener_transacciones_periodo(
            idarticulo, fecha_inicio, fecha_fin, idx, tipo_prioridad_map, to_decimal_safe
        )

        # ✅ NUEVO: PRE-PROCESAR GUÍAS ORIGEN
        self._preprocesar_guias_origen(transacciones_periodo, idarticulo, idx)

        # CONSTRUIR KARDEX FÍSICO (orden visual normal)
        kardex_data = self._construir_kardex_fisico(
            saldo_inicial, saldo_valorado_prev, costopro_inicial, 
            transacciones_periodo, fecha_inicio
        )

        # 7. Serializar y devolver
        serializer = KardexFisicoValSerializer(kardex_data, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)
    
    def _valorizar_ordenes_produccion_periodo(self, idarticulo, fecha_inicio, fecha_fin, 
                                               idsucursal, prioridad_map, to_decimal):
        """
        Valoriza todas las órdenes de producción del periodo
        que contengan el artículo (tanto en ingresos como salidas)
        """
        
        if isinstance(fecha_inicio, str):
            fecha_inicio = datetime.strptime(fecha_inicio, '%Y-%m-%d').date()
        if isinstance(fecha_fin, str):
            fecha_fin = datetime.strptime(fecha_fin, '%Y-%m-%d').date()

        # Identificar órdenes que afectan al artículo en el periodo
        ordenes_con_salidas = DetOrdenProdSalida.objects.filter(
            idproduct=idarticulo,
            idorden__fecha__range=[fecha_inicio, fecha_fin],
            idorden__idsucursal=idsucursal
        ).values_list('idorden', flat=True).distinct()

        ordenes_con_ingresos = DetOrdenProdIngreso.objects.filter(
            idproduct=idarticulo,
            fecha__range=[fecha_inicio, fecha_fin],
            idorden__idsucursal=idsucursal
        ).values_list('idorden', flat=True).distinct()

        # Unir ambas listas
        ordenes_ids = set(ordenes_con_salidas) | set(ordenes_con_ingresos)

        if not ordenes_ids:
            return  # No hay órdenes que valorizar

        # Obtener órdenes completas ordenadas por fecha
        ordenes = OrdenProduccion.objects.filter(
            idorden__in=ordenes_ids
        ).exclude(estado='ANU').order_by('fecha', 'hora')

        # Valorizar cada orden
        for orden in ordenes:
            try:
                self._valorizar_orden_produccion(orden, idsucursal, prioridad_map, to_decimal)
            except Exception as e:
                # Log del error pero continuar con las demás órdenes
                print(f"Error valorizando orden {orden.idorden}: {str(e)}")
                continue

    @transaction.atomic
    def _valorizar_orden_produccion(self, orden, idsucursal, prioridad_map, to_decimal):
        """
        Valoriza una orden de producción específica
        Calcula costos de materias primas y productos terminados
        """
        
        # 1. VALORIZAR MATERIAS PRIMAS (SALIDAS)
        materias_primas = DetOrdenProdSalida.objects.filter(
            idorden=orden
        ).select_related('idproduct')

        suma_total_mp = Decimal('0')

        for mp in materias_primas:
            # Obtener costo promedio a la fecha de la orden
            costo_promedio = self._obtener_costo_promedio_a_fecha(
                mp.idproduct.idproduct,
                orden.fecha,
                idsucursal,
                prioridad_map,
                to_decimal
            )

            cantidad = to_decimal(mp.cantidad)
            costouni = costo_promedio
            total = costouni * cantidad

            # Actualizar en BD solo si el costo es válido
            if costouni >= 0:
                mp.costouni = costouni
                mp.total = total

                print(f"Obtenidos costo unitario {costouni}, cantidad {mp.cantidad} y total {total} de articulo {mp.idproduct.nombre} de la orden de produccion {orden.idorden}, fecha: {orden.fecha}")                
                mp.save(update_fields=['costouni', 'total'])
                suma_total_mp += total

        # 2. VALORIZAR PRODUCTOS TERMINADOS (INGRESOS)
        productos_terminados = DetOrdenProdIngreso.objects.filter(
            idorden=orden
        ).select_related('idproduct')

        suma_produccion_merma = Decimal('0')

        # Calcular suma total de producción + merma
        for pt in productos_terminados:
            produccion = to_decimal(pt.produccion)
            mermas = to_decimal(pt.mermas)
            suma_produccion_merma += (produccion + mermas)

        # Calcular costo unitario del producto terminado
        if suma_produccion_merma > 0 and suma_total_mp > 0:
            costouni_pt = (suma_total_mp / suma_produccion_merma).quantize(Decimal('0.00001'))
        else:
            costouni_pt = Decimal('0')

        # Aplicar a cada producto terminado
        for pt in productos_terminados:
            produccion = to_decimal(pt.produccion)
            mermas = to_decimal(pt.mermas)
            total_pt = costouni_pt * (produccion + mermas)

            # Actualizar en BD
            pt.costounip = costouni_pt
            pt.total = total_pt
            print(f"costo unitario:{pt.costounip} \n merma:{mermas}")
            pt.save(update_fields=['costounip', 'total'])
        
        # DEBUG: Imprimir resultado de valorización (opcional, quitar en producción)
        # print(f"OP {orden.idorden} valorizada: suma_MP={suma_total_mp}, suma_prod+merma={suma_produccion_merma}, costo_unit={costouni_pt}")

    def _obtener_costo_promedio_a_fecha(self, idarticulo, fecha_limite, idsucursal, 
                                                   prioridad_map, to_decimal):
        """
        Método CORREGIDO: Usa lógica consistente con KardexValoradoAPIView
        Para salidas: precio_unitario = None (no Decimal('0'))
        """
        from datetime import datetime, time
        from django.db.models import Q
        
        if isinstance(fecha_limite, str):
            fecha_limite = datetime.strptime(fecha_limite, '%Y-%m-%d').date()

        movimientos = []

        # COMPRAS
        compras = Detcompra.objects.filter(
            idproduct=idarticulo,
            idcompra__fecemi__lt=fecha_limite,
            idcompra__idsucursal=idsucursal
        ).exclude(idcompra__estado='ANU')

        for c in compras:
            cantidad = to_decimal(c.cantidad)
            precio = to_decimal(c.precio)
            flete = to_decimal(c.flete)
            otros = to_decimal(c.otros)
            tcambio = to_decimal(getattr(c.idcompra, 'tcambio', 1))
            
            flete_unitario = (flete / cantidad) if cantidad != 0 else Decimal('0')
            otros_unitario = (otros / cantidad) if cantidad != 0 else Decimal('0')
            precompra = (precio + flete_unitario + otros_unitario) * tcambio
            
            movimientos.append({
                'fecha': c.idcompra.fecemi,
                'hora': getattr(c.idcompra, 'hora', time(0,0)),
                'tipo': 'compra',
                'cantidad': cantidad,
                'precio_unitario': precompra,
                'valor_total': precompra * cantidad,
                'prioridad': prioridad_map['compra']
            })

        # VENTAS - CORREGIDO: precio_unitario = None
        ventas = Detfactu.objects.filter(
            idproduct=idarticulo,
            idfactura__fecha__lt=fecha_limite,
            idfactura__idsucursal=idsucursal
        ).exclude(
            Q(idfactura__estado='ANU') |
            Q(idfactura__documen='NCR')
        )

        for v in ventas:
            cantidad = to_decimal(v.cantidad)
            movimientos.append({
                'fecha': v.idfactura.fecha,
                'hora': getattr(v.idfactura, 'hora', time(0,0)),
                'tipo': 'venta',
                'cantidad': cantidad,
                'precio_unitario': None,  # CORRECCIÓN: None en lugar de Decimal('0')
                'valor_total': None,      # CORRECCIÓN: None
                'prioridad': prioridad_map['venta']
            })

        # NOTAS DE CRÉDITO - CORREGIDO
        ncr = Detfactu.objects.filter(
            idproduct=idarticulo,
            idfactura__fecha__lt=fecha_limite,
            idfactura__idsucursal=idsucursal,
            idfactura__documen='NCR'
        ).exclude(
            Q(idfactura__motivo__in=['03', '04', '05', '08', '09', '13']) |
            Q(idfactura__estado='ANU')
        )

        for nc in ncr:
            cantidad = to_decimal(nc.cantidad)
            movimientos.append({
                'fecha': nc.idfactura.fecha,
                'hora': getattr(nc.idfactura, 'hora', time(0,0)),
                'tipo': 'nota_credito',
                'cantidad': cantidad,
                'precio_unitario': None,  # CORRECCIÓN: None
                'valor_total': None,      # CORRECCIÓN: None
                'prioridad': prioridad_map['nota_credito']
            })

        # AJUSTES - CORREGIDO
        ajustes = Detajuste.objects.filter(
            idproduct=idarticulo,
            idajuste__fecha__lt=fecha_limite,
            idajuste__idsucursal=idsucursal
        ).exclude(idajuste__estado='ANU')

        for aj in ajustes:
            cantidad = to_decimal(aj.cantidad)
            valunit = to_decimal(aj.valunit)
            tipo_ope = getattr(aj.idajuste, 'tipo_ope', None)
            
            if tipo_ope in ['02','05', '16']:
                movimientos.append({
                    'fecha': aj.idajuste.fecha,
                    'hora': getattr(aj.idajuste, 'hora', time(0,0)),
                    'tipo': 'ajuste_entrada',
                    'cantidad': abs(cantidad),
                    'precio_unitario': valunit,
                    'valor_total': valunit * abs(cantidad) if valunit > 0 else None,
                    'prioridad': prioridad_map['ajuste_entrada']
                })
            elif tipo_ope == '17':
                if cantidad >= 0:
                    movimientos.append({
                        'fecha': aj.idajuste.fecha,
                        'hora': getattr(aj.idajuste, 'hora', time(0,0)),
                        'tipo': 'ajuste_entrada',
                        'cantidad': abs(cantidad),
                        'precio_unitario': valunit,
                        'valor_total': valunit * abs(cantidad) if valunit > 0 else None,
                        'prioridad': prioridad_map['ajuste_entrada']
                    })
                else:
                    movimientos.append({
                        'fecha': aj.idajuste.fecha,
                        'hora': getattr(aj.idajuste, 'hora', time(0,0)),
                        'tipo': 'ajuste_salida',
                        'cantidad': abs(cantidad),
                        'precio_unitario': None,  # CORRECCIÓN: None
                        'valor_total': None,      # CORRECCIÓN: None
                        'prioridad': prioridad_map['ajuste_salida']
                    })
            else:
                movimientos.append({
                    'fecha': aj.idajuste.fecha,
                    'hora': getattr(aj.idajuste, 'hora', time(0,0)),
                    'tipo': 'ajuste_salida',
                    'cantidad': abs(cantidad),
                    'precio_unitario': None,  # CORRECCIÓN: None
                    'valor_total': None,      # CORRECCIÓN: None
                    'prioridad': prioridad_map['ajuste_salida']
                })

        # GUIAS ORIGEN - CORREGIDO
        guias = Detguia.objects.filter(
            idproduct=idarticulo,
            idguiar__fecha__lt=fecha_limite,
            idguiar__idsucursal=idsucursal
        ).exclude(
            Q(idguiar__motivo__in=['01','14']) |
            Q(idguiar__estado='ANU')
        )

        for g in guias:
            cantidad = to_decimal(g.cantidad)
            movimientos.append({
                'fecha': g.idguiar.fecha,
                'hora': getattr(g.idguiar, 'hora', time(0,0)),
                'tipo': 'guia_origen',
                'cantidad': cantidad,
                'precio_unitario': None,  # CORRECCIÓN: None
                'valor_total': None,      # CORRECCIÓN: None
                'prioridad': prioridad_map['guia_origen']
            })

        # GUIAS DESTINO - Usar costo si existe
        guias_dest = Detguia.objects.filter(
            idproduct=idarticulo,
            idguiar__fecha__lt=fecha_limite,
            idguiar__idsucursal_destino=idsucursal
        ).exclude(idguiar__estado='ANU')

        for g in guias_dest:
            cantidad = to_decimal(g.cantidad)
            costo_guia = to_decimal(g.costo)  # Usar costo de guía si existe
            
            movimientos.append({
                'fecha': g.idguiar.fecha,
                'hora': getattr(g.idguiar, 'hora', time(0,0)),
                'tipo': 'guia_destino',
                'cantidad': cantidad,
                'precio_unitario': costo_guia if costo_guia > 0 else Decimal('0'),
                'valor_total': (costo_guia * cantidad) if costo_guia > 0 else None,
                'prioridad': prioridad_map['guia_destino']
            })

        # OP INGRESOS (solo anteriores con costo calculado)
        op_ingresos = DetOrdenProdIngreso.objects.filter(
            idproduct=idarticulo,
            fecha__lt=fecha_limite,
            idorden__idsucursal=idsucursal
        ).select_related('idorden')

        for opi in op_ingresos:
            produccion = to_decimal(opi.produccion)
            costounip = to_decimal(opi.costounip)
            
            movimientos.append({
                'fecha': opi.fecha,
                'hora': getattr(opi.idorden, 'hora', time(0,0)),
                'tipo': 'op_ingreso',
                'cantidad': produccion,
                'precio_unitario': costounip,
                'valor_total': costounip * produccion if costounip > 0 else None,
                'prioridad': prioridad_map['op_ingreso']
            })

        # OP SALIDAS - CORREGIDO
        op_salidas = DetOrdenProdSalida.objects.filter(
            idproduct=idarticulo,
            idorden__fecha__lt=fecha_limite,
            idorden__idsucursal=idsucursal
        )

        for ops in op_salidas:
            cantidad = to_decimal(ops.cantidad)
            movimientos.append({
                'fecha': ops.idorden.fecha,
                'hora': getattr(ops.idorden, 'hora', time(0,0)),
                'tipo': 'op_salida',
                'cantidad': cantidad,
                'precio_unitario': None,  # CORRECCIÓN: None
                'valor_total': None,      # CORRECCIÓN: None
                'prioridad': prioridad_map['op_salida']
            })

        # ORDENAR
        movimientos.sort(key=lambda x: (
            x['fecha'], 
            x['hora'] or time(0,0), 
            x['prioridad']
        ))

        # Calcular costo promedio con lógica CORREGIDA
        inventario_fisico = Decimal('0')
        inventario_valorado = Decimal('0')
        costo_promedio = Decimal('0')

        tipos_entrada = {'compra', 'ajuste_entrada', 'nota_credito', 'guia_destino', 'op_ingreso'}
        tipos_salida = {'venta', 'ajuste_salida', 'guia_origen', 'op_salida'}

        for mov in movimientos:
            tipo = mov['tipo']
            cantidad = abs(mov['cantidad'])
            precio_unitario = mov['precio_unitario']
            valor_total = mov['valor_total']

            # Cantidad antes de la operación
            prev_qty = inventario_fisico

            if tipo == 'compra':
                inventario_fisico += cantidad
                inventario_valorado += valor_total

            elif tipo == 'ajuste_entrada':
                inventario_fisico += cantidad
                # Usar precio_unitario si existe y es > 0, sino usar costo_promedio
                if precio_unitario and precio_unitario > Decimal('0'):
                    inventario_valorado += (precio_unitario * cantidad)
                else:
                    inventario_valorado += (costo_promedio * cantidad)

            elif tipo in {'guia_destino', 'nota_credito', 'op_ingreso'}:
                inventario_fisico += cantidad
                # Usar precio_unitario si existe y es > 0, sino usar costo_promedio
                if precio_unitario and precio_unitario > Decimal('0'):
                    inventario_valorado += (precio_unitario * cantidad)
                else:
                    inventario_valorado += (costo_promedio * cantidad)

            elif tipo in tipos_salida:
                inventario_fisico -= cantidad
                inventario_valorado -= (costo_promedio * cantidad)

            # Actualizar costo promedio
            inventario_valorado = inventario_valorado.quantize(Decimal('0.00001'))
            
            if abs(inventario_valorado) < Decimal('0.01'):
                inventario_valorado = Decimal('0')
            
            if inventario_fisico > 0:
                costo_promedio = (inventario_valorado / inventario_fisico).quantize(Decimal('0.00001'))
            else:
                # Si no hay stock después de la operación
                if prev_qty <= Decimal('0') and tipo in {'compra', 'ajuste_entrada'}:
                    # Si era stock 0 y viene una entrada, usar precio de esa entrada
                    if precio_unitario and precio_unitario > Decimal('0'):
                        costo_promedio = precio_unitario
                    else:
                        costo_promedio = costo_promedio
                else:
                    # Mantener costo_promedio anterior
                    costo_promedio = costo_promedio

        return costo_promedio


    def _obtener_movimientos_hasta_fecha(self, idarticulo, fecha_limite, sucursal, 
                                          prioridad_map, to_decimal):
        """
        Obtiene todos los movimientos ordenados hasta una fecha específica
        IMPORTANTE: Excluye movimientos de OP para evitar recursión infinita
        """
        
        movimientos = []

        # COMPRAS
        compras = Detcompra.objects.filter(
            idproduct=idarticulo,
            idcompra__fecemi__lt=fecha_limite,
            idcompra__idsucursal=sucursal
        ).exclude(idcompra__estado='ANU')

        for c in compras:
            cantidad = to_decimal(c.cantidad)
            precio = to_decimal(c.precio)
            flete = to_decimal(c.flete)
            otros = to_decimal(c.otros)
            tcambio = to_decimal(getattr(c.idcompra, 'tcambio', 1))
            
            flete_unitario = (flete / cantidad) if cantidad != 0 else Decimal('0')
            otros_unitario = (otros / cantidad) if cantidad != 0 else Decimal('0')
            # precompra = (precio + flete_unitario) * tcambio
            # Sumar todos los conceptos
            precompra = (precio + flete_unitario + otros_unitario) * tcambio  # ← MODIFICADO
            
            movimientos.append({
                'fecha': c.idcompra.fecemi,
                'hora': getattr(c.idcompra, 'hora', time(0,0)),
                'tipo': 'compra',
                'cantidad': cantidad,
                'precio_unitario': precompra,
                'valor_total': precompra * cantidad,
                'prioridad': prioridad_map['compra']
            })

        # VENTAS
        ventas = Detfactu.objects.filter(
            idproduct=idarticulo,
            idfactura__fecha__lt=fecha_limite,
            idfactura__idsucursal=sucursal
        ).exclude(
            Q(idfactura__estado='ANU') |
            Q(idfactura__documen='NCR')
        )

        for v in ventas:
            cantidad = to_decimal(v.cantidad)
            movimientos.append({
                'fecha': v.idfactura.fecha,
                'hora': getattr(v.idfactura, 'hora', time(0,0)),
                'tipo': 'venta',
                'cantidad': cantidad,
                'precio_unitario': Decimal('0'),
                'valor_total': None,
                'prioridad': prioridad_map['venta']
            })

        # NOTAS DE CRÉDITO
        ncr = Detfactu.objects.filter(
            idproduct=idarticulo,
            idfactura__fecha__lt=fecha_limite,
            idfactura__idsucursal=sucursal,
            idfactura__documen='NCR'
        ).exclude(
            Q(idfactura__motivo__in=['03', '04', '05', '08', '09', '13']) |
            Q(idfactura__estado='ANU')
        )

        for nc in ncr:
            cantidad = to_decimal(nc.cantidad)
            movimientos.append({
                'fecha': nc.idfactura.fecha,
                'hora': getattr(nc.idfactura, 'hora', time(0,0)),
                'tipo': 'nota_credito',
                'cantidad': cantidad,
                'precio_unitario': Decimal('0'),
                'valor_total': None,
                'prioridad': prioridad_map['nota_credito']
            })

        # AJUSTES
        ajustes = Detajuste.objects.filter(
            idproduct=idarticulo,
            idajuste__fecha__lt=fecha_limite,
            idajuste__idsucursal=sucursal
        ).exclude(idajuste__estado='ANU')

        for aj in ajustes:
            cantidad = to_decimal(aj.cantidad)
            valunit = to_decimal(aj.valunit)
            tipo_ope = getattr(aj.idajuste, 'tipo_ope', None)
            
            if tipo_ope in ['02','05', '16']:
                movimientos.append({
                    'fecha': aj.idajuste.fecha,
                    'hora': getattr(aj.idajuste, 'hora', time(0,0)),
                    'tipo': 'ajuste_entrada',
                    'cantidad': abs(cantidad),
                    'precio_unitario': valunit,
                    'valor_total': valunit * abs(cantidad) if valunit > 0 else None,
                    'prioridad': prioridad_map['ajuste_entrada']
                })
            elif tipo_ope == '17':
                # Conversiones: determinar por el signo
                if cantidad >= 0:
                    movimientos.append({
                        'fecha': aj.idajuste.fecha,
                        'hora': getattr(aj.idajuste, 'hora', time(0,0)),
                        'tipo': 'ajuste_entrada',
                        'cantidad': abs(cantidad),
                        'precio_unitario': valunit,
                        'valor_total': valunit * abs(cantidad) if valunit > 0 else None,
                        'prioridad': prioridad_map['ajuste_entrada']
                    })
                else:
                    movimientos.append({
                        'fecha': aj.idajuste.fecha,
                        'hora': getattr(aj.idajuste, 'hora', time(0,0)),
                        'tipo': 'ajuste_salida',
                        'cantidad': abs(cantidad),
                        'precio_unitario': Decimal('0'),
                        'valor_total': None,
                        'prioridad': prioridad_map['ajuste_salida']
                    })
            else:
                movimientos.append({
                    'fecha': aj.idajuste.fecha,
                    'hora': getattr(aj.idajuste, 'hora', time(0,0)),
                    'tipo': 'ajuste_salida',
                    'cantidad': abs(cantidad),
                    'precio_unitario': Decimal('0'),
                    'valor_total': None,
                    'prioridad': prioridad_map['ajuste_salida']
                })
        # GUIAS ORIGEN
        guias = Detguia.objects.filter(
            idproduct=idarticulo,
            idguiar__fecha__lt=fecha_limite,
            idguiar__idsucursal=sucursal
        ).exclude(
            Q(idguiar__motivo__in=['01','14']) |
            Q(idguiar__estado='ANU')
        )

        for g in guias:
            cantidad = to_decimal(g.cantidad)
            movimientos.append({
                'fecha': g.idguiar.fecha,
                'hora': getattr(g.idguiar, 'hora', time(0,0)),
                'tipo': 'guia_origen',
                'cantidad': cantidad,
                'precio_unitario': Decimal('0'),
                'valor_total': None,
                'prioridad': prioridad_map['guia_origen']
            })

        # GUIAS DESTINO
        guias_dest = Detguia.objects.filter(
            idproduct=idarticulo,
            idguiar__fecha__lt=fecha_limite,
            idguiar__idsucursal_destino=sucursal
        ).exclude(idguiar__estado='ANU')

        for g in guias_dest:
            cantidad = to_decimal(g.cantidad)
            costo_guia = to_decimal(g.costo)  # Traer el costo registrado
            
            movimientos.append({
                'fecha': g.idguiar.fecha,
                'hora': getattr(g.idguiar, 'hora', time(0,0)),
                'tipo': 'guia_destino',
                'cantidad': cantidad,
                'precio_unitario': costo_guia if costo_guia > 0 else Decimal('0'),
                'valor_total': (costo_guia * cantidad) if costo_guia > 0 else None,
                'prioridad': prioridad_map['guia_destino']
            })

        # ORDEN PRODUCCIÓN INGRESOS (SOLO ANTERIORES, CON COSTO YA CALCULADO)
        op_ingresos = DetOrdenProdIngreso.objects.filter(
            idproduct=idarticulo,
            fecha__lt=fecha_limite,
            idorden__idsucursal=sucursal
        ).select_related('idorden')

        for opi in op_ingresos:
            produccion = to_decimal(opi.produccion)
            costounip = to_decimal(opi.costounip)
            
            movimientos.append({
                'fecha': opi.fecha,
                'hora': getattr(opi.idorden, 'hora', time(0,0)),
                'tipo': 'op_ingreso',
                'cantidad': produccion,
                'precio_unitario': costounip,
                'valor_total': costounip * produccion if costounip > 0 else None,
                'prioridad': prioridad_map['op_ingreso']
            })

        # ORDEN PRODUCCIÓN SALIDAS (SOLO ANTERIORES)
        op_salidas = DetOrdenProdSalida.objects.filter(
            idproduct=idarticulo,
            idorden__fecha__lt=fecha_limite,
            idorden__idsucursal=sucursal
        )

        for ops in op_salidas:
            cantidad = to_decimal(ops.cantidad)
            movimientos.append({
                'fecha': ops.idorden.fecha,
                'hora': getattr(ops.idorden, 'hora', time(0,0)),
                'tipo': 'op_salida',
                'cantidad': cantidad,
                'precio_unitario': Decimal('0'),
                'valor_total': None,
                'prioridad': prioridad_map['op_salida']
            })

        # ORDENAR
        movimientos.sort(key=lambda x: (
            x['fecha'], 
            x['hora'] or time(0,0), 
            x['prioridad']
        ))

        return movimientos

    def _obtener_movimientos_previos(self, idarticulo, fecha_inicio, sucursal, prioridad_map, to_decimal):
        """Obtiene y procesa movimientos anteriores a fecha_inicio"""
        
        if isinstance(fecha_inicio, str):
            fecha_inicio = datetime.strptime(fecha_inicio, '%Y-%m-%d').date()
        
        movimientos_prev = []

        # COMPRAS PREVIAS
        compras_antes = Detcompra.objects.filter(
            idproduct=idarticulo,
            idcompra__fecemi__lt=fecha_inicio,
            idcompra__idsucursal=sucursal
        ).exclude(idcompra__estado='ANU')

        for c in compras_antes:
            cantidad = to_decimal(c.cantidad)
            precio = to_decimal(c.precio)
            flete = to_decimal(c.flete)
            otros = to_decimal(c.otros)
            tcambio = to_decimal(getattr(c.idcompra, 'tcambio', 1))
            
            flete_unitario = (flete / cantidad) if cantidad != 0 else Decimal('0')
            otros_unitario = (otros / cantidad) if cantidad != 0 else Decimal('0')
            # precompra = (precio + flete_unitario) * tcambio
            # Sumar todos los conceptos
            precompra = (precio + flete_unitario + otros_unitario) * tcambio  # ← MODIFICADO
            
            movimientos_prev.append({
                'fecha': c.idcompra.fecemi,
                'hora': getattr(c.idcompra, 'hora', time(0,0)),
                'tipo': 'compra',
                'cantidad': cantidad,  # POSITIVO
                'precio_unitario': precompra,
                'valor_total': precompra * cantidad,
                'prioridad': prioridad_map['compra']
            })

        # VENTAS PREVIAS
        ventas_antes = Detfactu.objects.filter(
            idproduct=idarticulo,
            idfactura__fecha__lt=fecha_inicio,
            idfactura__idsucursal=sucursal
        ).exclude(
            Q(idfactura__estado='ANU') |
            Q(idfactura__documen='NCR')
        )

        for v in ventas_antes:
            cantidad = to_decimal(v.cantidad)
            movimientos_prev.append({
                'fecha': v.idfactura.fecha,
                'hora': getattr(v.idfactura, 'hora', time(0,0)),
                'tipo': 'venta',
                'cantidad': cantidad,  # POSITIVO (será procesado como salida)
                'precio_unitario': Decimal('0'),
                'valor_total': None,
                'prioridad': prioridad_map['venta']
            })

        # NOTAS DE CRÉDITO PREVIAS
        ncr_antes = Detfactu.objects.filter(
            idproduct=idarticulo,
            idfactura__fecha__lt=fecha_inicio,
            idfactura__idsucursal=sucursal,
            idfactura__documen='NCR'
        ).exclude(
            Q(idfactura__motivo__in=['03', '04', '05', '08', '09', '13']) |
            Q(idfactura__estado='ANU')
        )

        for nc in ncr_antes:
            cantidad = to_decimal(nc.cantidad)
            movimientos_prev.append({
                'fecha': nc.idfactura.fecha,
                'hora': getattr(nc.idfactura, 'hora', time(0,0)),
                'tipo': 'nota_credito',
                'cantidad': cantidad,  # POSITIVO
                'precio_unitario': Decimal('0'),
                'valor_total': None,
                'prioridad': prioridad_map['nota_credito']
            })

        # AJUSTES PREVIOS
        ajustes_antes = Detajuste.objects.filter(
            idproduct=idarticulo,
            idajuste__fecha__lt=fecha_inicio,
            idajuste__idsucursal=sucursal
        ).exclude(idajuste__estado='ANU')

        
        for aj in ajustes_antes:
            cantidad = to_decimal(aj.cantidad)
            valunit = to_decimal(aj.valunit)
            tipo_ope = getattr(aj.idajuste, 'tipo_ope', None)
            
            if tipo_ope in ['02','05', '16']:
                movimientos_prev.append({
                    'fecha': aj.idajuste.fecha,
                    'hora': getattr(aj.idajuste, 'hora', time(0,0)),
                    'tipo': 'ajuste_entrada',
                    'cantidad': abs(cantidad),
                    'precio_unitario': valunit,
                    'valor_total': valunit * abs(cantidad) if valunit > 0 else None,
                    'tipo_ope': tipo_ope,
                    'prioridad': prioridad_map['ajuste_entrada']
                })
            elif tipo_ope == '17':
                # Conversiones: determinar por el signo
                if cantidad >= 0:
                    movimientos_prev.append({
                        'fecha': aj.idajuste.fecha,
                        'hora': getattr(aj.idajuste, 'hora', time(0,0)),
                        'tipo': 'ajuste_entrada',
                        'cantidad': abs(cantidad),
                        'precio_unitario': valunit,
                        'valor_total': valunit * abs(cantidad) if valunit > 0 else None,
                        'tipo_ope': tipo_ope,
                        'prioridad': prioridad_map['ajuste_entrada']
                    })
                else:
                    movimientos_prev.append({
                        'fecha': aj.idajuste.fecha,
                        'hora': getattr(aj.idajuste, 'hora', time(0,0)),
                        'tipo': 'ajuste_salida',
                        'cantidad': abs(cantidad),
                        'precio_unitario': Decimal('0'),
                        'valor_total': None,
                        'tipo_ope': tipo_ope,
                        'prioridad': prioridad_map['ajuste_salida']
                    })
            else:
                movimientos_prev.append({
                    'fecha': aj.idajuste.fecha,
                    'hora': getattr(aj.idajuste, 'hora', time(0,0)),
                    'tipo': 'ajuste_salida',
                    'cantidad': abs(cantidad),
                    'precio_unitario': Decimal('0'),
                    'valor_total': None,
                    'tipo_ope': tipo_ope,
                    'prioridad': prioridad_map['ajuste_salida']
                })
        # GUIAS ORIGEN PREVIAS (SALIDA)
        guias_antes = Detguia.objects.filter(
            idproduct=idarticulo,
            idguiar__fecha__lt=fecha_inicio,
            idguiar__idsucursal=sucursal
        ).exclude(
            Q(idguiar__motivo__in=['01','14']) |
            Q(idguiar__estado='ANU')
        )

        for g in guias_antes:
            cantidad = to_decimal(g.cantidad)
            movimientos_prev.append({
                'fecha': g.idguiar.fecha,
                'hora': getattr(g.idguiar, 'hora', time(0,0)),
                'tipo': 'guia_origen',
                'cantidad': cantidad,  # POSITIVO
                'precio_unitario': Decimal('0'),
                'valor_total': None,
                'prioridad': prioridad_map['guia_origen']
            })

        # GUIAS DESTINO PREVIAS (ENTRADA)
        guias_antes_dest = Detguia.objects.filter(
            idproduct=idarticulo,
            idguiar__fecha__lt=fecha_inicio,
            idguiar__idsucursal_destino=sucursal
        ).exclude(idguiar__estado='ANU')

        for g in guias_antes_dest:
            cantidad = to_decimal(g.cantidad)
            movimientos_prev.append({
                'fecha': g.idguiar.fecha,
                'hora': getattr(g.idguiar, 'hora', time(0,0)),
                'tipo': 'guia_destino',
                'cantidad': cantidad,  # POSITIVO
                'precio_unitario': Decimal('0'),
                'valor_total': None,
                'prioridad': prioridad_map['guia_destino']
            })

        # ORDEN PRODUCCIÓN INGRESOS
        op_ingresos_antes = DetOrdenProdIngreso.objects.filter(
            idproduct=idarticulo,
            fecha__lt=fecha_inicio,
            idorden__idsucursal=sucursal
        )

        for opi in op_ingresos_antes:
            produccion = to_decimal(opi.produccion)
            movimientos_prev.append({
                'fecha': opi.fecha,
                'hora': getattr(opi.idorden, 'hora', time(0,0)),
                'tipo': 'op_ingreso',
                'cantidad': produccion,  # POSITIVO
                'precio_unitario': Decimal('0'),
                'valor_total': None,
                'prioridad': prioridad_map['op_ingreso']
            })

        # ORDEN PRODUCCIÓN SALIDAS
        op_salidas_antes = DetOrdenProdSalida.objects.filter(
            idproduct=idarticulo,
            idorden__fecha__lt=fecha_inicio,
            idorden__idsucursal=sucursal
        )

        for ops in op_salidas_antes:
            cantidad = to_decimal(ops.cantidad)
            movimientos_prev.append({
                'fecha': ops.idorden.fecha,
                'hora': getattr(ops.idorden, 'hora', time(0,0)),
                'tipo': 'op_salida',
                'cantidad': cantidad,  # POSITIVO
                'precio_unitario': Decimal('0'),
                'valor_total': None,
                'prioridad': prioridad_map['op_salida']
            })

        # ORDENAR POR FECHA, HORA Y PRIORIDAD
        movimientos_prev.sort(key=lambda x: (
            x['fecha'], 
            x['hora'] or time(0,0), 
            x['prioridad']
        ))

        return movimientos_prev
    
    def _calcular_saldo_inicial_valorado(self, movimientos_prev, fecha_inicio, fecha_fin, 
                                         idarticulo, sucursal, prioridad_map, to_decimal):
        """
        Calcula el saldo inicial SOLO con movimientos previos a fecha_inicio
        CORRECCIÓN: Todas las cantidades vienen POSITIVAS, el tipo define si es entrada/salida
        """
        
        if isinstance(fecha_inicio, str):
            fecha_inicio = datetime.strptime(fecha_inicio, '%Y-%m-%d').date()
        if isinstance(fecha_fin, str):
            fecha_fin = datetime.strptime(fecha_fin, '%Y-%m-%d').date()
        
        # FILTRAR SOLO MOVIMIENTOS ANTERIORES A fecha_inicio
        movimientos_previos_filtrados = [
            mov for mov in movimientos_prev 
            if mov['fecha'] < fecha_inicio
        ]
        
        inventario_fisico_previo = Decimal('0')
        inventario_valorado_previo = Decimal('0')
        costo_promedio_previo = Decimal('0')

        # Tipos de movimiento
        tipos_entrada = {'compra', 'ajuste_entrada', 'nota_credito', 'guia_destino', 'op_ingreso'}
        tipos_salida = {'venta', 'ajuste_salida', 'guia_origen', 'op_salida'}

        for mov in movimientos_previos_filtrados:
            tipo = mov['tipo']
            cantidad = abs(mov['cantidad'])  # Forzar positivo
            precio_unitario = mov['precio_unitario']
            valor_total = mov['valor_total']

            entrada_valorada = Decimal('0')
            salida_valorada = Decimal('0')

            # LÓGICA DE VALORIZACIÓN
            if tipo == 'compra':
                # Compras siempre traen valor_total calculado
                entrada_valorada = valor_total
                inventario_fisico_previo += cantidad
                inventario_valorado_previo += entrada_valorada

            elif tipo == 'ajuste_entrada':
                # Ajustes entrada: usar precio si existe, sino costo promedio
                if valor_total is not None and valor_total > 0:
                    entrada_valorada = valor_total
                else:
                    entrada_valorada = costo_promedio_previo * cantidad
                
                inventario_fisico_previo += cantidad
                inventario_valorado_previo += entrada_valorada

            elif tipo in tipos_salida:
                # Todas las salidas usan costo promedio
                salida_valorada = costo_promedio_previo * cantidad
                inventario_fisico_previo -= cantidad
                inventario_valorado_previo -= salida_valorada

            elif tipo in {'nota_credito', 'guia_destino', 'op_ingreso'}:
                # Entradas sin precio: usan costo promedio
                entrada_valorada = costo_promedio_previo * cantidad
                inventario_fisico_previo += cantidad
                inventario_valorado_previo += entrada_valorada

            # ACTUALIZAR COSTO PROMEDIO
            if inventario_fisico_previo > 0:
                costo_promedio_previo = (inventario_valorado_previo / inventario_fisico_previo).quantize(Decimal('0.00001'))
            else:
                costo_promedio_previo = Decimal('0')
            
            # Prevenir saldos valorados negativos
            if inventario_valorado_previo < 0:
                inventario_valorado_previo = Decimal('0')

        return {
            'saldo_fisico': inventario_fisico_previo,
            'saldo_valorado': inventario_valorado_previo,
            'costo_promedio': costo_promedio_previo
        }

    def _obtener_transacciones_periodo(self, idarticulo, fecha_inicio, fecha_fin, sucursal, prioridad_map, to_decimal):
        """
        Obtiene transacciones del período con ordenamiento correcto
        """
        from datetime import time
        
        transacciones = []

        # COMPRAS DEL PERIODO
        compras = Detcompra.objects.filter(
            idproduct=idarticulo,
            idcompra__fecemi__range=[fecha_inicio, fecha_fin],
            idcompra__idsucursal=sucursal
        ).exclude(idcompra__estado='ANU').select_related('idcompra')

        for compra in compras:
            cantidad = to_decimal(compra.cantidad)
            precio = to_decimal(compra.precio)
            flete = to_decimal(compra.flete)
            otros = to_decimal(compra.otros)
            tcambio = to_decimal(getattr(compra.idcompra, 'tcambio', 1))
            
            flete_unitario = (flete / cantidad) if cantidad != 0 else Decimal('0')
            otros_unitario = (otros / cantidad) if cantidad != 0 else Decimal('0')
            # precompra = (precio + flete_unitario) * tcambio
            # Sumar todos los conceptos
            precompra = (precio + flete_unitario + otros_unitario) * tcambio  # ← MODIFICADO

            print(f"Mostrar precompra: {precompra} , cantidad: {cantidad}, Otros unitario: {otros_unitario} y precio {precio}")
            
            transacciones.append({
                'fecha': compra.idcompra.fecemi,
                'hora': getattr(compra.idcompra, 'hora', None),
                'documento': compra.idcompra.documento,
                'serie': compra.idcompra.serie or '',
                'numero': compra.idcompra.numero or '',
                'referencia': compra.idcompra.referencia or '',
                'cantidad': cantidad,
                'tipo': 'compra',
                'precio_unitario': precompra,
                'valor_total': precompra * cantidad,
                'prioridad': prioridad_map['compra'],
                'tipo_ope': compra.idcompra.tipo_ope,
            })

        # VENTAS DEL PERIODO
        ventas = Detfactu.objects.filter(
            idproduct=idarticulo,
            idfactura__fecha__range=[fecha_inicio, fecha_fin],
            idfactura__idsucursal=sucursal
        ).exclude(
            Q(idfactura__estado='ANU') |
            Q(idfactura__documen='NCR')
        ).select_related('idfactura')

        for venta in ventas:
            cantidad = to_decimal(venta.cantidad)
            transacciones.append({
                'fecha': venta.idfactura.fecha,
                'hora': getattr(venta.idfactura, 'hora', None),
                'documento': venta.idfactura.documen or '',
                'serie': venta.idfactura.serie or '',
                'numero': venta.idfactura.numero or '',
                'referencia': venta.idfactura.referencia or '',
                'cantidad': -cantidad,
                'tipo': 'venta',
                'precio_unitario': Decimal('0'),
                'valor_total': Decimal('0'),
                'prioridad': prioridad_map['venta'],
                'tipo_ope': venta.idfactura.tipo_ope,
            })

        # NOTAS DE CRÉDITO DEL PERIODO
        ncr = Detfactu.objects.filter(
            idproduct=idarticulo,
            idfactura__fecha__range=[fecha_inicio, fecha_fin],
            idfactura__idsucursal=sucursal,
            idfactura__documen='NCR'
        ).exclude(
            Q(idfactura__motivo__in=['03', '04', '05', '08', '09', '13']) |
            Q(idfactura__estado='ANU')
        ).select_related('idfactura')

        for nc in ncr:
            cantidad = to_decimal(nc.cantidad)
            transacciones.append({
                'fecha': nc.idfactura.fecha,
                'hora': getattr(nc.idfactura, 'hora', None),
                'documento': nc.idfactura.documen or '',
                'serie': nc.idfactura.serie or '',
                'numero': nc.idfactura.numero or '',
                'referencia': nc.idfactura.referencia or '',
                'cantidad': cantidad,
                'tipo': 'nota_credito',
                'precio_unitario': Decimal('0'),
                'valor_total': Decimal('0'),
                'prioridad': prioridad_map['nota_credito'],
                'tipo_ope': nc.idfactura.tipo_ope
            })

        # AJUSTES DEL PERIODO
        ajustes = Detajuste.objects.filter(
            idproduct=idarticulo,
            idajuste__fecha__range=[fecha_inicio, fecha_fin],
            idajuste__idsucursal=sucursal
        ).exclude(idajuste__estado='ANU').select_related('idajuste')

        for ajuste in ajustes:
            cantidad = to_decimal(ajuste.cantidad)
            valunit = to_decimal(ajuste.valunit)
            tipo_ope = getattr(ajuste.idajuste, 'tipo_ope', None)
            
            if tipo_ope in ['02','05', '16']:
                transacciones.append({
                    'fecha': ajuste.idajuste.fecha,
                    'hora': getattr(ajuste.idajuste, 'hora', None),
                    'documento': 'ajuste_inventario',
                    'serie': getattr(ajuste.idajuste, 'serie', '') or '',
                    'numero': ajuste.idajuste.idajuste or '',
                    'referencia': getattr(ajuste.idajuste, 'referencia', '') or '',
                    'cantidad': abs(cantidad),
                    'tipo': 'ajuste_entrada',
                    'precio_unitario': valunit,
                    'valor_total': valunit * abs(cantidad) if valunit > 0 else Decimal('0'),
                    'prioridad': prioridad_map['ajuste_entrada'],
                    'tipo_ope': tipo_ope
                })
            elif tipo_ope == '17':
                # Conversiones: determinar por el signo
                if cantidad >= 0:
                    transacciones.append({
                        'fecha': ajuste.idajuste.fecha,
                        'hora': getattr(ajuste.idajuste, 'hora', None),
                        'documento': 'ajuste_inventario',
                        'serie': getattr(ajuste.idajuste, 'serie', '') or '',
                        'numero': ajuste.idajuste.idajuste or '',
                        'referencia': getattr(ajuste.idajuste, 'referencia', '') or '',
                        'cantidad': abs(cantidad),
                        'tipo': 'ajuste_entrada',
                        'precio_unitario': valunit,
                        'valor_total': valunit * abs(cantidad) if valunit > 0 else Decimal('0'),
                        'prioridad': prioridad_map['ajuste_entrada'],
                        'tipo_ope': tipo_ope
                    })
                else:
                    transacciones.append({
                        'fecha': ajuste.idajuste.fecha,
                        'hora': getattr(ajuste.idajuste, 'hora', None),
                        'documento': 'ajuste_inventario',
                        'serie': getattr(ajuste.idajuste, 'serie', '') or '',
                        'numero': ajuste.idajuste.idajuste or '',
                        'referencia': getattr(ajuste.idajuste, 'referencia', '') or '',
                        'cantidad': abs(cantidad),
                        'tipo': 'ajuste_salida',
                        'precio_unitario': valunit,
                        'valor_total': valunit * abs(cantidad),
                        'prioridad': prioridad_map['ajuste_salida'],
                        'tipo_ope': tipo_ope
                    })
            else:
                transacciones.append({
                    'fecha': ajuste.idajuste.fecha,
                    'hora': getattr(ajuste.idajuste, 'hora', None),
                    'documento': 'ajuste_inventario',
                    'serie': getattr(ajuste.idajuste, 'serie', '') or '',
                    'numero': ajuste.idajuste.idajuste or '',
                    'referencia': getattr(ajuste.idajuste, 'referencia', '') or '',
                    'cantidad': abs(cantidad),
                    'tipo': 'ajuste_salida',
                    'precio_unitario': valunit,
                    'valor_total': valunit * abs(cantidad),
                    'prioridad': prioridad_map['ajuste_salida'],
                    'tipo_ope': tipo_ope
                })
        # GUIAS DEL PERIODO (ORIGEN = SALIDA)
        guias = Detguia.objects.filter(
            idproduct=idarticulo,
            idguiar__fecha__range=[fecha_inicio, fecha_fin],
            idguiar__idsucursal=sucursal
        ).exclude(
            Q(idguiar__estado='ANU') |
            Q(idguiar__motivo__in=['01','14'])
        ).select_related('idguiar')

        for guia in guias:
            cantidad = to_decimal(guia.cantidad)
            transacciones.append({
                'fecha': guia.idguiar.fecha,
                'hora': getattr(guia.idguiar, 'hora', None),
                'documento': guia.idguiar.docum or '',
                'serie': guia.idguiar.serie or '',
                'numero': guia.idguiar.numero or '',
                'idguiar': guia.idguiar.idguiar,
                'referencia': getattr(guia, 'text', '') or getattr(guia, 'texto', '') or '',
                'cantidad': -cantidad,
                'tipo': 'guia_origen',
                'precio_unitario': Decimal('0'),
                'valor_total': Decimal('0'),
                'prioridad': prioridad_map['guia_origen'],
                'tipo_ope': guia.idguiar.tipo_ope
            })

        # GUIAS DESTINO DEL PERIODO (ENTRADA)
        guias_dest = Detguia.objects.filter(
            idproduct=idarticulo,
            idguiar__fecha__range=[fecha_inicio, fecha_fin],
            idguiar__idsucursal_destino=sucursal
        ).exclude(idguiar__estado='ANU').select_related('idguiar')

        for guia in guias_dest:
            cantidad = to_decimal(guia.cantidad)
            transacciones.append({
                'fecha': guia.idguiar.fecha,
                'hora': getattr(guia.idguiar, 'hora', None),
                'documento': guia.idguiar.docum or '',
                'serie': guia.idguiar.serie or '',
                'numero': guia.idguiar.numero or '',
                'idguiar': guia.idguiar.idguiar,
                'referencia': getattr(guia, 'texto', '') or '',
                'cantidad': cantidad,
                'tipo': 'guia_destino',
                'precio_unitario': Decimal('0'),
                'valor_total': Decimal('0'),
                'prioridad': prioridad_map['guia_destino'],
                'tipo_ope': guia.idguiar.tipo_ope
            })

        # ORDEN PRODUCCIÓN INGRESOS DEL PERIODO
        op_ingresos = DetOrdenProdIngreso.objects.filter(
            idproduct=idarticulo,
            fecha__range=[fecha_inicio, fecha_fin],
            idorden__idsucursal=sucursal
        ).select_related('idorden')

        for ingreso in op_ingresos:
            produccion = to_decimal(ingreso.produccion)
            transacciones.append({
                'fecha': ingreso.fecha,
                'hora': getattr(ingreso.idorden, 'hora', None),
                'documento': 'ORDPROD',
                'serie': '',
                'numero': ingreso.idorden.idorden,
                'referencia': ingreso.idorden.referencia or '',
                'cantidad': produccion,
                'tipo': 'op_ingreso',
                'precio_unitario': Decimal('0'),
                'valor_total': Decimal('0'),
                'prioridad': prioridad_map['op_ingreso'],
                'tipo_ope': 'op_ingreso'
            })

        # ORDEN PRODUCCIÓN SALIDAS DEL PERIODO
        op_salidas = DetOrdenProdSalida.objects.filter(
            idproduct=idarticulo,
            idorden__fecha__range=[fecha_inicio, fecha_fin],
            idorden__idsucursal=sucursal
        ).select_related('idorden')

        for salida in op_salidas:
            cantidad = to_decimal(salida.cantidad)
            transacciones.append({
                'fecha': salida.idorden.fecha,
                'hora': getattr(salida.idorden, 'hora', None),
                'documento': 'ORDPROD',
                'serie': '',
                'numero': salida.idorden.idorden,
                'referencia': salida.idorden.referencia or '',
                'cantidad': -cantidad,
                'tipo': 'op_salida',
                'precio_unitario': Decimal('0'),
                'valor_total': Decimal('0'),
                'prioridad': prioridad_map['op_salida'],
                'tipo_ope': 'op_salida'
            })

        # ORDENAMIENTO CORRECTO
        transacciones.sort(
            key=lambda x: (
                x['fecha'],
                x['prioridad'],
                0 if x['cantidad'] >= 0 else 1,
                x['hora'] or time(0, 0)
            )
        )

        return transacciones

    def _construir_kardex_fisico(self, saldo_inicial, saldo_valorado, costo_promedio, transacciones, fecha_inicio):
        """
        Construye el kardex físico con saldo previo correcto
        CORRECCIÓN: Operadores explícitos para entrada/salida
        """
        kardex_data = []
        inventario_actual = saldo_inicial
        valor_actual = saldo_valorado

        # AGREGAR SALDO PREVIO (si existe)
        if saldo_inicial != Decimal('0') or saldo_valorado != Decimal('0'):
            kardex_data.append({
                'fecha': fecha_inicio,
                'hora': None,
                'documento': '',
                'serie': '',
                'numero': '',
                'referencia': 'Saldo Previo',
                'tipomovimiento': '',
                'cantidad': 0,
                'saldoinventario': float(inventario_actual),
                'saldo_valorado': float(valor_actual),
                'costopromedio': float(costo_promedio),
                'tipo': 99,
                'tipo_ope': '',
                'precompra': float(Decimal('0'))
            })

        # Tipos de movimiento
        tipos_entrada = ['compra', 'ajuste_entrada', 'nota_credito', 'guia_destino', 'op_ingreso']
        tipos_salida = ['venta', 'ajuste_salida', 'guia_origen', 'op_salida']

        # PROCESAR TRANSACCIONES DEL PERIODO
        for trans in transacciones:
            cantidad = trans['cantidad']  # Puede venir con signo negativo
            tipo = trans['tipo']
            precio_unitario = trans['precio_unitario']
            
            # Normalizar cantidad a valor absoluto
            cantidad_abs = abs(cantidad)
            
            # ACTUALIZAR INVENTARIO SEGÚN TIPO
            if tipo in tipos_entrada:
                inventario_actual += cantidad_abs  # SUMA explícita
                tipomovimiento = 'ENTRADA'
                
            elif tipo in tipos_salida:
                inventario_actual -= cantidad_abs  # RESTA explícita
                tipomovimiento = 'SALIDA'
                
            else:
                # Fallback para tipos no reconocidos
                if cantidad >= 0:
                    inventario_actual += cantidad_abs
                    tipomovimiento = 'ENTRADA'
                else:
                    inventario_actual -= cantidad_abs
                    tipomovimiento = 'SALIDA'

            # Construir registro
            registro = {
                'fecha': trans['fecha'],
                'hora': trans.get('hora'),
                'documento': trans['documento'],
                'serie': trans['serie'],
                'numero': trans['numero'],
                'referencia': trans['referencia'],
                'tipomovimiento': tipomovimiento,
                'cantidad': float(cantidad_abs),  # Siempre positivo para visualización
                'saldoinventario': float(inventario_actual),
                'saldo_valorado': 0.0,  # Se calculará en KardexValoradoAPIView
                'costopromedio': 0.0,   # Se calculará en KardexValoradoAPIView
                'precompra': float(precio_unitario),
                'tipo': tipo,
                'tipo_ope': trans.get('tipo_ope'),
                'subtipo': None
            }

            # Metadata adicional para guías
            if tipo in ['guia_origen', 'guia_destino']:
                registro['idguiar'] = trans.get('idguiar')
                registro['subtipo'] = 'destino' if tipo == 'guia_destino' else 'origen'

            # Metadata adicional para órdenes de producción
            if tipo in ['op_ingreso', 'op_salida']:
                registro['subtipo'] = 'ingreso' if tipo == 'op_ingreso' else 'salida'

            kardex_data.append(registro)
        
        return kardex_data

    def _preprocesar_guias_origen(self, transacciones, idarticulo, idsucursal):
        """
        PRE-PROCESA las guías origen para calcular y guardar sus costos ANTES
        de procesar todo el kardex. Esto evita que las guías destino usen
        costos incorrectos.
        
        Esta función NO modifica el orden de visualización.
        """
        from decimal import Decimal
        
        # Identificar todas las guías origen en las transacciones
        guias_origen = [t for t in transacciones if t.get('tipo') == 'guia_origen']
        
        if not guias_origen:
            return  # No hay guías que preprocesar
        
        # print(f"Pre-procesando {len(guias_origen)} guías origen...")
        
        # Para cada guía origen, calcular su costo promedio en ese momento
        for guia in guias_origen:
            fecha_guia = guia['fecha']
            idguiar = guia.get('idguiar')
            
            if not idguiar:
                continue
            
            # Calcular costo promedio HASTA esa fecha (sin incluir la guía misma)
            costo_promedio = self._calcular_costo_promedio_hasta_fecha(
                idarticulo, fecha_guia, idsucursal, transacciones
            )
            
            # Guardar el costo en la base de datos
            try:
                cantidad_actualizada = Detguia.objects.filter(
                    idguiar_id=idguiar,
                    idproduct=idarticulo
                ).update(costo=float(costo_promedio))
                
                if cantidad_actualizada > 0:
                    print(f"  ✅ Guía {idguiar}: costo {costo_promedio}")
                else:
                    print(f"  ⚠️ Guía {idguiar}: no se encontró registro para actualizar")
            except Exception as e:
                print(f"  ❌ Error en guía {idguiar}: {str(e)}")
    
    def _calcular_costo_promedio_hasta_fecha(self, idarticulo, fecha_limite,
                                              idsucursal, transacciones):
        """
        Calcula el costo promedio hasta una fecha específica
        usando las transacciones ya obtenidas.
        """
        from decimal import Decimal

        def to_decimal_safe(v):
            if v is None or v == '':
                return Decimal('0')
            if isinstance(v, Decimal):
                return v
            try:
                return Decimal(str(v))
            except:
                return Decimal('0')

        # Movimientos anteriores a fecha_limite, más op_ingreso del mismo día
        # (producción siempre ocurre antes del despacho, aunque sea la misma fecha)
        movs_previos = [
            t for t in transacciones
            if t['fecha'] < fecha_limite
            or (t['fecha'] == fecha_limite and t.get('tipo') == 'op_ingreso')
        ]
        
        # Si no hay movimientos previos, necesitamos el saldo inicial
        # Usar el método existente para obtener movimientos previos al periodo
        tipo_prioridad_map = {
            'ajuste_entrada': 0,
            'compra': 1,
            'guia_destino': 2,
            'op_ingreso': 2,
            'nota_credito': 3,
            'ajuste_salida': 4,
            'guia_origen': 5,
            'op_salida': 5,
            'venta': 6
        }
        
        # Obtener movimientos históricos antes del periodo
        movimientos_previos = self._obtener_movimientos_previos(
            idarticulo, fecha_limite, idsucursal, tipo_prioridad_map, to_decimal_safe
        )
        
        # Calcular saldo inicial hasta fecha_limite
        resultado_saldo = self._calcular_saldo_inicial_valorado(
            movimientos_previos, fecha_limite, fecha_limite, 
            idarticulo, idsucursal, tipo_prioridad_map, to_decimal_safe
        )
        
        inventario_fisico = resultado_saldo['saldo_fisico']
        inventario_valorado = resultado_saldo['saldo_valorado']
        costo_promedio = resultado_saldo['costo_promedio']
        
        # Procesar movimientos del periodo hasta fecha_limite
        tipos_entrada = {'compra', 'ajuste_entrada', 'nota_credito', 'guia_destino', 'op_ingreso'}
        tipos_salida = {'venta', 'ajuste_salida', 'guia_origen', 'op_salida'}
        
        for mov in movs_previos:
            tipo = mov['tipo']
            cantidad = abs(mov.get('cantidad', 0))
            precio_unitario = to_decimal_safe(mov.get('precio_unitario', 0))
            valor_total = to_decimal_safe(mov.get('valor_total', 0))
            
            if tipo == 'compra':
                inventario_fisico += cantidad
                inventario_valorado += valor_total
            
            elif tipo == 'ajuste_entrada':
                inventario_fisico += cantidad
                if valor_total and valor_total > 0:
                    inventario_valorado += valor_total
                else:
                    inventario_valorado += (costo_promedio * cantidad)
            
            elif tipo in tipos_salida:
                inventario_fisico -= cantidad
                inventario_valorado -= (costo_promedio * cantidad)
            
            elif tipo in {'nota_credito', 'guia_destino', 'op_ingreso'}:
                inventario_fisico += cantidad
                if tipo == 'op_ingreso' and precio_unitario > 0:
                    inventario_valorado += (precio_unitario * cantidad)
                else:
                    inventario_valorado += (costo_promedio * cantidad)
            
            # Actualizar costo promedio
            inventario_valorado = inventario_valorado.quantize(Decimal('0.00001'))
            
            if abs(inventario_valorado) < Decimal('0.01'):
                inventario_valorado = Decimal('0')
            
            if inventario_fisico > 0:
                costo_promedio = (inventario_valorado / inventario_fisico).quantize(Decimal('0.00001'))
        
        return costo_promedio


class KardexAPIPreValGlobal(APIView):
    """
    Version GLOBAL (todas las sucursales) para cálculo del kardex
    No requiere idsucursal pero muestra el nombre de la sucursal de cada movimiento
    """

    def post(self, request):
        def to_decimal_safe(value):
            if value is None or value == '':
                return Decimal('0')
            if isinstance(value, Decimal):
                return value
            try:
                return Decimal(str(value))
            except (InvalidOperation, TypeError, ValueError):
                return Decimal('0')

        # 1. Validaciones básicas (SIN idsucursal)
        idarticulo = request.data.get('id')
        fecha_inicio = request.data.get('fecini')
        fecha_fin = request.data.get('fecfin')

        if not all([idarticulo, fecha_inicio, fecha_fin]):
            return Response(
                {'error': 'Se requieren id, fecha de inicio y fecha de fin'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            articulo = Articulos.objects.get(idproduct=idarticulo)
        except Articulos.DoesNotExist:
            return Response(
                {'error': f'No se encontró el artículo con id {idarticulo}'},
                status=status.HTTP_404_NOT_FOUND
            )

        # 2. MAPA DE PRIORIDADES
        tipo_prioridad_map = {
            'ajuste_entrada': 0,
            'compra': 1,
            'guia_destino': 2,
            'op_ingreso': 2,
            'nota_credito': 3,
            'ajuste_salida': 4,
            'guia_origen': 5,
            'op_salida': 5,
            'venta': 6
        }

        # 3. VALORIZAR ÓRDENES DE PRODUCCIÓN DEL PERIODO (GLOBAL)
        self._valorizar_ordenes_produccion_periodo_global(
            idarticulo, fecha_inicio, fecha_fin, tipo_prioridad_map, to_decimal_safe
        )

        # 4. OBTENER MOVIMIENTOS PREVIOS (GLOBAL)
        movimientos_prev = self._obtener_movimientos_previos_global(
            idarticulo, fecha_inicio, tipo_prioridad_map, to_decimal_safe
        )
        
        # 5. CALCULAR SALDO INICIAL (GLOBAL)
        resultado_saldo = self._calcular_saldo_inicial_valorado_global(
            movimientos_prev, fecha_inicio, fecha_fin, idarticulo, 
            tipo_prioridad_map, to_decimal_safe
        )
        
        saldo_inicial = resultado_saldo['saldo_fisico']
        saldo_valorado_prev = resultado_saldo['saldo_valorado']
        costopro_inicial = resultado_saldo['costo_promedio']

        # 6. OBTENER MOVIMIENTOS DEL PERIODO (GLOBAL)
        transacciones_periodo = self._obtener_transacciones_periodo_global(
            idarticulo, fecha_inicio, fecha_fin, tipo_prioridad_map, to_decimal_safe
        )

        # AGREGAR: PRE-PROCESAR GUÍAS ORIGEN (GLOBAL)
        self._preprocesar_guias_origen_global(transacciones_periodo, idarticulo)

        # 7. CONSTRUIR KARDEX FÍSICO
        kardex_data = self._construir_kardex_fisico(
            saldo_inicial, saldo_valorado_prev, costopro_inicial, 
            transacciones_periodo, fecha_inicio
        )

        # 8. Serializar y devolver
        serializer = KardexFisicoValGlobalSerializer(kardex_data, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)
    
    def _valorizar_ordenes_produccion_periodo_global(self, idarticulo, fecha_inicio, fecha_fin, 
                                                      prioridad_map, to_decimal):
        """Valoriza todas las órdenes de producción del periodo (TODAS LAS SUCURSALES)"""
        
        if isinstance(fecha_inicio, str):
            fecha_inicio = datetime.strptime(fecha_inicio, '%Y-%m-%d').date()
        if isinstance(fecha_fin, str):
            fecha_fin = datetime.strptime(fecha_fin, '%Y-%m-%d').date()

        # Identificar órdenes (SIN FILTRO DE SUCURSAL)
        ordenes_con_salidas = DetOrdenProdSalida.objects.filter(
            idproduct=idarticulo,
            idorden__fecha__range=[fecha_inicio, fecha_fin]
        ).values_list('idorden', flat=True).distinct()

        ordenes_con_ingresos = DetOrdenProdIngreso.objects.filter(
            idproduct=idarticulo,
            fecha__range=[fecha_inicio, fecha_fin]
        ).values_list('idorden', flat=True).distinct()

        ordenes_ids = set(ordenes_con_salidas) | set(ordenes_con_ingresos)

        if not ordenes_ids:
            return

        ordenes = OrdenProduccion.objects.filter(
            idorden__in=ordenes_ids
        ).exclude(estado='ANU').order_by('fecha', 'hora')

        for orden in ordenes:
            try:
                self._valorizar_orden_produccion_global(orden, prioridad_map, to_decimal)
            except Exception as e:
                print(f"Error valorizando orden global {orden.idorden}: {str(e)}")
                continue

    @transaction.atomic
    def _valorizar_orden_produccion_global(self, orden, prioridad_map, to_decimal):
        """Valoriza una orden de producción específica (contexto global)"""
        
        # 1. VALORIZAR MATERIAS PRIMAS
        materias_primas = DetOrdenProdSalida.objects.filter(
            idorden=orden
        ).select_related('idproduct')

        suma_total_mp = Decimal('0')

        for mp in materias_primas:
            costo_promedio = self._obtener_costo_promedio_a_fecha_global(
                mp.idproduct.idproduct,
                orden.fecha,
                prioridad_map,
                to_decimal
            )

            cantidad = to_decimal(mp.cantidad)
            costouni = costo_promedio
            total = costouni * cantidad

            if costouni >= 0:
                mp.costouni = costouni
                mp.total = total
                mp.save(update_fields=['costouni', 'total'])
                suma_total_mp += total

        # 2. VALORIZAR PRODUCTOS TERMINADOS
        productos_terminados = DetOrdenProdIngreso.objects.filter(
            idorden=orden
        ).select_related('idproduct')

        suma_produccion_merma = Decimal('0')

        for pt in productos_terminados:
            produccion = to_decimal(pt.produccion)
            mermas = to_decimal(pt.mermas)
            suma_produccion_merma += (produccion + mermas)

        if suma_produccion_merma > 0 and suma_total_mp > 0:
            costouni_pt = (suma_total_mp / suma_produccion_merma).quantize(Decimal('0.00001'))
        else:
            costouni_pt = Decimal('0')

        for pt in productos_terminados:
            produccion = to_decimal(pt.produccion)
            mermas = to_decimal(pt.mermas)
            total_pt = costouni_pt * (produccion + mermas)

            pt.costounip = costouni_pt
            pt.total = total_pt
            pt.save(update_fields=['costounip', 'total'])

    def _obtener_costo_promedio_a_fecha_global(self, idarticulo, fecha_limite, 
                                                prioridad_map, to_decimal):
        """Obtiene el costo promedio GLOBAL hasta una fecha específica"""
        
        if isinstance(fecha_limite, str):
            fecha_limite = datetime.strptime(fecha_limite, '%Y-%m-%d').date()

        movimientos = self._obtener_movimientos_hasta_fecha_global(
            idarticulo, fecha_limite, prioridad_map, to_decimal
        )

        inventario_fisico = Decimal('0')
        inventario_valorado = Decimal('0')
        costo_promedio = Decimal('0')

        tipos_entrada = {'compra', 'ajuste_entrada', 'nota_credito', 'guia_destino', 'op_ingreso'}
        tipos_salida = {'venta', 'ajuste_salida', 'guia_origen', 'op_salida'}

        for mov in movimientos:
            tipo = mov['tipo']
            cantidad = abs(mov['cantidad'])
            precio_unitario = mov['precio_unitario']
            valor_total = mov['valor_total']

            if tipo == 'compra':
                inventario_fisico += cantidad
                inventario_valorado += valor_total

            elif tipo == 'ajuste_entrada':
                if valor_total is not None and valor_total > 0:
                    inventario_fisico += cantidad
                    inventario_valorado += valor_total
                else:
                    inventario_fisico += cantidad
                    inventario_valorado += (costo_promedio * cantidad)

            elif tipo in tipos_salida:
                inventario_fisico -= cantidad
                inventario_valorado -= (costo_promedio * cantidad)

            elif tipo in {'nota_credito', 'guia_destino', 'op_ingreso'}:
                inventario_fisico += cantidad
                inventario_valorado += (costo_promedio * cantidad)

            if inventario_fisico > 0:
                costo_promedio = (inventario_valorado / inventario_fisico).quantize(Decimal('0.00001'))
            else:
                costo_promedio = Decimal('0')

        return costo_promedio

    def _obtener_movimientos_hasta_fecha_global(self, idarticulo, fecha_limite, 
                                                 prioridad_map, to_decimal):
        """Obtiene movimientos hasta fecha (TODAS LAS SUCURSALES)"""
        
        movimientos = []

        from datetime import time

        # COMPRAS (SIN FILTRO SUCURSAL) - incluye nombre de sucursal
        compras = Detcompra.objects.filter(
            idproduct=idarticulo,
            idcompra__fecemi__lt=fecha_limite
        ).exclude(idcompra__estado='ANU').select_related('idcompra', 'idcompra__idsucursal')

        for c in compras:
            cantidad = to_decimal(c.cantidad)
            precio = to_decimal(c.precio)
            flete = to_decimal(c.flete)
            otros = to_decimal(c.otros)
            tcambio = to_decimal(getattr(c.idcompra, 'tcambio', 1))
            
            flete_unitario = (flete / cantidad) if cantidad != 0 else Decimal('0')
            otros_unitario = (otros / cantidad) if cantidad != 0 else Decimal('0')
            # precompra = (precio + flete_unitario) * tcambio
            # Sumar todos los conceptos
            precompra = (precio + flete_unitario + otros_unitario) * tcambio  # ← MODIFICADO
            
            # Obtener nombre de sucursal
            nombre_sucursal = ''
            if hasattr(c.idcompra, 'idsucursal') and c.idcompra.idsucursal:
                nombre_sucursal = c.idcompra.idsucursal.nombre or ''
            
            movimientos.append({
                'fecha': c.idcompra.fecemi,
                'hora': getattr(c.idcompra, 'hora', time(0,0)),
                'tipo': 'compra',
                'cantidad': cantidad,
                'precio_unitario': precompra,
                'valor_total': precompra * cantidad,
                'prioridad': prioridad_map['compra'],
                'sucursal': nombre_sucursal
            })

        # VENTAS (SIN FILTRO SUCURSAL)
        ventas = Detfactu.objects.filter(
            idproduct=idarticulo,
            idfactura__fecha__lt=fecha_limite
        ).exclude(
            Q(idfactura__estado='ANU') |
            Q(idfactura__documen='NCR')
        ).select_related('idfactura', 'idfactura__idsucursal')

        for v in ventas:
            cantidad = to_decimal(v.cantidad)
            
            nombre_sucursal = ''
            if hasattr(v.idfactura, 'idsucursal') and v.idfactura.idsucursal:
                nombre_sucursal = v.idfactura.idsucursal.nombre or ''
            
            movimientos.append({
                'fecha': v.idfactura.fecha,
                'hora': getattr(v.idfactura, 'hora', time(0,0)),
                'tipo': 'venta',
                'cantidad': cantidad,
                'precio_unitario': Decimal('0'),
                'valor_total': None,
                'prioridad': prioridad_map['venta'],
                'sucursal': nombre_sucursal
            })

        # NOTAS DE CRÉDITO (SIN FILTRO SUCURSAL)
        ncr = Detfactu.objects.filter(
            idproduct=idarticulo,
            idfactura__fecha__lt=fecha_limite,
            idfactura__documen='NCR'
        ).exclude(
            Q(idfactura__motivo__in=['03', '04', '05', '08', '09', '13']) |
            Q(idfactura__estado='ANU')
        ).select_related('idfactura', 'idfactura__idsucursal')

        for nc in ncr:
            cantidad = to_decimal(nc.cantidad)
            
            nombre_sucursal = ''
            if hasattr(nc.idfactura, 'idsucursal') and nc.idfactura.idsucursal:
                nombre_sucursal = nc.idfactura.idsucursal.nombre or ''
            
            movimientos.append({
                'fecha': nc.idfactura.fecha,
                'hora': getattr(nc.idfactura, 'hora', time(0,0)),
                'tipo': 'nota_credito',
                'cantidad': cantidad,
                'precio_unitario': Decimal('0'),
                'valor_total': None,
                'prioridad': prioridad_map['nota_credito'],
                'sucursal': nombre_sucursal
            })

        # AJUSTES (SIN FILTRO SUCURSAL)
        ajustes = Detajuste.objects.filter(
            idproduct=idarticulo,
            idajuste__fecha__lt=fecha_limite
        ).exclude(idajuste__estado='ANU').select_related('idajuste', 'idajuste__idsucursal')

        for aj in ajustes:
            cantidad = to_decimal(aj.cantidad)
            valunit = to_decimal(aj.valunit)
            tipo_ope = getattr(aj.idajuste, 'tipo_ope', None)
            
            nombre_sucursal = ''
            if hasattr(aj.idajuste, 'idsucursal') and aj.idajuste.idsucursal:
                nombre_sucursal = aj.idajuste.idsucursal.nombre or ''
            
            if tipo_ope in ['02','05', '16']:
                movimientos.append({
                    'fecha': aj.idajuste.fecha,
                    'hora': getattr(aj.idajuste, 'hora', time(0,0)),
                    'tipo': 'ajuste_entrada',
                    'cantidad': abs(cantidad),
                    'precio_unitario': valunit,
                    'valor_total': valunit * abs(cantidad) if valunit > 0 else None,
                    'tipo_ope': tipo_ope,
                    'prioridad': prioridad_map['ajuste_entrada'],
                    'sucursal': nombre_sucursal
                })
            elif tipo_ope == '17':
                if cantidad >= 0:
                    movimientos.append({
                        'fecha': aj.idajuste.fecha,
                        'hora': getattr(aj.idajuste, 'hora', time(0,0)),
                        'tipo': 'ajuste_entrada',
                        'cantidad': abs(cantidad),
                        'precio_unitario': valunit,
                        'valor_total': valunit * abs(cantidad) if valunit > 0 else None,
                        'tipo_ope': tipo_ope,
                        'prioridad': prioridad_map['ajuste_entrada'],
                        'sucursal': nombre_sucursal
                    })
                else:
                    movimientos.append({
                        'fecha': aj.idajuste.fecha,
                        'hora': getattr(aj.idajuste, 'hora', time(0,0)),
                        'tipo': 'ajuste_salida',
                        'cantidad': abs(cantidad),
                        'precio_unitario': Decimal('0'),
                        'valor_total': None,
                        'tipo_ope': tipo_ope,
                        'prioridad': prioridad_map['ajuste_salida'],
                        'sucursal': nombre_sucursal
                    })
            else:
                movimientos.append({
                    'fecha': aj.idajuste.fecha,
                    'hora': getattr(aj.idajuste, 'hora', time(0,0)),
                    'tipo': 'ajuste_salida',
                    'cantidad': abs(cantidad),
                    'precio_unitario': Decimal('0'),
                    'valor_total': None,
                    'tipo_ope': tipo_ope,
                    'prioridad': prioridad_map['ajuste_salida'],
                    'sucursal': nombre_sucursal
                })

        todas_guias = Detguia.objects.filter(
            idproduct=idarticulo,
            idguiar__fecha__lt=fecha_limite
        ).exclude(idguiar__estado='ANU').select_related('idguiar', 'idguiar__idsucursal')

        for g in todas_guias:
            cantidad = to_decimal(g.cantidad)
            guia = g.idguiar
            
            # MOVIMIENTO DE SALIDA (origen) - siempre existe si hay guía
            if guia.motivo not in ['01', '14']:  # Excluir motivos de ajuste
                nombre_sucursal_origen = guia.idsucursal.nombre if guia.idsucursal else ''
                
                movimientos.append({
                    'fecha': guia.fecha,
                    'hora': getattr(guia, 'hora', time(0,0)),
                    'tipo': 'guia_origen',
                    'cantidad': cantidad,
                    'precio_unitario': Decimal('0'),
                    'valor_total': None,
                    'prioridad': prioridad_map['guia_origen'],
                    'sucursal': nombre_sucursal_origen,
                    'es_origen': True,
                    'motivo': guia.motivo
                })
            
            # MOVIMIENTO DE ENTRADA (destino) - solo si es traslado (motivo='04')
            if guia.motivo == '04' and guia.idsucursal_destino:
                nombre_sucursal_destino = guia.idsucursal_destino.nombre if guia.idsucursal_destino else ''
                
                # CORRECCION: Leer el costo guardado en Detguia
                costo_guia = to_decimal(g.costo)
                
                movimientos.append({
                    'fecha': guia.fecha,
                    'hora': getattr(guia, 'hora', time(0,0)),
                    'tipo': 'guia_destino',
                    'cantidad': cantidad,
                    'precio_unitario': costo_guia if costo_guia > 0 else Decimal('0'),
                    'valor_total': (costo_guia * cantidad) if costo_guia > 0 else None,
                    'prioridad': prioridad_map['guia_destino'],
                    'sucursal': nombre_sucursal_destino,
                    'es_origen': False,
                    'motivo': guia.motivo
                })

        # ORDEN PRODUCCIÓN INGRESOS
        op_ingresos = DetOrdenProdIngreso.objects.filter(
            idproduct=idarticulo,
            fecha__lt=fecha_limite
        ).select_related('idorden', 'idorden__idsucursal')

        for opi in op_ingresos:
            produccion = to_decimal(opi.produccion)
            costounip = to_decimal(getattr(opi, 'costounip', Decimal('0')))
            
            nombre_sucursal = ''
            if hasattr(opi.idorden, 'idsucursal') and opi.idorden.idsucursal:
                nombre_sucursal = opi.idorden.idsucursal.nombre or ''
            
            movimientos.append({
                'fecha': opi.fecha,
                'hora': getattr(opi.idorden, 'hora', time(0,0)),
                'tipo': 'op_ingreso',
                'cantidad': produccion,
                'precio_unitario': costounip,
                'valor_total': (costounip * produccion) if costounip > 0 else None,
                'prioridad': prioridad_map['op_ingreso'],
                'sucursal': nombre_sucursal
            })

        # ORDEN PRODUCCIÓN SALIDAS
        op_salidas = DetOrdenProdSalida.objects.filter(
            idproduct=idarticulo,
            idorden__fecha__lt=fecha_limite
        ).select_related('idorden', 'idorden__idsucursal')

        for ops in op_salidas:
            cantidad = to_decimal(ops.cantidad)
            
            nombre_sucursal = ''
            if hasattr(ops.idorden, 'idsucursal') and ops.idorden.idsucursal:
                nombre_sucursal = ops.idorden.idsucursal.nombre or ''
            
            movimientos.append({
                'fecha': ops.idorden.fecha,
                'hora': getattr(ops.idorden, 'hora', time(0,0)),
                'tipo': 'op_salida',
                'cantidad': cantidad,
                'precio_unitario': Decimal('0'),
                'valor_total': None,
                'prioridad': prioridad_map['op_salida'],
                'sucursal': nombre_sucursal
            })

        # ORDENAR
        movimientos.sort(key=lambda x: (x['fecha'], x['hora'] or time(0,0), x['prioridad']))
        return movimientos

    def _obtener_movimientos_previos_global(self, idarticulo, fecha_inicio, prioridad_map, to_decimal):
        """Obtiene movimientos previos (TODAS LAS SUCURSALES)"""
        return self._obtener_movimientos_hasta_fecha_global(idarticulo, fecha_inicio, prioridad_map, to_decimal)
    
    def _calcular_saldo_inicial_valorado_global(self, movimientos_prev, fecha_inicio, fecha_fin, 
                                                 idarticulo, prioridad_map, to_decimal):
        """Calcula saldo inicial GLOBAL"""
        
        if isinstance(fecha_inicio, str):
            fecha_inicio = datetime.strptime(fecha_inicio, '%Y-%m-%d').date()
        if isinstance(fecha_fin, str):
            fecha_fin = datetime.strptime(fecha_fin, '%Y-%m-%d').date()
        
        movimientos_previos_filtrados = [
            mov for mov in movimientos_prev 
            if mov['fecha'] < fecha_inicio
        ]
        
        inventario_fisico_previo = Decimal('0')
        inventario_valorado_previo = Decimal('0')
        costo_promedio_previo = Decimal('0')

        tipos_entrada = {'compra', 'ajuste_entrada', 'nota_credito', 'guia_destino', 'op_ingreso'}
        tipos_salida = {'venta', 'ajuste_salida', 'guia_origen', 'op_salida'}

        for mov in movimientos_previos_filtrados:
            tipo = mov['tipo']
            cantidad = abs(mov['cantidad'])
            precio_unitario = mov['precio_unitario']
            valor_total = mov['valor_total']

            entrada_valorada = Decimal('0')
            salida_valorada = Decimal('0')

            if tipo == 'compra':
                entrada_valorada = valor_total
                inventario_fisico_previo += cantidad
                inventario_valorado_previo += entrada_valorada

            elif tipo == 'ajuste_entrada':
                if valor_total is not None and valor_total > 0:
                    entrada_valorada = valor_total
                else:
                    entrada_valorada = costo_promedio_previo * cantidad
                
                inventario_fisico_previo += cantidad
                inventario_valorado_previo += entrada_valorada

            elif tipo in tipos_salida:
                salida_valorada = costo_promedio_previo * cantidad
                inventario_fisico_previo -= cantidad
                inventario_valorado_previo -= salida_valorada

            elif tipo in {'nota_credito', 'guia_destino', 'op_ingreso'}:
                entrada_valorada = costo_promedio_previo * cantidad
                inventario_fisico_previo += cantidad
                inventario_valorado_previo += entrada_valorada

            if inventario_fisico_previo > 0:
                costo_promedio_previo = (inventario_valorado_previo / inventario_fisico_previo).quantize(Decimal('0.00001'))
            else:
                costo_promedio_previo = Decimal('0')
            
            if inventario_valorado_previo < 0:
                inventario_valorado_previo = Decimal('0')

        return {
            'saldo_fisico': inventario_fisico_previo,
            'saldo_valorado': inventario_valorado_previo,
            'costo_promedio': costo_promedio_previo
        }

    def _obtener_transacciones_periodo_global(self, idarticulo, fecha_inicio, fecha_fin, prioridad_map, to_decimal):
        """Obtiene transacciones del período (TODAS LAS SUCURSALES) con nombre de sucursal"""
        
        transacciones = []

        from datetime import time

        # COMPRAS (SIN FILTRO SUCURSAL) - incluye nombre de sucursal
        compras = Detcompra.objects.filter(
            idproduct=idarticulo,
            idcompra__fecemi__range=[fecha_inicio, fecha_fin]
        ).exclude(idcompra__estado='ANU').select_related('idcompra', 'idcompra__idsucursal')

        for compra in compras:
            cantidad = to_decimal(compra.cantidad)
            precio = to_decimal(compra.precio)
            flete = to_decimal(compra.flete)
            otros = to_decimal(compra.otros)
            tcambio = to_decimal(getattr(compra.idcompra, 'tcambio', 1))
            
            flete_unitario = (flete / cantidad) if cantidad != 0 else Decimal('0')
            otros_unitario = (otros / cantidad) if cantidad != 0 else Decimal('0')
            # precompra = (precio + flete_unitario) * tcambio
            # Sumar todos los conceptos
            precompra = (precio + flete_unitario + otros_unitario) * tcambio  # ← MODIFICADO

            # Obtener nombre de sucursal
            nombre_sucursal = ''
            if hasattr(compra.idcompra, 'idsucursal') and compra.idcompra.idsucursal:
                nombre_sucursal = compra.idcompra.idsucursal.nombre or ''

            transacciones.append({
                'fecha': compra.idcompra.fecemi,
                'hora': getattr(compra.idcompra, 'hora', None),
                'documento': compra.idcompra.documento,
                'serie': compra.idcompra.serie or '',
                'numero': compra.idcompra.numero or '',
                'referencia': compra.idcompra.referencia or '',
                'cantidad': cantidad,
                'tipo': 'compra',
                'precio_unitario': precompra,
                'valor_total': precompra * cantidad,
                'prioridad': prioridad_map['compra'],
                'tipo_ope': None,
                'sucursal': nombre_sucursal
            })

        # VENTAS DEL PERIODO
        ventas = Detfactu.objects.filter(
            idproduct=idarticulo,
            idfactura__fecha__range=[fecha_inicio, fecha_fin]
        ).exclude(
            Q(idfactura__estado='ANU') |
            Q(idfactura__documen='NCR')
        ).select_related('idfactura', 'idfactura__idsucursal')

        for venta in ventas:
            cantidad = to_decimal(venta.cantidad)
            
            nombre_sucursal = ''
            if hasattr(venta.idfactura, 'idsucursal') and venta.idfactura.idsucursal:
                nombre_sucursal = venta.idfactura.idsucursal.nombre or ''
            
            transacciones.append({
                'fecha': venta.idfactura.fecha,
                'hora': getattr(venta.idfactura, 'hora', None),
                'documento': venta.idfactura.documen or '',
                'serie': venta.idfactura.serie or '',
                'numero': venta.idfactura.numero or '',
                'referencia': venta.idfactura.referencia or '',
                'cantidad': -cantidad,
                'tipo': 'venta',
                'precio_unitario': Decimal('0'),
                'valor_total': Decimal('0'),
                'prioridad': prioridad_map['venta'],
                'tipo_ope': None,
                'sucursal': nombre_sucursal
            })

        # NOTAS DE CRÉDITO DEL PERIODO
        ncr = Detfactu.objects.filter(
            idproduct=idarticulo,
            idfactura__fecha__range=[fecha_inicio, fecha_fin],
            idfactura__documen='NCR'
        ).exclude(
            Q(idfactura__motivo__in=['03', '04', '05', '08', '09', '13']) |
            Q(idfactura__estado='ANU')
        ).select_related('idfactura', 'idfactura__idsucursal')

        for nc in ncr:
            cantidad = to_decimal(nc.cantidad)
            
            nombre_sucursal = ''
            if hasattr(nc.idfactura, 'idsucursal') and nc.idfactura.idsucursal:
                nombre_sucursal = nc.idfactura.idsucursal.nombre or ''
            
            transacciones.append({
                'fecha': nc.idfactura.fecha,
                'hora': getattr(nc.idfactura, 'hora', None),
                'documento': nc.idfactura.documen or '',
                'serie': nc.idfactura.serie or '',
                'numero': nc.idfactura.numero or '',
                'referencia': nc.idfactura.referencia or '',
                'cantidad': cantidad,
                'tipo': 'nota_credito',
                'precio_unitario': Decimal('0'),
                'valor_total': Decimal('0'),
                'prioridad': prioridad_map['nota_credito'],
                'tipo_ope': None,
                'sucursal': nombre_sucursal
            })

        # AJUSTES DEL PERIODO (SIN FILTRO SUCURSAL)
        ajustes = Detajuste.objects.filter(
            idproduct=idarticulo,
            idajuste__fecha__range=[fecha_inicio, fecha_fin]
        ).exclude(idajuste__estado='ANU').select_related('idajuste', 'idajuste__idsucursal')

        for ajuste in ajustes:
            cantidad = to_decimal(ajuste.cantidad)
            valunit = to_decimal(ajuste.valunit)
            tipo_ope = getattr(ajuste.idajuste, 'tipo_ope', None)
            
            nombre_sucursal = ''
            if hasattr(ajuste.idajuste, 'idsucursal') and ajuste.idajuste.idsucursal:
                nombre_sucursal = ajuste.idajuste.idsucursal.nombre or ''
            
            if tipo_ope in ['02','05', '16']:
                transacciones.append({
                    'fecha': ajuste.idajuste.fecha,
                    'hora': getattr(ajuste.idajuste, 'hora', None),
                    'documento': 'ajuste_inventario',
                    'serie': getattr(ajuste.idajuste, 'serie', '') or '',
                    'numero': ajuste.idajuste.idajuste or '',
                    'referencia': getattr(ajuste.idajuste, 'referencia', '') or '',
                    'cantidad': abs(cantidad),
                    'tipo': 'ajuste_entrada',
                    'precio_unitario': valunit,
                    'valor_total': valunit * abs(cantidad) if valunit > 0 else Decimal('0'),
                    'prioridad': prioridad_map['ajuste_entrada'],
                    'tipo_ope': tipo_ope,
                    'sucursal': nombre_sucursal
                })
            elif tipo_ope == '17':
                if cantidad >= 0:
                    transacciones.append({
                        'fecha': ajuste.idajuste.fecha,
                        'hora': getattr(ajuste.idajuste, 'hora', None),
                        'documento': 'ajuste_inventario',
                        'serie': getattr(ajuste.idajuste, 'serie', '') or '',
                        'numero': ajuste.idajuste.idajuste or '',
                        'referencia': getattr(ajuste.idajuste, 'referencia', '') or '',
                        'cantidad': abs(cantidad),
                        'tipo': 'ajuste_entrada',
                        'precio_unitario': valunit,
                        'valor_total': valunit * abs(cantidad) if valunit > 0 else Decimal('0'),
                        'prioridad': prioridad_map['ajuste_entrada'],
                        'tipo_ope': tipo_ope,
                        'sucursal': nombre_sucursal
                    })
                else:
                    transacciones.append({
                        'fecha': ajuste.idajuste.fecha,
                        'hora': getattr(ajuste.idajuste, 'hora', None),
                        'documento': 'ajuste_inventario',
                        'serie': getattr(ajuste.idajuste, 'serie', '') or '',
                        'numero': ajuste.idajuste.idajuste or '',
                        'referencia': getattr(ajuste.idajuste, 'referencia', '') or '',
                        'cantidad': abs(cantidad),
                        'tipo': 'ajuste_salida',
                        'precio_unitario': valunit,
                        'valor_total': valunit * abs(cantidad),
                        'prioridad': prioridad_map['ajuste_salida'],
                        'tipo_ope': tipo_ope,
                        'sucursal': nombre_sucursal
                    })
            else:
                transacciones.append({
                    'fecha': ajuste.idajuste.fecha,
                    'hora': getattr(ajuste.idajuste, 'hora', None),
                    'documento': 'ajuste_inventario',
                    'serie': getattr(ajuste.idajuste, 'serie', '') or '',
                    'numero': ajuste.idajuste.idajuste or '',
                    'referencia': getattr(ajuste.idajuste, 'referencia', '') or '',
                    'cantidad': abs(cantidad),
                    'tipo': 'ajuste_salida',
                    'precio_unitario': valunit,
                    'valor_total': valunit * abs(cantidad),
                    'prioridad': prioridad_map['ajuste_salida'],
                    'tipo_ope': tipo_ope,
                    'sucursal': nombre_sucursal
                })

        todas_guias = Detguia.objects.filter(
            idproduct=idarticulo,
            idguiar__fecha__range=[fecha_inicio, fecha_fin]
        ).exclude(idguiar__estado='ANU').select_related('idguiar', 'idguiar__idsucursal')

        for guia_det in todas_guias:
            cantidad = to_decimal(guia_det.cantidad)
            guia = guia_det.idguiar
            
            # MOVIMIENTO DE SALIDA (origen)
            if guia.motivo not in ['01', '14']:  # Excluir motivos de ajuste
                nombre_sucursal_origen = guia.idsucursal.nombre if guia.idsucursal else ''
                
                transacciones.append({
                    'fecha': guia.fecha,
                    'hora': getattr(guia, 'hora', None),
                    'documento': guia.docum or '',
                    'serie': guia.serie or '',
                    'numero': guia.numero or '',
                    'idguiar': guia.idguiar,
                    'referencia': getattr(guia_det, 'text', '') or getattr(guia_det, 'texto', '') or '',
                    'cantidad': -cantidad,  # NEGATIVO = SALIDA
                    'tipo': 'guia_origen',
                    'precio_unitario': Decimal('0'),
                    'valor_total': Decimal('0'),
                    'prioridad': prioridad_map['guia_origen'],
                    'tipo_ope': None,
                    'sucursal': nombre_sucursal_origen,
                    'es_origen': True
                })
            
            # MOVIMIENTO DE ENTRADA (destino) - solo si es traslado (motivo='04')
            if guia.motivo == '04' and guia.idsucursal_destino:
                nombre_sucursal_destino = guia.idsucursal_destino.nombre if guia.idsucursal_destino else ''
                
                # CORRECCION: Leer el costo guardado en Detguia
                costo_guia = to_decimal(guia_det.costo)
                
                transacciones.append({
                    'fecha': guia.fecha,
                    'hora': getattr(guia, 'hora', None),
                    'documento': guia.docum or '',
                    'serie': guia.serie or '',
                    'numero': guia.numero or '',
                    'idguiar': guia.idguiar,
                    'referencia': getattr(guia_det, 'texto', '') or '',
                    'cantidad': cantidad,  # POSITIVO = ENTRADA
                    'tipo': 'guia_destino',
                    'precio_unitario': costo_guia if costo_guia > 0 else Decimal('0'),
                    'valor_total': (costo_guia * cantidad) if costo_guia > 0 else Decimal('0'),
                    'prioridad': prioridad_map['guia_destino'],
                    'tipo_ope': None,
                    'sucursal': nombre_sucursal_destino,
                    'es_origen': False
                })

        # ORDEN PRODUCCIÓN INGRESOS DEL PERIODO
        op_ingresos = DetOrdenProdIngreso.objects.filter(
            idproduct=idarticulo,
            fecha__range=[fecha_inicio, fecha_fin]
        ).select_related('idorden', 'idorden__idsucursal')

        for ingreso in op_ingresos:
            produccion = to_decimal(ingreso.produccion)
            costounip = to_decimal(getattr(ingreso, 'costounip', Decimal('0')))
            
            nombre_sucursal = ''
            if hasattr(ingreso.idorden, 'idsucursal') and ingreso.idorden.idsucursal:
                nombre_sucursal = ingreso.idorden.idsucursal.nombre or ''
            
            transacciones.append({
                'fecha': ingreso.fecha,
                'hora': getattr(ingreso.idorden, 'hora', None),
                'documento': 'ORDPROD',
                'serie': '',
                'numero': ingreso.idorden.idorden,
                'referencia': ingreso.idorden.referencia or '',
                'cantidad': produccion,
                'tipo': 'op_ingreso',
                'precio_unitario': costounip,
                'valor_total': (costounip * produccion) if costounip > 0 else Decimal('0'),
                'prioridad': prioridad_map['op_ingreso'],
                'tipo_ope': None,
                'sucursal': nombre_sucursal
            })

        # ORDEN PRODUCCIÓN SALIDAS DEL PERIODO
        op_salidas = DetOrdenProdSalida.objects.filter(
            idproduct=idarticulo,
            idorden__fecha__range=[fecha_inicio, fecha_fin]
        ).select_related('idorden', 'idorden__idsucursal')

        for salida in op_salidas:
            cantidad = to_decimal(salida.cantidad)
            
            nombre_sucursal = ''
            if hasattr(salida.idorden, 'idsucursal') and salida.idorden.idsucursal:
                nombre_sucursal = salida.idorden.idsucursal.nombre or ''
            
            transacciones.append({
                'fecha': salida.idorden.fecha,
                'hora': getattr(salida.idorden, 'hora', None),
                'documento': 'ORDPROD',
                'serie': '',
                'numero': salida.idorden.idorden,
                'referencia': salida.idorden.referencia or '',
                'cantidad': -cantidad,
                'tipo': 'op_salida',
                'precio_unitario': Decimal('0'),
                'valor_total': Decimal('0'),
                'prioridad': prioridad_map['op_salida'],
                'tipo_ope': None,
                'sucursal': nombre_sucursal
            })

        # ORDENAMIENTO CORRECTO
        transacciones.sort(
            key=lambda x: (
                x['fecha'],
                x['prioridad'],
                0 if x.get('cantidad', 0) >= 0 else 1,
                x['hora'] or time(0, 0)
            )
        )

        return transacciones

    def _construir_kardex_fisico(self, saldo_inicial, saldo_valorado, costo_promedio, transacciones, fecha_inicio):
        """Construye el kardex físico con nombre de sucursal"""
        kardex_data = []
        inventario_actual = saldo_inicial
        valor_actual = saldo_valorado

        if saldo_inicial != Decimal('0') or saldo_valorado != Decimal('0'):
            kardex_data.append({
                'fecha': fecha_inicio,
                'hora': None,
                'documento': '',
                'serie': '',
                'numero': '',
                'referencia': 'Saldo Previo',
                'tipomovimiento': '',
                'cantidad': 0,
                'saldoinventario': float(inventario_actual),
                'saldo_valorado': float(valor_actual),
                'costopromedio': float(costo_promedio),
                'tipo': 99,
                'tipo_ope': '',
                'precompra': float(Decimal('0')),
                'sucursal': ''
            })

        tipos_entrada = ['compra', 'ajuste_entrada', 'nota_credito', 'guia_destino', 'op_ingreso']
        tipos_salida = ['venta', 'ajuste_salida', 'guia_origen', 'op_salida']

        for trans in transacciones:
            cantidad = trans['cantidad']
            tipo = trans['tipo']
            precio_unitario = trans['precio_unitario']
            sucursal = trans.get('sucursal', '')
            
            cantidad_abs = abs(cantidad)
            
            if tipo in tipos_entrada:
                inventario_actual += cantidad_abs
                tipomovimiento = 'ENTRADA'
            elif tipo in tipos_salida:
                inventario_actual -= cantidad_abs
                tipomovimiento = 'SALIDA'
            else:
                if cantidad >= 0:
                    inventario_actual += cantidad_abs
                    tipomovimiento = 'ENTRADA'
                else:
                    inventario_actual -= cantidad_abs
                    tipomovimiento = 'SALIDA'

            registro = {
                'fecha': trans['fecha'],
                'hora': trans.get('hora'),
                'documento': trans.get('documento', ''),
                'serie': trans.get('serie', ''),
                'numero': trans.get('numero', ''),
                'referencia': trans.get('referencia', ''),
                'tipomovimiento': tipomovimiento,
                'cantidad': float(cantidad_abs),
                'saldoinventario': float(inventario_actual),
                'saldo_valorado': 0.0,
                'costopromedio': 0.0,
                'precompra': float(precio_unitario),
                'tipo': tipo,
                'tipo_ope': trans.get('tipo_ope') ,
                'subtipo': None,
                'sucursal': sucursal
            }

            if tipo in ['guia_origen', 'guia_destino']:
                registro['idguiar'] = trans.get('idguiar')
                registro['subtipo'] = 'destino' if tipo == 'guia_destino' else 'origen'

            if tipo in ['op_ingreso', 'op_salida']:
                registro['subtipo'] = 'ingreso' if tipo == 'op_ingreso' else 'salida'

            kardex_data.append(registro)
        
        return kardex_data

    def _preprocesar_guias_origen_global(self, transacciones, idarticulo):
        """
        PRE-PROCESA las guías origen GLOBALES para calcular y guardar sus costos ANTES
        de procesar todo el kardex. Esto evita que las guías destino usen costos incorrectos.
        
        Versión GLOBAL: procesa guías de todas las sucursales
        """
        from decimal import Decimal
        
        # Identificar todas las guías origen en las transacciones
        guias_origen = [t for t in transacciones if t.get('tipo') == 'guia_origen']
        
        if not guias_origen:
            return  # No hay guías que preprocesar
        
        print(f"Pre-procesando {len(guias_origen)} guias origen (contexto global)...")
        
        # Para cada guía origen, calcular su costo promedio en ese momento
        for guia in guias_origen:
            fecha_guia = guia['fecha']
            idguiar = guia.get('idguiar')
            
            if not idguiar:
                continue
            
            # Calcular costo promedio HASTA esa fecha (sin incluir la guía misma)
            costo_promedio = self._calcular_costo_promedio_hasta_fecha_global(
                idarticulo, fecha_guia, transacciones
            )
            
            # Guardar el costo en la base de datos
            try:
                cantidad_actualizada = Detguia.objects.filter(
                    idguiar_id=idguiar,
                    idproduct=idarticulo
                ).update(costo=float(costo_promedio))
                
                if cantidad_actualizada > 0:
                    print(f"  [OK] Guia {idguiar}: costo {costo_promedio}")
                else:
                    print(f"  [WARN] Guia {idguiar}: no se encontro registro para actualizar")
            except Exception as e:
                print(f"  [ERROR] Error en guia {idguiar}: {str(e)}")

    def _calcular_costo_promedio_hasta_fecha_global(self, idarticulo, fecha_limite, transacciones):
        """
        Calcula el costo promedio GLOBAL hasta una fecha específica
        usando las transacciones ya obtenidas.
        """
        from decimal import Decimal

        def to_decimal_safe(v):
            if v is None or v == '':
                return Decimal('0')
            if isinstance(v, Decimal):
                return v
            try:
                return Decimal(str(v))
            except:
                return Decimal('0')

        # Movimientos anteriores a fecha_limite, más op_ingreso del mismo día
        movs_previos = [
            t for t in transacciones
            if t['fecha'] < fecha_limite
            or (t['fecha'] == fecha_limite and t.get('tipo') == 'op_ingreso')
        ]
        
        # Mapa de prioridades
        tipo_prioridad_map = {
            'ajuste_entrada': 0,
            'compra': 1,
            'guia_destino': 2,
            'op_ingreso': 2,
            'nota_credito': 3,
            'ajuste_salida': 4,
            'guia_origen': 5,
            'op_salida': 5,
            'venta': 6
        }
        
        # Obtener movimientos históricos antes del periodo
        movimientos_previos = self._obtener_movimientos_previos_global(
            idarticulo, fecha_limite, tipo_prioridad_map, to_decimal_safe
        )
        
        # Calcular saldo inicial hasta fecha_limite
        resultado_saldo = self._calcular_saldo_inicial_valorado_global(
            movimientos_previos, fecha_limite, fecha_limite, 
            idarticulo, tipo_prioridad_map, to_decimal_safe
        )
        
        inventario_fisico = resultado_saldo['saldo_fisico']
        inventario_valorado = resultado_saldo['saldo_valorado']
        costo_promedio = resultado_saldo['costo_promedio']
        
        # Procesar movimientos del periodo hasta fecha_limite
        tipos_entrada = {'compra', 'ajuste_entrada', 'nota_credito', 'guia_destino', 'op_ingreso'}
        tipos_salida = {'venta', 'ajuste_salida', 'guia_origen', 'op_salida'}
        
        for mov in movs_previos:
            tipo = mov['tipo']
            cantidad = abs(mov.get('cantidad', 0))
            precio_unitario = to_decimal_safe(mov.get('precio_unitario', 0))
            valor_total = to_decimal_safe(mov.get('valor_total', 0))
            
            if tipo == 'compra':
                inventario_fisico += cantidad
                inventario_valorado += valor_total
            
            elif tipo == 'ajuste_entrada':
                inventario_fisico += cantidad
                if valor_total and valor_total > 0:
                    inventario_valorado += valor_total
                else:
                    inventario_valorado += (costo_promedio * cantidad)
            
            elif tipo in tipos_salida:
                inventario_fisico -= cantidad
                inventario_valorado -= (costo_promedio * cantidad)
            
            elif tipo in {'nota_credito', 'guia_destino', 'op_ingreso'}:
                inventario_fisico += cantidad
                if tipo == 'op_ingreso' and precio_unitario > 0:
                    inventario_valorado += (precio_unitario * cantidad)
                else:
                    inventario_valorado += (costo_promedio * cantidad)
            
            # Actualizar costo promedio
            inventario_valorado = inventario_valorado.quantize(Decimal('0.00001'))
            
            if abs(inventario_valorado) < Decimal('0.01'):
                inventario_valorado = Decimal('0')
            
            if inventario_fisico > 0:
                costo_promedio = (inventario_valorado / inventario_fisico).quantize(Decimal('0.00001'))
        
        return costo_promedio


class KardexValoradoAPIView(APIView):
    """
    Kardex valorado con soporte para órdenes de producción valorizadas
    """

    def post(self, request):
        from decimal import Decimal, InvalidOperation

        def to_decimal_safe(v):
            if v is None or v == '':
                return Decimal('0')
            if isinstance(v, Decimal):
                return v
            try:
                return Decimal(str(v))
            except (InvalidOperation, TypeError, ValueError):
                return Decimal('0')

        idarticulo = request.data.get('id')
        fecha_inicio = request.data.get('fecini')
        fecha_fin = request.data.get('fecfin')
        idsucursal = request.data.get('idsucursal')

        if not (idarticulo and fecha_inicio and fecha_fin and idsucursal):
            return Response({'error': 'Faltan parámetros requeridos'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            Articulos.objects.get(idproduct=idarticulo)
        except Articulos.DoesNotExist:
            return Response({'error': f'Artículo con id {idarticulo} no encontrado'}, status=status.HTTP_404_NOT_FOUND)

        try:
            idx = int(idsucursal)
            if not (1 <= idx <= 9): raise ValueError
        except (ValueError, TypeError):
            return Response({'error': 'idsucursal inválido. Debe ser entre 1 y 9'}, status=status.HTTP_400_BAD_REQUEST)

        # Llamar a preVal (ya incluye valorización de OP)
        fiz = KardexAPIPreVal()
        resp = fiz.post(request)
        if resp.status_code != 200:
            return resp
        datos = resp.data

        # Buscar 'Saldo Previo'
        saldo_prev_item = next((i for i in datos if i.get('referencia') == 'Saldo Previo'), None)

        acum_entrada_fisica = Decimal('0')
        acum_salida_fisica = Decimal('0')
        acum_entrada_valorada = Decimal('0')
        acum_salida_valorada = Decimal('0')
        costopro = Decimal('0')

        if saldo_prev_item:
            saldo_fisico_inicial = to_decimal_safe(saldo_prev_item.get('saldoinventario'))
            saldo_valorado_inicial = to_decimal_safe(saldo_prev_item.get('saldo_valorado'))
            costopro_inicial = to_decimal_safe(saldo_prev_item.get('costopromedio'))

            acum_entrada_fisica = saldo_fisico_inicial
            acum_entrada_valorada = saldo_valorado_inicial
            costopro = costopro_inicial
        else:
            datos_ordenados = self._ordenar_por_prioridad(datos)
            datos = datos_ordenados

        resultados = []
        guias_a_actualizar = {}

        # Prefetch de costos (keys conservadas como ints en las tuplas)
        guias_cost_map = {
            (int(g['idguiar']), int(g['idproduct'])): to_decimal_safe(g['costo'])
            for g in Detguia.objects.filter(costo__gt=0).values('idguiar', 'idproduct', 'costo')
        }

        op_cost_map = {
            (int(op['idorden_id']), int(op['idproduct_id'])): to_decimal_safe(op['costounip'])
            for op in DetOrdenProdIngreso.objects.filter(costounip__gt=0).values('idorden_id', 'idproduct_id', 'costounip')
        }

        for item in datos:
            if item.get('referencia') == 'Saldo Previo':
                item['precompra'] = float(costopro)
                item['entrada_valorada'] = 0.0
                item['salida_valorada'] = 0.0
                item['saldo_valorado'] = float((acum_entrada_valorada - acum_salida_valorada))
                item['costopromedio'] = float(costopro)
                resultados.append(item)
                continue

            # Cantidad como Decimal (evitar float intermedio)
            try:
                cnt = to_decimal_safe(item.get('cantidad') or 0)
            except (TypeError, ValueError, InvalidOperation):
                cnt = Decimal('0')

            tipomov = (item.get('tipomovimiento') or '').upper()
            entrada_d = abs(cnt) if tipomov == 'ENTRADA' else Decimal('0')
            salida_d = abs(cnt) if tipomov == 'SALIDA' else Decimal('0')

            # extraer precompra: None = no viene precio en la línea
            raw_pre = item.get('precompra', None)
            precompra = None if raw_pre in (None, '') else to_decimal_safe(raw_pre)

            tipo = item.get('tipo')
            subt = (item.get('subtipo') or '').lower()
            idguiar = item.get('idguiar')

            # costo disponible de guías/OP
            costo_guia = Decimal('0')
            if idguiar:
                try:
                    idg_tmp = int(idguiar)
                    idart_tmp = int(idarticulo)
                    costo_guia = guias_cost_map.get((idg_tmp, idart_tmp), Decimal('0'))
                except (TypeError, ValueError):
                    costo_guia = Decimal('0')

            costo_op = Decimal('0')
            if tipo == 'op_ingreso' and item.get('numero'):
                try:
                    idorden_int = int(item.get('numero'))
                    idart_int = int(idarticulo)
                    costo_op = op_cost_map.get((idorden_int, idart_int), Decimal('0'))
                except (TypeError, ValueError, Exception):
                    costo_op = Decimal('0')

            # costo vigente *antes* de esta operación (para valorización de salidas)
            costo_para_valorizacion = costopro

            # unidad de precio de la línea (unit_price) y valores resultantes
            unit_price = costopro
            entval = Decimal('0')
            salval = Decimal('0')

            # Prev qty (cantidad antes de la operación)
            prev_qty = acum_entrada_fisica - acum_salida_fisica

            # ---- Reglas por tipo (unit_price se usa solo para entval; costopro se recalcula desde acumuladores) ----
            if tipo == 'compra':
                # si la línea trae precompra (incluso 0), respetarla; sino fallback a costopro
                if precompra is not None:
                    unit_price = precompra
                else:
                    unit_price = costopro

                # calcular entrada valorizada usando unit_price (no usar costopro directo)
                entval = (unit_price * entrada_d).quantize(Decimal('0.00001'))

                # aplicar acumuladores
                acum_entrada_fisica += entrada_d
                acum_entrada_valorada += entval

                # recalcular nuevo promedio desde acumuladores
                sal_fis = acum_entrada_fisica - acum_salida_fisica
                sal_val = (acum_entrada_valorada - acum_salida_valorada).quantize(Decimal('0.00001'))

                if sal_fis > 0:
                    new_costopro = (sal_val / sal_fis).quantize(Decimal('0.00001'))
                else:
                    # política: si antes no había stock, puedes decidir new_costopro = unit_price
                    if prev_qty <= Decimal('0'):
                        new_costopro = unit_price
                    else:
                        # mantener el costopro anterior si no hay stock final (evita 0 inesperado)
                        new_costopro = costopro

                costopro = new_costopro

                # asignar para mostrar
                item['precompra'] = float(unit_price)
                item['entrada_valorada'] = float(entval)
                item['costopromedio'] = float(new_costopro)

            elif tipo == 'ajuste_entrada':
                # si ajuste trae precompra lo respetamos; si no, fallback costopro
                if precompra is not None:
                    unit_price = precompra
                else:
                    unit_price = costopro

                entval = (unit_price * entrada_d).quantize(Decimal('0.00001'))
                acum_entrada_fisica += entrada_d
                acum_entrada_valorada += entval

                sal_fis = acum_entrada_fisica - acum_salida_fisica
                sal_val = (acum_entrada_valorada - acum_salida_valorada).quantize(Decimal('0.00001'))

                if sal_fis > 0:
                    new_costopro = (sal_val / sal_fis).quantize(Decimal('0.00001'))
                else:
                    if prev_qty <= Decimal('0'):
                        new_costopro = unit_price
                    else:
                        new_costopro = costopro

                costopro = new_costopro

                item['precompra'] = float(unit_price)
                item['entrada_valorada'] = float(entval)
                item['costopromedio'] = float(new_costopro)

            elif tipo == 'guia_destino':
                # usar costo de guia si existe; sino fallback costopro
                if costo_guia > 0:
                    unit_price = costo_guia
                else:
                    unit_price = costopro

                entval = (unit_price * entrada_d).quantize(Decimal('0.00001'))
                acum_entrada_fisica += entrada_d
                acum_entrada_valorada += entval

                sal_fis = acum_entrada_fisica - acum_salida_fisica
                sal_val = (acum_entrada_valorada - acum_salida_valorada).quantize(Decimal('0.00001'))

                if sal_fis > 0:
                    new_costopro = (sal_val / sal_fis).quantize(Decimal('0.00001'))
                else:
                    if prev_qty <= Decimal('0'):
                        new_costopro = unit_price
                    else:
                        new_costopro = costopro

                costopro = new_costopro

                item['precompra'] = float(unit_price)
                item['entrada_valorada'] = float(entval)
                item['costopromedio'] = float(new_costopro)

            elif tipo == 'nota_credito':
                # política: valorizar con costopro (ajusta según tu regla si es distinto)
                unit_price = costopro
                entval = (unit_price * entrada_d).quantize(Decimal('0.00001'))
                acum_entrada_fisica += entrada_d
                acum_entrada_valorada += entval

                sal_fis = acum_entrada_fisica - acum_salida_fisica
                sal_val = (acum_entrada_valorada - acum_salida_valorada).quantize(Decimal('0.00001'))
                if sal_fis > 0:
                    new_costopro = (sal_val / sal_fis).quantize(Decimal('0.00001'))
                else:
                    if prev_qty <= Decimal('0'):
                        new_costopro = unit_price
                    else:
                        new_costopro = costopro

                costopro = new_costopro

                item['precompra'] = float(unit_price)
                item['entrada_valorada'] = float(entval)
                item['costopromedio'] = float(new_costopro)

            elif tipo == 'op_ingreso':
                # intentar usar costo OP si existe
                if costo_op > 0:
                    unit_price = costo_op
                else:
                    unit_price = costopro

                entval = (unit_price * entrada_d).quantize(Decimal('0.00001'))
                acum_entrada_fisica += entrada_d
                acum_entrada_valorada += entval

                sal_fis = acum_entrada_fisica - acum_salida_fisica
                sal_val = (acum_entrada_valorada - acum_salida_valorada).quantize(Decimal('0.00001'))
                if sal_fis > 0:
                    new_costopro = (sal_val / sal_fis).quantize(Decimal('0.00001'))
                else:
                    if prev_qty <= Decimal('0'):
                        new_costopro = unit_price
                    else:
                        new_costopro = costopro

                costopro = new_costopro

                item['precompra'] = float(unit_price)
                item['entrada_valorada'] = float(entval)
                item['costopromedio'] = float(new_costopro)

            elif tipo in ('venta', 'ajuste_salida', 'guia_origen', 'op_salida'):
                # Salidas usan el costo vigente ANTES de la operación
                salval = (costo_para_valorizacion * salida_d).quantize(Decimal('0.00001'))
                acum_salida_fisica += salida_d
                acum_salida_valorada += salval
                
                sal_fis = acum_entrada_fisica - acum_salida_fisica
                sal_val = (acum_entrada_valorada - acum_salida_valorada).quantize(Decimal('0.00001'))
                
                if abs(sal_val) < Decimal('0.01'):
                    sal_val = Decimal('0')
                
                if sal_fis > 0:
                    new_costopro = (sal_val / sal_fis).quantize(Decimal('0.00001'))
                else:
                    # si no hay stock después de la salida, mantener costopro previo
                    new_costopro = costopro
                
                costopro = new_costopro
                
                # CORRECCIÓN: Mostrar el costo promedio utilizado para valorizar la salida
                item['precompra'] = float(costo_para_valorizacion)  # Cambiado de 0
                item['salida_valorada'] = float(salval)
                item['costopromedio'] = float(new_costopro)
                
                # si es guia_origen, preparar actualización de costo de guía
                if tipo == 'guia_origen':
                    if idguiar and costo_para_valorizacion > 0:
                        try:
                            idg_int = int(idguiar)
                            guias_a_actualizar[str(idg_int)] = {
                                'idguiar': idg_int,
                                'costo': float(costo_para_valorizacion)
                            }
                        except (TypeError, ValueError):
                            pass

            else:
                # fallback: valorar entradas con costopro
                if entrada_d > 0:
                    unit_price = costopro
                    entval = (unit_price * entrada_d).quantize(Decimal('0.00001'))
                    acum_entrada_fisica += entrada_d
                    acum_entrada_valorada += entval
                else:
                    salval = (costo_para_valorizacion * salida_d).quantize(Decimal('0.00001'))
                    acum_salida_fisica += salida_d
                    acum_salida_valorada += salval

                sal_fis = acum_entrada_fisica - acum_salida_fisica
                sal_val = (acum_entrada_valorada - acum_salida_valorada).quantize(Decimal('0.00001'))
                if abs(sal_val) < Decimal('0.01'):
                    sal_val = Decimal('0')
                if sal_fis > 0:
                    new_costopro = (sal_val / sal_fis).quantize(Decimal('0.00001'))
                else:
                    new_costopro = costopro

                costopro = new_costopro

                item['precompra'] = float(unit_price)
                item['entrada_valorada'] = float(entval) if entrada_d > 0 else 0.0
                item['salida_valorada'] = float(salval) if salida_d > 0 else 0.0
                item['costopromedio'] = float(new_costopro)

            # Protección contra costo promedio negativo
            if costopro < 0:
                costopro = Decimal('0')
                item['costopromedio'] = float(costopro)

            # Asegurar campos mostrados (si no asignados en ramas anteriores)
            if 'entrada_valorada' not in item:
                item['entrada_valorada'] = float(entval)
            if 'salida_valorada' not in item:
                item['salida_valorada'] = float(salval)
            # saldo valorado actual
            saldo_valorado_actual = (acum_entrada_valorada - acum_salida_valorada).quantize(Decimal('0.00001'))
            item['saldo_valorado'] = float(saldo_valorado_actual)

            resultados.append(item)

        # Actualizar DB con costos de guías detectadas
        if guias_a_actualizar:
            self._actualizar_costos_guias(guias_a_actualizar, idarticulo)

        return Response(resultados, status=status.HTTP_200_OK)


    def _preprocesar_guias_origen(self, transacciones, idarticulo, idsucursal):
        """
        PRE-PROCESA las guías origen para calcular y guardar sus costos ANTES
        de procesar todo el kardex. Esto evita que las guías destino usen
        costos incorrectos.
        
        Esta función NO modifica el orden de visualización.
        """
        from datetime import time
        from decimal import Decimal
        
        def to_decimal_safe(v):
            if v is None or v == '':
                return Decimal('0')
            if isinstance(v, Decimal):
                return v
            try:
                return Decimal(str(v))
            except:
                return Decimal('0')
        
        # Identificar todas las guías origen en las transacciones
        guias_origen = [t for t in transacciones if t.get('tipo') == 'guia_origen']
        
        if not guias_origen:
            return  # No hay guías que preprocesar
        
        # print(f"Pre-procesando {len(guias_origen)} guías origen...")
        
        # Para cada guía origen, calcular su costo promedio en ese momento
        for guia in guias_origen:
            fecha_guia = guia['fecha']
            idguiar = guia.get('idguiar')
            
            if not idguiar:
                continue
            
            # Calcular costo promedio HASTA esa fecha (sin incluir la guía misma)
            costo_promedio = self._calcular_costo_promedio_hasta_fecha(
                idarticulo, fecha_guia, idsucursal, transacciones
            )
            
            # Guardar el costo en la base de datos
            try:
                
                Detguia.objects.filter(
                    idguiar_id=idguiar,
                    idproduct=idarticulo
                ).update(costo=float(costo_promedio))
                
                print(f"  ✅ Guía {idguiar}: costo {costo_promedio}")
            except Exception as e:
                print(f"  ❌ Error en guía {idguiar}: {str(e)}")

    def _calcular_costo_promedio_hasta_fecha(self, idarticulo, fecha_limite,
                                          idsucursal, transacciones):
        """
        Calcula el costo promedio hasta una fecha específica
        usando las transacciones ya obtenidas.
        """

        def to_decimal_safe(v):
            if v is None or v == '':
                return Decimal('0')
            if isinstance(v, Decimal):
                return v
            try:
                return Decimal(str(v))
            except:
                return Decimal('0')

        # Movimientos anteriores a fecha_limite, más op_ingreso del mismo día
        movs_previos = [
            t for t in transacciones
            if t['fecha'] < fecha_limite
            or (t['fecha'] == fecha_limite and t.get('tipo') == 'op_ingreso')
        ]
        
        # Simular el kardex hasta esa fecha
        inventario_fisico = Decimal('0')
        inventario_valorado = Decimal('0')
        costo_promedio = Decimal('0')
        
        tipos_entrada = {'compra', 'ajuste_entrada', 'nota_credito', 'guia_destino', 'op_ingreso'}
        tipos_salida = {'venta', 'ajuste_salida', 'guia_origen', 'op_salida'}
        
        for mov in movs_previos:
            tipo = mov['tipo']
            cantidad = abs(mov['cantidad'])
            precio_unitario = mov.get('precio_unitario', Decimal('0'))
            
            if tipo == 'compra':
                inventario_fisico += cantidad
                inventario_valorado += (precio_unitario * cantidad)
            
            elif tipo == 'ajuste_entrada':
                inventario_fisico += cantidad
                if precio_unitario > 0:
                    inventario_valorado += (precio_unitario * cantidad)
                else:
                    inventario_valorado += (costo_promedio * cantidad)
            
            elif tipo in tipos_salida:
                inventario_fisico -= cantidad
                inventario_valorado -= (costo_promedio * cantidad)
            
            elif tipo in {'nota_credito', 'guia_destino', 'op_ingreso'}:
                inventario_fisico += cantidad
                inventario_valorado += (costo_promedio * cantidad)
            
            # Actualizar costo promedio
            if inventario_fisico > 0:
                costo_promedio = (inventario_valorado / inventario_fisico).quantize(Decimal('0.00001'))
        
        return costo_promedio

    def _ordenar_por_prioridad(self, datos):
        """Ordena los movimientos por fecha, hora y prioridad cuando no hay saldo previo"""
        
        tipo_prioridad_map = {
            'ajuste_entrada': 0,      # ENTRADA: Prioridad más alta
            'compra': 1,
            'guia_destino': 2,
            'op_ingreso': 2,
            'nota_credito': 3,
            'ajuste_salida': 4,       # SALIDA: Después de todas las entradas
            'guia_origen': 5,
            'op_salida': 5,
            'venta': 6
        }
        
        saldo_previo = None
        movimientos = []
        
        for item in datos:
            if item.get('referencia') == 'Saldo Previo':
                saldo_previo = item
            else:
                tipo = item.get('tipo', '')
                
                if tipo == 'ajuste':
                    precompra = item.get('precompra', 0)
                    if precompra > 0:
                        tipo = 'ajuste_entrada'
                    else:
                        tipo = 'ajuste_salida'
                elif tipo == 'guia':
                    subtipo = item.get('subtipo', '')
                    if subtipo == 'destino':
                        tipo = 'guia_destino'
                    else:
                        tipo = 'guia_origen'
                elif tipo == 'ordenproduccion':
                    subtipo = item.get('subtipo', '')
                    if subtipo == 'ingreso':
                        tipo = 'op_ingreso'
                    else:
                        tipo = 'op_salida'
                
                prioridad = tipo_prioridad_map.get(tipo, 99)
                
                item['prioridad_calculada'] = prioridad
                item['tipo_actualizado'] = tipo
                movimientos.append(item)
        
        movimientos_ordenados = sorted(movimientos, 
            key=lambda x: (
                x['fecha'], 
                x.get('hora') or time(0, 0), 
                x['prioridad_calculada']
            ))
        
        resultado = []
        if saldo_previo:
            resultado.append(saldo_previo)
        resultado.extend(movimientos_ordenados)
        
        return resultado

    @transaction.atomic
    def _actualizar_costos_guias(self, guias_dict, idarticulo):
        """
        Actualiza Detguia.costo para los detalles de cada guía
        """
        for key, info in guias_dict.items():
            try:
                idguiar_val = info.get('idguiar')
                if not idguiar_val:
                    continue

                cantidad_actualizada = Detguia.objects.filter(
                    idguiar_id=idguiar_val,
                    idproduct=idarticulo
                ).update(costo=info['costo'])

            except Exception:
                pass


class KardexGeneralAPIView(APIView):
    def post(self, request):
        fecini = request.data.get('fecini')
        fecfin = request.data.get('fecfin')
        idsucursal = request.data.get('idsucursal')
        
        # Validaciones...
        
        # Usar el servicio optimizado
        resultados = KardexGeneralService.generar_kardex_general(
            fecha_inicio=fecini,
            fecha_fin=fecfin, 
            idsucursal=idsucursal,
            batch_size=50  # Ajustar según performance
        )
        
        return Response(resultados, status=status.HTTP_200_OK)


class KardexGeneralGlobalAPIView(APIView):
    def post(self, request):
        fecini = request.data.get('fecini')
        fecfin = request.data.get('fecfin')
        
        # Validaciones...
        if not fecini or not fecfin:
            return Response(
                {'error': 'Los parámetros fecini y fecfin son requeridos'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Usar el servicio optimizado GLOBAL
        resultados = KardexGeneralService.generar_kardex_general_global(
            fecha_inicio=fecini,
            fecha_fin=fecfin,
            batch_size=50  # Ajustar según performance
        )
        
        return Response(resultados, status=status.HTTP_200_OK)


class KardexGeneralExcelGlobalSinCabeceraAPIView(APIView):
    """
    Versión GLOBAL usando el servicio (todas las sucursales)
    """
    def post(self, request):
        fecini = request.data.get('fecini')
        fecfin = request.data.get('fecfin')
        
        if not (fecini and fecfin):
            return Response(
                {'error': 'Faltan parámetros: fecini, fecfin'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Usar el servicio GLOBAL
        excel_data = KardexExcelService.generar_excel_kardex_general_global(
            fecha_inicio=fecini,
            fecha_fin=fecfin
        )
        
        # Crear archivo temporal
        with tempfile.NamedTemporaryFile(
            suffix='.xlsx',
            dir=settings.MEDIA_ROOT,
            delete=False
        ) as tmp:
            path = tmp.name
        
        # Generar Excel GLOBAL
        KardexExcelService.crear_archivo_excel_kardex_general_global_con_tabla(excel_data, path)
        
        download_url = f'/{os.path.basename(path)}'  
        return JsonResponse({'download_url': download_url})

    """
    Versión GLOBAL usando el servicio (todas las sucursales)
    """
    def post(self, request):
        fecini = request.data.get('fecini')
        fecfin = request.data.get('fecfin')
        
        if not (fecini and fecfin):
            return Response(
                {'error': 'Faltan parámetros: fecini, fecfin'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Usar el servicio GLOBAL
        excel_data = KardexExcelService.generar_excel_kardex_general_global(
            fecha_inicio=fecini,
            fecha_fin=fecfin
        )
        
        # Crear archivo temporal
        with tempfile.NamedTemporaryFile(
            suffix='.xlsx',
            dir=settings.MEDIA_ROOT,
            delete=False
        ) as tmp:
            path = tmp.name
        
        # Generar Excel GLOBAL
        KardexExcelService.crear_archivo_excel_kardex_general_global_con_tabla(excel_data, path)
        
        download_url = f'/{os.path.basename(path)}'  
        return JsonResponse({'download_url': download_url})

class DashboardApiView(APIView):
    def post(self, request, action=None, *args, **kwargs):
        actions = {
            'ventasdiarias': self.ventas_diarias,
            'ventasmetodos': self.ventas_por_metodo,
            'ventasmensuales': self.ventas_mensuales,
            'ventasrecientes': self.ventas_recientes,
            'topventasmes': self.topventas_mes,
            'stockproductos': self.stock_producto,
        }

        # Validar acción
        if action not in actions:
            return Response({'error': 'Opcion no válida'}, status=404)
        
        return actions[action](request, *args, **kwargs)
        
    def ventas_diarias(self, request, *args, **kwargs):
        mes = kwargs.get('mes')
        year = now().year
        query = (Factura.objects.filter(fecha__year=year, fecha__month=mes)
                 .annotate(
                    totaldia=Sum(
                        Case(
                            When(documen='NCR', then=-F('totalfactu')),  # Si es NCR, restar
                            default=F('totalfactu'),  # Si no es NCR, sumar
                            output_field=DecimalField(),  # Usamos DecimalField aquí
                        )
                    )
                ).values('fecha', 'totaldia'))
        return Response(list(query))
    
    def ventas_mensuales(self, request, *args, **kwargs):
        year = now().year
        
        # Obtener parámetros de filtro
        sucursal = request.data.get('sucursal')  # Obligatorio
        metodo = request.data.get('metodo', 'todos')  # Opcional
        producto = request.data.get('producto', 'todos')  # Opcional
        
        # Validar que sucursal sea obligatorio
        if not sucursal:
            return Response({'error': 'El parámetro sucursal es obligatorio'}, status=400)
        
        # Query base con filtro obligatorio de sucursal
        query = Factura.objects.filter(
            fecha__year=year,
            idsucursal=sucursal
        ).exclude(estado='ANU')
        
        # Filtro opcional por método de pago
        if metodo and metodo != 'todos':
            query = query.filter(tarjeta=metodo)
        
        # Filtro opcional por producto (requiere join con Detfactu)
        if producto and producto != 'todos':
            query = query.filter(
                detfactu__idproduct__id=producto
            ).distinct()


        # Agrupar por mes
        query = (query
                .annotate(mes=TruncMonth('fecha'))
                .values('mes')
                .annotate(
                    totalmes=Sum(
                        Case(
                            When(documen='NCR', then=-F('totalfactu')),
                            default=F('totalfactu'),
                            output_field=DecimalField(),
                        )
                    )
                )
                .order_by('mes'))

        # Inicializar todos los meses en 0
        meses_nombres = ['Ene', 'Feb', 'Mar', 'Abr', 'May', 'Jun',
                        'Jul', 'Ago', 'Sep', 'Oct', 'Nov', 'Dic']
        ventas_por_mes = {i+1: 0 for i in range(12)}
        
        # Llenar con datos reales
        for item in query:
            mes_num = item['mes'].month
            ventas_por_mes[mes_num] = float(item['totalmes'] or 0)
        
        # Formatear respuesta
        resultado = [
            {
                'mes': meses_nombres[i],
                'ventas': ventas_por_mes[i+1]
            }
            for i in range(12)
        ]
        
        return Response(resultado)

    
    def ventas_por_metodo(self, request, *args, **kwargs):
        mes_param = request.data.get('mes', None)
        sucursal = request.data.get('sucursal')
        producto = request.data.get('producto', 'todos')
        metodo_param = request.data.get('metodo', 'todos')  # viene como código (ej: "10")
        year = now().year

        print(f"Parametros recibidos: mes: {mes_param}, sucursal: {sucursal}, metodo: {metodo_param} y producto: {producto}")

        # Validar sucursal obligatoria
        if not sucursal:
            return Response({'detail': 'El campo "sucursal" es obligatorio.'}, status=400)

        # Query base: facturas del año actual, excluir anuladas
        base_qs = Factura.objects.filter(fecha__year=year).exclude(estado='ANU')

        # Filtrar por sucursal (idsucursal según tus vistas previas)
        try:
            base_qs = base_qs.filter(idsucursal=int(sucursal))
        except (ValueError, TypeError):
            base_qs = base_qs.filter(idsucursal=sucursal)

        # Filtrar por mes si viene
        if mes_param:
            try:
                base_qs = base_qs.filter(fecha__month=int(mes_param))
            except (ValueError, TypeError):
                return Response({'detail': 'El parámetro "mes" debe ser numérico (1-12) o ausente.'}, status=400)

        # Filtrar por producto si viene
        if producto and producto != 'todos':
            base_qs = base_qs.filter(Q(detfactu__idproduct__nombre__icontains=producto)).distinct()

        # Recolectar tarjetas definidas
        tarjeta_objs = list(TarjetaCre.objects.all())
        tarjeta_codigos_en_tarjetacre = {str(t.codigo) for t in tarjeta_objs}

        resultados = []

        # Función local para calcular total ajustado por código (string)
        def calc_for_code(code_str):
            # escoger campo según código: '10' -> efectivo, else -> tarjetachq
            campo = 'efectivo' if code_str == '10' else 'tarjetachq'
            
            
            # queryset específico
            qs = base_qs.filter(tarjeta=code_str)

            for item in qs:
                print(f"Total del item obtenido: {item.efectivo} o {item.tarjetachq} tipo: {item.documen}")
            
            agg = qs.aggregate(
                adjusted_total=Sum(
                    Case(
                        When(documen='NCR', then=ExpressionWrapper(F(campo) * Value(-1), output_field=DecimalField())),
                        default=F(campo),
                        output_field=DecimalField()
                    )
                )
            )

            print(f"Agrupado: {agg}")


            total = agg.get('adjusted_total') or 0
            return float(total)


        # Si piden un metodo específico (código)
        if metodo_param and metodo_param != 'todos':
            code = str(metodo_param).strip()
            # calcular total para el código
            total = calc_for_code(code)

            # buscar nombre en TarjetaCre si existe
            tarjeta_obj = TarjetaCre.objects.filter(codigo=code).first()
            if tarjeta_obj:
                nombre_metodo = tarjeta_obj.nombre
            else:
                # nombre por defecto si no existe registro
                nombre_metodo = 'Efectivo' if code == '10' else f'Tarjeta {code}'

            resultados.append({
                'metodo': nombre_metodo,
                'totalfactu': total,
                'codigo': code
            })

        else:
            # caso 'todos': calcular para cada tarjeta en TarjetaCre
            for t in tarjeta_objs:
                code = str(t.codigo)
                total = calc_for_code(code)
                resultados.append({
                    'metodo': t.nombre,
                    'totalfactu': total,
                    'codigo': code
                })

            
        # ordenar y preparar salida
        resultados.sort(key=lambda x: x['totalfactu'], reverse=True)
        salida = [{'metodo': r['metodo'], 'totalfactu': float(r['totalfactu']), 'codigo': r['codigo']} for r in resultados]

        return Response(salida)

    def topventas_mes(self, request, *args, **kwargs):
        """
        Devuelve top N productos por cantidad en un mes dado,
        con filtros opcionales: sucursal (obligatorio), producto (opcional), metodo (código opcional).
        Las Notas de Crédito (documen == 'NCR') invierten la cantidad (se restan).
        """
        # Parámetros
        mes = request.data.get('mes', None)
        year = now().year
        sucursal = request.data.get('sucursal')
        producto_filter = request.data.get('producto', 'todos')
        metodo_param = request.data.get('metodo', 'todos')  # viene como código, ej "10"
        top_n = int(request.data.get('top_n', 10))

        # validar sucursal obligatoria
        if not sucursal:
            return Response({'detail': 'El campo "sucursal" es obligatorio.'}, status=400)

        # construir filtro base sobre Detfactu unido a Factura
        # Excluir facturas anuladas
        base_filter = Q(idfactura__fecha__year=year) & Q(idfactura__fecha__month=int(mes)) & ~Q(idfactura__estado='ANU')

        # filtrar por sucursal (idsucursal en factura)
        try:
            base_filter &= Q(idfactura__idsucursal=int(sucursal))
        except (ValueError, TypeError):
            base_filter &= Q(idfactura__idsucursal=sucursal)

        # filtrar por producto si viene (aunque es raro en topventas, lo permites)
        if producto_filter and producto_filter != 'todos':
            base_filter &= Q(idproduct__nombre__icontains=producto_filter)

        # filtrar por metodo (código) si viene
        # si metodo == '10' -> efectivo: incluir facturas con tarjeta '10' o tarjeta null/''
        if metodo_param and metodo_param != 'todos':
            code = str(metodo_param).strip()
            if code == '10':
                base_filter &= (Q(idfactura__tarjeta='10') | Q(idfactura__tarjeta__isnull=True) | Q(idfactura__tarjeta=''))
            else:
                base_filter &= Q(idfactura__tarjeta=code)

        # expresión para cantidad ajustada por NCR: When(documen__iexact='NCR', then = -cantidad) else cantidad
        cantidad_negada = ExpressionWrapper(F('cantidad') * Value(-1), output_field=DecimalField())
        cantidad_expr = Case(
            When(idfactura__documen__iexact='NCR', then=cantidad_negada),
            default=F('cantidad'),
            output_field=DecimalField()
        )

        # queryset: agrupar por producto (nombre)
        ventas_filtradas = (
            Detfactu.objects
            .filter(base_filter)
            .values(producto=F('idproduct__nombre'))
            .annotate(total_ventas=Sum(cantidad_expr))
            .order_by('-total_ventas')
        )

        # Tomar top N
        top_ventas = list(ventas_filtradas[:top_n])

        # Agrupar resto como 'Otros' (si existe resto)
        otros_qs = ventas_filtradas[top_n:]
        total_otros = 0
        if otros_qs:
            # sumarlos en Python; otros_qs es un queryset que devolverá dicts con key 'total_ventas'
            total_otros = sum((item.get('total_ventas') or 0) for item in otros_qs)

        if total_otros and total_otros != 0:
            top_ventas.append({'producto': 'Otros', 'total_ventas': total_otros})

        # Preparar respuesta: convertir a tipos más manejables (float o int según convenga)
        labels = []
        values = []
        for item in top_ventas:
            labels.append(item.get('producto') or 'N/A')
            # total_ventas es Decimal o None; convertir a float/int
            tv = item.get('total_ventas') or 0
            # si es entero "cantidad", lo dejamos como int si no tiene decimales
            try:
                # si tv es Decimal o float
                if float(tv).is_integer():
                    values.append(int(float(tv)))
                else:
                    values.append(float(tv))
            except Exception:
                values.append(float(tv or 0))

        response_data = {
            "labels": labels,
            "values": values
        }

        return Response(response_data)
    
    def stock_producto(self, request, *args, **kwargs):
        """
        Devuelve top N productos por stock en una sucursal.
        Parámetros (request.data):
        - sucursal (obligatorio)
        - producto (opcional, filtro por nombre)
        - mes (opcional, si se envía se calcula movimientos del mes aplicando NCR)
        - top_n (opcional, por defecto 10)
        """
        sucursal = request.data.get('sucursal')
        producto = request.data.get('producto', 'todos')
        mes = request.data.get('mes', None)  # opcional, para calcular movimientos del mes
        year = now().year
        top_n = int(request.data.get('top_n', 10))

        # validar sucursal
        if not sucursal:
            return Response({'detail': 'El campo "sucursal" es obligatorio.'}, status=400)

        # Determinar nombre del campo de stock según convención: saldoNNNNN (5 dígitos)
        try:
            suc_int = int(str(sucursal).strip())
            saldo_field = f"saldo{ suc_int:05d }"  # e.g. saldo00001
        except (ValueError, TypeError):
            # si no es numérico, usar tal cual
            saldo_field = f"saldo{str(sucursal).strip()}"

        # Si el campo no existe en el modelo, hacer fallback a saldo00001 para evitar FieldError
        try:
            Articulos._meta.get_field(saldo_field)
        except FieldDoesNotExist:
            # fallback conservador
            saldo_field = 'saldo00001'

        # queryset base de artículos (excluir anulados si existe el campo estado)
        articulos_qs = Articulos.objects.all()
        # intentar excluir estado='ANU' si el campo existe
        try:
            Articulos._meta.get_field('estado')
            articulos_qs = articulos_qs.exclude(estado='ANU')
        except FieldDoesNotExist:
            pass

        # filtro por nombre de producto si se envía
        if producto and producto != 'todos':
            articulos_qs = articulos_qs.filter(nombre__icontains=producto)

        # Anotar el stock para la sucursal (usando Coalesce por si el campo es NULL)
        # Forzamos Value(0) como DecimalField para evitar mezclas de tipo más adelante
        articulos_qs = articulos_qs.annotate(stock=Coalesce(F(saldo_field), Value(0, output_field=DecimalField())))

        # Si se envió mes, anotamos también movimientos del mes (sumando cantidades en Detfactu)
        if mes:
            try:
                mes_int = int(mes)
            except (ValueError, TypeError):
                return Response({'detail': 'El parámetro "mes" debe ser numérico (1-12).'}, status=400)

            # when_anulado: si factura anulada -> 0 (Decimal)
            when_anulado = When(
                detfactu__idfactura__fecha__year=year,
                detfactu__idfactura__fecha__month=mes_int,
                detfactu__idfactura__idsucursal=str(sucursal),
                detfactu__idfactura__estado__iexact='ANU',
                then=Value(0, output_field=DecimalField())
            )

            # when_ncr: NCR -> sumar cantidad (convertida a Decimal)
            when_ncr = When(
                detfactu__idfactura__fecha__year=year,
                detfactu__idfactura__fecha__month=mes_int,
                detfactu__idfactura__idsucursal=str(sucursal),
                detfactu__idfactura__documen__iexact='NCR',
                then=ExpressionWrapper(F('detfactu__cantidad'), output_field=DecimalField())
            )

            # when_fac: factura normal -> restar cantidad (multiplicar por -1 decimal)
            when_fac = When(
                detfactu__idfactura__fecha__year=year,
                detfactu__idfactura__fecha__month=mes_int,
                detfactu__idfactura__idsucursal=str(sucursal),
                then=ExpressionWrapper(F('detfactu__cantidad') * Value(Decimal('-1'), output_field=DecimalField()), output_field=DecimalField())
            )

            movimiento_case = Case(
                when_anulado,
                when_ncr,
                when_fac,
                default=Value(0, output_field=DecimalField()),
                output_field=DecimalField()
            )

            # Coalesce para el Sum por si devuelve NULL
            articulos_qs = articulos_qs.annotate(
                movimientos_mes=Coalesce(Sum(movimiento_case), Value(0, output_field=DecimalField()))
            )
        else:
            # si no se solicitó mes, dejar movimientos_mes en 0 para facilitar el manejo en frontend
            articulos_qs = articulos_qs.annotate(movimientos_mes=Value(0, output_field=DecimalField()))

        # Ordenar por stock descendente y limitar top_n
        ordenado = articulos_qs.order_by('-stock')
        top_stocks = list(ordenado[:top_n])

        # Preparar respuesta (labels y values = stock). También incluir movimientos_mes por item si se envió mes.
        labels = []
        values = []
        movimientos = []  # opcional, devuelve los movimientos si se pidió mes

        for item in top_stocks:
            labels.append(item.nombre)
            # convertir stock a numero (int si entero)
            s = getattr(item, 'stock', 0) or 0
            try:
                s_float = float(s)
                if float(s_float).is_integer():
                    values.append(int(s_float))
                else:
                    values.append(round(s_float, 2))
            except Exception:
                values.append(0)

            if mes:
                mv = getattr(item, 'movimientos_mes', 0) or 0
                try:
                    mvf = float(mv)
                    if float(mvf).is_integer():
                        movimientos.append(int(mvf))
                    else:
                        movimientos.append(round(mvf, 2))
                except Exception:
                    movimientos.append(0)

        response_data = {
            "labels": labels,
            "values": values
        }
        if mes:
            response_data['movimientos_mes'] = movimientos

        return Response(response_data)

    def ventas_recientes(self, request, *args, **kwargs):
        mes = request.data.get('mes', 'todos')
        producto = request.data.get('producto', 'todos')
        metodo = request.data.get('metodo', 'todos')
        sucursal = request.data.get('sucursal')  # obligatorio
        year = now().year

        # Validar sucursal obligatoria
        if not sucursal:
            return Response({'detail': 'El campo "sucursal" es obligatorio.'}, status=400)

        # Query base - solo facturas del año actual
        query = Factura.objects.filter(fecha__year=year).exclude(estado='ANU').select_related('idcliente')

        # Filtrar por sucursal (intenta como id si viene numérico, si no filtra por el valor tal cual)
        try:
            query = query.filter(idsucursal=int(sucursal))
        except (ValueError, TypeError):
            query = query.filter(idsucursal=sucursal)

        # Aplicar filtros
        if mes != 'todos':
            query = query.filter(fecha__month=int(mes))

        # Filtro por método de pago (código de tarjeta)
        if metodo != 'todos':
            query = query.filter(tarjeta=metodo)

        # Filtro por producto
        if producto != 'todos':
            query = query.filter(
                Q(detfactu__idproduct__nombre__icontains=producto)
            ).distinct()

        ventas = query.order_by('-fecha', '-hora')

        resultado = []
        for venta in ventas:
            primer_detalle = venta.detfactu_set.first()

            # Determinar método de pago dinámicamente (tarjeta guardada como string)
            metodo_pago = 'Efectivo'  # Por defecto
            if venta.tarjeta:
                tarjeta_obj = TarjetaCre.objects.filter(codigo=str(venta.tarjeta)).first()
                if tarjeta_obj:
                    metodo_pago = tarjeta_obj.nombre
                else:
                    metodo_pago = f'Tarjeta {venta.tarjeta}'

            # Formatear producto
            nombre_producto = 'N/A'
            if primer_detalle:
                if primer_detalle.descrip:
                    nombre_producto = primer_detalle.descrip[:30] + '...' if len(primer_detalle.descrip) > 30 else primer_detalle.descrip
                elif primer_detalle.idproduct and primer_detalle.idproduct.nombre:
                    nombre_producto = primer_detalle.idproduct.nombre[:30] + '...' if len(primer_detalle.idproduct.nombre) > 30 else primer_detalle.idproduct.nombre

            # Cantidad (si es nota de crédito, invertimos el signo)
            if primer_detalle and primer_detalle.cantidad is not None:
                cant_val = float(primer_detalle.cantidad)
                if getattr(venta, 'documen', None) == 'NCR':
                    cant_val = -abs(cant_val)
            else:
                cant_val = 0.0

            # Total (usar totalfactu > total > 0); invertir si es NCR
            base_total = venta.totalfactu if getattr(venta, 'totalfactu', None) not in (None, '') else (venta.total or 0)
            try:
                total_val = float(base_total)
            except (TypeError, ValueError):
                total_val = 0.0
            if getattr(venta, 'documen', None) == 'NCR':
                total_val = -abs(total_val)

            resultado.append({
                'id': f'{venta.serie}-{venta.numero}',
                'fecha': venta.fecha.strftime('%d/%m/%Y') if venta.fecha else 'N/A',
                'producto': nombre_producto,
                'cant': cant_val,
                'metodo': metodo_pago,
                'total': total_val
            })

        return Response(resultado)


#ListaPrecios
class ListaPreciosView(APIView):
    def post(self, request):
        # Obtener todos los precios
        clase = request.data.get('clase', None)
        subclase = request.data.get('subclase', None)
        subgrupo = request.data.get('subgrupo', None)
        filters = {}
        if clase is not None:
            filters['idproduct__idclase'] = clase
        if subclase is not None:
            filters['idproduct__idsubcla'] = subclase
        if subgrupo is not None:
            filters['idproduct__clase3'] = subgrupo

        # Aplicamos el filtro dinámico
        precios = Precios.objects.filter(**filters)
        
        # Serializar los precios
        serializer = PreciosSerializer(precios, many=True)
        return Response(serializer.data)
    

class ProductoListView(APIView):
    def get_object(self, pk):
        try:
            if not pk:
                return Articulos.objects.all()
            else:
                return Articulos.objects.get(pk=pk)
                    
        except Articulos.DoesNotExist:
            raise Http404
    
    def get(self, request, pk=None, format=None):
        query = self.get_object(pk)
        serializer = ProductoSerializer(query, many=False if pk else True)
        return Response(serializer.data)


#Cotizacion
class CotizacionView(APIView):
    
    def get(self, request, format=None):
        detalles = Cotizacion.objects.all()
        serializer = CotizacionReadSerializer(detalles, many=True)
        return Response(serializer.data)

    def post(self, request, format=None):
        serializer = CotizacionSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
class CotizacionDetails(APIView):
    
    def get_object(self,opt, pk):
        try:
            if not opt:
                return Cotizacion.objects.get(pk=pk)
            else:
                if opt != 'like':
                    dictquery = {opt:pk}
                    return Cotizacion.objects.filter(**dictquery)
                else:
                    return Cotizacion.objects.filter(fecha__icontains=pk)
        except Cotizacion.DoesNotExist:
            raise Http404
    
    def get(self, request, option=None, pk=None, format=None):
        query = self.get_object(option,pk)
        serializer = CotizacionReadSerializer(query, many= True if option else False)
        return Response(serializer.data)
    def put(self, request, pk, format=None):
        query = self.get_object(None,pk)
        serializer = CotizacionSerializer(query, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({"message":"Datos actualizados exitosamente.",
                             "data":serializer.data,
                             "status":"success"})
        else:
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    def patch(self, request, pk, format=None):
        query = self.get_object(None,pk)
        serializer = CotizacionSerializer(query, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response({"message":"Datos actualizados exitosamente.",
                             "data":serializer.data,
                             "status":"success"})
        else:
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    def delete(self, request, pk, format=None):
        query = self.get_object(None,pk)
        query.delete()
        return Response({"message":"Elemento eliminado exitosamente.",
                        "status":"success"},status=status.HTTP_200_OK) 

class SearchCotizacion(APIView):
    def post(self, request):
        queryset = CotizacionFilter(request.data, queryset=Cotizacion.objects.all()).qs
        serializer = CotizacionReadSerializer(queryset, many= True)
        return Response(serializer.data)




#DetCotiza
class DetCotizaView(generics.ListCreateAPIView):
    def get(self, request, format=None):
        queryset = DetCotiza.objects.all()
        serializer = DetCotizaReadSerializer(queryset, many=True)
        return Response(serializer.data)

    def post(self, request, format=None):
        serializer = DetCotizaSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({"message":"success",
                             "data":serializer.data}, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class DetCotizaDetails(APIView):

    def get_object(self,opt, pk):
        try:
            if not opt:
                return DetCotiza.objects.get(pk=pk)
            else:
                if opt != 'like':
                    dictquery = {opt:pk}
                    return DetCotiza.objects.filter(**dictquery)
                else:
                    return DetCotiza.objects.filter(apellidos__icontains=pk)
        except DetCotiza.DoesNotExist:
            raise Http404
        
    def get(self, request, option, pk, format=None):
        query = self.get_object(option, pk)
        serializer = DetCotizaReadSerializer(query, many=True)
        return Response(serializer.data)
    def put(self, request, pk, format=None):
        query = self.get_object(None,pk)
        serializer = DetCotizaSerializer(query, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({"message":"Datos actualizados exitosamente.",
                             "data":serializer.data,
                             "status":"success"})
        else:
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    def delete(self, request, pk, format=None):
        query = self.get_object(None,pk)
        query.delete()
        return Response({"message":"Elemento eliminado exitosamente.",
                        "status":"success"},status=status.HTTP_200_OK) 
    


class GenerarCodigoAPIView(APIView):
    def get(self, request, format=None):
        # Obtener el último idproduct
        last_articulo = Articulos.objects.last()
        
        # Si hay artículos, tomar el último idproduct y sumar 1
        if last_articulo:
            next_idproduct = last_articulo.idproduct + 1
        else:
            # Si no hay artículos, empezar con 1
            next_idproduct = 1
        
        # Generar el código basado en el siguiente idproduct
        codigo = str(next_idproduct)

        return Response({"codigo": codigo}, status=status.HTTP_200_OK)
    

class CaracteristicaListCreateView(generics.ListCreateAPIView):
    queryset = Caracteristica.objects.all()
    serializer_class = CaracteristicaSerializer

class CaracteristicaDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Caracteristica.objects.all()
    serializer_class = CaracteristicaSerializer

# Estrategia
class EstrategiaListCreateView(generics.ListCreateAPIView):
    queryset = EstrategiaLiberacion.objects.all()
    serializer_class = EstrategiaLiberacionSerializer

class EstrategiaDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = EstrategiaLiberacion.objects.all()
    serializer_class = EstrategiaLiberacionSerializer

# Valor de Caracteristica
class ValorCaracteristicaListCreateView(generics.ListCreateAPIView):
    queryset = ValorCaracteristica.objects.all()
    serializer_class = ValorCaracteristicaSerializer

class ValorCaracteristicaDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = ValorCaracteristica.objects.all()
    serializer_class = ValorCaracteristicaSerializer


class ValorCaracteristicaFiltroView(generics.ListAPIView):
    serializer_class = ValorCaracteristicaSerializer

    def get_queryset(self):
        campo = self.kwargs['campo']
        valor = self.kwargs['valor']

        # Verifica que el campo es válido para evitar inyecciones
        if campo not in ['idcaracteristica', 'idestrategia', 'operador', 'valor']:
            raise ValidationError({'error': 'Campo no permitido'})

        # Filtrar dinámicamente usando **kwargs
        filtro = {campo: valor}
        return ValorCaracteristica.objects.filter(**filtro)


# Nivel de Aprobacion
class NivelAprobacionListCreateView(generics.ListCreateAPIView):
    queryset = NivelAprobacion.objects.all()
    serializer_class = NivelAprobacionSerializer

class NivelAprobacionDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = NivelAprobacion.objects.all()
    serializer_class = NivelAprobacionSerializer

# Aprobador
class AprobadorListCreateView(generics.ListCreateAPIView):
    queryset = Aprobador.objects.all()
    serializer_class = AprobadorSerializer

class AprobadorDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Aprobador.objects.all()
    serializer_class = AprobadorSerializer


class NivelAprobacionListView(APIView):
    def get(self, request, estrategia_id, format=None):
        niveles = NivelAprobacion.objects.filter(estrategia_id=estrategia_id)
        serializer = NivelAprobacionSerializer(niveles, many=True)
        return Response(serializer.data)
    
# Listar aprobaciones (para consultar las aprobaciones de un documento, por ejemplo)
class AprobacionListView(generics.ListAPIView):
    queryset = Aprobacion.objects.all()
    serializer_class = AprobacionSerializer

# Vista detalle de Aprobacion (CRUD básico)
class AprobacionDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Aprobacion.objects.all()
    serializer_class = AprobacionSerializer


class AprobacionesPorDocumentoView(generics.ListAPIView):
    serializer_class = AprobacionDetailSerializer

    def get_queryset(self):
        id_documento = self.kwargs.get('pk')
        tipo_documento = self.kwargs.get('tipo')

        # Mapeamos el tipo de documento a su modelo correspondiente
        modelos_documento = {
            'factura': Factura,
            'solicitud_req': SolicitudRequerimiento,
            'orden_compra': OrdenCompra,
        }

        modelo = modelos_documento.get(tipo_documento.lower())
        if not modelo:
            return Aprobacion.objects.none()  # Si el tipo no es válido, devolver lista vacía

        # Filtrar las aprobaciones por object_id y content_type
        content_type = ContentType.objects.get_for_model(modelo)
        return Aprobacion.objects.filter(object_id=id_documento, content_type=content_type)


class AprobacionesPorAprobadorView(generics.ListAPIView):
    serializer_class = AprobacionDetailSerializer
    #permission_classes = [IsAuthenticated]

    def get_queryset(self):
        aprobador_id = self.kwargs.get('aprobador_id')
        tipo_doc = self.kwargs.get('tipo')  # Tipo de documento como parámetro en la URL

        queryset = Aprobacion.objects.all()

        if aprobador_id:
            queryset = queryset.filter(aprobador_id=aprobador_id)

        if tipo_doc:
            try:
                content_type = ContentType.objects.get(id=tipo_doc)
                queryset = queryset.filter(content_type=content_type)
            except ContentType.DoesNotExist:
                return Aprobacion.objects.none()  # Retorna vacío si el tipo de documento no existe

        return queryset
    

@api_view(["POST"])
def search_aprobaciones(request, aprobador_id):
    data = request.data

    if not aprobador_id:
        return Response({"message": "El aprobador_id es requerido.", "status": "error"}, 
                        status=status.HTTP_400_BAD_REQUEST)
    
    tipo_doc = data.get("tipo_doc")
    if not tipo_doc:
        return Response({"message": "El tipo de documento es obligatorio.", "status": "error"},
                        status=status.HTTP_400_BAD_REQUEST)

    print(tipo_doc)
    try:
        content_type = ContentType.objects.get(id=tipo_doc)
    except ContentType.DoesNotExist:
        return Response({"message": "El tipo de documento no existe.", "status": "error"}, 
                        status=status.HTTP_400_BAD_REQUEST)

    try:
        top = int(data.get("top", 10))  
        opcion = data.get("opcion", "fecha_aprobacion")  
        scale = "-" + opcion if data.get("scale") == "DESC" else opcion
    except ValueError:
        return Response({"message": "El parámetro 'top' debe ser un número.", "status": "error"}, 
                        status=status.HTTP_400_BAD_REQUEST)

    queryset = Aprobacion.objects.filter(aprobador_id=aprobador_id, content_type=content_type)

    queryset = AprobacionFilter(data, queryset=queryset).qs

    queryset = queryset.order_by(scale)[:top]

    serializer = AprobacionDetailSerializer(queryset, many=True)
    return Response({"message": "success", "data": serializer.data}, status=status.HTTP_200_OK)
    
# Vista para aprobar documentos
class AprobarDocumentoView(APIView):
    def post(self, request, format=None):
        aprobacion_id = request.data.get('aprobacion_id')
        aprobador_id = request.data.get('aprobador_id')
        nuevo_estado = request.data.get('estado')

        # Validar que el estado sea correcto
        if nuevo_estado not in ['Aprobado', 'Rechazado']:
            return Response(
                {"error": "Estado inválido, debe ser 'Aprobado' o 'Rechazado'."},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Buscar la aprobación, asegurando que pertenece al aprobador enviado
        aprobacion = get_object_or_404(Aprobacion, id=aprobacion_id, aprobador_id=aprobador_id)

        # Obtener el documento asociado
        documento = aprobacion.content_type.model_class().objects.get(pk=aprobacion.object_id)

        # Obtener la estrategia de liberación del documento
        estrategia = documento.idestrategia

        # Obtener el nivel de aprobación actual
        nivel_actual = get_object_or_404(NivelAprobacion, estrategia=estrategia, idaprobador=aprobador_id)

        # Verificar que los niveles anteriores ya fueron aprobados
        niveles_previos = NivelAprobacion.objects.filter(
            estrategia=estrategia, 
            orden__lt=nivel_actual.orden
        )

        for nivel in niveles_previos:
            if not Aprobacion.objects.filter(nivel=nivel, estado="Aprobado").exists():
                return Response(
                    {"error": f"No puedes aprobar aún. El nivel {nivel.orden} ({nivel.idaprobador}) no ha sido aprobado."},
                    status=status.HTTP_400_BAD_REQUEST
                )

        # Actualizar la aprobación
        aprobacion.estado = nuevo_estado
        aprobacion.fecha_aprobacion = timezone.now()
        aprobacion.save()

        # Verificar si todas las aprobaciones del documento ya fueron aprobadas
        documento.verificar_liberacion()  

        return Response(AprobacionSerializer(aprobacion).data, status=status.HTTP_200_OK)


# Vista opcional para re-evaluar manualmente la estrategia de un documento.
class EvaluarEstrategiaView(APIView):
    def post(self, request, documento_id, format=None):
        # En este ejemplo, asumimos que el documento es una Factura. En un sistema real, podrías utilizar GenericForeignKey o endpoints separados para cada tipo.
        factura = get_object_or_404(Factura, id=documento_id)
        estrategia = factura.asignar_estrategia()
        if estrategia:
            factura.generar_aprobaciones()
            return Response({"mensaje": "Estrategia aplicada y aprobaciones generadas.", "estrategia": estrategia.nombre},
                            status=status.HTTP_200_OK)
        else:
            return Response({"mensaje": "No se encontró estrategia aplicable. Proceso manual requerido."},
                            status=status.HTTP_200_OK)
        


class ListarModelosDocumentoBase(APIView):
    #permission_classes = [IsAuthenticated]

    def _listar_modelos_documento_base(self):
        modelos = []
        for model in apps.get_models():
            if issubclass(model, DocumentoBase) and model is not DocumentoBase:
                modelos.append({
                    'nombre': model.__name__,
                    'content_type_id': ContentType.objects.get_for_model(model).id
                })
        return modelos

    def get(self, request):
        modelos = self._listar_modelos_documento_base()
        return Response(modelos)


class SolicitudRequerimientoAPIView(APIView):
    def get(self, request, pk=None):
        if pk:
            try:
                solicitud = SolicitudRequerimiento.objects.select_related('idpersonal', 'idproveedor').get(pk=pk)
                serializer = SolicitudRequerimientoDetailSerializer(solicitud)
                return Response(serializer.data)
            except SolicitudRequerimiento.DoesNotExist:
                return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)
        else:
            solicitudes = SolicitudRequerimiento.objects.all()
            serializer = SolicitudRequerimientoSerializer(solicitudes, many=True)
            return Response(serializer.data)

    def post(self, request):
        serializer = SolicitudRequerimientoSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def put(self, request, pk):
        try:
            solicitud = SolicitudRequerimiento.objects.get(pk=pk)
        except SolicitudRequerimiento.DoesNotExist:
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)
        serializer = SolicitudRequerimientoSerializer(solicitud, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, pk):
        try:
            solicitud = SolicitudRequerimiento.objects.get(pk=pk)
        except SolicitudRequerimiento.DoesNotExist:
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)
        solicitud.delete()
        return Response({"detail": "Deleted successfully."}, status=status.HTTP_204_NO_CONTENT)


# CRUD para OrdenCompra
class OrdenCompraAPIView(APIView):
    def get(self, request, pk=None):
        if pk:
            try:
                orden = OrdenCompra.objects.select_related('idpersonal', 'idproveedor').get(pk=pk)
                serializer = OrdenCompraDetailSerializer(orden)
                return Response(serializer.data)
            except OrdenCompra.DoesNotExist:
                return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)
        else:
            ordenes = OrdenCompra.objects.all()
            serializer = OrdenCompraSerializer(ordenes, many=True)
            return Response(serializer.data)

    def post(self, request):
        serializer = OrdenCompraSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def put(self, request, pk):
        try:
            orden = OrdenCompra.objects.get(pk=pk)
        except OrdenCompra.DoesNotExist:
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)
        serializer = OrdenCompraSerializer(orden, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, pk):
        try:
            orden = OrdenCompra.objects.get(pk=pk)
        except OrdenCompra.DoesNotExist:
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)
        orden.delete()
        return Response({"detail": "Deleted successfully."}, status=status.HTTP_204_NO_CONTENT)
    

class SolicitudCompraDetalleList(APIView):
    """
    Lista todos los detalles de solicitudes de compra o crea un nuevo detalle.
    """
    def get(self, request, format=None):
        detalles = SolicitudCompraDetalle.objects.all()
        serializer = SolicitudCompraDetalleSerializer(detalles, many=True)
        return Response(serializer.data)

    def post(self, request, format=None):
        serializer = SolicitudCompraDetalleSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class SolicitudCompraDetalleDetail(APIView):
    """
    Recupera, actualiza o elimina un detalle de solicitud de compra específico.
    """
    def get_object(self, pk):
        try:
            return SolicitudCompraDetalle.objects.get(pk=pk)
        except SolicitudCompraDetalle.DoesNotExist:
            raise Http404

    def get(self, request, pk, format=None):
        detalle = self.get_object(pk)
        serializer = SolicitudCompraDetalleSerializer(detalle)
        return Response(serializer.data)

    def put(self, request, pk, format=None):
        detalle = self.get_object(pk)
        serializer = SolicitudCompraDetalleSerializer(detalle, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, pk, format=None):
        detalle = self.get_object(pk)
        detalle.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class OrdenCompraDetalleList(APIView):
    
    def get(self, request, format=None):
        detalles = OrdenCompraDetalle.objects.all()
        serializer = OrdenCompraDetalleSerializer(detalles, many=True)
        return Response(serializer.data)

    def post(self, request, format=None):
        serializer = OrdenCompraDetalleSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class OrdenCompraDetalleDetail(APIView):
    
    def get_object(self, pk):
        try:
            return OrdenCompraDetalle.objects.get(pk=pk)
        except OrdenCompraDetalle.DoesNotExist:
            raise Http404

    def get(self, request, pk, format=None):
        detalle = self.get_object(pk)
        serializer = OrdenCompraDetalleSerializer(detalle)
        return Response(serializer.data)

    def put(self, request, pk, format=None):
        detalle = self.get_object(pk)
        serializer = OrdenCompraDetalleSerializer(detalle, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, pk, format=None):
        detalle = self.get_object(pk)
        detalle.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
    

class DetallesPorSolicitudView(APIView):
    """
    Vista para obtener los detalles de una solicitud de compra específica.
    """
    def get(self, request, idsolicitud):
        """
        Maneja las solicitudes GET para recuperar los detalles de una solicitud de compra.
        """
        try:
            detalles = SolicitudCompraDetalle.objects.filter(idsolicitud=idsolicitud).select_related('idproduct')
            if not detalles.exists():
                return Response(
                    {"detail": "No se encontraron detalles para la solicitud de compra proporcionada."},
                    status=status.HTTP_404_NOT_FOUND
                )
            serializer = SolicitudCompraDetalleSerializerP(detalles, many=True)
            return Response(serializer.data, status=status.HTTP_200_OK)
        except Exception as e:
            return Response(
                {"detail": f"Error al recuperar los detalles: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
        

class DetallesPorOrdenCompraView(APIView):
    """
    Vista para obtener los detalles de una solicitud de compra específica.
    """
    def get(self, request, idorden):
        """
        Maneja las solicitudes GET para recuperar los detalles de una solicitud de compra.
        """
        try:
            detalles = OrdenCompraDetalle.objects.filter(idorden=idorden).select_related('idproduct')
            if not detalles.exists():
                return Response(
                    {"detail": "No se encontraron detalles para la orden de compra proporcionada."},
                    status=status.HTTP_404_NOT_FOUND
                )
            serializer = OrdenCompraDetalleSerializerP(detalles, many=True)
            return Response(serializer.data, status=status.HTTP_200_OK)
        except Exception as e:
            return Response(
                {"detail": f"Error al recuperar los detalles: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
        
class SolicitudesAprobadas(APIView):
    """
    Vista para obtener los la lista de solicitudes liberadas
    """
    def get(self,request, id):
        try:
            detalles = SolicitudRequerimiento.objects.filter(estado_liberacion="liberado")
            if not detalles.exists():
                return Response(
                    {"detail": "No se encontraron solicitudes liberadas."},
                    status=status.HTTP_404_NOT_FOUND
                )
            serializer = SolicitudRequerimientoDetailSerializer(detalles, many=True)
            return Response(serializer.data, status=status.HTTP_200_OK)
        except Exception as e:
            return Response(
                {"detail": f"Error al recuperar las solicitudes: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        

#Clientedirecciones
class ClienDireListCreateView(generics.ListCreateAPIView):
    queryset = ClienDire.objects.all()
    serializer_class = ClienDireSerializer
    name = "ZonaUbicacion List View"

# Obtener, actualizar (PUT/PATCH) y eliminar (DELETE)
class ClienDireRetrieveUpdateDestroyView(generics.RetrieveUpdateDestroyAPIView):
    queryset = ClienDire.objects.all()
    serializer_class = ClienDireSerializer
    name = "ZonaUbicacion Detail View"


#Orden Produccion
class OrdenProduccionList(APIView):
    
    def get(self, request, format=None):
        detalles = OrdenProduccion.objects.all()
        serializer = OrdenProduccionSerializer(detalles, many=True)
        return Response(serializer.data)

    def post(self, request, format=None):
        serializer = OrdenProduccionSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

#OrdenProduccion
class OrdenProduccionDetail(APIView):
    
    def get_object(self, pk):
        try:
            return OrdenProduccion.objects.get(pk=pk)
        except OrdenProduccion.DoesNotExist:
            raise Http404

    def get(self, request, pk, format=None):
        detalle = self.get_object(pk)
        serializer = OrdenProduccionReadSerializer(detalle)
        return Response(serializer.data)

    def put(self, request, pk, format=None):
        detalle = self.get_object(pk)
        serializer = OrdenProduccionSerializer(detalle, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, pk, format=None):
        detalle = self.get_object(pk)
        detalle.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
    

class DetOrdenProdIngresoList(APIView):
    
    def get(self, request, format=None):
        detalles = DetOrdenProdIngreso.objects.all()
        serializer = DetOrdenProdIngresoSerializer(detalles, many=True)
        return Response(serializer.data)

    def post(self, request, format=None):
        serializer = DetOrdenProdIngresoSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

#DetOrdenProdIngreso
class DetOrdenProdIngresoDetail(APIView):
    
    def get_object(self, pk):
        try:
            return DetOrdenProdIngreso.objects.get(pk=pk)
        except DetOrdenProdIngreso.DoesNotExist:
            raise Http404

    def get(self, request, pk, format=None):
        detalle = self.get_object(pk)
        serializer = DetOrdenProdIngresoSerializer(detalle)
        return Response(serializer.data)

    def put(self, request, pk, format=None):
        detalle = self.get_object(pk)
        serializer = DetOrdenProdIngresoSerializer(detalle, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, pk, format=None):
        detalle = self.get_object(pk)
        detalle.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
    
#DetOrdenProdSalida
class DetOrdenProdSalidaList(APIView):
    
    def get(self, request, format=None):
        detalles = DetOrdenProdSalida.objects.all()
        serializer = DetOrdenProdSalidaSerializer(detalles, many=True)
        return Response(serializer.data)

    def post(self, request, format=None):
        serializer = DetOrdenProdSalidaSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class DetOrdenProdSalidaDetail(APIView):
    
    def get_object(self, pk):
        try:
            return DetOrdenProdSalida.objects.get(pk=pk)
        except DetOrdenProdSalida.DoesNotExist:
            raise Http404

    def get(self, request, pk, format=None):
        detalle = self.get_object(pk)
        serializer = DetOrdenProdSalidaSerializer(detalle)
        return Response(serializer.data)

    def put(self, request, pk, format=None):
        detalle = self.get_object(pk)
        serializer = DetOrdenProdSalidaSerializer(detalle, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, pk, format=None):
        detalle = self.get_object(pk)
        detalle.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
    



class ReporteVentasDiario(APIView):
    
    def post(self, request):
        fecini = request.data.get('fecini')
        fecfin = request.data.get('fecfin')
        idsucursal = request.data.get('idsucursal')
        idpersonal = request.data.get('idpersonal')

        # Validación básica de fechas
        if not fecini or not fecfin or not idpersonal:
            return Response(
                {"message": "Debe proporcionar un rango de fechas y usuario validos."},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        personal = Personal.objects.get(idpersonal=idpersonal)

        es_aprobador = False
        if personal:
            es_aprobador = Aprobador.objects.filter(idusuario=personal.idusuario.id).exists()

        # Si no es aprobador, idsucursal es obligatorio
        if not es_aprobador and not idsucursal:
            return Response(
                {"message": "Debe proporcionar la sucursal."},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Función para sanear nombres a alias válidos
        def sanitize(name):
            return re.sub(r'[^0-9a-zA-Z]+', '_', name)

        # Cargar métodos de tarjeta
        tarjetas = TarjetaCre.objects.all()
        metodos = []
        for t in tarjetas:
            alias = sanitize(t.nombre)
            metodos.append({'alias': alias, 'nombre': t.nombre, 'codigo': t.codigo})

        # Anotaciones dinámicas: efectivo y cada tarjeta usando alias
        annotations = {
            'efectivo': Sum(Coalesce(F('efectivo'), Value(0), output_field=DecimalField()))
        }
        for m in metodos:
            annotations[m['alias']] = Sum(
                Case(
                    When(tarjeta=m['codigo'], then=F('tarjetachq')),
                    default=Value(0),
                    output_field=DecimalField()
                )
            )

        # Construir queryset según permisos
        qs = Factura.objects.filter(fecha__range=(fecini, fecfin)).exclude(
            Q(estado='ANU') | Q(documen='NCR')
        )
       
        if not es_aprobador:
            qs = qs.filter(idsucursal=idsucursal)

        # Agregar agrupación y anotaciones
        resumen = (
            qs.values('idsucursal', 'idsucursal__nombre')
              .annotate(**annotations)
              .order_by('idsucursal')
        )

        # Columnas con nombres originales
        columnas = ['efectivo'] + [m['nombre'] for m in metodos]

        # Construir datos
        data = []
        for row in resumen:
            suc_id = row.pop('idsucursal')
            suc_nombre = row.pop('idsucursal__nombre', '')
            registro = {'sucursal_id': suc_id, 'sucursal_nombre': suc_nombre}
            registro['efectivo'] = row.get('efectivo', 0)
            for m in metodos:
                registro[m['nombre']] = row.get(m['alias'], 0)
            data.append(registro)

        if not data:
            return Response(
                {"message": "No se encontraron facturas para los criterios proporcionados."},
                status=status.HTTP_404_NOT_FOUND
            )

        return Response({
            "message": "success",
            "columnas": columnas,
            "data": data
        }, status=status.HTTP_200_OK)



class ReporteVentasDiarioCaja(APIView):
    """
    Retorna resumen diario de caja por sucursal incluyendo:
    - Ventas totales (efectivo + otros)
    - Ventas efectivo (solo efectivo)
    - Ingresos efectivo (Ingresos.formapago='10')
    - Salidas efectivo (todas en Salidas.total)
    - Saldo efectivo = ventas efectivo + ingresos efectivo − salidas efectivo
    - Total bancos venta (solo tarjetachq)
    - Total bancos otros (Ingresos.formapago!='10')
    - Total bancos = total bancos venta + total bancos otros
    """
    def post(self, request):
        fecini     = request.data.get('fecini')
        fecfin     = request.data.get('fecfin')
        idsucursal = request.data.get('idsucursal')
        idpersonal = request.data.get('idpersonal')

        if not fecini or not fecfin or not idpersonal:
            return Response(
                {"message": "Debe proporcionar un rango de fechas y usuario validos."},
                status=status.HTTP_400_BAD_REQUEST
            )
        try:
            personal = Personal.objects.get(idpersonal=idpersonal)
        except Personal.DoesNotExist:
            return Response(
                {"message": "Personal no encontrado."},
                status=status.HTTP_404_NOT_FOUND
            )

        es_aprobador = Aprobador.objects.filter(
            idusuario=personal.idusuario.id
        ).exists()
        if not es_aprobador and not idsucursal:
            return Response(
                {"message": "Debe proporcionar la sucursal para usuarios no aprobadores."},
                status=status.HTTP_400_BAD_REQUEST
            )

        # 1. Ventas por sucursal (pagos mixtos)
        qs = Factura.objects.filter(fecha__range=(fecini, fecfin)) \
                             .exclude(estado='ANU')
        if not es_aprobador:
            qs = qs.filter(idsucursal=idsucursal)

        ventas_qs = qs.values(
            'idsucursal',
            'idsucursal__nombre',
            'moneda',
        ).annotate(
            ventas_efectivo=Sum(
                Case(
                    When(documen='NCR', then=-F('efectivo')),
                    default=F('efectivo'),
                    output_field=DecimalField()
                )
            ),
            total_bancos_venta=Sum(
                Case(
                    When(documen='NCR', then=-F('tarjetachq')),
                    default=F('tarjetachq'),
                    output_field=DecimalField()
                )
            )
        ).annotate(
            ventas=F('ventas_efectivo') + F('total_bancos_venta')
        ).order_by('idsucursal', 'moneda')
        
        # 2. Ingresos de caja por sucursal y moneda
        ing_qs = Ingreso.objects.filter(fecha__range=(fecini, fecfin))
        if not es_aprobador:
            ing_qs = ing_qs.filter(idsucursal=idsucursal)

        ingresos_qs = ing_qs.values('idsucursal', 'moneda').annotate(
            ingresos_efectivo=Sum(
                Case(
                    When(formapago='10', then=F('total')),
                    default=Value(0),
                    output_field=DecimalField()
                )
            ),
            ingresos_otros=Sum(
                Case(
                    When(~Q(formapago='10'), then=F('total')),
                    default=Value(0),
                    output_field=DecimalField()
                )
            )
        )
        # clave: (sucursal, moneda)
        ingresos_map = {
            (x['idsucursal'], x['moneda']): x
            for x in ingresos_qs
        }

        # 3. Salidas de caja por sucursal y moneda (siempre efectivo)
        sal_qs = Salida.objects.filter(fecha__range=(fecini, fecfin))
        if not es_aprobador:
            sal_qs = sal_qs.filter(idsucursal=idsucursal)

        salidas_qs = sal_qs.values('idsucursal', 'moneda').annotate(
            salidas_efectivo=Sum('total')
        )
        salidas_map = {
            (x['idsucursal'], x['moneda']): x['salidas_efectivo']
            for x in salidas_qs
        }

        # 4. Columnas y armado de data
        columnas = [
            'Sucursal',
            'Moneda',
            'ventas',
            'ventas efectivo',
            'ingresos efectivo',
            'salidas efectivo',
            'saldo efectivo',
            'total bancos venta',
            'total bancos otros',
            'total bancos'
        ]
        data = []
        for row in ventas_qs:
            suc    = row['idsucursal']
            nombre = row['idsucursal__nombre']
            mon    = row['moneda']

            ve   = float(row['ventas_efectivo']   or 0)
            tbv  = float(row['total_bancos_venta'] or 0)
            vtot = ve + tbv

            ing = ingresos_map.get((suc, mon), {})
            ie  = float(ing.get('ingresos_efectivo') or 0)
            io  = float(ing.get('ingresos_otros')     or 0)

            se       = float(salidas_map.get((suc, mon), 0) or 0)
            saldo_ef = ve + ie - se

            tb = tbv + io   

            data.append({
                'sucursal_id':         suc,
                'sucursal_nombre':     nombre,
                'moneda':              mon,
                'ventas':              round(vtot, 2),
                'ventas efectivo':     round(ve, 2),
                'ingresos efectivo':   round(ie, 2),
                'salidas efectivo':    round(se, 2),
                'saldo efectivo':      round(saldo_ef, 2),
                'total bancos venta':  round(tbv, 2),
                'total bancos otros':  round(io, 2),
                'total bancos':        round(tb, 2),
            })

        if not data:
            return Response(
                {"message": "No se encontraron registros para los criterios proporcionados."},
                status=status.HTTP_404_NOT_FOUND
            )

        return Response({
            "message":  "success",
            "columnas": columnas,
            "data":     data
        }, status=status.HTTP_200_OK)


class ExportVentasDiarioExcel(APIView):
    """Genera un Excel del reporte de ventas diario usando xlsxwriter y tempfile"""
    def post(self, request):
        rep = ReporteVentasDiario()
        json_resp = rep.post(request)
        if json_resp.status_code != 200:
            return json_resp
        payload = json_resp.data

        # Crear archivo temporal en MEDIA_ROOT
        with tempfile.NamedTemporaryFile(suffix='.xlsx', dir=MEDIA_ROOT, delete=False) as tmp:
            tmp_path = tmp.name
            workbook = xlsxwriter.Workbook(tmp_path)
            worksheet = workbook.add_worksheet('Ventas Diario')

            # Escribir encabezados
            headers = ['Sucursal'] + payload['columnas']
            for col_num, header in enumerate(headers):
                worksheet.write(0, col_num, header)

            # Escribir datos
            for row_num, row in enumerate(payload['data'], start=1):
                worksheet.write(row_num, 0, row.get('sucursal_nombre', ''))
                for col_num, key in enumerate(payload['columnas'], start=1):
                    worksheet.write(row_num, col_num, row.get(key, 0))

            workbook.close()

        download_url = f'/{os.path.basename(tmp_path)}'  

        return JsonResponse({'download_url': download_url})


class ExportVentasDiarioCajaExcel(APIView):
    """Genera un Excel del reporte de caja diario usando xlsxwriter y tempfile"""
    def post(self, request):
        rep = ReporteVentasDiarioCaja()
        json_resp = rep.post(request)
        if json_resp.status_code != 200:
            return json_resp
        payload = json_resp.data

        fixed_cols = ['Sucursal','Moneda', 'efectivo', 'ingresos caja', 'salidas caja', 'total caja']
        dynamic = [c for c in payload['columnas'] if c not in fixed_cols]
        headers = fixed_cols + dynamic
        
        with tempfile.NamedTemporaryFile(suffix='.xlsx', dir=settings.MEDIA_ROOT, delete=False) as tmp:
            tmp_path = tmp.name
            workbook = xlsxwriter.Workbook(tmp_path)
            worksheet = workbook.add_worksheet('Caja Diario')

            # Encabezados
            for col_num, header in enumerate(headers):
                worksheet.write(0, col_num, header)

            # Filas
            for row_num, row in enumerate(payload['data'], start=1):
                # Sucursal
                worksheet.write(row_num, 0, row.get('sucursal_nombre', ''))
                # columnas fijas
                worksheet.write(row_num, 1, row.get('moneda', 0))
                worksheet.write(row_num, 2, row.get('efectivo', 0))
                worksheet.write(row_num, 3, row.get('ingresos caja', 0))
                worksheet.write(row_num, 4, row.get('salidas caja', 0))
                worksheet.write(row_num, 5, row.get('total caja', 0))
                # dinámicas
                for col_index, key in enumerate(dynamic, start=5):
                    worksheet.write(row_num, col_index, row.get(key, 0))

            workbook.close()

        download_url = f'/{os.path.basename(tmp_path)}'  

        return JsonResponse({'download_url': download_url})

#GuiaCompra
class GuiaCompraList(APIView):
    
    def get(self, request, format=None):
        detalles = GuiaCompra.objects.all()
        serializer = GuiaCompraSerializer(detalles, many=True)
        return Response(serializer.data)

    def post(self, request, format=None):
        serializer = GuiaCompraSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class GuiaCompraDetail(APIView):
    
    def get_object(self, pk):
        try:
            return GuiaCompra.objects.get(pk=pk)
        except GuiaCompra.DoesNotExist:
            raise Http404

    def get(self, request, pk, format=None):
        detalle = self.get_object(pk)
        serializer = GuiaCompraSerializer(detalle)
        return Response(serializer.data)

    def put(self, request, pk, format=None):
        detalle = self.get_object(pk)
        serializer = GuiaCompraSerializer(detalle, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, pk, format=None):
        detalle = self.get_object(pk)
        detalle.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
    
#DocGuiaRelaci
class DocGuiaRelaciListCreateView(generics.ListCreateAPIView):
    queryset = DocGuiaRelaci.objects.all()
    serializer_class = DocGuiaRelaciSerializer
    name = "ZonaUbicacion List View"

# Obtener, actualizar (PUT/PATCH) y eliminar (DELETE)
class DocGuiaRelaciRetrieveUpdateDestroyView(generics.RetrieveUpdateDestroyAPIView):
    queryset = DocGuiaRelaci.objects.all()
    serializer_class = DocGuiaRelaciSerializer
    name = "ZonaUbicacion Detail View"


class FillDetajusteCostoPromedioAPIView(APIView):
    """
    POST: { "idajuste": <int> }
    - Calcula costo promedio usando lógica CORREGIDA
    - Asigna valunit solo si es NULL o 0
    - NO persiste
    ACTUALIZADO: Usa lógica consistente con KardexValoradoAPIView
    """
    def post(self, request):
        def to_decimal_safe(value):
            if value is None or value == '':
                return Decimal('0')
            if isinstance(value, Decimal):
                return value
            try:
                return Decimal(str(value))
            except (InvalidOperation, TypeError, ValueError):
                return Decimal('0')

        idajuste = request.data.get('idajuste')
        if not idajuste:
            return Response({'error': 'Falta parámetro: idajuste'}, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            idajuste = int(idajuste)
        except (ValueError, TypeError):
            return Response({'error': 'idajuste inválido'}, status=status.HTTP_400_BAD_REQUEST)

        # Obtener el ajuste para conocer fecha y sucursal
        try:
            ajuste = Ajuste.objects.get(idajuste=idajuste)
        except Ajuste.DoesNotExist:
            return Response({'error': 'Ajuste no encontrado'}, status=status.HTTP_404_NOT_FOUND)

        detalles = Detajuste.objects.filter(
            Q(idajuste__idajuste=idajuste) | Q(idajuste=idajuste),
            Q(valunit__isnull=True) | Q(valunit=0)
        ).select_related('idproduct')

        if not detalles.exists():
            return JsonResponse({'detalles': [], 'count': 0})

        # Mapa de prioridades actualizado
        tipo_prioridad_map = {
            'ajuste_entrada': 0,
            'compra': 1,
            'guia_destino': 2,
            'op_ingreso': 2,
            'nota_credito': 3,
            'ajuste_salida': 4,
            'guia_origen': 5,
            'op_salida': 5,
            'venta': 6
        }

        result = []
        for det in detalles:
            try:
                # Usar el método CORREGIDO para calcular costo promedio
                costo_promedio = self._obtener_costo_promedio_a_fecha_corregido(
                    idarticulo=det.idproduct.idproduct,
                    fecha_limite=ajuste.fecha,
                    idsucursal=ajuste.idsucursal,
                    prioridad_map=tipo_prioridad_map,
                    to_decimal=to_decimal_safe
                )

                # Normalizar a 6 decimales para valunit
                valunit = costo_promedio.quantize(Decimal('0.000000'))

                result.append({
                    'id_det': det.id_det,
                    'valunit': format(valunit, 'f')
                })
            except Exception as e:
                result.append({
                    'id_det': det.id_det,
                    'error': f'Error calculando costo promedio: {str(e)}'
                })

        return JsonResponse({
            'detalles': result,
            'count': len(result)
        })
    
    def _obtener_costo_promedio_a_fecha_corregido(self, idarticulo, fecha_limite, idsucursal, 
                                                   prioridad_map, to_decimal):
        """
        Método CORREGIDO: Usa lógica consistente con KardexValoradoAPIView
        Para salidas: precio_unitario = None (no Decimal('0'))
        """
        from datetime import datetime, time
        from django.db.models import Q
        
        if isinstance(fecha_limite, str):
            fecha_limite = datetime.strptime(fecha_limite, '%Y-%m-%d').date()

        movimientos = []

        # COMPRAS
        compras = Detcompra.objects.filter(
            idproduct=idarticulo,
            idcompra__fecemi__lt=fecha_limite,
            idcompra__idsucursal=idsucursal
        ).exclude(idcompra__estado='ANU')

        for c in compras:
            cantidad = to_decimal(c.cantidad)
            precio = to_decimal(c.precio)
            flete = to_decimal(c.flete)
            otros = to_decimal(c.otros)
            tcambio = to_decimal(getattr(c.idcompra, 'tcambio', 1))
            
            flete_unitario = (flete / cantidad) if cantidad != 0 else Decimal('0')
            otros_unitario = (otros / cantidad) if cantidad != 0 else Decimal('0')
            precompra = (precio + flete_unitario + otros_unitario) * tcambio
            
            movimientos.append({
                'fecha': c.idcompra.fecemi,
                'hora': getattr(c.idcompra, 'hora', time(0,0)),
                'tipo': 'compra',
                'cantidad': cantidad,
                'precio_unitario': precompra,
                'valor_total': precompra * cantidad,
                'prioridad': prioridad_map['compra']
            })

        # VENTAS - CORREGIDO: precio_unitario = None
        ventas = Detfactu.objects.filter(
            idproduct=idarticulo,
            idfactura__fecha__lt=fecha_limite,
            idfactura__idsucursal=idsucursal
        ).exclude(
            Q(idfactura__estado='ANU') |
            Q(idfactura__documen='NCR')
        )

        for v in ventas:
            cantidad = to_decimal(v.cantidad)
            movimientos.append({
                'fecha': v.idfactura.fecha,
                'hora': getattr(v.idfactura, 'hora', time(0,0)),
                'tipo': 'venta',
                'cantidad': cantidad,
                'precio_unitario': None,  # CORRECCIÓN: None en lugar de Decimal('0')
                'valor_total': None,      # CORRECCIÓN: None
                'prioridad': prioridad_map['venta']
            })

        # NOTAS DE CRÉDITO - CORREGIDO
        ncr = Detfactu.objects.filter(
            idproduct=idarticulo,
            idfactura__fecha__lt=fecha_limite,
            idfactura__idsucursal=idsucursal,
            idfactura__documen='NCR'
        ).exclude(
            Q(idfactura__motivo__in=['03', '04', '05', '08', '09', '13']) |
            Q(idfactura__estado='ANU')
        )

        for nc in ncr:
            cantidad = to_decimal(nc.cantidad)
            movimientos.append({
                'fecha': nc.idfactura.fecha,
                'hora': getattr(nc.idfactura, 'hora', time(0,0)),
                'tipo': 'nota_credito',
                'cantidad': cantidad,
                'precio_unitario': None,  # CORRECCIÓN: None
                'valor_total': None,      # CORRECCIÓN: None
                'prioridad': prioridad_map['nota_credito']
            })

        # AJUSTES - CORREGIDO
        ajustes = Detajuste.objects.filter(
            idproduct=idarticulo,
            idajuste__fecha__lt=fecha_limite,
            idajuste__idsucursal=idsucursal
        ).exclude(idajuste__estado='ANU')

        for aj in ajustes:
            cantidad = to_decimal(aj.cantidad)
            valunit = to_decimal(aj.valunit)
            tipo_ope = getattr(aj.idajuste, 'tipo_ope', None)
            
            if tipo_ope in ['02','05', '16']:
                movimientos.append({
                    'fecha': aj.idajuste.fecha,
                    'hora': getattr(aj.idajuste, 'hora', time(0,0)),
                    'tipo': 'ajuste_entrada',
                    'cantidad': abs(cantidad),
                    'precio_unitario': valunit,
                    'valor_total': valunit * abs(cantidad) if valunit > 0 else None,
                    'prioridad': prioridad_map['ajuste_entrada']
                })
            elif tipo_ope == '17':
                if cantidad >= 0:
                    movimientos.append({
                        'fecha': aj.idajuste.fecha,
                        'hora': getattr(aj.idajuste, 'hora', time(0,0)),
                        'tipo': 'ajuste_entrada',
                        'cantidad': abs(cantidad),
                        'precio_unitario': valunit,
                        'valor_total': valunit * abs(cantidad) if valunit > 0 else None,
                        'prioridad': prioridad_map['ajuste_entrada']
                    })
                else:
                    movimientos.append({
                        'fecha': aj.idajuste.fecha,
                        'hora': getattr(aj.idajuste, 'hora', time(0,0)),
                        'tipo': 'ajuste_salida',
                        'cantidad': abs(cantidad),
                        'precio_unitario': None,  # CORRECCIÓN: None
                        'valor_total': None,      # CORRECCIÓN: None
                        'prioridad': prioridad_map['ajuste_salida']
                    })
            else:
                movimientos.append({
                    'fecha': aj.idajuste.fecha,
                    'hora': getattr(aj.idajuste, 'hora', time(0,0)),
                    'tipo': 'ajuste_salida',
                    'cantidad': abs(cantidad),
                    'precio_unitario': None,  # CORRECCIÓN: None
                    'valor_total': None,      # CORRECCIÓN: None
                    'prioridad': prioridad_map['ajuste_salida']
                })

        # GUIAS ORIGEN - CORREGIDO
        guias = Detguia.objects.filter(
            idproduct=idarticulo,
            idguiar__fecha__lt=fecha_limite,
            idguiar__idsucursal=idsucursal
        ).exclude(
            Q(idguiar__motivo__in=['01','14']) |
            Q(idguiar__estado='ANU')
        )

        for g in guias:
            cantidad = to_decimal(g.cantidad)
            movimientos.append({
                'fecha': g.idguiar.fecha,
                'hora': getattr(g.idguiar, 'hora', time(0,0)),
                'tipo': 'guia_origen',
                'cantidad': cantidad,
                'precio_unitario': None,  # CORRECCIÓN: None
                'valor_total': None,      # CORRECCIÓN: None
                'prioridad': prioridad_map['guia_origen']
            })

        # GUIAS DESTINO - Usar costo si existe
        guias_dest = Detguia.objects.filter(
            idproduct=idarticulo,
            idguiar__fecha__lt=fecha_limite,
            idguiar__idsucursal_destino=idsucursal
        ).exclude(idguiar__estado='ANU')

        for g in guias_dest:
            cantidad = to_decimal(g.cantidad)
            costo_guia = to_decimal(g.costo)  # Usar costo de guía si existe
            
            movimientos.append({
                'fecha': g.idguiar.fecha,
                'hora': getattr(g.idguiar, 'hora', time(0,0)),
                'tipo': 'guia_destino',
                'cantidad': cantidad,
                'precio_unitario': costo_guia if costo_guia > 0 else Decimal('0'),
                'valor_total': (costo_guia * cantidad) if costo_guia > 0 else None,
                'prioridad': prioridad_map['guia_destino']
            })

        # OP INGRESOS (solo anteriores con costo calculado)
        op_ingresos = DetOrdenProdIngreso.objects.filter(
            idproduct=idarticulo,
            fecha__lt=fecha_limite,
            idorden__idsucursal=idsucursal
        ).select_related('idorden')

        for opi in op_ingresos:
            produccion = to_decimal(opi.produccion)
            costounip = to_decimal(opi.costounip)
            
            movimientos.append({
                'fecha': opi.fecha,
                'hora': getattr(opi.idorden, 'hora', time(0,0)),
                'tipo': 'op_ingreso',
                'cantidad': produccion,
                'precio_unitario': costounip,
                'valor_total': costounip * produccion if costounip > 0 else None,
                'prioridad': prioridad_map['op_ingreso']
            })

        # OP SALIDAS - CORREGIDO
        op_salidas = DetOrdenProdSalida.objects.filter(
            idproduct=idarticulo,
            idorden__fecha__lt=fecha_limite,
            idorden__idsucursal=idsucursal
        )

        for ops in op_salidas:
            cantidad = to_decimal(ops.cantidad)
            movimientos.append({
                'fecha': ops.idorden.fecha,
                'hora': getattr(ops.idorden, 'hora', time(0,0)),
                'tipo': 'op_salida',
                'cantidad': cantidad,
                'precio_unitario': None,  # CORRECCIÓN: None
                'valor_total': None,      # CORRECCIÓN: None
                'prioridad': prioridad_map['op_salida']
            })

        # ORDENAR
        movimientos.sort(key=lambda x: (
            x['fecha'], 
            x['hora'] or time(0,0), 
            x['prioridad']
        ))

        # Calcular costo promedio con lógica CORREGIDA
        inventario_fisico = Decimal('0')
        inventario_valorado = Decimal('0')
        costo_promedio = Decimal('0')

        tipos_entrada = {'compra', 'ajuste_entrada', 'nota_credito', 'guia_destino', 'op_ingreso'}
        tipos_salida = {'venta', 'ajuste_salida', 'guia_origen', 'op_salida'}

        for mov in movimientos:
            tipo = mov['tipo']
            cantidad = abs(mov['cantidad'])
            precio_unitario = mov['precio_unitario']
            valor_total = mov['valor_total']

            # Cantidad antes de la operación
            prev_qty = inventario_fisico

            if tipo == 'compra':
                inventario_fisico += cantidad
                inventario_valorado += valor_total

            elif tipo == 'ajuste_entrada':
                inventario_fisico += cantidad
                # Usar precio_unitario si existe y es > 0, sino usar costo_promedio
                if precio_unitario and precio_unitario > Decimal('0'):
                    inventario_valorado += (precio_unitario * cantidad)
                else:
                    inventario_valorado += (costo_promedio * cantidad)

            elif tipo in {'guia_destino', 'nota_credito', 'op_ingreso'}:
                inventario_fisico += cantidad
                # Usar precio_unitario si existe y es > 0, sino usar costo_promedio
                if precio_unitario and precio_unitario > Decimal('0'):
                    inventario_valorado += (precio_unitario * cantidad)
                else:
                    inventario_valorado += (costo_promedio * cantidad)

            elif tipo in tipos_salida:
                inventario_fisico -= cantidad
                inventario_valorado -= (costo_promedio * cantidad)

            # Actualizar costo promedio
            inventario_valorado = inventario_valorado.quantize(Decimal('0.00001'))
            
            if abs(inventario_valorado) < Decimal('0.01'):
                inventario_valorado = Decimal('0')
            
            if inventario_fisico > 0:
                costo_promedio = (inventario_valorado / inventario_fisico).quantize(Decimal('0.00001'))
            else:
                # Si no hay stock después de la operación
                if prev_qty <= Decimal('0') and tipo in {'compra', 'ajuste_entrada'}:
                    # Si era stock 0 y viene una entrada, usar precio de esa entrada
                    if precio_unitario and precio_unitario > Decimal('0'):
                        costo_promedio = precio_unitario
                    else:
                        costo_promedio = costo_promedio
                else:
                    # Mantener costo_promedio anterior
                    costo_promedio = costo_promedio

        return costo_promedio

class ActualizarSaldosArticulosView(APIView):
    """
    Endpoint para actualizar los saldos de artículos por sucursal
    POST /api/actualizar_saldos/
    Body: {
        "fecha": "2025-01-09",  # Opcional, si no se envía usa fecha actual
        "idsucursal": 1         # Opcional, si no se envía actualiza todas las sucursales
    }
    """
    
    # Mapeo de campos por sucursal
    CAMPOS_POR_SUCURSAL = {
        1: 'saldo00001',
        2: 'saldo00002',
        3: 'saldo00003',
        4: 'saldo00004',
        5: 'saldo00005',
        6: 'saldo00006',
        7: 'saldo00007',
        8: 'saldo00008',
        9: 'saldo00009',
    }
    
    def post(self, request):
        try:
            # Obtener parámetros del request
            fecha_str = request.data.get('fecha')
            idsucursal = request.data.get('idsucursal')
            
            # Procesar fecha
            if fecha_str:
                try:
                    fecha_corte = datetime.strptime(fecha_str, '%Y-%m-%d').date()
                except ValueError:
                    return Response(
                        {'error': 'Formato de fecha inválido. Use YYYY-MM-DD'},
                        status=status.HTTP_400_BAD_REQUEST
                    )
            else:
                fecha_corte = timezone.now().date()
            
            # Validar sucursal si se proporciona
            if idsucursal is not None:
                try:
                    idsucursal = int(idsucursal)
                    if idsucursal not in self.CAMPOS_POR_SUCURSAL:
                        return Response(
                            {'error': f'Sucursal inválida. Debe ser entre 1 y {len(self.CAMPOS_POR_SUCURSAL)}'},
                            status=status.HTTP_400_BAD_REQUEST
                        )
                except (ValueError, TypeError):
                    return Response(
                        {'error': 'El idsucursal debe ser un número entero'},
                        status=status.HTTP_400_BAD_REQUEST
                    )
            
            # Determinar qué sucursales procesar
            if idsucursal is not None:
                sucursales_a_procesar = {idsucursal: self.CAMPOS_POR_SUCURSAL[idsucursal]}
            else:
                sucursales_a_procesar = self.CAMPOS_POR_SUCURSAL
            
            # Obtener todos los artículos
            articulos = Articulos.objects.all()
            total_articulos = articulos.count()
            
            articulos_actualizados = 0
            errores = []
            
            with transaction.atomic():
                for articulo in articulos:
                    actualizado = False
                    campos_a_actualizar = []
                    
                    # Calcular y actualizar saldo para cada sucursal seleccionada
                    for sucursal_id, campo in sucursales_a_procesar.items():
                        try:
                            saldo_sucursal = calcular_saldo_articulo(
                                articulo.idproduct,
                                sucursal_id,
                                fecha_corte
                            )
                            
                            # Actualizar solo si el valor cambió
                            if getattr(articulo, campo) != saldo_sucursal:
                                setattr(articulo, campo, saldo_sucursal)
                                campos_a_actualizar.append(campo)
                                actualizado = True
                                
                        except Exception as e:
                            errores.append({
                                'articulo': articulo.idproduct,
                                'sucursal': sucursal_id,
                                'error': str(e)
                            })
                    
                    # Si se actualizó algún campo, guardar el artículo
                    if actualizado:
                        articulo.save(update_fields=campos_a_actualizar)
                        articulos_actualizados += 1
            
            # Preparar respuesta
            response_data = {
                'mensaje': 'Actualización completada exitosamente',
                'fecha_corte': fecha_corte.strftime('%Y-%m-%d'),
                'total_articulos': total_articulos,
                'articulos_actualizados': articulos_actualizados,
            }
            
            if idsucursal is not None:
                response_data['sucursal'] = idsucursal
            else:
                response_data['sucursales'] = list(sucursales_a_procesar.keys())
            
            if errores:
                response_data['errores'] = errores[:10]  # Limitar a 10 errores
                response_data['total_errores'] = len(errores)
            
            return Response(response_data, status=status.HTTP_200_OK)
            
        except Exception as e:
            return Response(
                {'error': f'Error al actualizar saldos: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

class ActualizarCostosGuiasView(APIView):
    """
    Endpoint para actualizar los costos de guías de remisión
    POST /api/actualizar-costos-guias/
    Body: {
        "fecha_inicio": "2025-01-01",  # Opcional, si no se envía usa inicio del año
        "fecha_fin": "2025-01-09",     # Opcional, si no se envía usa fecha actual
        "idsucursal": 1                # Opcional, si no se envía actualiza todas las sucursales
    }
    """
    
    # Mapeo de prioridades (mismo que en KardexAPIPreVal)
    PRIORIDAD_MAP = {
        'ajuste_entrada': 0,
        'compra': 1,
        'guia_destino': 2,
        'op_ingreso': 2,
        'nota_credito': 3,
        'ajuste_salida': 4,
        'guia_origen': 5,
        'op_salida': 5,
        'venta': 6
    }
    
    def post(self, request):
        try:
            # Obtener parámetros del request
            fecha_inicio_str = request.data.get('fecha_inicio')
            fecha_fin_str = request.data.get('fecha_fin')
            idsucursal = request.data.get('idsucursal')
            
            # Procesar fechas
            if fecha_inicio_str:
                try:
                    fecha_inicio = datetime.strptime(fecha_inicio_str, '%Y-%m-%d').date()
                except ValueError:
                    return Response(
                        {'error': 'Formato de fecha_inicio inválido. Use YYYY-MM-DD'},
                        status=status.HTTP_400_BAD_REQUEST
                    )
            else:
                # Si no se proporciona, usar inicio del año actual
                fecha_inicio = date(timezone.now().year, 1, 1)
            
            if fecha_fin_str:
                try:
                    fecha_fin = datetime.strptime(fecha_fin_str, '%Y-%m-%d').date()
                except ValueError:
                    return Response(
                        {'error': 'Formato de fecha_fin inválido. Use YYYY-MM-DD'},
                        status=status.HTTP_400_BAD_REQUEST
                    )
            else:
                fecha_fin = timezone.now().date()
            
            # Validar que fecha_inicio <= fecha_fin
            if fecha_inicio > fecha_fin:
                return Response(
                    {'error': 'La fecha_inicio no puede ser mayor que fecha_fin'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            # Validar sucursal si se proporciona
            if idsucursal is not None:
                try:
                    idsucursal = int(idsucursal)
                    if idsucursal < 1 or idsucursal > 9:
                        return Response(
                            {'error': 'idsucursal debe ser entre 1 y 9'},
                            status=status.HTTP_400_BAD_REQUEST
                        )
                except (ValueError, TypeError):
                    return Response(
                        {'error': 'El idsucursal debe ser un número entero'},
                        status=status.HTTP_400_BAD_REQUEST
                    )
            
            # Determinar contexto (sucursal específica o global)
            es_global = idsucursal is None
            
            # Ejecutar actualización
            resultado = self._actualizar_costos_por_sucursal(
                    fecha_inicio, fecha_fin, idsucursal
                )
            
            # Preparar respuesta
            response_data = {
                'mensaje': 'Actualización de costos de guías completada',
                'fecha_inicio': fecha_inicio.strftime('%Y-%m-%d'),
                'fecha_fin': fecha_fin.strftime('%Y-%m-%d'),
                'contexto': 'global' if es_global else f'sucursal {idsucursal}',
                **resultado
            }
            
            return Response(response_data, status=status.HTTP_200_OK)
            
        except Exception as e:
            return Response(
                {'error': f'Error al actualizar costos de guías: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    def _actualizar_costos_por_sucursal(self, fecha_inicio, fecha_fin, idsucursal):
        """Actualiza costos de guías para una sucursal específica"""
        
        # Obtener guías origen del periodo en la sucursal
        guias_origen = Detguia.objects.filter(
            idguiar__fecha__range=[fecha_inicio, fecha_fin],
            idguiar__idsucursal=idsucursal,
            idguiar__motivo__in=['02', '03', '04', '05', '06', '07', '08', '09', '13', '18', '19']  # Excluir 01 y 14
        ).exclude(
            idguiar__estado='ANU'
        ).select_related('idguiar', 'idproduct').order_by('idguiar__fecha', 'idguiar__hora')
        
        total_guias = guias_origen.count()
        guias_actualizadas = 0
        errores = []
        
        # Agrupar por idguiar para procesar guías completas
        guias_procesadas = set()
        
        with transaction.atomic():
            for detalle_guia in guias_origen:
                idguiar = detalle_guia.idguiar.idguiar
                
                # Evitar procesar la misma guía múltiples veces
                if idguiar in guias_procesadas:
                    continue
                
                guias_procesadas.add(idguiar)
                
                try:
                    # Obtener todos los detalles de esta guía
                    detalles = Detguia.objects.filter(
                        idguiar=idguiar
                    ).select_related('idproduct')
                    
                    # Actualizar costo para cada artículo en la guía
                    for detalle in detalles:
                        costo_promedio = self._calcular_costo_promedio_hasta_fecha(
                            idarticulo=detalle.idproduct.idproduct,
                            fecha_limite=detalle_guia.idguiar.fecha,
                            idsucursal=idsucursal
                        )
                        
                        # Actualizar solo si cambió
                        if detalle.costo != float(costo_promedio):
                            detalle.costo = float(costo_promedio)
                            detalle.save(update_fields=['costo'])
                            guias_actualizadas += 1
                    
                except Exception as e:
                    errores.append({
                        'idguiar': idguiar,
                        'error': str(e)
                    })
        
        return {
            'total_guias_procesadas': len(guias_procesadas),
            'detalles_actualizados': guias_actualizadas,
            'errores': errores[:10] if errores else [],
            'total_errores': len(errores)
        }
    
    def _to_decimal_safe(self, value):
        """Convierte valores a Decimal de forma segura"""
        from decimal import Decimal, InvalidOperation
        
        if value is None or value == '':
            return Decimal('0')
        if isinstance(value, Decimal):
            return value
        try:
            return Decimal(str(value))
        except (InvalidOperation, TypeError, ValueError):
            return Decimal('0')
    
    def _calcular_costo_promedio_hasta_fecha(self, idarticulo, fecha_limite, idsucursal):
        """
        Calcula el costo promedio de un artículo en una sucursal hasta una fecha específica
        REVISADO usando la lógica de KardexValoradoAPIView
        """
        from datetime import time
        from decimal import Decimal
        
        to_decimal = self._to_decimal_safe
        
        if isinstance(fecha_limite, str):
            fecha_limite = datetime.strptime(fecha_limite, '%Y-%m-%d').date()
        
        movimientos = []
        
        # ================= COMPRAS - CORREGIDO =================
        compras = Detcompra.objects.filter(
            idproduct=idarticulo,
            idcompra__fecemi__lte=fecha_limite,
            idcompra__idsucursal=idsucursal
        ).exclude(idcompra__estado='ANU').select_related('idcompra')
        
        for c in compras:
            cantidad = to_decimal(c.cantidad)
            
            # Obtener precio según KardexValoradoAPIView
            precio = to_decimal(c.precio)
            flete = to_decimal(c.flete)
            otros = to_decimal(c.otros)
            tcambio = to_decimal(getattr(c.idcompra, 'tcambio', 1))
            
            # Cálculo de precio unitario por unidad
            if cantidad > Decimal('0'):
                flete_unitario = flete / cantidad
                otros_unitario = otros / cantidad
            else:
                flete_unitario = Decimal('0')
                otros_unitario = Decimal('0')
            
            precompra = (precio + flete_unitario + otros_unitario) * tcambio
            
            movimientos.append({
                'fecha': c.idcompra.fecemi,
                'hora': getattr(c.idcompra, 'hora', time(0,0)),
                'tipo': 'compra',
                'cantidad': cantidad,
                'precio_unitario': precompra,  # Usar precompra calculada
                'valor_total': precompra * cantidad,
                'prioridad': self.PRIORIDAD_MAP['compra']
            })
        
        # ================= AJUSTES - CORREGIDO =================
        ajustes = Detajuste.objects.filter(
            idproduct=idarticulo,
            idajuste__fecha__lt=fecha_limite,
            idajuste__idsucursal=idsucursal
        ).exclude(idajuste__estado='ANU').select_related('idajuste')
        
        for aj in ajustes:
            cantidad = to_decimal(aj.cantidad)
            valunit = to_decimal(aj.valunit)
            tipo_ope = getattr(aj.idajuste, 'tipo_ope', None)
            
            # Según KardexValoradoAPIView, ajustes con valunit > 0 son entradas
            if tipo_ope in ['05', '16'] or (tipo_ope == '17' and cantidad >= 0):
                # Ajuste entrada: usar valunit si es > 0
                precio_unitario = valunit if valunit > Decimal('0') else Decimal('0')
                
                movimientos.append({
                    'fecha': aj.idajuste.fecha,
                    'hora': getattr(aj.idajuste, 'hora', time(0,0)),
                    'tipo': 'ajuste_entrada',
                    'cantidad': abs(cantidad),
                    'precio_unitario': precio_unitario,
                    'valor_total': precio_unitario * abs(cantidad) if precio_unitario > 0 else None,
                    'prioridad': self.PRIORIDAD_MAP['ajuste_entrada']
                })
            else:
                # Ajuste salida: no aporta valor
                movimientos.append({
                    'fecha': aj.idajuste.fecha,
                    'hora': getattr(aj.idajuste, 'hora', time(0,0)),
                    'tipo': 'ajuste_salida',
                    'cantidad': abs(cantidad),
                    'precio_unitario': Decimal('0'),
                    'valor_total': None,
                    'prioridad': self.PRIORIDAD_MAP['ajuste_salida']
                })
        
        # ================= VENTAS =================
        ventas = Detfactu.objects.filter(
            idproduct=idarticulo,
            idfactura__fecha__lt=fecha_limite,
            idfactura__idsucursal=idsucursal
        ).exclude(
            Q(idfactura__estado='ANU') | Q(idfactura__documen='NCR')
        ).select_related('idfactura')
        
        for v in ventas:
            cantidad = to_decimal(v.cantidad)
            movimientos.append({
                'fecha': v.idfactura.fecha,
                'hora': getattr(v.idfactura, 'hora', time(0,0)),
                'tipo': 'venta',
                'cantidad': abs(cantidad),
                'precio_unitario': Decimal('0'),
                'valor_total': None,
                'prioridad': self.PRIORIDAD_MAP['venta']
            })
        
        # ================= NOTAS DE CRÉDITO =================
        ncr = Detfactu.objects.filter(
            idproduct=idarticulo,
            idfactura__fecha__lt=fecha_limite,
            idfactura__idsucursal=idsucursal,
            idfactura__documen='NCR'
        ).exclude(
            Q(idfactura__motivo__in=['03', '04', '05', '08', '09', '13']) |
            Q(idfactura__estado='ANU')
        ).select_related('idfactura')
        
        for nc in ncr:
            cantidad = to_decimal(nc.cantidad)
            movimientos.append({
                'fecha': nc.idfactura.fecha,
                'hora': getattr(nc.idfactura, 'hora', time(0,0)),
                'tipo': 'nota_credito',
                'cantidad': abs(cantidad),
                'precio_unitario': Decimal('0'),
                'valor_total': None,
                'prioridad': self.PRIORIDAD_MAP['nota_credito']
            })
        
        # ================= GUÍAS ORIGEN =================
        guias = Detguia.objects.filter(
            idproduct=idarticulo,
            idguiar__fecha__lt=fecha_limite,
            idguiar__idsucursal=idsucursal
        ).exclude(
            Q(idguiar__motivo__in=['01','14']) | Q(idguiar__estado='ANU')
        ).select_related('idguiar')
        
        for g in guias:
            cantidad = to_decimal(g.cantidad)
            movimientos.append({
                'fecha': g.idguiar.fecha,
                'hora': getattr(g.idguiar, 'hora', time(0,0)),
                'tipo': 'guia_origen',
                'cantidad': abs(cantidad),
                'precio_unitario': Decimal('0'),
                'valor_total': None,
                'prioridad': self.PRIORIDAD_MAP['guia_origen']
            })
        
        # ================= GUÍAS DESTINO =================
        guias_dest = Detguia.objects.filter(
            idproduct=idarticulo,
            idguiar__fecha__lt=fecha_limite,
            idguiar__idsucursal_destino=idsucursal
        ).exclude(idguiar__estado='ANU').select_related('idguiar')
        
        for g in guias_dest:
            cantidad = to_decimal(g.cantidad)
            costo_guia = to_decimal(g.costo)
            
            # Usar costo de guía si existe, sino 0
            precio_unitario = costo_guia if costo_guia > Decimal('0') else Decimal('0')
            
            movimientos.append({
                'fecha': g.idguiar.fecha,
                'hora': getattr(g.idguiar, 'hora', time(0,0)),
                'tipo': 'guia_destino',
                'cantidad': cantidad,
                'precio_unitario': precio_unitario,
                'valor_total': precio_unitario * cantidad if precio_unitario > 0 else None,
                'prioridad': self.PRIORIDAD_MAP['guia_destino']
            })
        
        # ================= ORDEN PRODUCCIÓN INGRESOS =================
        op_ingresos = DetOrdenProdIngreso.objects.filter(
            idproduct=idarticulo,
            fecha__lte=fecha_limite,  # lte para incluir OPs del mismo día que la guía
            idorden__idsucursal=idsucursal
        ).select_related('idorden')
        
        for opi in op_ingresos:
            produccion = to_decimal(opi.produccion)
            costounip = to_decimal(opi.costounip)
            
            precio_unitario = costounip if costounip > Decimal('0') else Decimal('0')
            
            movimientos.append({
                'fecha': opi.fecha,
                'hora': getattr(opi.idorden, 'hora', time(0,0)),
                'tipo': 'op_ingreso',
                'cantidad': produccion,
                'precio_unitario': precio_unitario,
                'valor_total': precio_unitario * produccion if precio_unitario > 0 else None,
                'prioridad': self.PRIORIDAD_MAP['op_ingreso']
            })
        
        # ================= ORDEN PRODUCCIÓN SALIDAS =================
        op_salidas = DetOrdenProdSalida.objects.filter(
            idproduct=idarticulo,
            idorden__fecha__lt=fecha_limite,
            idorden__idsucursal=idsucursal
        ).select_related('idorden')
        
        for ops in op_salidas:
            cantidad = to_decimal(ops.cantidad)
            movimientos.append({
                'fecha': ops.idorden.fecha,
                'hora': getattr(ops.idorden, 'hora', time(0,0)),
                'tipo': 'op_salida',
                'cantidad': abs(cantidad),
                'precio_unitario': Decimal('0'),
                'valor_total': None,
                'prioridad': self.PRIORIDAD_MAP['op_salida']
            })
        
        # ================= ORDENAR MOVIMIENTOS =================
        movimientos.sort(key=lambda x: (
            x['fecha'], 
            x['hora'] or time(0,0), 
            x['prioridad']
        ))
        
        # ================= CALCULAR COSTO PROMEDIO =================
        # Usando lógica similar a KardexValoradoAPIView
        acum_entrada_fisica = Decimal('0')
        acum_salida_fisica = Decimal('0')
        acum_entrada_valorada = Decimal('0')
        acum_salida_valorada = Decimal('0')
        costopro = Decimal('0')
        
        for mov in movimientos:
            tipo = mov['tipo']
            cantidad = abs(mov['cantidad'])
            precio_unitario = mov['precio_unitario']
            valor_total = mov['valor_total']
            
            # Cantidad antes de la operación
            prev_qty = acum_entrada_fisica - acum_salida_fisica
            
            if tipo == 'compra':
                # Para compras: usar el precio de compra
                entval = (precio_unitario * cantidad).quantize(Decimal('0.00001'))
                acum_entrada_fisica += cantidad
                acum_entrada_valorada += entval
                
            elif tipo == 'ajuste_entrada':
                # Para ajustes entrada: usar precio_unitario si > 0, sino costopro actual
                if precio_unitario > Decimal('0'):
                    entval = (precio_unitario * cantidad).quantize(Decimal('0.00001'))
                else:
                    entval = (costopro * cantidad).quantize(Decimal('0.00001'))
                
                acum_entrada_fisica += cantidad
                acum_entrada_valorada += entval
                
            elif tipo in {'guia_destino', 'nota_credito', 'op_ingreso'}:
                # Para estas entradas: usar precio_unitario si > 0, sino costopro actual
                if precio_unitario > Decimal('0'):
                    entval = (precio_unitario * cantidad).quantize(Decimal('0.00001'))
                else:
                    entval = (costopro * cantidad).quantize(Decimal('0.00001'))
                
                acum_entrada_fisica += cantidad
                acum_entrada_valorada += entval
                
            elif tipo in {'venta', 'ajuste_salida', 'guia_origen', 'op_salida'}:
                # Para salidas: usar costopro actual antes de la operación
                salval = (costopro * cantidad).quantize(Decimal('0.00001'))
                acum_salida_fisica += cantidad
                acum_salida_valorada += salval
            
            # Recalcular costo promedio después de cada operación
            sal_fis = acum_entrada_fisica - acum_salida_fisica
            sal_val = (acum_entrada_valorada - acum_salida_valorada).quantize(Decimal('0.00001'))
            
            # Limpiar valores muy pequeños
            if abs(sal_val) < Decimal('0.01'):
                sal_val = Decimal('0')
            
            if sal_fis > Decimal('0'):
                new_costopro = (sal_val / sal_fis).quantize(Decimal('0.00001'))
            else:
                # Si no hay stock después de la operación
                if prev_qty <= Decimal('0') and tipo in {'compra', 'ajuste_entrada'}:
                    # Si era stock 0 y viene una entrada, usar precio de esa entrada
                    new_costopro = precio_unitario if precio_unitario > Decimal('0') else costopro
                else:
                    # Mantener costopro anterior
                    new_costopro = costopro
            
            costopro = new_costopro
            
            # Protección contra costos negativos
            if costopro < Decimal('0'):
                costopro = Decimal('0')
        
        return costopro
    
class ReporteUtilidadAPIView(APIView):

    def post(self, request, *args, **kwargs):
        fecha_inicio = request.data.get('fecha_inicio')
        fecha_fin = request.data.get('fecha_fin')

        if not fecha_inicio or not fecha_fin:
            return Response({"error": "Debe proporcionar fecha_inicio y fecha_fin"}, status=400)

        detalles_validos = Detfactu.objects.filter(
            idfactura__fecha__range=[fecha_inicio, fecha_fin],
            idfactura__documen__in=['FAC', 'BOL'],
            idfactura__estado__in=['EMI', 'CJE']
        )

        reporte = detalles_validos.values(
            codigo_art=F('idproduct__codigo'),
            nombre_art=F('idproduct__nombre'),
            unidad_medida=F('unidad'),
        ).annotate(
            cantidad_total=Coalesce(Sum('cantidad'), 0, output_field=DecimalField()),
            total_venta=Coalesce(Sum('impnetoct'), 0, output_field=DecimalField()),
            costo_unitario=Coalesce(Avg('idproduct__ultcosto'), 0, output_field=DecimalField())
        ).annotate(
            precio_venta_promedio=ExpressionWrapper(
                F('total_venta') / F('cantidad_total'),
                output_field=DecimalField(max_digits=15, decimal_places=4)
            ),
            total_costo=ExpressionWrapper(
                F('cantidad_total') * F('costo_unitario'),
                output_field=DecimalField(max_digits=15, decimal_places=2)
            )
        ).annotate(
            margen_utilidad=ExpressionWrapper(
                F('total_venta') - F('total_costo'),
                output_field=DecimalField(max_digits=15, decimal_places=2)
            )
        ).order_by('codigo_art')

        return Response({
            "status": "success",
            "data": list(reporte)
        })
