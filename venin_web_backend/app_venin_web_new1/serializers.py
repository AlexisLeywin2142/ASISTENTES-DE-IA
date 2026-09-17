from decimal import Decimal
from rest_framework import serializers , fields


import base64
import uuid
from django.core.files.base import ContentFile
from collections import defaultdict
from app_venin_web_new1.services import actualizar_stock_producto, calcular_costo_para_guia
from app_venin_web_new1.utils import numero_a_letras_con_centavos
from .models import *
from django.contrib.auth import get_user_model
from django.db import transaction, models as dj_models


class UserSerializer(serializers.ModelSerializer):
    username = serializers.CharField(required=True)
    password = serializers.CharField(min_length=8, required=True, write_only=True)
    idpersonal = serializers.SerializerMethodField()
    idsucursal = serializers.SerializerMethodField()
    aprobador = serializers.SerializerMethodField()
    
    class Meta:
        model = get_user_model()
        fields = '__all__'
        depth = 1 #('username', 'password')
    
    def get_idsucursal(self, user):
        try:
            personal = Personal.objects.get(idusuario=user)
            return personal.idsucursal.idsucursal  # O personal.idsucursal.nombre si necesitas el nombre
        except Personal.DoesNotExist:
            return None
        
    def get_idpersonal(self, user):
        try:
            personal = Personal.objects.get(idusuario=user)
            return personal.idpersonal  
        except Personal.DoesNotExist:
            return None
        
    def get_aprobador(self, user):
        try:
            # Obtener el perfil de Aprobador asociado con el usuario
            aprobador = Aprobador.objects.get(idusuario=user)
            
            # Devolver los datos relacionados con el Aprobador
            return {
                'idaprobador': aprobador.pk,
                'nombre': aprobador.idusuario.first_name,  # O cualquier otro campo que necesites
                'cargo': aprobador.cargo,
                'codigo': aprobador.codigo
            }
        except Aprobador.DoesNotExist:
            return None


class ImprimirHeaderSerializer(serializers.ModelSerializer):
    idfactura = serializers.CharField(required=True)
    class Meta:
        model = CabezeraImpresion
        fields = '__all__'


class ImprimirDetalleSerializer(serializers.ModelSerializer):
    class Meta:
        model = DetalleImpresion
        fields = '__all__'


class EstadoCuentaSerializer(serializers.ModelSerializer):
    producto = serializers.SerializerMethodField()
    vendedor = serializers.SerializerMethodField()
    class Meta:
        model = Factura
        fields = ['fecha','documen','serie','numero','fvcto','moneda','saldo','producto','vendedor']
        depth = 1
    
    def get_producto(self, obj):
        # Obtener el primer detalle de la factura
        primer_detalle = obj.detfactu_set.first()  # Ajusta según el nombre de tu relación inversa
        if primer_detalle:
            return primer_detalle.idproduct.nombre  # Ajusta según el nombre del campo de tu modelo de detalles
        return None
        
    def get_vendedor(self, obj):
        # Obtener el objeto vendedor basado en el campo idvende
        id_vendedor = obj.idvende  # Ajusta según tu campo
        if id_vendedor:
            try:
                # Suponiendo que tienes un modelo llamado Vendedor
                vendedor = Personal.objects.get(idpersonal=id_vendedor)
                return vendedor.nombre  # Ajusta según el campo de tu modelo Vendedor
            except Personal.DoesNotExist:
                return None
        return None

class CreditosCobrarSerializer(serializers.ModelSerializer):
    producto = serializers.SerializerMethodField()

    class Meta:
        model = Factura
        fields = ['apellidos','fecha','documen','serie','numero','fvcto','moneda','producto','saldo']  # Incluye todos los campos del modelo Factura y el campo adicional 'producto'

    def get_producto(self, obj):
        # Obtener el primer detalle de la factura
        primer_detalle = obj.detfactu_set.first()  # Ajusta según el nombre de tu relación inversa
        if primer_detalle:
            return {
                'nombre': primer_detalle.idproduct.nombre,  # Ajusta según el nombre del campo en tu modelo Producto
                'cantidad': primer_detalle.cantidad,  # Ajusta según el nombre del campo en tu modelo Detfactu
                'unidad': primer_detalle.idproduct.unidad.unidad  # Ajusta según la relación y nombre de campo en tu modelo Unidad
            }  # Ajusta según el nombre del campo de tu modelo de detalles
        return None
        



class ValorCaracteristicaSerializer(serializers.ModelSerializer):
    class Meta:
        model = ValorCaracteristica
        fields = ['operador', 'valor']

class CaracteristicaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Caracteristica
        fields = ['idcaracteristica', 'nombre', 'tipo_dato','campo']

class CaracteristicaConValoresSerializer(serializers.ModelSerializer):
    valores = ValorCaracteristicaSerializer(many=True, read_only=True, source='valorcaracteristica_set')

    class Meta:
        model = Caracteristica
        fields = ['idcaracteristica', 'nombre', 'tipo_dato', 'valores']


class NivelAprobacionSerializer(serializers.ModelSerializer):
    class Meta:
        model = NivelAprobacion
        fields = '__all__'


class EstrategiaLiberacionSerializer(serializers.ModelSerializer):
    # Campos de entrada que no existen en el modelo
    caracteristicas = serializers.ListField(child=serializers.DictField(), write_only=True)
    niveles = serializers.ListField(child=serializers.DictField(), write_only=True)

    class Meta:
        model = EstrategiaLiberacion
        fields = ['idestrategia', 'nombre', 'descripcion', 'prioridad', 'tipo_doc', 'caracteristicas', 'niveles']

    def create(self, validated_data):
        # Extraemos los datos extra que no están en el modelo
        caracteristicas_data = validated_data.pop('caracteristicas', [])
        niveles_data = validated_data.pop('niveles', [])
        
        estrategia = EstrategiaLiberacion.objects.create(**validated_data)
        
        # Procesamos la creación de características y niveles
        self._process_caracteristicas(estrategia, caracteristicas_data)
        self._process_niveles(estrategia, niveles_data)
        
        return estrategia

    def update(self, instance, validated_data):
        # Actualizamos los campos básicos
        instance.nombre = validated_data.get('nombre', instance.nombre)
        instance.descripcion = validated_data.get('descripcion', instance.descripcion)
        instance.prioridad = validated_data.get('prioridad', instance.prioridad)
        instance.tipo_doc = validated_data.get('tipo_doc', instance.tipo_doc)
        instance.save()
        
        # Obtenemos los datos de entrada desde self.initial_data, ya que
        # "caracteristicas" y "niveles" no forman parte directamente del modelo
        caracteristicas_data = self.initial_data.get('caracteristicas', [])
        niveles_data = self.initial_data.get('niveles', [])
        
        # Actualizamos las características
        self._update_caracteristicas(instance, caracteristicas_data)
        # Actualizamos los niveles
        self._update_niveles(instance, niveles_data)
        
        return instance

    def _process_caracteristicas(self, estrategia, caracteristicas_data):
        """Para create: crea los registros de ValorCaracteristica según los datos recibidos."""
        for c_data in caracteristicas_data:
            idcaracteristica = c_data.get('idcaracteristica')
            valores_data = c_data.get('valores', [])
            if not idcaracteristica:
                continue
            try:
                caracteristica = Caracteristica.objects.get(idcaracteristica=idcaracteristica)
            except Caracteristica.DoesNotExist:
                raise serializers.ValidationError(f"Caracteristica con id {idcaracteristica} no existe.")
            for valor_data in valores_data:
                ValorCaracteristica.objects.create(
                    idcaracteristica=caracteristica,
                    idestrategia=estrategia,
                    **valor_data
                )

    def _update_caracteristicas(self, estrategia, caracteristicas_data):
        """
        Para update: compara la lista de valores recibidos para cada característica
        con los registros existentes y:
          - Crea nuevos registros si no existen.
          - Actualiza (o deja inalterado) los que ya existen.
          - Elimina aquellos que no estén en los datos de entrada.
        """
        for c_data in caracteristicas_data:
            idcaracteristica = c_data.get('idcaracteristica')
            incoming_valores = c_data.get('valores', [])
            if not idcaracteristica:
                continue
            try:
                caracteristica = Caracteristica.objects.get(idcaracteristica=idcaracteristica)
            except Caracteristica.DoesNotExist:
                raise serializers.ValidationError(f"Caracteristica con id {idcaracteristica} no existe.")
            
            # Obtenemos los valores existentes para esta característica y estrategia
            existing_valores_qs = ValorCaracteristica.objects.filter(
                idestrategia=estrategia, 
                idcaracteristica=caracteristica
            )
            # Convertimos los existentes en un set de tuplas para facilitar la comparación
            existing_set = {(val.operador, val.valor) for val in existing_valores_qs}
            # Construimos el set de los valores entrantes
            incoming_set = {(v.get('operador'), v.get('valor')) for v in incoming_valores}
            
            # Crear nuevos registros que estén en incoming_set y no en existing_set
            for valor_data in incoming_valores:
                key = (valor_data.get('operador'), valor_data.get('valor'))
                if key not in existing_set:
                    ValorCaracteristica.objects.create(
                        idcaracteristica=caracteristica,
                        idestrategia=estrategia,
                        **valor_data
                    )
            
            # Eliminar los registros existentes que no se encuentren en incoming_set
            for valor in existing_valores_qs:
                if (valor.operador, valor.valor) not in incoming_set:
                    valor.delete()

    def _process_niveles(self, estrategia, niveles_data):
        """Para create: crea los registros de NivelAprobacion según los datos recibidos."""
        for n_data in niveles_data:
            idaprobador = n_data.get('idaprobador')
            orden = n_data.get('orden')
            if idaprobador is None or orden is None:
                continue
            try:
                aprobador = Aprobador.objects.get(pk=idaprobador)
            except Aprobador.DoesNotExist:
                raise serializers.ValidationError(f"Aprobador con id {idaprobador} no existe.")
            NivelAprobacion.objects.create(
                estrategia=estrategia,
                idaprobador=aprobador,
                orden=orden
            )

    def _update_niveles(self, estrategia, niveles_data):
        """
        Para update: compara los niveles de aprobación recibidos con los existentes,
        creando, actualizando o eliminando según corresponda.
        """
        # Obtenemos los niveles existentes para la estrategia
        existing_niveles_qs = NivelAprobacion.objects.filter(estrategia=estrategia)
        # Creamos un diccionario con idaprobador como clave para los existentes
        existing_dict = {nivel.idaprobador.id: nivel for nivel in existing_niveles_qs}
        # Construimos el set de idaprobador entrantes
        incoming_ids = {n.get('idaprobador') for n in niveles_data if n.get('idaprobador') is not None}

        for n_data in niveles_data:
            idaprobador = n_data.get('idaprobador')
            orden = n_data.get('orden')
            if idaprobador is None or orden is None:
                continue
            try:
                aprobador = Aprobador.objects.get(pk=idaprobador)
            except Aprobador.DoesNotExist:
                raise serializers.ValidationError(f"Aprobador con id {idaprobador} no existe.")

            if idaprobador in existing_dict:
                # Actualizamos el orden si es diferente
                nivel_existente = existing_dict[idaprobador]
                if nivel_existente.orden != orden:
                    nivel_existente.orden = orden
                    nivel_existente.save()
            else:
                # Creamos el nuevo nivel
                NivelAprobacion.objects.create(
                    estrategia=estrategia,
                    idaprobador=aprobador,
                    orden=orden
                )
        
        # Eliminamos niveles existentes que no están en los datos entrantes
        for id_aprobador, nivel in existing_dict.items():
            if id_aprobador not in incoming_ids:
                nivel.delete()

    

class EstrategiaLiberacionReadSerializer(serializers.ModelSerializer):
    caracteristicas = serializers.SerializerMethodField()
    niveles = NivelAprobacionSerializer(many=True, source='nivelaprobacion_set', read_only=True)

    class Meta:
        model = EstrategiaLiberacion
        fields = ['idestrategia', 'nombre', 'descripcion', 'prioridad', 'tipo_doc', 'caracteristicas', 'niveles']

    def get_caracteristicas(self, obj):
        # Obtener todos los valores de caracteristicas asociadas a esta estrategia
        valores = ValorCaracteristica.objects.filter(idestrategia=obj)

        # Agrupar por caracteristica
        caracteristicas_dict = {}
        for valor in valores:
            idcaracteristica = valor.idcaracteristica.idcaracteristica
            if idcaracteristica not in caracteristicas_dict:
                caracteristicas_dict[idcaracteristica] = {
                    'idcaracteristica': idcaracteristica,
                    'nombre': valor.idcaracteristica.nombre,
                    'tipo_dato': valor.idcaracteristica.tipo_dato,
                    'valores': []
                }
            caracteristicas_dict[idcaracteristica]['valores'].append({
                'operador': valor.operador,
                'valor': valor.valor
            })

        return list(caracteristicas_dict.values())


class AprobadorSerializer(serializers.ModelSerializer):
    class Meta:
        model = Aprobador
        fields = '__all__'


class AprobacionSerializer(serializers.ModelSerializer):
    # Si deseas, puedes mostrar el documento mediante un método, pero aquí lo dejamos como PKs.
    class Meta:
        model = Aprobacion
        fields = '__all__'


class AprobacionDetailSerializer(serializers.ModelSerializer):
    documento_info = serializers.SerializerMethodField()

    class Meta:
        model = Aprobacion
        fields = '__all__' 
        depth = 1 # Agrega otros campos de Aprobación si los necesitas

    def get_documento_info(self, obj):
        """
        Obtiene información del documento asociado a la aprobación.
        Usa content_type y object_id para recuperar el documento.
        """
        modelo = obj.content_type.model_class()  # Obtiene el modelo asociado
        documento = modelo.objects.filter(pk=obj.object_id).first()  # Busca el documento por ID
        
        if documento:
            return {
                "id": documento.pk,
                "serie": documento.serie if hasattr(documento, "serie") else None,
                "numero": documento.numero if hasattr(documento, "numero") else None,
                "monto": documento.total if hasattr(documento, "total") else None,
                "fecha": documento.fecha if hasattr(documento, "fecha") else None
            }
        return None
        


class ClientesSerializer(serializers.ModelSerializer):
    class Meta:
        model = Clientes
        fields = '__all__'
        depth = 1

class UnidadesSerializer(serializers.ModelSerializer):
    class Meta:
        model = Unidades
        fields = '__all__'
        depth = 1

class FacturaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Factura
        fields = '__all__'
        depth = 1
        

class DetfactuSerializer(serializers.ModelSerializer):
    class Meta:
        model = Detfactu
        fields = '__all__'
        depth = 1

class DetCotizaReadSerializer(serializers.ModelSerializer):
    articulo = serializers.SerializerMethodField()
    class Meta:
        model = DetCotiza
        fields = '__all__'

    def get_articulo(self, obj):
        # Aquí puedes seleccionar solo los campos que necesites del objeto relacionado
        return {
            'idproduct': obj.idproduct.idproduct, 
            'nombre': obj.idproduct.nombre,
            'unidad': obj.idproduct.unidad.unidad,
            'codigo': obj.idproduct.codigo,
            'marca': obj.idproduct.marca,
        }


class CotizacionReadSerializer(serializers.ModelSerializer):
    cliente = ClientesSerializer(source="idcliente")
    detalles = DetCotizaReadSerializer(many=True)
    class Meta:
        model = Cotizacion
        fields = '__all__'
        
        
class DocrelaciSerializer(serializers.ModelSerializer):
    class Meta:
        model = Docrelaci
        fields = '__all__'
        depth = 1
        

class DocCreditoSerializer(serializers.ModelSerializer):
    class Meta:
        model = DocCredito
        fields = '__all__'
        depth = 1
        

class PreciosSerializer(serializers.ModelSerializer):
    class Meta:
        model = Precios
        fields = '__all__'
        depth = 2
        

class LineasSerializer(serializers.ModelSerializer):
    class Meta:
        model = Lineas
        fields = '__all__'
        depth = 1


class SubclaseSerializer(serializers.ModelSerializer):
    class Meta:
        model = Subclase
        fields = '__all__'
        depth = 1


class SsgrupoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Ssgrupo
        fields = '__all__'
        depth = 1


class ArticulosSerializer(serializers.ModelSerializer):
    precios_set = PreciosSerializer(many=True, read_only=True)

    class Meta:
        model = Articulos
        fields = '__all__'
        depth = 1
        

class DetcompraSerializer(serializers.ModelSerializer):
    idproduct = serializers.SerializerMethodField() # Anida el serializador de Articulos
    class Meta:
        model = Detcompra
        fields = '__all__'

    def get_idproduct(self, obj):
        # Aquí puedes seleccionar solo los campos que necesites del objeto relacionado
        return {
            'idproduct': obj.idproduct.idproduct, 
            'nombre': obj.idproduct.nombre,
            'unidad': obj.idproduct.unidad.unidad,
            'codigo': obj.idproduct.codigo,
            'marca': obj.idproduct.marca,
        }
    

class DetguiaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Detguia
        fields = '__all__'
        depth = 1


class ComprasSerializer(serializers.ModelSerializer):
    fecemi = fields.DateField(input_formats=["%d-%m-%Y"],required=False)
    fvcto = fields.DateField(input_formats=["%d-%m-%Y"],required=False)
    fectra = fields.DateField(input_formats=["%d-%m-%Y"],required=False)
    fecven = fields.DateField(input_formats=["%d-%m-%Y"],required=False)
    feccan = fields.DateField(input_formats=["%d-%m-%Y"],required=False)
    fletefec = fields.DateField(input_formats=["%d-%m-%Y"],required=False)
    fechaest = fields.DateField(input_formats=["%d-%m-%Y"],required=False)
    reffecha = fields.DateField(input_formats=["%d-%m-%Y"],required=False)
    ncrfecha = fields.DateField(input_formats=["%d-%m-%Y"],required=False)
    fec_depos = fields.DateField(input_formats=["%d-%m-%Y"],required=False)
    class Meta:
        model = Compras
        fields = '__all__'
        depth = 1
        

class GuiaremSerializer(serializers.ModelSerializer):
    docsrelaci = serializers.SerializerMethodField()
    class Meta:
        model = Guiarem
        fields = '__all__'
        depth = 1
    
    def get_docsrelaci(self, obj):
        return DocGuiaRelaciSerializer(obj.doc_relacionado,many=True).data

class AjusteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Ajuste
        fields = '__all__'
        depth = 1

class DetajusteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Detajuste
        fields = '__all__'
        depth = 2

class ZonasSerializer(serializers.ModelSerializer):
    class Meta:
        model = Zonas
        fields = '__all__'
        depth = 1

class MonedasSerializer(serializers.ModelSerializer):
    class Meta:
        model = Monedas
        fields = '__all__'
        depth = 1

class OtrasTasasSerializer(serializers.ModelSerializer):
    class Meta:
        model = OtrasTasas
        fields = '__all__'
        depth = 1

class Catalogo07Serializer(serializers.ModelSerializer):
    class Meta:
        model = Catalogo07
        fields = '__all__'
        depth = 1
        
class Catalogo10Serializer(serializers.ModelSerializer):
    class Meta:
        model = Catalogo10
        fields = '__all__'
        depth = 1

class Catalogo17Serializer(serializers.ModelSerializer):
    class Meta:
        model = Catalogo17
        fields = '__all__'
        depth = 1
        
class Catalogo54Serializer(serializers.ModelSerializer):
    class Meta:
        model = Catalogo54
        fields = '__all__'

class CatalogProductSerializer(serializers.ModelSerializer):
    class Meta:
        model = CatalogProduct
        fields = '__all__'
        depth = 1

class Tip_exitbl05Serializer(serializers.ModelSerializer):
    class Meta:
        model = Tip_exitbl05
        fields = '__all__'
        depth = 1

class Tbl1_tipoopeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tbl1_tipoope
        fields = '__all__'
#store

class ClientesSerializerP(serializers.ModelSerializer):
    class Meta:
        model = Clientes
        fields = '__all__'

class UnidadesSerializerP(serializers.ModelSerializer):
    class Meta:
        model = Unidades
        fields = '__all__'

import logging
from django.db import transaction

logger = logging.getLogger(__name__)

class FacturaSerializerP(serializers.ModelSerializer):

    class Meta:
        model = Factura
        fields = '__all__'

    def create(self, validated_data):
        clasedoc = validated_data.get('documen')
        serie = validated_data.get('serie')

        with transaction.atomic():
            # Usamos defaults para que si se crea el registro, 'ultimo' empiece en 0
            numero_obj, created = Numero.objects.select_for_update().get_or_create(
                clasedoc=clasedoc, 
                serie=serie,
                defaults={'ultimo': 0} 
            )
            
            # Incrementamos el contador
            nuevo_numero = numero_obj.ultimo + 1
            numero_obj.ultimo = nuevo_numero
            numero_obj.save()
            
            # Creamos la factura con el número generado
            factura = Factura.objects.create(**validated_data, numero=str(nuevo_numero))

        return factura


        

class DetfactuSerializerP(serializers.ModelSerializer):
    class Meta:
        model = Detfactu
        fields = '__all__'


class CotizacionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Cotizacion
        fields = '__all__'

    def create(self, validated_data):
        # print(validated_data)
        clasedoc = validated_data.get('documen')
        serie = validated_data.get('serie')

        with transaction.atomic():  
            numero_obj, created = Numero.objects.get_or_create(clasedoc=clasedoc, serie=serie)
            nuevo_numero = numero_obj.ultimo + 1
            numero_obj.ultimo = nuevo_numero
            numero_obj.save()
            cotizacion = Cotizacion.objects.create(**validated_data, numero=str(nuevo_numero))

        return cotizacion
        

class DetCotizaSerializer(serializers.ModelSerializer):
    class Meta:
        model = DetCotiza
        fields = '__all__'
        

class DocrelaciSerializerP(serializers.ModelSerializer):
    class Meta:
        model = Docrelaci
        fields = '__all__'
        

class DocCreditoSerializerP(serializers.ModelSerializer):
    class Meta:
        model = DocCredito
        fields = '__all__'
        


class PreciosSerializerP(serializers.ModelSerializer):
    class Meta:
        model = Precios
        fields = '__all__'
        

class LineasSerializerP(serializers.ModelSerializer):
    class Meta:
        model = Lineas
        fields = '__all__'

class SubclaseSerializerP(serializers.ModelSerializer):
    class Meta:
        model = Subclase
        fields = '__all__'

class SsgrupoSerializerP(serializers.ModelSerializer):
    class Meta:
        model = Ssgrupo
        fields = '__all__'


class Base64ImageField(serializers.ImageField):
    def to_internal_value(self, data):
        if not data or data == "" or data == "null":
            return None
            
        if isinstance(data, str):
            if data.startswith('data:image'):
                format, imgstr = data.split(';base64,') 
                ext = format.split('/')[-1] 
                name = f"{uuid.uuid4()}.{ext}" 
                data = ContentFile(base64.b64decode(imgstr), name=name)
            elif data.startswith('http') or data.startswith('/media') or data.startswith('/'):
                raise serializers.SkipField()
                
        return super().to_internal_value(data)

class ArticulosSerializerP(serializers.ModelSerializer):
    # 👉 AGREGA ESTAS 3 LÍNEAS AQUÍ:
    imagen_1 = Base64ImageField(required=False, allow_null=True)
    imagen_2 = Base64ImageField(required=False, allow_null=True)
    imagen_3 = Base64ImageField(required=False, allow_null=True)
    
    class Meta:
        model = Articulos
        fields = '__all__'
        read_only_fields = [
            'saldo00001','saldo00002','saldo00003','saldo00004','saldo00005',
            'saldo00006','saldo00007','saldo00008','saldo00009'
        ]

    def create(self, validated_data):
        articulo = Articulos.objects.create(**validated_data)

        # Ahora que el artículo tiene un idproduct (PK), asignamos el código
        if not articulo.codigo:  # Si no se proporcionó un código
            articulo.codigo = str(articulo.idproduct)

            # Guardar el artículo con el código asignado
            articulo.save()

        return articulo
    

class DetcompraSerializerP(serializers.ModelSerializer):
    class Meta:
        model = Detcompra
        fields = '__all__'

class DetguiaSerializerP(serializers.ModelSerializer):
    class Meta:
        model = Detguia
        fields = '__all__'

    def create(self, validated_data):
        with transaction.atomic():
            detalle = super().create(validated_data)
            guia = detalle.idguiar
            actualizar_stock_producto(
                producto=detalle.idproduct,
                sucursal_origen_id=guia.idsucursal.idsucursal,
                sucursal_destino_id=guia.idsucursal_destino.idsucursal if getattr(guia, 'idsucursal_destino', None) else None,
                cantidad=detalle.cantidad,
                motivo=guia.motivo,
                operacion_tipo='create'
            )
            # Calcular y guardar el costo para guías de traslado (motivo='04')
            if guia.motivo == '04' and getattr(guia, 'idsucursal', None):
                try:
                    costo = calcular_costo_para_guia(
                        idarticulo=detalle.idproduct.idproduct,
                        fecha=guia.fecha,
                        idsucursal=guia.idsucursal.idsucursal,
                    )
                    if costo > 0:
                        detalle.costo = float(costo)
                        detalle.save(update_fields=['costo'])
                except Exception:
                    pass  # No interrumpir el guardado si falla el cálculo de costo
            return detalle

    def update(self, instance, validated_data):
        cantidad_prev = instance.cantidad
        with transaction.atomic():
            detalle = super().update(instance, validated_data)
            guia = detalle.idguiar
            actualizar_stock_producto(
                producto=detalle.idproduct,
                sucursal_origen_id=guia.idsucursal.idsucursal,
                sucursal_destino_id=guia.idsucursal_destino.idsucursal if getattr(guia, 'idsucursal_destino', None) else None,
                cantidad=detalle.cantidad,
                cantidad_anterior=cantidad_prev,
                motivo=guia.motivo,
                operacion_tipo='update'
            )
            return detalle


class GuiaCompraSerializer(serializers.ModelSerializer):
    class Meta:
        model = GuiaCompra
        fields = '__all__'
        
        
class ComprasSerializerP(serializers.ModelSerializer):
    
    class Meta:
        model = Compras
        fields = '__all__'

class GuiaremSerializerP(serializers.ModelSerializer):
    class Meta:
        model = Guiarem
        fields = '__all__'

    def create(self, validated_data):
        #print(validated_data)
        clasedoc = validated_data.get('docum')
        serie = validated_data.get('serie')

        with transaction.atomic():  
            numero_obj, created = Numero.objects.get_or_create(clasedoc=clasedoc, serie=serie)
            nuevo_numero = numero_obj.ultimo + 1
            numero_obj.ultimo = nuevo_numero
            numero_obj.save()
            guia = Guiarem.objects.create(**validated_data, numero=str(nuevo_numero))

        return guia

class AjusteSerializerP(serializers.ModelSerializer):
    class Meta:
        model = Ajuste
        fields = '__all__'

class DetajusteSerializerP(serializers.ModelSerializer):
    class Meta:
        model = Detajuste
        fields = '__all__'

class ZonasSerializerP(serializers.ModelSerializer):
    class Meta:
        model = Zonas
        fields = '__all__'

class MonedasSerializerP(serializers.ModelSerializer):
    class Meta:
        model = Monedas
        fields = '__all__'

class OtrasTasasSerializerP(serializers.ModelSerializer):
    class Meta:
        model = OtrasTasas
        fields = '__all__'

class Catalogo03Serializer(serializers.ModelSerializer):
    class Meta:
        model = Catalogo03
        fields = '__all__'
        
class Catalogo07SerializerP(serializers.ModelSerializer):
    class Meta:
        model = Catalogo07
        fields = '__all__'

class Catalogo10Serializer(serializers.ModelSerializer):
    class Meta:
        model = Catalogo10
        fields = '__all__'

class CatalogProductSerializerP(serializers.ModelSerializer):
    class Meta:
        model = CatalogProduct
        fields = '__all__'

class Tip_exitbl05SerializerP(serializers.ModelSerializer):
    class Meta:
        model = Tip_exitbl05
        fields = '__all__'

class PersonalSerializer(serializers.ModelSerializer):
    class Meta:
        model = Personal
        fields = '__all__'

class NumeroSerializer(serializers.ModelSerializer):
    class Meta:
        model = Numero
        fields = '__all__'
        
        
class ProveedorSerializer(serializers.ModelSerializer):
    class Meta:
        model = Proveedor
        fields = '__all__'


class Tip_opetbl12Serializer(serializers.ModelSerializer):
    class Meta:
        model = Tip_opetbl12
        fields = '__all__'


class Tbl2TipdocSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tbl2Tipdoc
        fields = '__all__'
        
        
class TarjetaCreSerializer(serializers.ModelSerializer):
    class Meta:
        model = TarjetaCre
        fields = '__all__'


class IngresoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Ingreso
        fields = '__all__'
        depth = 1
        
       
class IngresoSerializerP(serializers.ModelSerializer):
    class Meta:
        model = Ingreso
        fields = '__all__'


class SalidaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Salida
        fields = '__all__'
        depth = 1
        
       
class SalidaWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Salida
        fields = '__all__'

        
class DetCajaIngSerializer(serializers.ModelSerializer):
    class Meta:
        model = DetCajaIng
        fields = '__all__'
        depth = 1
        
        
class DetCajaIngSerializerP(serializers.ModelSerializer):
    class Meta:
        model = DetCajaIng
        fields = '__all__'
        
        
class TarjetaCreSerializer(serializers.ModelSerializer):
    class Meta:
        model = TarjetaCre
        fields = '__all__'


class BancoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Banco
        fields = '__all__'

        
class MotivoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Motivo
        fields = '__all__'
        

class BajaDocumentoSerializer(serializers.ModelSerializer):
    class Meta:
        model = BajaDocumento
        fields = '__all__'
        #depth = 1


class VehiculoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Vehiculo
        fields = '__all__'
        depth = 1


class VehiculoSerializerP(serializers.ModelSerializer):
    class Meta:
        model = Vehiculo
        fields = '__all__'
        

class ChoferSerializer(serializers.ModelSerializer):
    class Meta:
        model = Chofer
        fields = '__all__'
        depth = 1
        
        
class ChoferSerializerP(serializers.ModelSerializer):
    class Meta:
        model = Chofer
        fields = '__all__'
        
        
class TransporteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Transporte
        fields = '__all__'
        depth = 1
        
        
class TransporteSerializerP(serializers.ModelSerializer):
    class Meta:
        model = Transporte
        fields = '__all__'
        
        
class GuiaMotivoSerializer(serializers.ModelSerializer):
    class Meta:
        model = GuiaMotivo
        fields = '__all__'
        
        
class UbigeoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Ubigeo
        fields = '__all__'


class SucursalSerializer(serializers.ModelSerializer):
    class Meta:
        model = Sucursal
        fields = '__all__'
    


class DetcompraInfSerializer(serializers.ModelSerializer):
    idproduct = serializers.SerializerMethodField() # Anida el serializador de Articulos
    idcompra = ComprasSerializerP()
    class Meta:
        model = Detcompra
        fields = '__all__'

    def get_idproduct(self, obj):
        # Aquí puedes seleccionar solo los campos que necesites del objeto relacionado
        return {
            'idproduct': obj.idproduct.idproduct, 
            'nombre': obj.idproduct.nombre,
            'unidad': obj.idproduct.unidad.unidad,
            'codigo': obj.idproduct.codigo,
            'marca': obj.idproduct.marca,
        }
    

class EmpresaWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Empresa
        fields = '__all__'
        extra_kwargs = {
            'logo': {'required': False},
            'logo2': {'required': False},
            'logo3': {'required': False}
        }


class EmpresaReadSerializer(serializers.ModelSerializer):
    logo = serializers.SerializerMethodField()
    logo2 = serializers.SerializerMethodField()
    logo3 = serializers.SerializerMethodField()

    class Meta:
        model = Empresa
        fields = '__all__'

    # Método genérico para evitar repetición
    def _get_image_url(self, obj, field_name):
        image = getattr(obj, field_name)
        if image:
            request = self.context.get('request')
            return request.build_absolute_uri(image.url) if request else image.url
        return None

    def get_logo(self, obj):
        return self._get_image_url(obj, 'logo')

    def get_logo2(self, obj):  # ¡Método faltante!
        return self._get_image_url(obj, 'logo2')

    def get_logo3(self, obj):  # ¡Método faltante!
        return self._get_image_url(obj, 'logo3')
     
class EmpresaSerializer(serializers.ModelSerializer):
    logo = serializers.ImageField(use_url=True, required=False)
    logo2 = serializers.ImageField(use_url=True, required=False)
    logo3 = serializers.ImageField(use_url=True, required=False)

    class Meta:
        model = Empresa
        
        fields = ['razonsocial','direccion','logo','logo2','logo3','ruc','nombrecomercial','banco','cuenta','cci','refran','email','telefono',
                  'fax','email','codigofis','dtr_bconac','codigoubigeo']
        
        
class KardexSerializer(serializers.Serializer):
    fecha = serializers.DateField()
    documento = serializers.CharField()
    serie = serializers.CharField()
    numero = serializers.CharField()
    referencia = serializers.CharField()
    tipomovimiento = serializers.CharField()
    cantidad = serializers.DecimalField(max_digits=12, decimal_places=3)
    saldoinventario = serializers.DecimalField(max_digits=12, decimal_places=3)


class KardexFisicoValSerializer(serializers.Serializer):
    fecha = serializers.DateField()
    documento = serializers.CharField()
    serie = serializers.CharField()
    numero = serializers.CharField()
    referencia = serializers.CharField()
    tipomovimiento = serializers.CharField()
    cantidad = serializers.DecimalField(max_digits=12, decimal_places=3)
    saldoinventario = serializers.DecimalField(max_digits=12, decimal_places=3)
    tipo = serializers.CharField()
    tipo_ope = serializers.CharField()
    saldo_valorado = serializers.DecimalField(max_digits=15, decimal_places=3, required=False, allow_null=True)
    costopromedio = serializers.DecimalField(max_digits=15, decimal_places=3, required=False, allow_null=True)
    precompra = serializers.DecimalField(max_digits=15, decimal_places=3)
    idguiar = serializers.IntegerField(required=False, allow_null=True)
    subtipo = serializers.CharField(required=False, allow_null=True)


class KardexFisicoValGlobalSerializer(serializers.Serializer):
    fecha = serializers.DateField()
    documento = serializers.CharField()
    serie = serializers.CharField()
    numero = serializers.CharField()
    referencia = serializers.CharField()
    tipomovimiento = serializers.CharField()
    cantidad = serializers.DecimalField(max_digits=12, decimal_places=3)
    saldoinventario = serializers.DecimalField(max_digits=12, decimal_places=3)
    tipo = serializers.CharField()
    saldo_valorado = serializers.DecimalField(max_digits=15, decimal_places=3, required=False, allow_null=True)
    costopromedio = serializers.DecimalField(max_digits=15, decimal_places=3, required=False, allow_null=True)
    precompra = serializers.DecimalField(max_digits=15, decimal_places=3)
    idguiar = serializers.IntegerField(required=False, allow_null=True)
    subtipo = serializers.CharField(required=False, allow_null=True)
    sucursal = serializers.CharField(required=False, allow_null=True)
class ProductoSerializer(serializers.ModelSerializer):
    precio = serializers.SerializerMethodField()

    class Meta:
        model = Articulos
        fields = ['idproduct', 'nombre', 'precio', 'idclase']

    def get_precio(self, obj):
        # Aquí obtienes el primer precio relacionado
        precio = Precios.objects.filter(idproduct=obj.idproduct).first()  # Asegúrate de ordenar correctamente
        return precio.preventa if precio else None
    


class SolicitudCompraDetalleSerializer(serializers.ModelSerializer):
    class Meta:
        model = SolicitudCompraDetalle
        fields = '__all__'


class SolicitudCompraDetalleSerializerP(serializers.ModelSerializer):
    idproduct = ArticulosSerializer()  # Anida el serializador de Articulos
    idproduct = serializers.SerializerMethodField()

    class Meta:
        model = SolicitudCompraDetalle
        fields = '__all__'
    
    def get_idproduct(self, obj):
        # Aquí puedes seleccionar solo los campos que necesites del objeto relacionado
        return {
            'idproduct': obj.idproduct.idproduct, 
            'nombre': obj.idproduct.nombre,
            'unidad': obj.idproduct.unidad.unidad,
        }

class OrdenCompraDetalleSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrdenCompraDetalle
        fields = '__all__'

class OrdenCompraDetalleSerializerP(serializers.ModelSerializer):
    idproduct = ArticulosSerializer()  # Anida el serializador de Articulos
    idproduct = serializers.SerializerMethodField() # Anida el serializador de Articulos

    class Meta:
        model = OrdenCompraDetalle
        fields = '__all__'

    def get_idproduct(self, obj):
        # Aquí puedes seleccionar solo los campos que necesites del objeto relacionado
        return {
            'idproduct': obj.idproduct.idproduct, 
            'nombre': obj.idproduct.nombre,
            'unidad': obj.idproduct.unidad.unidad,
        }

    
class SolicitudRequerimientoSerializer(serializers.ModelSerializer):
    class Meta:
        model = SolicitudRequerimiento
        fields = '__all__'
    
    def create(self, validated_data):
        clasedoc = validated_data.get('documen')
        serie = validated_data.get('serie')

        with transaction.atomic():  
            numero_obj, created = Numero.objects.get_or_create(clasedoc=clasedoc, serie=serie)
            nuevo_numero = numero_obj.ultimo + 1
            numero_obj.ultimo = nuevo_numero
            numero_obj.save()
            validated_data.pop('numero', None)
            sol_requerimiento = SolicitudRequerimiento.objects.create(**validated_data, numero=str(nuevo_numero))

        return sol_requerimiento

class SolicitudRequerimientoDetailSerializer(SolicitudRequerimientoSerializer):
    
    idpersonal = PersonalSerializer()
    idproveedor = ProveedorSerializer()
    detalles = SolicitudCompraDetalleSerializerP(many=True, read_only=True)

    class Meta:
        model = SolicitudRequerimiento
        fields = '__all__'
        

class OrdenCompraSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrdenCompra
        fields = '__all__'

    def create(self, validated_data):
        clasedoc = validated_data.get('documen')
        serie = validated_data.get('serie')
        print(f"Clase de documento: {clasedoc}, Serie: {serie}")

        with transaction.atomic():  
            numero_obj, created = Numero.objects.get_or_create(clasedoc=clasedoc, serie=serie)
            print(f"Numero objeto: {numero_obj}")
            nuevo_numero = numero_obj.ultimo + 1
            numero_obj.ultimo = nuevo_numero
            numero_obj.save()
            validated_data.pop('numero', None)
            orden = OrdenCompra.objects.create(**validated_data, numero=str(nuevo_numero))

        return orden


class OrdenCompraDetailSerializer(OrdenCompraSerializer):
    
    idpersonal = PersonalSerializer()
    idproveedor = ProveedorSerializer()
    detalles = OrdenCompraDetalleSerializerP(many=True, read_only=True)
    total_str = serializers.SerializerMethodField()

    class Meta:
        model = OrdenCompra
        fields = '__all__'

    def get_total_str(self, obj):
        return numero_a_letras_con_centavos(obj.total) if obj.total else None
 
   
class DetCompraDocSerializer(serializers.ModelSerializer):
    class Meta:
        model = DetCompraDoc
        fields = '__all__'

class ComprasDetailSerializer(serializers.ModelSerializer):
    idprovee = ProveedorSerializer()
    detalles = DetcompraSerializer(many=True)
    detallesDoc = DetCompraDocSerializer(many=True, source='docs_detalles')
    guias = GuiaCompraSerializer(many=True)

    class Meta:
        model = Compras
        fields = '__all__'


class ClienDireSerializer(serializers.ModelSerializer):
    class Meta:
        model = ClienDire
        fields = '__all__'
        

class ClientesReadSerializer(serializers.ModelSerializer):
    direcciones = ClienDireSerializer(many=True, read_only=True)
    class Meta:
        model = Clientes
        fields = '__all__'

class OrdenProduccionSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrdenProduccion
        fields = '__all__'



class DetOrdenProdIngresoSerializer(serializers.ModelSerializer):
    class Meta:
        model = DetOrdenProdIngreso
        fields = '__all__'


class DetOrdenProdSalidaSerializer(serializers.ModelSerializer):
    class Meta:
        model = DetOrdenProdSalida
        fields = '__all__'


class DetOrdenProdIngresoReadSerializer(serializers.ModelSerializer):
    idproduct = ArticulosSerializerP()
    class Meta:
        model = DetOrdenProdIngreso
        fields = '__all__'


class DetOrdenProdSalidaReadSerializer(serializers.ModelSerializer):
    idproduct = ArticulosSerializerP()
    class Meta:
        model = DetOrdenProdSalida
        fields = '__all__'


class OrdenProduccionReadSerializer(serializers.ModelSerializer):
    operador = PersonalSerializer()
    detalles_ingreso = DetOrdenProdIngresoReadSerializer(many=True)
    detalles_salida = DetOrdenProdSalidaReadSerializer(many=True)
    class Meta:
        model = OrdenProduccion
        fields = '__all__'


class GuiaCompraSerializer(serializers.ModelSerializer):
    class Meta:
        model = GuiaCompra
        fields = '__all__'

class GuiaCompraSerializerP(serializers.ModelSerializer):
    class Meta:
        model = GuiaCompra
        fields = '__all__'

class DocGuiaRelaciSerializer(serializers.ModelSerializer):
    class Meta:
        model = DocGuiaRelaci
        fields = '__all__'