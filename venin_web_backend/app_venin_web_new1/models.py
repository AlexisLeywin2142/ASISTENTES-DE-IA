# This is an auto-generated Django model module.
# You'll have to do the following manually to clean this up:
#   * Rearrange models' order
#   * Make sure each model has one field with primary_key=True
#   * Make sure each ForeignKey and OneToOneField has `on_delete` set to the desired behavior
#   * Remove `#managed = False` lines if you wish to allow Django to create, modify, and delete the table
# Feel free to rename the models, but don't rename db_table values or field names.
from datetime import date
from django.utils import timezone
from django.db import models
from django.contrib.auth.models import User
from .validators import validar_fecha
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
import logging

logger = logging.getLogger(__name__)


class DocumentoBase(models.Model):
    # Campo para almacenar la estrategia asignada (puede quedar en null si no se asigna ninguna)
    idestrategia = models.ForeignKey('EstrategiaLiberacion', on_delete=models.SET_NULL, null=True, blank=True)
    ESTADO_CHOICES = [
        ('pendiente', 'Pendiente'),
        ('liberado', 'Liberado'),
        ('rechazado', 'Rechazado'),
    ]

    estado_liberacion = models.CharField(max_length=10,choices=ESTADO_CHOICES,default='pendiente')
    
    class Meta:
        abstract = True

    def asignar_estrategia(self):
        """
        Evalúa los campos del documento contra las condiciones definidas en ValorCaracteristica.
        Se asigna la estrategia con más condiciones cumplidas. En caso de empate, se usa la prioridad.
        """
        mejor_estrategia = None
        max_criterios_cumplidos = 0
        mejor_prioridad = 0  # Inicialmente 0 para asegurar comparación (1=Baja, 2=Media, 3=Alta)

        documento_ct = ContentType.objects.get_for_model(self.__class__)

        estrategias = EstrategiaLiberacion.objects.filter(tipo_doc=documento_ct)

        for estrategia in estrategias:

            # if estrategia.tipo_doc != documento_ct:
            #     continue

            condiciones = ValorCaracteristica.objects.filter(idestrategia=estrategia)
            criterios_cumplidos = 0

            print(f"[INFO] Evaluando estrategia: {estrategia.nombre} para Documento PK {self.pk}")

            for cond in condiciones:
                field_name = cond.idcaracteristica.campo.lower()
                document_value = getattr(self, field_name, None)

                if document_value is None:
                    print(f"[WARNING] Campo {field_name} no encontrado en Documento PK {self.pk}")
                    break

                try:
                    cond_value = float(cond.valor)
                    document_value = float(document_value)
                except ValueError:
                    cond_value = cond.valor

                comparaciones = {
                    '>=': document_value >= cond_value,
                    '<=': document_value <= cond_value,
                    '>': document_value > cond_value,
                    '<': document_value < cond_value,
                    '=': document_value == cond_value,
                    '!=': document_value != cond_value
                }

                if comparaciones.get(cond.operador, False):
                    criterios_cumplidos += 1
                    print(f"[INFO] Condición cumplida: {document_value} {cond.operador} {cond_value}")
                else:
                    print(f"[INFO] Condición no cumplida: {document_value} {cond.operador} {cond_value}")
                    break  # Si una condición falla, la estrategia no aplica

            if criterios_cumplidos == len(condiciones):  # Se cumplen todas las condiciones
                prioridad_actual = estrategia.prioridad  # 1=Baja, 2=Media, 3=Alta

                # Evaluar si es la mejor estrategia
                if (criterios_cumplidos > max_criterios_cumplidos) or \
                (criterios_cumplidos == max_criterios_cumplidos and prioridad_actual > mejor_prioridad):

                    mejor_estrategia = estrategia
                    max_criterios_cumplidos = criterios_cumplidos
                    mejor_prioridad = prioridad_actual

        # Asignar la mejor estrategia encontrada
        if mejor_estrategia:
            self.idestrategia = mejor_estrategia
            self.save(update_fields=['idestrategia'])
            print(f"[INFO] Estrategia {mejor_estrategia.nombre} asignada a Documento PK {self.pk}")
            return mejor_estrategia

        print(f"[WARNING] Ninguna estrategia aplicada a Documento PK {self.pk}")
        self.estado_liberacion = 'liberado'
        self.save(update_fields=['estado_liberacion'])
        return None

    def generar_aprobaciones(self):
        """
        Genera los registros de aprobación en función de los niveles definidos para la estrategia asignada.
        Se utiliza GenericForeignKey en Aprobacion para relacionar el documento.
        """
        if self.idestrategia:
            niveles = NivelAprobacion.objects.filter(estrategia=self.idestrategia).order_by('orden')
            print(niveles)
            from django.contrib.contenttypes.models import ContentType
            ct = ContentType.objects.get_for_model(self.__class__)
            for nivel in niveles:
                Aprobacion.objects.create(
                    content_type=ct,
                    object_id=self.pk,
                    nivel=nivel,
                    aprobador=nivel.idaprobador,
                    estado="Pendiente"
                )
    
    def verificar_liberacion(self):
        """Verifica si todas las aprobaciones están en estado 'Aprobado' y libera el documento."""
        content_type = ContentType.objects.get_for_model(self.__class__)

        if Aprobacion.objects.filter(object_id=self.pk, content_type=content_type, estado='Rechazado').exists():
            self.estado_liberacion = 'rechazado'
            self.save(update_fields=['estado_liberacion'])
            return
        aprobaciones_pendientes = Aprobacion.objects.filter(
            object_id=self.pk,
            content_type=content_type,
            estado='Pendiente'###
        ).exists()
        if not aprobaciones_pendientes:
            self.estado_liberacion = 'liberado'
            self.save(update_fields=['estado_liberacion'])
    
    def generar_ordencompra(self):
        """
        Genera una Orden de Compra (OC) a partir de una Solicitud de Requerimiento (SC) aprobada.
        Transfiere la cabecera y los detalles.
        """
        if self.estado_liberacion != 'liberado':
            raise ValueError("No se puede generar una OC de una SC que no ha sido aprobada.")

        # Crear la cabecera de la OC
        orden_compra = OrdenCompra.objects.create(
            #idsolicitud=self,  # Relación con la SC
            serie=self.serie,
            fecha=self.fecha,
            moneda=self.moneda,
            tcambio=self.tcambio,
            idsucursal=self.idsucursal,
            referencia=self.referencia,
            total=self.total,
            estado="ABI",  # Estado inicial de la OC
            proveedor=None,  # Se debe definir manualmente o por lógica
            org_compras="ORG001",  # Valor de ejemplo
            grupo_compras="GRUPO01",
            sociedad="SOC001",
            cond_pago="30D",
            fecha_entrega=timezone.now() + timezone.timedelta(days=15)
        )

        # Crear los detalles de la OC a partir de los detalles de la SC
        for detalle_sc in self.detalles.all():
            OrdenCompraDetalle.objects.create(
                idorden=orden_compra,
                idproduct=detalle_sc.idproduct,
                texto=detalle_sc.texto,
                cantidad=detalle_sc.cantidad,
                unidad=detalle_sc.unidad,
                valorunit=detalle_sc.valorunit,
                moneda=detalle_sc.moneda,
                centro=detalle_sc.centro,
                almacen=detalle_sc.almacen,
                grupo_art=detalle_sc.grupo_art,
                impneto=detalle_sc.impneto
            )
            print(detalle_sc.__dict__)

        return orden_compra

    def save(self, *args, **kwargs):
        is_new = self.pk is None  
        super().save(*args, **kwargs)  
        
        if is_new:
            estrategia = self.asignar_estrategia()
            if estrategia:
                self.generar_aprobaciones()


class Zonas(models.Model):
    idzona = models.CharField(primary_key=True, max_length=2, blank=False, null=False)
    descripcion = models.CharField(max_length=25, blank=True, null=True)
    otro = models.CharField(max_length=15, blank=True, null=True)

    class Meta:
        #managed = False
        db_table = 'zonas'


class Monedas(models.Model):
    idmoneda = models.AutoField(primary_key=True)
    simbolo = models.CharField(max_length=3, blank=True, null=True)
    nombre = models.CharField(max_length=30, blank=True, null=True)
    bandera = models.CharField(max_length=100, blank=True, null=True)
    codigo = models.CharField(max_length=3,blank=True, null=True)

    class Meta:
        #managed = False
        db_table = 'monedas'


class TarjetaCre(models.Model):
    codigo = models.CharField(max_length=2)
    nombre = models.CharField(max_length=60)
    porcien = models.DecimalField(max_digits=4, decimal_places=2)
    
    class Meta:
        #managed = False
        db_table = 'tarjetacre'


class OtrasTasas(models.Model):
    idtasa = models.CharField(primary_key=True, max_length=5, blank=False, null=False)
    nombre = models.CharField(max_length=30, blank=True, null=False)
    abrevia = models.CharField(max_length=5, blank=True, null=False)
    porcien = models.DecimalField(max_digits=8, decimal_places=2, blank=True, null=False)

    class Meta:
        #managed = False
        db_table = 'otrastasas'


class CatalogProduct(models.Model):
    id = models.AutoField(primary_key=True)
    nombre = models.CharField(max_length=150, blank=True, null=True)
    codigo = models.CharField(max_length=20, blank=True, null=True)

    class Meta:
        #managed = False
        db_table = 'caltlog_prod'


class Catalogo07(models.Model):
    id = models.AutoField(primary_key=True)
    codigo = models.CharField(max_length=2, blank=True, null=True)
    descrip = models.CharField(max_length=133, blank=True, null=True)
    
    class Meta:
        #managed = False
        db_table = 'catalogo07'
   
        
class Catalogo03(models.Model):
    id = models.AutoField(primary_key=True)
    codigo = models.CharField(max_length=3, blank=True, null=True)
    original = models.CharField(max_length=80, blank=True, null=True)
    descripcion = models.CharField(max_length=80, blank=True, null=True)
    
    class Meta:
        #managed = False
        db_table = 'catalogo03'


class Catalogo54(models.Model):
    id = models.AutoField(primary_key=True)
    codigo = models.CharField(max_length=3, blank=True, null=True)
    nombre = models.CharField(max_length=100, blank=True, null=True)
    porcien = models.DecimalField(max_digits=14, decimal_places=2, blank=True, null=True)
    
    class Meta:
        #managed = False
        db_table = 'catalogo54'


class Catalogo10(models.Model):
    id = models.AutoField(primary_key=True)
    codigo = models.CharField(max_length=3, blank=True, null=True)
    descripcion = models.CharField(max_length=100, blank=True, null=True)
    
    class Meta:
        #managed = False
        db_table = 'catalogo10'


class Catalogo17(models.Model):
    id = models.AutoField(primary_key=True)
    codigo = models.CharField(max_length=4, blank=True, null=True)
    descripcion = models.CharField(max_length=100, blank=True, null=True)
    
    class Meta:
        #managed = False
        db_table = 'catalogo17'


class Tbl1_tipoope(models.Model):
    
    idtb = models.CharField(primary_key=True, max_length=2, blank=True, null=False)
    nombre = models.CharField(max_length=101, blank=True, null=True)
    codigo = models.CharField(max_length=3, blank=True, null=True)
    
    
    class Meta:
        #managed = False
        db_table = 'Tbl1_tipoope'


class Tip_exitbl05(models.Model):
    
    descripcion = models.CharField(max_length=50, blank=True, null=True)
    cod = models.CharField(primary_key=True, max_length=2, blank=True, null=False)

    class Meta:
        #managed = False
        db_table = 'tip_exitbl05'


class Tip_opetbl12(models.Model):
    
    cod = models.CharField(primary_key=True, max_length=2, blank=True, null=False)
    descripcion = models.CharField(max_length=50, blank=True, null=True)
    
    class Meta:
        #managed = False
        db_table = 'tip_opetbl12'


class Tbl2Tipdoc(models.Model):
    nombre = models.CharField(max_length=50, blank=True, null=True)
    codigo = models.CharField(max_length=2, blank=True, null=True)
    
    class Meta:
        db_table = 'tbl2_tipdoc'


class Motivo(models.Model):
    
    idmotivo = models.AutoField(primary_key=True)
    nombre = models.CharField(max_length=55, blank=True, null=True)
    abrevia = models.CharField(max_length=4, blank=True, null=True)
    clase = models.CharField(max_length=3, blank=True, null=True)
    
    class Meta:
        #managed = False
        db_table = 'motivo'



class Articulos(models.Model):
    idproduct = models.AutoField(primary_key=True)
    codigo = models.CharField(max_length=30,blank=True, null=True)
    nombre = models.CharField(max_length=100,blank=False, null=False)
    modelo = models.CharField(max_length=50,blank=True, null=True)
    unidad = models.ForeignKey('Unidades', models.PROTECT, db_column='unidad')
    marca = models.CharField(max_length=25, blank=True, null=True)
    idprovee = models.CharField(max_length=7, blank=True, null=True)
    codpro = models.CharField(max_length=30, blank=True, null=True)
    pais = models.CharField(max_length=20, blank=True, null=True)
    stockmini = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)
    stockmax = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)
    valvta = models.DecimalField(max_digits=10, decimal_places=6, blank=True, null=True)
    moneda = models.CharField(max_length=3, blank=True, null=True)
    idsubcla = models.ForeignKey('Subclase', models.PROTECT, db_column='idsubcla')
    idclase = models.ForeignKey('Lineas', models.PROTECT, db_column='idclase')
    tipo = models.CharField(max_length=3, blank=False, null=False, default="ART")
    moncosto = models.CharField(max_length=3, blank=True, null=True)
    igv = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)
    costopro = models.DecimalField(max_digits=10, decimal_places=3, blank=True, null=True)
    ultcosto = models.DecimalField(max_digits=10, decimal_places=3, blank=True, null=True, default=0)
    utilipor = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)
    tcambio = models.DecimalField(max_digits=10, decimal_places=3, blank=True, null=True)
    igvt = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)
    total = models.DecimalField(max_digits=10, decimal_places=3, blank=True, null=True)
    pesouni = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True, default=0)
    clase3 = models.ForeignKey('Ssgrupo', models.PROTECT, db_column='idgrupo')
    stockmin = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)
    color = models.CharField(max_length=20, blank=True, null=True)
    flete = models.DecimalField(max_digits=10, decimal_places=3, blank=True, null=True)
    otrocosto = models.DecimalField(max_digits=10, decimal_places=3, blank=True, null=True)
    tipo_exis = models.CharField(max_length=2, blank=False, null=False)
    otros = models.TextField(blank=True, null=True)
    saldo00001 = models.DecimalField(max_digits=14, decimal_places=4, blank=True, default=0)
    saldo00002 = models.DecimalField(max_digits=14, decimal_places=4, blank=True, default=0)
    saldo00003 = models.DecimalField(max_digits=14, decimal_places=4, blank=True, default=0)
    saldo00004 = models.DecimalField(max_digits=14, decimal_places=4, blank=True, default=0)
    saldo00005 = models.DecimalField(max_digits=14, decimal_places=4, blank=True, default=0)
    saldo00006 = models.DecimalField(max_digits=14, decimal_places=4, blank=True, default=0)
    saldo00007 = models.DecimalField(max_digits=14, decimal_places=4, blank=True, default=0)
    saldo00008 = models.DecimalField(max_digits=14, decimal_places=4, blank=True, default=0)
    saldo00009 = models.DecimalField(max_digits=14, decimal_places=4, blank=True, default=0)
    saldo00010 = models.DecimalField(max_digits=14, decimal_places=4, blank=True, default=0)
    personalc_id = models.CharField(max_length=5, blank=True, null=True)
    personalm_id = models.CharField(max_length=5, blank=True, null=True)
    dtmodificacion = models.DateTimeField(auto_now=True, blank=True, null=True)
    s_image = models.BinaryField(blank=True, null=True)
    n_image = models.BinaryField(blank=True, null=True)
    codsunat = models.CharField(max_length=20, blank=True, null=True)
    afectoigv = models.CharField(max_length=2, blank=False, null=False)
    codigo_fe = models.CharField(max_length=20, blank=True, null=True)
    impto_cbp = models.IntegerField(blank=True, null=True)
    
    imagen_1 = models.ImageField(upload_to='articulos/', blank=True, null=True)
    imagen_2 = models.ImageField(upload_to='articulos/', blank=True, null=True)
    imagen_3 = models.ImageField(upload_to='articulos/', blank=True, null=True)

    class Meta:
        #managed = False
        db_table = 'articulos'
        


class Clientes(models.Model):
    idcliente1 = models.CharField(max_length=10, blank=True, null=True)
    apellidos = models.CharField(max_length=100, blank=True, null=True)
    nombre = models.CharField(max_length=150, blank=True, null=True)
    direccion = models.CharField(max_length=250, blank=True, null=True)
    ruc = models.CharField(max_length=11, blank=True, null=True)
    telefono = models.CharField(max_length=40, blank=True, null=True)
    fax = models.CharField(max_length=15, blank=True, null=True)
    distrito = models.CharField(max_length=20, blank=True, null=True)
    region = models.CharField(max_length=30, blank=True, null=True)
    pais = models.CharField(max_length=30, blank=True, null=True)
    ctacli = models.CharField(max_length=10, blank=True, null=True)
    email = models.CharField(max_length=100, blank=True, null=True)
    email1 = models.CharField(max_length=100, blank=True, null=True)
    email2 = models.CharField(max_length=100, blank=True, null=True)
    documento = models.CharField(max_length=16, blank=True, null=True, unique=True)
    actividad = models.CharField(max_length=40, blank=True, null=True)
    notas = models.CharField(max_length=40, blank=True, null=True)
    contacto = models.CharField(max_length=40, blank=True, null=True)
    fecha_crea = models.DateField(blank=True, null=True)
    idvende = models.CharField(max_length=5, blank=True, null=True)
    creditomax = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)
    saldo_sol = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)
    idcliente = models.AutoField(primary_key=True)
    tipodocide = models.CharField(max_length=1, blank=True, null=True)
    personalc_id = models.CharField(max_length=5, blank=True, null=True)
    personalm_id = models.CharField(max_length=5, blank=True, null=True)
    dtmodificacion = models.DateTimeField(auto_now=True, blank=True, null=True)
    tip_iden = models.CharField(max_length=1, blank=True, null=True)
    ubigeo = models.CharField(max_length=6, blank=True,null=True)
    nomubigeo = models.CharField(max_length=50, blank=True, null=True)

    class Meta:
        #managed = False
        db_table = 'clientes'


class Factura(models.Model):
    idfactura = models.AutoField(primary_key=True)
    idcliente = models.ForeignKey(Clientes, models.PROTECT, db_column='idcliente',blank=True, null=True)
    idcotiza = models.ForeignKey('Cotizacion', models.SET_NULL, db_column='idcotiza',blank=True, null=True)
    serie = models.CharField(max_length=4, blank=True, null=True)
    numero = models.CharField(max_length=8, blank=True, null=True)
    fecha = models.DateField(blank=True, null=True,default=date.today)
    moneda = models.CharField(max_length=3, blank=True, null=True)
    tcambio = models.DecimalField(max_digits=7, decimal_places=3, blank=True, null=True)
    idsucursal = models.ForeignKey('Sucursal', models.PROTECT,db_column='idsucursal')
    idvende = models.ForeignKey('Personal',models.PROTECT,blank=True, null=True,db_column='idvende')
    documen = models.CharField(max_length=3, blank=True, null=True)
    clasepago = models.CharField(max_length=3, blank=True, null=True)
    estado = models.CharField(max_length=3, blank=True, null=True)
    descuadi = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    igv = models.DecimalField(max_digits=7, decimal_places=2, blank=True, null=True)
    valorvta = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    igvt = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    total = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    impriglo = models.CharField(max_length=1, blank=True, null=True)
    referencia = models.CharField(max_length=100, blank=True, null=True)
    guia = models.CharField(max_length=1, blank=True, null=True)
    apellidos = models.CharField(max_length=100, blank=True, null=True)
    cdoc = models.CharField(max_length=3, blank=True, null=True)
    cserie = models.CharField(max_length=4, blank=True, null=True)
    cnumero = models.CharField(max_length=8, blank=True, null=True)
    diasletras = models.DecimalField(max_digits=3, decimal_places=0, blank=True, null=True)
    gastosfin = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    fvcto = models.DateField(blank=True, null=True)
    total_anticipo = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    hora = models.DateTimeField(blank=True, null=True,default=timezone.now)
    retporcien = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)
    tot_reten = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    totalfactu = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    pedido = models.CharField(max_length=20, blank=True, null=True)
    despacho = models.CharField(max_length=10, blank=True, null=True)
    recibido = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)
    vuelto = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)
    direccion = models.CharField(max_length=250, blank=True, null=True)
    efectivo = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)
    tarjeta = models.CharField(max_length=2, blank=True, null=True)
    tarjetachq = models.DecimalField(max_digits=10, decimal_places=2, blank=True, default=0)
    voucher = models.CharField(max_length=25, blank=True, null=True)
    banco = models.CharField(max_length=35, blank=True, null=True)
    motivo = models.CharField(max_length=4, blank=True, null=True)
    cfecha = models.DateField(blank=True, null=True)
    cod_banco = models.CharField(max_length=3, blank=True, null=True)
    autori_maq = models.CharField(max_length=20, blank=True, null=True)
    cod_ope = models.CharField(max_length=3, blank=True, null=True)
    impnogrv = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    tipo_ope = models.CharField(max_length=2, blank=True, null=True)
    fec_depos = models.DateField(blank=True, null=True)
    ciu_depos = models.CharField(max_length=20, blank=True, null=True)
    turno = models.CharField(max_length=2, blank=True, null=True)
    totaldscto = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    tipoopera = models.CharField(max_length=2, blank=True, null=True)
    impinafec = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    isct = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    cod_nota = models.CharField(max_length=2, blank=True, null=True)
    motivonota = models.CharField(max_length=100, blank=True, null=True)
    ciendscto = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)
    totgratui = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    ruc = models.CharField(max_length=15, blank=True, null=True)
    tip_iden = models.CharField(max_length=1, blank=True, null=True)
    respuesta = models.TextField(blank=True, null=True)
    texto = models.TextField(blank=True, null=True)
    tot_icbp = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    dtr_cod_bien = models.CharField(max_length=3, blank=True, null=True)
    dtr_porcien = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    dtr_monto = models.DecimalField(max_digits=14, decimal_places=2, blank=True, null=True)
    dtr_mediopago = models.CharField(max_length=3, blank=True, null=True)
    dtr_bconac = models.CharField(max_length=20, blank=True, null=True)
    placa = models.CharField(max_length=10, blank=True, null=True)#cambios añadido placa
    saldo = models.DecimalField(max_digits=14, decimal_places=2, blank=True, null=True, default=0)
    habilitado = models.BooleanField(blank=True, null=True, default=False)
    cotserie = models.CharField(max_length=4, blank=True, null=True)
    cotnumero = models.CharField(max_length=8, blank=True, null=True)
    
    class Meta:
        #managed = False
        
        # ordering = ['-fecha']
        db_table = 'factura'


class Detfactu(models.Model):
    item = models.IntegerField(blank=True, null=True)
    idproduct = models.ForeignKey(Articulos, models.PROTECT, db_column='idproduct')
    cantidad = models.DecimalField(max_digits=10, decimal_places=3, blank=True, null=True) #cambio de 2 a 3
    valorunit = models.DecimalField(max_digits=17, decimal_places=8, blank=True, null=True)
    descuento = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    igv = models.DecimalField(max_digits=6, decimal_places=2, blank=True, null=True)
    descrip = models.CharField(max_length=150, blank=True, null=True)
    impneto = models.DecimalField(max_digits=17, decimal_places=7, blank=True, null=True)
    preuni = models.DecimalField(max_digits=15, decimal_places=6, blank=True, null=True)
    unidad = models.CharField(max_length=10, blank=True, null=True)
    
    idunidad = models.ForeignKey('Unidades', models.PROTECT, db_column='idunidad', blank=True, null=True)
    unico = models.CharField(max_length=3, blank=True, null=True)
    idfactura = models.ForeignKey(Factura, models.PROTECT, db_column='idfactura')
    id_det = models.AutoField(primary_key=True)
    totdscto = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    igvi = models.DecimalField(max_digits=17, decimal_places=8, blank=True, null=True)
    afectoigv = models.CharField(max_length=2, blank=True, null=True)
    montoisc = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    valgratui = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    impnetoct = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    dcto_valor = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    impto_cbp = models.IntegerField(blank=True, null=True)
    icbp = models.DecimalField(max_digits=12, decimal_places=2, blank=True, default=0)
    anticipodt = models.CharField(max_length=10, blank=True, null=True)
    anticipo =models.BooleanField(blank=True, null=True,default=False)
    anticipo_serie = models.CharField(max_length=4,blank=True, null=True)
    anticipo_numero = models.CharField(max_length=8,blank=True, null=True)
    serie_docant = models.CharField(max_length=4, blank=True, null=True)
    numerodocant = models.CharField(max_length=8, blank=True, null=True)
    cantidadreal = models.DecimalField(max_digits=10, decimal_places=3, blank=True, null=True, default=0)
    conversion = models.DecimalField(max_digits=10, decimal_places=5, blank=True, null=True, default=1)
    
    def save(self, *args, **kwargs):
        if not self.item:
            max_item = Detfactu.objects.all().aggregate(models.Max('item'))['item__max']
            self.item = (max_item or 0) + 1
            # self.conversion = self.cantidad * self.idunidad.equivale
            # self.cantidadreal = self.conversion / self.idproduct.unidad.equivale
            
        super(Detfactu, self).save(*args, **kwargs)

    class Meta:
        #managed = False
        db_table = 'detfactu'


class DocCredito(models.Model):
    estado = models.CharField(max_length=3, blank=True, null=True, default="EMI")
    nrocuota = models.IntegerField(blank=True, null=True)
    fechapgo = models.DateField(blank=True, null=True)
    total = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    idfactura = models.ForeignKey(Factura, models.PROTECT, db_column='idfactura', blank=True, null=True)

    class Meta:
        #managed = False
        db_table = 'doc_credito'


class Docrelaci(models.Model):
    idfactura = models.ForeignKey(Factura, models.PROTECT, db_column='idfactura', blank=True, null=True)
    serie = models.CharField(max_length=4, blank=True, null=True)
    numero = models.CharField(max_length=27, blank=True, null=True)
    indicador = models.CharField(max_length=1, blank=True, null=True)
    tipdocrela = models.CharField(max_length=2, blank=True, null=True)
    tipdocemi = models.CharField(max_length=1, blank=True, null=True)
    numemi = models.CharField(max_length=12, blank=True, null=True)
    monto = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    iddocr = models.AutoField(primary_key=True)

    class Meta:
        #managed = False
        db_table = 'docrelaci'

class Lineas(models.Model):
    idclase = models.AutoField(primary_key=True)
    nombre = models.CharField(max_length=72, blank=True, null=True)

    class Meta:
        #managed = False
        db_table = 'lineas'


class Precios(models.Model):
    idprecio = models.AutoField(primary_key=True)
    idproduct = models.ForeignKey(Articulos, models.PROTECT, db_column='idproduct')
    moneda = models.ForeignKey(Monedas, models.PROTECT, db_column='moneda')
    igv = models.DecimalField(max_digits=8, decimal_places=2, blank=False, null=False, default=18.00)
    valvta = models.DecimalField(max_digits=15, decimal_places=6, blank=False, null=False, default=1.00)
    impuesto = models.DecimalField(max_digits=10, decimal_places=6, blank=False, null=False)
    preventa = models.DecimalField(max_digits=12, decimal_places=6, blank=False, null=False, default=1.00)
    unidad = models.ForeignKey('Unidades',models.PROTECT, db_column='unidad')
    idzona = models.CharField(max_length=2, blank=False, null=False, default="1")
    personalc_id = models.CharField(max_length=5, blank=True, null=True)
    personalm_id = models.CharField(max_length=5, blank=True, null=True)
    dtmodificacion = models.DateTimeField(auto_now=True, blank=True, null=True)
    codbar = models.CharField(max_length=20, blank=True, null=True)
    preciomin = models.DecimalField(max_digits=12, decimal_places=6, blank=False, null=False, default=0.00)
    

    class Meta:
        #managed = False
        db_table = 'precios'


class Ssgrupo(models.Model):
    idgrupo = models.AutoField(primary_key=True)
    idclase = models.ForeignKey('Subclase', models.PROTECT, db_column='idclase')
    nombre = models.CharField(max_length=80, blank=True, null=True)
    inventario = models.CharField(max_length=1, blank=True, null=True)

    class Meta:
        #managed = False
        db_table = 'ssgrupo'


class Subclase(models.Model):
    idsubcla = models.AutoField(primary_key=True)
    nombre = models.CharField(max_length=72)
    idclase = models.ForeignKey(Lineas, models.PROTECT, db_column='idclase')
    inventario = models.CharField(max_length=1, blank=True, null=True)

    class Meta:
        #managed = False
        db_table = 'subclase'


class Unidades(models.Model):
    unidad = models.CharField(unique=True, max_length=10)
    idunidad = models.AutoField(primary_key=True)
    equivale = models.DecimalField(max_digits=10, decimal_places=5, blank=True, null=True)
    codigo = models.CharField(max_length=20, blank=True, null=True)

    class Meta:
        #managed = False
        db_table = 'unidades'


class Ajuste(models.Model):
    idajuste = models.AutoField(primary_key=True)
    serie = models.CharField(max_length=4,blank=True, null=True)
    numero = models.CharField(max_length=8,blank=True, null=True)
    fecha = models.DateField(blank=True, null=True)
    motivo = models.CharField(max_length=4,blank=True, null=True)
    referencia = models.CharField(max_length=100,blank=True, null=True)
    estado = models.CharField(max_length=3,blank=True, null=True)
    idsucursal = models.ForeignKey('Sucursal', models.PROTECT,db_column='idsucursal',default=1)
    moneda = models.CharField(max_length=3,blank=True, null=True)
    tcambio = models.DecimalField(max_digits=8, decimal_places=3,blank=True, null=True)
    tipo_ope = models.CharField(max_length=2, blank=True, null=True)
    idsucur2 = models.CharField(max_length=5, blank=True, null=True)
    total = models.DecimalField(max_digits=10, decimal_places=3,blank=True, null=True)
    personalc_id = models.CharField(max_length=5, blank=True, null=True)
    personalm_id = models.CharField(max_length=5, blank=True, null=True)
    dtmodificacion = models.DateTimeField(auto_now=True, blank=True, null=True)
    hora = models.DateTimeField(blank=True, null=True,default=timezone.now)
    habilitado = models.BooleanField(blank=True, null=True, default=False)
    

    class Meta:
        #managed = False
        db_table = 'ajuste'


class Compras(models.Model):
    idcompra1 = models.CharField(max_length=10,blank=True, null=True)
    documento = models.CharField(max_length=4, blank=True, null=True)
    serie = models.CharField(max_length=4, blank=True, null=True)
    numero = models.CharField(max_length=8, blank=True, null=True)
    serdoc = models.CharField(max_length=4, blank=True, null=True)
    numdoc = models.CharField(max_length=8, blank=True, null=True)
    idprovee = models.ForeignKey('Proveedor', models.PROTECT, db_column='idprovee')
    fecemi = models.DateField(blank=True, null=True)
    fectra = models.DateField(blank=True, null=True)
    fecven = models.DateField(blank=True, null=True)
    feccan = models.DateField(blank=True, null=True)
    estado = models.CharField(max_length=3, blank=True, null=True)
    valorcom = models.DecimalField(max_digits=11, decimal_places=3, blank=True, null=True, default=0)
    total = models.DecimalField(max_digits=12, decimal_places=3, blank=True, null=True, default=0)
    igv = models.DecimalField(max_digits=11, decimal_places=3, blank=True, null=True, default=0)
    tcambio = models.DecimalField(max_digits=9, decimal_places=3, blank=True, null=True, default=0)
    moneda = models.CharField(max_length=3, blank=True, null=True)
    idsucursal = models.ForeignKey('Sucursal', models.PROTECT,db_column='idsucursal',default=1)
    pago = models.CharField(max_length=3, blank=True, null=True)
    impbruto = models.DecimalField(max_digits=10, decimal_places=3, blank=True, null=True, default=0)
    impren = models.DecimalField(max_digits=10, decimal_places=3, blank=True, null=True, default=0)
    impes = models.DecimalField(max_digits=10, decimal_places=3, blank=True, null=True, default=0)
    impneto = models.DecimalField(max_digits=10, decimal_places=3, blank=True, null=True, default=0)
    mercad = models.CharField(max_length=10, blank=True, null=True)
    referencia = models.CharField(max_length=50, blank=True, null=True)
    transporte = models.CharField(max_length=50, blank=True, null=True)
    transruc = models.CharField(max_length=11, blank=True, null=True)
    fletefec = models.DateField(blank=True, null=True)
    fletedoc = models.CharField(max_length=4, blank=True, null=True)
    fletenum = models.CharField(max_length=7, blank=True, null=True)
    fechaest = models.DateField(blank=True, null=True)
    documest = models.CharField(max_length=30, blank=True, null=True)
    motivo = models.CharField(max_length=4, blank=True, null=True)
    reffecha = models.DateField(blank=True, null=True)
    idorden = models.CharField(max_length=9, blank=True, null=True)
    ordser = models.CharField(max_length=3, blank=True, null=True)
    ordnum = models.CharField(max_length=7, blank=True, null=True)
    afectoigv = models.CharField(max_length=2, blank=True, null=True)
    documeng = models.CharField(max_length=4, blank=True, null=True)
    serieg = models.CharField(max_length=3, blank=True, null=True)
    numerog = models.CharField(max_length=8, blank=True, null=True)
    observa = models.CharField(max_length=50, blank=True, null=True)
    trp_valvta = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True, default=0)
    trp_igv = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True, default=0)
    fleteser = models.CharField(max_length=4, blank=True, null=True)
    peso_total = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True, default=0)
    costo_kilo = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True, default=0)
    tipo_ope = models.CharField(max_length=2, blank=True, null=True)
    fvcto = models.DateField(blank=True, null=True)
    pedido_ser = models.CharField(max_length=4, blank=True, null=True)
    pedido_num = models.CharField(max_length=17, blank=True, null=True)
    mon_flete = models.CharField(max_length=3, blank=True, null=True)
    cambioflet = models.DecimalField(max_digits=9, decimal_places=3, blank=True, null=True, default=0)
    idcompra = models.AutoField(primary_key=True)
    ncrdoc = models.CharField(max_length=4, blank=True, null=True)
    ncrser = models.CharField(max_length=3, blank=True, null=True)
    ncrnum = models.CharField(max_length=8, blank=True, null=True)
    ncrfecha = models.DateField(blank=True, null=True,default=date.today)
    ncrvalvta = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True, default=0)
    ncrigvt = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True, default=0)
    ncrtotal = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True, default=0)
    personalc_id = models.CharField(max_length=5, blank=True, null=True)
    personalm_id = models.CharField(max_length=5, blank=True, null=True)
    dtmodificacion = models.DateTimeField(auto_now=True, blank=True, null=True)
    percepcion = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True, default=0)
    tasapercepcion = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True, default=0)
    totalper = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True, default=0)
    fec_depos = models.DateField(blank=True, null=True)
    ciu_depos = models.CharField(max_length=20, blank=True, null=True)
    tarjeta = models.CharField(max_length=2, blank=True, null=True)
    voucher = models.CharField(max_length=20, blank=True, null=True)
    tarjetachq = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True, default=0)
    banco = models.CharField(max_length=35, blank=True, null=True)
    cod_banco = models.CharField(max_length=2, blank=True, null=True)
    porrenta = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True, default=0)
    apagar = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True, default=0)
    renta = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True, default=0)
    nogravado = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True, default=0)
    hora = models.DateTimeField(blank=True, null=True,default=timezone.now)
    habilitado = models.BooleanField(blank=True, null=True, default=False)

    class Meta:
        #managed = False
        db_table = 'compras'


class Detajuste(models.Model):
    idajuste = models.ForeignKey(Ajuste, models.PROTECT, db_column='idajuste')
    idproduct = models.ForeignKey(Articulos, models.PROTECT, db_column='idproduct')
    cantidad = models.DecimalField(max_digits=12, decimal_places=3)
    valunit = models.DecimalField(max_digits=14, decimal_places=6)
    inven = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)
    inven_sald = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)
    item = models.DecimalField(max_digits=4, decimal_places=0)
    texto = models.CharField(max_length=50, blank=True, null=True)
    id_det = models.AutoField(primary_key=True)
    total = models.DecimalField(max_digits=10, decimal_places=3,blank=True, null=True)
    personalc_id = models.CharField(max_length=5, blank=True, null=True)
    personalm_id = models.CharField(max_length=5, blank=True, null=True)
    dtmodificacion = models.DateTimeField(auto_now=True, blank=True, null=True)

    class Meta:
        #managed = False
        db_table = 'detajuste'


class Detcompra(models.Model):
    idproduct = models.ForeignKey(Articulos, models.PROTECT, db_column='idproduct')
    precio = models.DecimalField(max_digits=14, decimal_places=6, blank=True, null=True, default=0)
    cantidad = models.DecimalField(max_digits=9, decimal_places=3, blank=True, null=True, default=0)
    dcto1 = models.DecimalField(max_digits=6, decimal_places=3, blank=True, null=True, default=0)
    dcto2 = models.DecimalField(max_digits=6, decimal_places=3, blank=True, null=True, default=0)
    neto = models.DecimalField(max_digits=10, decimal_places=6, blank=True, null=True, default=0)
    igv = models.DecimalField(max_digits=7, decimal_places=2, blank=True, null=True, default=0)
    subtotal1 = models.DecimalField(max_digits=16, decimal_places=6, blank=True, null=True, default=0)
    subtotal2 = models.DecimalField(max_digits=10, decimal_places=3, blank=True, null=True, default=0)
    atendida = models.DecimalField(max_digits=8, decimal_places=2, blank=True, null=True, default=0)
    desped = models.DecimalField(max_digits=7, decimal_places=2, blank=True, null=True, default=0)
    flete = models.DecimalField(max_digits=14, decimal_places=6, blank=True, null=True, default=0)
    otros = models.DecimalField(max_digits=14, decimal_places=6, blank=True, null=True, default=0)
    precioreal = models.DecimalField(max_digits=17, decimal_places=7, blank=True, null=True, default=0)
    canti_oc = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True, default=0)
    saldo_oc = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True, default=0)
    item = models.DecimalField(max_digits=4, decimal_places=0, blank=True, null=True, default=0)
    igv_unit = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True, default=0)
    afectoigv = models.CharField(max_length=10,blank=True, null=True)
    serieoc = models.CharField(max_length=3, blank=True, null=True)
    numerooc = models.CharField(max_length=7, blank=True, null=True)
    idorden = models.CharField(max_length=9, blank=True, null=True)
    texto = models.CharField(max_length=50, blank=True, null=True)
    preciobrut = models.DecimalField(max_digits=14, decimal_places=6, blank=True, null=True, default=0)
    idcompra = models.ForeignKey(Compras, models.PROTECT , db_column='idcompra',related_name='detalles')
    id_det = models.AutoField(primary_key=True)
    flet_subt = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True, default=0)
    fl_sub_uni = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True, default=0)
    notacredito = models.DecimalField(max_digits=14, decimal_places=6, blank=True, null=True, default=0)
    personalc_id = models.CharField(max_length=5, blank=True, null=True)
    personalm_id = models.CharField(max_length=5, blank=True, null=True)
    dtmodificacion = models.DateTimeField(auto_now=True, blank=True, null=True)

    class Meta:
        #managed = False
        db_table = 'detcompra'


class DetCompraDoc(models.Model):
    id_det = models.AutoField(primary_key=True)
    proveedor =  models.ForeignKey('Proveedor', models.CASCADE, db_column='idproveedor',null=True)
    idcompra = models.ForeignKey(Compras, models.CASCADE , db_column='idcompra',related_name='docs_detalles')
    nomproveedor = models.CharField(max_length=150,blank=True, null=True)
    tipodoc = models.CharField(max_length=20,blank=True, null=True)
    documento = models.CharField(max_length=20,blank=True, null=True)
    fecemi = models.DateField(blank=True, null=True)
    moneda = models.CharField(max_length=3,blank=True, null=True)
    valvta = models.DecimalField(max_digits=15, decimal_places=6,blank=True, null=True)
    igv = models.DecimalField(max_digits=15, decimal_places=3,blank=True, null=True)
    igvi = models.DecimalField(max_digits=15, decimal_places=3,blank=True, null=True)
    total = models.DecimalField(max_digits=15, decimal_places=6,blank=True, null=True)
    totalsoles = models.DecimalField(max_digits=15, decimal_places=6,blank=True, null=True)
    tcambio = models.DecimalField(max_digits=9, decimal_places=3, blank=True, null=True, default=0)
    tipocosto = models.CharField(max_length=50,blank=True, null=True)

    class Meta:
        #managed = False
        db_table = 'detcompradoc'


class Guiarem(models.Model):
    idguiar1 = models.CharField(max_length=10,blank=True, null=True)
    serie = models.CharField(max_length=4, blank=True, null=True)
    numero = models.CharField(max_length=8, blank=True, null=True)
    fecha = models.DateField(blank=True, null=True)
    idvende = models.CharField(max_length=5, blank=True, null=True)
    idsucursal = models.ForeignKey('Sucursal', models.PROTECT, db_column='idsucursal', related_name="sucursal", blank=True, null=True)
    idsucursal_destino = models.ForeignKey('Sucursal', models.PROTECT, db_column='idsucursal_destino', related_name="sucursal_destino", blank=True, null=True)
    idtrans = models.ForeignKey('Transporte', models.PROTECT, db_column='idtrans', blank=True, null=True)
    idcliente = models.ForeignKey(Clientes, models.PROTECT, db_column='idcliente', blank=True, null=True)
    dirpartida = models.CharField(max_length=50, blank=True, null=True)
    motivo = models.CharField(max_length=4, blank=True, null=True)
    fectras = models.DateField(blank=True, null=True)
    fecha_de_entrega_al_transportista = models.DateField(blank=True, null=True)
    estado = models.CharField(max_length=3, blank=True, null=True)
    serfac = models.CharField(max_length=4, blank=True, null=True)
    sernum = models.CharField(max_length=8, blank=True, null=True)
    igv = models.DecimalField(max_digits=6, decimal_places=2, blank=True, null=True)
    tcambio = models.DecimalField(max_digits=8, decimal_places=4, blank=True, null=True)
    dirptopar = models.CharField(max_length=150, blank=True, null=True)
    dscto2 = models.DecimalField(max_digits=6, decimal_places=2, blank=True, null=True)
    fecfac = models.DateField(blank=True, null=True)
    tipodoc = models.CharField(max_length=2, blank=True, null=True)
    documen = models.CharField(max_length=3, blank=True, null=True)
    material = models.CharField(max_length=70, blank=True, null=True)
    costomin = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    moneda = models.CharField(max_length=3, blank=True, null=True)
    pago = models.CharField(max_length=3, blank=True, null=True)
    pidfactura = models.IntegerField(blank=True, null=True)
    tra_confve = models.CharField(max_length=15, blank=True, null=True)
    otromotivo = models.CharField(max_length=30, blank=True, null=True)
    tra_pla = models.CharField(max_length=40, blank=True, null=True)
    tra_cer = models.CharField(max_length=30, blank=True, null=True)
    tra_lic = models.CharField(max_length=15, blank=True, null=True)
    zona_field = models.CharField(db_column='zona_', max_length=20, blank=True, null=True)  # Field renamed because it ended with '_'.
    dpto_field = models.CharField(db_column='dpto_', max_length=20, blank=True, null=True)  # Field renamed because it ended with '_'.
    provin_field = models.CharField(db_column='provin_', max_length=20, blank=True, null=True)  # Field renamed because it ended with '_'.
    chofer = models.CharField(max_length=30, blank=True, null=True)
    dirllegada = models.CharField(max_length=150, blank=True, null=True)
    choferdni = models.CharField(max_length=12, blank=True, null=True)
    apellidos = models.CharField(max_length=50, blank=True, null=True)
    tipo_ope = models.CharField(max_length=2, blank=True, null=True)
    idsucur2 = models.CharField(max_length=5, blank=True, null=True)
    docum = models.CharField(max_length=3, blank=True, null=True)
    idguiar = models.AutoField(primary_key=True)
    zona_p = models.CharField(max_length=20, blank=True, null=True)
    provin_p = models.CharField(max_length=20, blank=True, null=True)
    dpto_p = models.CharField(max_length=20, blank=True, null=True)
    razsoc_d = models.CharField(max_length=50, blank=True, null=True)
    ruc_d = models.CharField(max_length=11, blank=True, null=True)
    razsoc_c = models.CharField(max_length=50, blank=True, null=True)
    ruc_c = models.CharField(max_length=11, blank=True, null=True)
    pedidosap = models.CharField(max_length=10, blank=True, null=True)
    personalc_id = models.CharField(max_length=5, blank=True, null=True)
    personalm_id = models.CharField(max_length=5, blank=True, null=True)
    dtmodificacion = models.DateTimeField(auto_now=True, blank=True, null=True)
    dni_d = models.CharField(max_length=8, blank=True, null=True)
    unidad = models.CharField(max_length=10, blank=True, null=True)
    cond_nombre = models.CharField(max_length=100, blank=True, null=True)
    cond_apellido = models.CharField(max_length=100, blank=True, null=True)
    licencia = models.CharField(max_length=10, blank=True, null=True)
    cod_est_pto_par = models.CharField(max_length=4, blank=True, null=True)
    cod_est_pto_lle = models.CharField(max_length=4, blank=True, null=True)
    enlace_qr = models.TextField(blank=True, null=True)
    enlace_xml = models.TextField(blank=True, null=True)
    enlace_cdr = models.TextField(blank=True, null=True)
    enlace_pdf = models.TextField(blank=True, null=True)
    observa = models.CharField(max_length=200, blank=True, null=True)
    ptopt_ubig = models.CharField(max_length=6, blank=True, null=True)
    ptollg_ubig = models.CharField(max_length=6, blank=True, null=True)
    ubigeopart = models.CharField(max_length=100, blank=True, null=True)
    ubigeolleg = models.CharField(max_length=100, blank=True, null=True)
    respuesta = models.TextField(blank=True, null=True)
    text = models.TextField(blank=True, null=True)
    pesobruto = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    num_bulto = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)
    tipo_trans = models.CharField(max_length=2, blank=True, null=True)
    conduct_nr = models.CharField(max_length=11, blank=True, null=True)
    conduct_td = models.CharField(max_length=11, blank=True, null=True)
    destinatario_denom = models.CharField(max_length=150, blank=True, null=True)
    destinatario_tipo = models.CharField(max_length=2, blank=True, null=True)
    destinatario_numero = models.CharField(max_length=20, blank=True, null=True)
    hora = models.DateTimeField(blank=True, null=True,default=timezone.now)
    habilitado = models.BooleanField(blank=True, null=True, default=False)


    class Meta:
        #managed = False
        db_table = 'guiarem'


class Detguia(models.Model):
    idproduct = models.ForeignKey(Articulos, models.PROTECT, db_column='idproduct', blank=True, null=True)
    cantidad = models.DecimalField(max_digits=10, decimal_places=3, blank=True, null=True)
    descuen = models.DecimalField(max_digits=2, decimal_places=1, blank=True, null=True)
    precio = models.DecimalField(max_digits=8, decimal_places=3, blank=True, null=True)
    facturado = models.DecimalField(max_digits=8, decimal_places=2, blank=True, null=True)
    texto = models.CharField(max_length=100, blank=True, null=True)
    saldo = models.DecimalField(max_digits=10, decimal_places=3, blank=True, null=True)
    total = models.DecimalField(max_digits=10, decimal_places=3, blank=True, null=True)
    igv = models.DecimalField(max_digits=6, decimal_places=2, blank=True, null=True)
    pesototal = models.CharField(max_length=10, blank=True, null=True)
    pesouni = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)
    unidad = models.CharField(max_length=10, blank=True, null=True)
    item = models.DecimalField(max_digits=4, decimal_places=0, blank=True, null=True)
    idguiar = models.ForeignKey(Guiarem, models.PROTECT, db_column='idguiar', blank=True, null=True)
    idfactura = models.IntegerField()
    id_det = models.AutoField(primary_key=True)
    personalc_id = models.CharField(max_length=5, blank=True, null=True)
    personalm_id = models.CharField(max_length=5, blank=True, null=True)
    costo = models.DecimalField(max_digits=12, decimal_places=4, blank=True, null=True)
    dtmodificacion = models.DateTimeField(auto_now=True, blank=True, null=True)

    class Meta:
        #managed = False
        db_table = 'detguia'


class BajaDocumento(models.Model):
    idb = models.AutoField(primary_key=True)
    fechagen = models.DateField(null=True, blank=True)
    fechacom = models.DateField(null=True, blank=True)
    tipodoc = models.CharField(max_length=2, null=True, blank=True)
    numerodoc = models.CharField(max_length=13, null=True, blank=True)
    descrip = models.CharField(max_length=100, null=True, blank=True)
    correlat = models.DecimalField(max_digits=3, decimal_places=0, default=0)
    respuesta = models.TextField(null=True, blank=True)
    serie = models.CharField(max_length=4, null=True, blank=True)
    idfactura = models.IntegerField(null=True, blank=True)
    texto = models.TextField(null=True, blank=True)

    class Meta:
        #managed = False
        db_table = 'bajadocumento'

class Proveedor(models.Model):
    idprovee = models.AutoField(primary_key=True)
    razonsocial = models.CharField(max_length=100)
    direccion = models.CharField(max_length=250, blank=True, null=True)
    ruc = models.CharField(max_length=11,unique=True)
    telefono = models.CharField(max_length=40, blank=True, null=True)
    contacto = models.CharField(max_length=35, blank=True, null=True)
    nota = models.CharField(max_length=30, blank=True, null=True)
    cuenta = models.CharField(max_length=6, blank=True, null=True)
    email = models.CharField(max_length=100, blank=True, null=True)
    actividad = models.CharField(max_length=100, blank=True, null=True)
    distrito = models.CharField(max_length=30, blank=True, null=True)
    dtmodificacion = models.DateTimeField(auto_now=True, blank=True, null=True)
    tip_iden = models.CharField(max_length=1, blank=True, null=True)
    codubigeo = models.CharField(max_length=6, blank=True, null=True)

    class Meta:
        #managed = False
        db_table = 'proveedor'

class Empresa(models.Model):
    idempresa = models.AutoField(primary_key=True)
    razonsocial = models.CharField(max_length=100, blank=True, null=True)
    ruc = models.CharField(max_length=11, blank=True, null=True)
    direccion = models.CharField(max_length=250, blank=True, null=True)
    nombrecomercial = models.CharField(max_length=100, blank=True, null=True)
    distrito = models.CharField(max_length=50, blank=True, null=True)
    ciudad = models.CharField(max_length=30, blank=True, null=True)
    telefono = models.CharField(max_length=15, blank=True, null=True)
    celular = models.CharField(max_length=9, blank=True, null=True)
    fax = models.CharField(max_length=15, blank=True, null=True)
    email = models.CharField(max_length=50, blank=True, null=True)
    logotipo = models.CharField(max_length=150, blank=True, null=True)
    dominio = models.CharField(max_length=100, blank=True, null=True)
    codigofis = models.CharField(max_length=4, blank=True, null=True)
    codigoubigeo = models.CharField(max_length=6, blank=True, null=True)
    resolucion = models.CharField(max_length=100, blank=True, null=True)
    current_sucursal_dir = models.CharField(max_length=300, blank=True, null=True)
    dtr_bconac = models.CharField(max_length=50, blank=True, null=True)
    logo = models.ImageField(upload_to='logos/',blank=True)
    logo2 = models.ImageField(upload_to='logos/',blank=True,null=True) #cambios
    logo3 = models.ImageField(upload_to='logos/',blank=True,null=True) #cambios
    observacion = models.CharField(max_length=200, blank=True, null=True) #cambios
    refran = models.CharField(max_length=100, blank=True, null=True) #cambios
    banco = models.CharField(max_length=100, blank=True, null=True)
    cuenta = models.CharField(max_length=20, blank=True, null=True)
    cci = models.CharField(max_length=30, blank=True, null=True)

    class Meta:
        #managed = False
        db_table = 'empresa'


class Sucursal(models.Model):
    idsucursal = models.AutoField(primary_key=True)
    nombre = models.CharField(max_length=20, blank=True, null=True)
    direccion = models.CharField(max_length=250, blank=True, null=True)
    region = models.CharField(max_length=30, blank=True, null=True)
    telefono = models.CharField(max_length=60, blank=True, null=True)
    fax = models.CharField(max_length=60, blank=True, null=True)
    email = models.CharField(max_length=40, blank=True, null=True)
    token = models.CharField(max_length=200, blank=True, null=True)
    ruta = models.CharField(max_length=200, blank=True, null=True)
    notas = models.CharField(max_length=20, blank=True, null=True)
    tam_boleta = models.CharField(max_length=8, blank=True, null=True)
    tam_factura = models.CharField(max_length=8, blank=True, null=True)
    tam_pedido = models.CharField(max_length=8, blank=True, null=True)
    empresa = models.ForeignKey(Empresa, on_delete=models.PROTECT, default=1)

    class Meta:
        #managed = False
        db_table = 'sucursal'


class Personal(models.Model):
    idpersonal = models.AutoField(primary_key=True)
    nombre = models.CharField(max_length=40, blank=True, null=True)
    direccion = models.CharField(max_length=250, blank=True, null=True)
    tipodocumento = models.CharField(max_length=1, blank=True, null=True)
    documento = models.CharField(max_length=20, blank=True, null=True)
    fecha_ingreso = models.DateField(blank=True, null=True, default=timezone.now)
    notas = models.CharField(max_length=50, blank=True, null=True)
    cargo = models.CharField(max_length=3, blank=True, null=True)
    celular = models.CharField(max_length=15, blank=True, null=True)
    activo = models.CharField(max_length=1, blank=True, null=True, default="1")
    idusuario = models.OneToOneField(User, on_delete=models.PROTECT,null=True, blank=True)
    idsucursal = models.ForeignKey(Sucursal, on_delete=models.PROTECT,default=1,blank=True, null=True)

    class Meta:
        #managed = False
        db_table = 'personal'

    def __str__(self):
        return f"Personal:  {self.idpersonal} - {self.nombre}"
       
        
class Ingreso(models.Model):
    idingreso = models.AutoField(primary_key=True)
    concepto = models.CharField(max_length=50)
    total = models.DecimalField(max_digits=12, decimal_places=2)
    fecha = models.DateField(blank=True, null=True)
    hora = models.TimeField(blank=True, null=True)
    estado = models.CharField(max_length=10)
    moneda = models.CharField(max_length=3,blank=True, null=True)
    tcambio = models.DecimalField(max_digits=13, decimal_places=3, blank=True, null=True)
    idcliente = models.ForeignKey('Clientes',on_delete=models.PROTECT, db_column='idcliente')
    cod_banco = models.CharField(max_length=2, blank=True, null=True)
    voucher = models.CharField(max_length=15, blank=True, null=True)
    idsucursal = models.ForeignKey('Sucursal', models.PROTECT,db_column='idsucursal',default=1)
    importe = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    formapago = models.CharField(max_length=4, blank=True, null=True)
    habilitado = models.BooleanField(blank=True, null=True, default=False)

    class Meta:
        #managed = False
        db_table = 'ingreso'        
        

class DetCajaIng(models.Model):
    iddet = models.AutoField(primary_key=True)
    tipodoc = models.CharField(max_length=2, default=1)
    apagar = models.DecimalField(max_digits=14, decimal_places=2, blank=True)
    saldo = models.DecimalField(max_digits=14, decimal_places=2, blank=True)
    nue_saldo = models.DecimalField(max_digits=14, decimal_places=2)
    idfactura = models.ForeignKey('Factura', db_column="idfactura", on_delete=models.PROTECT, null=False)
    idingreso = models.ForeignKey('Ingreso', db_column="idingreso", on_delete=models.CASCADE, null=False)
    
    class Meta:
        #managed = False
        db_table = 'detcajaing' 
        

class Salida(models.Model):
    idsalida = models.AutoField(primary_key=True)
    concepto = models.CharField(max_length=100)
    total = models.DecimalField(max_digits=12, decimal_places=2)
    fecha = models.DateField(blank=True, null=True)
    hora = models.TimeField(blank=True, null=True)
    estado = models.CharField(max_length=10)
    moneda = models.CharField(max_length=3,blank=True, null=True)
    tcambio = models.DecimalField(max_digits=13, decimal_places=3, blank=True, null=True)
    ruc = models.CharField(max_length=15,blank=True, null=True)
    razonsocial = models.CharField(max_length=100,blank=True, null=True)
    tipodoc = models.CharField(max_length=2,blank=True, null=True)
    cod_banco = models.CharField(max_length=2, blank=True, null=True)
    voucher = models.CharField(max_length=15, blank=True, null=True)
    idsucursal = models.ForeignKey('Sucursal', models.PROTECT,db_column='idsucursal',default=1)
    importe = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    formapago = models.CharField(max_length=4, blank=True, null=True)
    habilitado = models.BooleanField(blank=True, null=True, default=False)

    class Meta:
        #managed = False
        db_table = 'salida'       

        
class Numero(models.Model):
    serie = models.CharField(max_length=4)
    clasedoc = models.CharField(max_length=3)
    ultimo = models.DecimalField(max_digits=8, decimal_places=0)
    idnumero = models.AutoField(primary_key=True)

    class Meta:
        db_table = 'numero'
        constraints = [
            models.UniqueConstraint(fields=['serie', 'clasedoc'], name='numero_idx')
        ]

class Banco(models.Model):
    cod_banco = models.CharField(max_length=3, primary_key=True)
    nombre = models.CharField(max_length=35)

    class Meta:
        db_table = 'banco_list'
        constraints = [
            models.UniqueConstraint(fields=['cod_banco'], name='banco_list_pkey')
        ]
        

class GuiaMotivo(models.Model):
    abrevia = models.CharField(max_length=4)
    descrip = models.CharField(max_length=80)
    id = models.AutoField(primary_key=True)
    codigo = models.CharField(max_length=2)

    class Meta:
        #managed = False
        db_table = 'guiamot' 


class Ubigeo(models.Model):
    id_ubi = models.CharField(primary_key=True, max_length=100)
    descrip_ubigeo = models.CharField(max_length=100,null=True,blank=True)
    id_prov = models.CharField(max_length=2)
    descrip_prov = models.CharField(max_length=100,null=True,blank=True)
    id_dep = models.CharField(max_length=2)
    descrip_dep = models.CharField(max_length=100)

    class Meta:
        #managed = False
        db_table = 'ubigeo_peru' 
        
        
class Chofer(models.Model):
    idchofer = models.AutoField(primary_key=True)
    nombre = models.CharField(max_length=100)
    dni = models.CharField(max_length=8)
    licencia = models.CharField(max_length=15)
    idvehiculo = models.ForeignKey('Vehiculo', db_column="idvehiculo", on_delete=models.CASCADE, null=False)
    tipo_doc = models.CharField(max_length=2)
    apellidos = models.CharField(max_length=100,blank=True, null=True)
    email = models.CharField(max_length=150,blank=True, null=True)

    class Meta:
        #managed = False
        db_table = 'choferes' 


class Transporte(models.Model):
    idtransporte = models.AutoField(primary_key=True)
    razonsocial = models.CharField(max_length=100)
    ruc = models.CharField(max_length=11)
    direccion = models.CharField(max_length=250,blank=True, null=True)
    ciudad = models.CharField(max_length=100,blank=True, null=True)
    provincia = models.CharField(max_length=100,blank=True, null=True)
    codpostal = models.CharField(max_length=15,blank=True, null=True)
    region = models.CharField(max_length=50,blank=True, null=True)
    email = models.CharField(max_length=150,blank=True, null=True)
    telefono = models.CharField(max_length=15,blank=True, null=True)
    fax = models.CharField(max_length=15,blank=True, null=True)
    nacion = models.CharField(max_length=1,blank=True, null=True)
    nota = models.CharField(max_length=50,blank=True, null=True)
    tipo_doc = models.CharField(max_length=2)
    
    class Meta:
        #managed = False
        db_table = 'transportes'


class Vehiculo(models.Model):
    idvehiculo = models.AutoField(primary_key=True)
    placa = models.CharField(max_length=50)
    certifica = models.CharField(max_length=30,blank=True, null=True)
    confvehi  = models.CharField(max_length=15,blank=True, null=True)
    color = models.CharField(max_length=50,blank=True, null=True )
    anio = models.CharField(max_length=4,blank=True, null=True)
    
    class Meta:
        #managed = False
        db_table = 'vehiculo' 


class CabezeraImpresion(models.Model):
    cli_direccion = models.CharField(max_length=255, blank=True)  
    cli_nombre = models.CharField(max_length=255, blank=True)    
    cli_ruc = models.CharField(max_length=20, blank=True)        
    fac_banco = models.CharField(max_length=255, blank=True)      
    fac_direccion = models.CharField(max_length=255, blank=True)  
    fac_efectivo = models.CharField(max_length=255, blank=True)    
    fac_empresa = models.CharField(max_length=255, blank=True)     
    fac_fecha = models.CharField(max_length=100, blank=True)       
    fac_hora = models.CharField(max_length=100, blank=True)       
    fac_igvt = models.CharField(max_length=255, blank=True)       
    fac_ruc = models.CharField(max_length=20, blank=True)        
    fac_tarjeta = models.CharField(max_length=255, blank=True)    
    fac_total = models.CharField(max_length=255, blank=True)       
    fac_valorvta = models.CharField(max_length=255, blank=True)     
    idfactura = models.CharField(max_length=255, primary_key=True)  
    numero = models.CharField(max_length=255, blank=True)        
    serie = models.CharField(max_length=255, blank=True)          
    fac_personal = models.CharField(max_length=255, blank=True)   
    fac_exonerado = models.CharField(max_length=255, blank=True)  
    fac_inafecto = models.CharField(max_length=255, blank=True)   

    class Meta:
        managed = False

class DetalleImpresion(models.Model):
    idfactura = models.CharField(max_length=255, primary_key=True)  
    det_cantidad = models.CharField(max_length=255, blank=True, null=True)
    det_descripcion = models.CharField(max_length=255, blank=True, null=True)
    det_impneto = models.CharField(max_length=255, blank=True, null=True)
    det_preuni = models.CharField(max_length=255, blank=True, null=True)
    det_moneda = models.CharField(max_length=255, blank=True, null=True)
    det_unidad = models.CharField(max_length=255, blank=True, null=True)

    class Meta:
        managed = False


class Cotizacion(models.Model):
    atencion = models.CharField(blank=True, null=True,max_length=100)
    validezdia = models.IntegerField(blank=True, null=True)
    validezfec = models.DateField(blank=True, null=True,default=date.today)
    entrega = models.CharField(max_length=100, blank=True, null=True)
    nota = models.CharField(max_length=100, blank=True, null=True)
    serie = models.CharField(max_length=4, blank=True, null=True)
    numero = models.CharField(max_length=8, blank=True, null=True)
    fecha = models.DateField(blank=True, null=True,default=date.today)
    moneda = models.CharField(max_length=3, blank=True, null=True)
    tcambio = models.DecimalField(max_digits=7, decimal_places=3, blank=True, null=True)
    idsucursal = models.ForeignKey('Sucursal', models.PROTECT,db_column='idsucursal')
    idvende = models.ForeignKey('Personal', models.CASCADE,db_column='idvende',blank=True, null=True)
    documen = models.CharField(max_length=3, blank=True, null=True)
    clasepago = models.CharField(max_length=3, blank=True, null=True)
    estado = models.CharField(max_length=3, blank=True, null=True)
    descuadi = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    igv = models.DecimalField(max_digits=7, decimal_places=2, blank=True, null=True)
    valorvta = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    igvt = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    total = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    impriglo = models.CharField(max_length=1, blank=True, null=True)
    referencia = models.CharField(max_length=40, blank=True, null=True)
    guia = models.CharField(max_length=1, blank=True, null=True)
    apellidos = models.CharField(max_length=100, blank=True, null=True)
    cdoc = models.CharField(max_length=3, blank=True, null=True)
    cserie = models.CharField(max_length=4, blank=True, null=True)
    cnumero = models.CharField(max_length=8, blank=True, null=True)
    diasletras = models.DecimalField(max_digits=3, decimal_places=0, blank=True, null=True)
    gastosfin = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    fvcto = models.DateField(blank=True, null=True)
    hora = models.DateTimeField(blank=True, null=True,default=timezone.now)
    totalfactu = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    pedido = models.CharField(max_length=20, blank=True, null=True)
    despacho = models.CharField(max_length=10, blank=True, null=True)
    recibido = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)
    vuelto = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)
    direccion = models.CharField(max_length=250, blank=True, null=True)
    banco = models.CharField(max_length=35, blank=True, null=True)
    motivo = models.CharField(max_length=4, blank=True, null=True)
    cfecha = models.DateField(blank=True, null=True)
    cod_banco = models.CharField(max_length=3, blank=True, null=True)
    autori_maq = models.CharField(max_length=20, blank=True, null=True)
    cod_ope = models.CharField(max_length=3, blank=True, null=True)
    impnogrv = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    idcotiza = models.AutoField(primary_key=True)
    idcliente = models.ForeignKey(Clientes, models.PROTECT, db_column='idcliente',blank=True, null=True, related_name="cliente")
    tipo_ope = models.CharField(max_length=2, blank=True, null=True)
    fec_depos = models.DateField(blank=True, null=True)
    ciu_depos = models.CharField(max_length=20, blank=True, null=True)
    turno = models.CharField(max_length=2, blank=True, null=True)
    totaldscto = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    tipoopera = models.CharField(max_length=2, blank=True, null=True)
    impinafec = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    isct = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    cod_nota = models.CharField(max_length=2, blank=True, null=True)
    motivonota = models.CharField(max_length=100, blank=True, null=True)
    ciendscto = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)
    totgratui = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    ruc = models.CharField(max_length=15, blank=True, null=True)
    tip_iden = models.CharField(max_length=1, blank=True, null=True)
    texto = models.TextField(blank=True, null=True)
    saldo = models.DecimalField(max_digits=14, decimal_places=2, blank=True, null=True, default=0)
    
    class Meta:
        #managed = False
        db_table = 'cotizacion' 


class DetCotiza(models.Model):
    item = models.IntegerField(blank=True, null=True)
    idproduct = models.ForeignKey(Articulos, models.PROTECT, db_column='idproduct')
    cantidad = models.DecimalField(max_digits=10, decimal_places=3, blank=True, null=True) #cambio de 2 a 3
    valorunit = models.DecimalField(max_digits=17, decimal_places=8, blank=True, null=True)
    descuento = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    igv = models.DecimalField(max_digits=6, decimal_places=2, blank=True, null=True)
    descrip = models.CharField(max_length=150, blank=True, null=True)
    impneto = models.DecimalField(max_digits=17, decimal_places=7, blank=True, null=True)
    preuni = models.DecimalField(max_digits=15, decimal_places=6, blank=True, null=True)
    unidad = models.CharField(max_length=10, blank=True, null=True)
    idunidad = models.ForeignKey('Unidades', models.PROTECT, db_column='idunidad', blank=True, null=True)
    unico = models.CharField(max_length=3, blank=True, null=True)
    idcotiza = models.ForeignKey(Cotizacion, models.CASCADE, db_column='idcotiza',related_name="detalles")
    id_det = models.AutoField(primary_key=True)
    totdscto = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    igvi = models.DecimalField(max_digits=17, decimal_places=8, blank=True, null=True)
    afectoigv = models.CharField(max_length=2, blank=True, null=True)
    montoisc = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    valgratui = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    impnetoct = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    dcto_valor = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    anticipodt = models.CharField(max_length=10, blank=True, null=True)
    serie_docant = models.CharField(max_length=4, blank=True, null=True)
    numerodocant = models.CharField(max_length=8, blank=True, null=True)
    
    class Meta:
        #managed = False
        db_table = 'detcotiza'


class StockSucursal(models.Model):
    producto = models.ForeignKey(Articulos, on_delete=models.CASCADE)
    sucursal = models.ForeignKey(Sucursal, on_delete=models.CASCADE)
    stock = models.DecimalField(max_digits=10, decimal_places=3, default=0)

    class Meta:
        unique_together = ('producto', 'sucursal')

    def __str__(self):
        return f"{self.producto.nombre} - Sucursal {self.sucursal.id} - Stock: {self.stock}"


class EstrategiaLiberacion(models.Model):
    idestrategia = models.AutoField(primary_key=True)
    nombre = models.CharField(max_length=150)
    descripcion = models.TextField(blank=True, null=True)
    prioridad = models.PositiveIntegerField(default=1)
    tipo_doc = models.ForeignKey(ContentType, on_delete=models.CASCADE, help_text="Tipo de documento al que aplica la estrategia")

    def __str__(self):
        return self.nombre


class Caracteristica(models.Model):
    TIPO_DATO_CHOICES = [
        ('NUMERICO', 'Numérico'),
        ('TEXTO', 'Texto'),
    ]
    idcaracteristica = models.AutoField(primary_key=True)
    nombre = models.CharField(max_length=150)
    campo = models.CharField(max_length=100,null=True)
    tipo_dato = models.CharField(max_length=10, choices=TIPO_DATO_CHOICES)

    def __str__(self):
        return self.nombre


class ValorCaracteristica(models.Model):
    OPERADOR_CHOICES = [
        ('<', '<'),
        ('<=', '<='),
        ('>', '>'),
        ('>=', '>='),
        ('=', '='),
        ('!=', '!='),
    ]
    idestrategia = models.ForeignKey(EstrategiaLiberacion,db_column="idestrategia", on_delete=models.CASCADE, null=True)
    idcaracteristica = models.ForeignKey(Caracteristica, db_column="idcaracteristica", on_delete=models.CASCADE, null=True)
    operador = models.CharField(max_length=2, choices=OPERADOR_CHOICES)
    valor = models.CharField(max_length=100)


class NivelAprobacion(models.Model):
    idnivel = models.AutoField(primary_key=True)
    estrategia = models.ForeignKey(EstrategiaLiberacion, on_delete=models.CASCADE)
    orden = models.PositiveIntegerField()
    idaprobador = models.ForeignKey('Aprobador', db_column="idaprobador",on_delete=models.CASCADE,null=True)

    def __str__(self):
        return f"{self.estrategia.nombre} - Nivel {self.orden}"


class Aprobador(models.Model):
    codigo = models.CharField(max_length=50, unique=True)
    nombre = models.TextField(null=True, blank=True)
    cargo = models.CharField(max_length=100, blank=True, null=True)
    idusuario = models.OneToOneField(User, on_delete=models.SET_NULL, null=True, blank=True)

    def __str__(self):
        return self.nombre


class Aprobacion(models.Model):
    ESTADO_CHOICES = [
        ('Pendiente', 'Pendiente'),
        ('Aprobado', 'Aprobado'),
        ('Rechazado', 'Rechazado'),
    ]
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)  # Tipo de documento (Factura, Compra, etc.)
    object_id = models.PositiveIntegerField()  # ID del documento específico
    documento = GenericForeignKey('content_type', 'object_id')  # Relación dinámica
    nivel = models.ForeignKey(NivelAprobacion, on_delete=models.CASCADE)
    aprobador = models.ForeignKey(Aprobador, db_column="idaprobador" , on_delete=models.CASCADE)
    estado = models.CharField(max_length=20, choices=ESTADO_CHOICES, default='Pendiente')
    fecha_aprobacion = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"Aprobación {self.id} - {self.estado}"
    


class SolicitudRequerimiento(DocumentoBase):
    idsolicitud = models.AutoField(primary_key=True)
    idsucursal = models.ForeignKey('Sucursal', models.PROTECT, db_column='idsucursal', related_name="sucursal_or", blank=True, null=True)
    numero = models.CharField(max_length=10, blank=True, null=True)
    documen = models.CharField(max_length=3, blank=True, null=True)
    fecha = models.DateField(default=timezone.now)
    idpersonal = models.ForeignKey(Personal, on_delete=models.CASCADE)
    solicitante = models.CharField(max_length=150, blank=True, null=True)
    solicitante_tipodoc = models.CharField(max_length=2, blank=True, null=True)
    doc_solicitante = models.CharField(max_length=20, blank=True, null=True)
    area_solicitante = models.CharField(max_length=50, blank=True, null=True)
    idproveedor = models.ForeignKey(Proveedor, on_delete=models.CASCADE, blank=True, null=True) 
    proveedor = models.CharField(max_length=150, blank=True, null=True)
    proveedor_tipodoc = models.CharField(max_length=2, blank=True, null=True)
    proveedor_ruc = models.CharField(max_length=20, blank=True, null=True)
    proveedor_direccion = models.CharField(max_length=250, blank=True, null=True)
    contacto = models.CharField(max_length=100, blank=True, null=True)
    motivo = models.TextField(blank=True, null=True)
    estado = models.CharField(
        max_length=10,
        choices=[
            ('PENDIENTE', 'Pendiente'),
            ('APROBADO', 'Aprobado'),
            ('RECHAZADO', 'Rechazado')
        ],
        default='PENDIENTE'
    )
    
    serie = models.CharField(max_length=4, blank=True, null=True)
    moneda = models.CharField(max_length=3, blank=True, null=True)
    tcambio = models.DecimalField(max_digits=7, decimal_places=3, blank=True, null=True)
    referencia = models.CharField(max_length=100, blank=True, null=True)    
    total = models.DecimalField(max_digits=12, decimal_places=3, blank=True, null=True)

    class Meta:
        db_table = 'solicitud_requerimiento'
        ordering = ['-fecha']
        verbose_name = "Solicitud de Requerimiento "
        verbose_name_plural = "Solicitudes de Requerimientos"

    def __str__(self):
        return f"Solicitud N° {self.numero} - Estado: {self.estado}"
    

class OrdenCompra(DocumentoBase):
    idordencompra = models.AutoField(primary_key=True)
    idsucursal = models.ForeignKey('Sucursal', models.PROTECT, db_column='idsucursal', related_name="sucursal_oc", blank=True, null=True)
    numero = models.CharField(max_length=10 , blank=True, null=True)
    documen = models.CharField(max_length=3, blank=True, null=True)
    idpersonal = models.ForeignKey(Personal, on_delete=models.CASCADE)
    solicitante = models.CharField(max_length=150, blank=True, null=True)
    solicitante_tipodoc = models.CharField(max_length=2, blank=True, null=True)
    doc_solicitante = models.CharField(max_length=20, blank=True, null=True)
    area_solicitante = models.CharField(max_length=50, blank=True, null=True)
    idproveedor = models.ForeignKey(Proveedor, on_delete=models.CASCADE, blank=True, null=True) 
    proveedor = models.CharField(max_length=150, blank=True, null=True)
    proveedor_tipodoc = models.CharField(max_length=2, blank=True, null=True)
    proveedor_ruc = models.CharField(max_length=20, blank=True, null=True)
    proveedor_direccion = models.CharField(max_length=250, blank=True, null=True)
    proveedor_telefono = models.CharField(max_length=20, blank=True, null=True)
    proveedor_email = models.CharField(max_length=100, blank=True, null=True)
    contacto = models.CharField(max_length=100, blank=True, null=True)
    sociedad = models.CharField(max_length=100, blank=True, null=True)
    cond_pago = models.CharField(max_length=20, blank=True, null=True)
    fecha_entrega = models.DateField(blank=True, null=True)
    dias_entrega = models.IntegerField(blank=True, null=True)
    lugar_entrega = models.CharField(max_length=100, blank=True, null=True)
    serie = models.CharField(max_length=4, blank=True, null=True)
    fecha = models.DateField(default=timezone.now)
    moneda = models.CharField(max_length=3, blank=True, null=True)
    tcambio = models.DecimalField(max_digits=7, decimal_places=3, blank=True, null=True)
    estado = models.CharField(max_length=10, blank=True, null=True)
    referencia = models.CharField(max_length=100, blank=True, null=True)
    valvta = models.DecimalField(max_digits=12, decimal_places=3, blank=True, null=True)
    igv = models.DecimalField(max_digits=7, decimal_places=3, blank=True, null=True, default=18)
    igvi = models.DecimalField(max_digits=7, decimal_places=3, blank=True, null=True)
    total = models.DecimalField(max_digits=12, decimal_places=3, blank=True, null=True)
    

    class Meta:
        db_table = 'orden_compra'
        ordering = ['-fecha']   
        verbose_name = "Orden de Compra"
        verbose_name_plural = "Órdenes de Compra"

    def __str__(self):
        return f"OC N° {self.numero} - Proveedor: {self.proveedor}"
    


class SolicitudCompraDetalle(models.Model):
    item = models.IntegerField(blank=True, null=True)
    idsolicitud = models.ForeignKey('SolicitudRequerimiento', on_delete=models.CASCADE, related_name='detalles')
    idproduct = models.ForeignKey('Articulos', on_delete=models.CASCADE)
    cantidad = models.DecimalField(max_digits=16, decimal_places=6, blank=True, null=True)
    texto = models.CharField(max_length=150, blank=True, null=True)
    unidad = models.CharField(max_length=10, blank=True, null=True)
    valorunit = models.DecimalField(max_digits=12, decimal_places=6, blank=True, null=True)
    moneda = models.CharField(max_length=3, blank=True, null=True)
    centro = models.CharField(max_length=20, blank=True, null=True)
    almacen = models.CharField(max_length=20, blank=True, null=True)
    grupo_art = models.CharField(max_length=20, blank=True, null=True)
    impneto = models.DecimalField(max_digits=12, decimal_places=6, blank=True, null=True)
    id_det = models.AutoField(primary_key=True)

    def save(self, *args, **kwargs):
        if not self.item:
            max_item = SolicitudCompraDetalle.objects.filter(idsolicitud=self.idsolicitud).aggregate(models.Max('item'))['item__max']
            self.item = (max_item or 0) + 1
        super().save(*args, **kwargs)

    class Meta:
        db_table = 'solicitud_compra_det'


class OrdenCompraDetalle(models.Model):
    item = models.IntegerField(blank=True, null=True)
    idorden = models.ForeignKey('OrdenCompra',  related_name='detalles', on_delete=models.CASCADE)
    idproduct = models.ForeignKey('Articulos',  on_delete=models.CASCADE)
    texto = models.CharField(max_length=150, blank=True, null=True)
    cantidad = models.DecimalField(max_digits=16, decimal_places=6, blank=True, null=True)
    unidad = models.CharField(max_length=10, blank=True, null=True)
    valorunit = models.DecimalField(max_digits=12, decimal_places=6, blank=True, null=True)
    moneda = models.CharField(max_length=3, blank=True, null=True)
    centro = models.CharField(max_length=20, blank=True, null=True)
    almacen = models.CharField(max_length=20, blank=True, null=True)
    grupo_art = models.CharField(max_length=20, blank=True, null=True)
    impneto = models.DecimalField(max_digits=12, decimal_places=6, blank=True, null=True)
    id_det = models.AutoField(primary_key=True)
    
    def save(self, *args, **kwargs):
        if not self.item:
            max_item = OrdenCompraDetalle.objects.filter(idorden=self.idorden).aggregate(models.Max('item'))['item__max']
            self.item = (max_item or 0) + 1
        super().save(*args, **kwargs)
    
    class Meta:
        db_table = 'orden_compra_detalle'


class ClienDire(models.Model):
    iddireccion = models.AutoField(primary_key=True)
    idcliente = models.ForeignKey(Clientes,models.CASCADE, db_column='idcliente',related_name='direcciones')
    direccion = models.CharField(max_length=250, null=True, blank=True)
    fechamod = models.TimeField(null=True, blank=True)

    class Meta:
        db_table = 'clien_dire'


class OrdenProduccion(models.Model):
    idorden = models.AutoField(primary_key=True)
    fecha = models.DateField(blank=True, null=True, default=timezone.now)
    estado = models.CharField(max_length=10, blank=True, null=True)
    operador = models.ForeignKey(Personal, on_delete=models.CASCADE, null=True, blank=True)
    turno = models.CharField(max_length=2, blank=True, null=True)
    referencia = models.CharField(max_length=100, blank=True, null=True)
    hora = models.DateTimeField(blank=True, null=True,default=timezone.now)
    idsucursal = models.ForeignKey(Sucursal, on_delete=models.CASCADE, db_column='idsucursal', default=1)

    class Meta:
        db_table = 'orden_produccion'

    def __str__(self):
        return f"Orden de produccion N° {self.idorden}"
    


class DetOrdenProdSalida(models.Model):
    id_det = models.AutoField(primary_key=True)
    item = models.IntegerField(blank=True, null=True)
    idorden = models.ForeignKey(OrdenProduccion, on_delete=models.CASCADE, related_name='detalles_salida',db_column='idorden')
    idproduct = models.ForeignKey(Articulos, on_delete=models.CASCADE,db_column='idproduct')
    unidad = models.CharField(max_length=10, blank=True, null=True)
    cantidad = models.DecimalField(max_digits=10, decimal_places=3, blank=True, null=True)
    costouni = models.DecimalField(max_digits=14, decimal_places=5, blank=True, null=True, default=0)
    total = models.DecimalField(max_digits=14, decimal_places=3, blank=True, null=True, default=0)
    
    class Meta:
        db_table = 'det_ordprod_out'



class DetOrdenProdIngreso(models.Model):
    id_det = models.AutoField(primary_key=True)
    item = models.IntegerField(blank=True, null=True)
    idorden = models.ForeignKey(OrdenProduccion, on_delete=models.CASCADE, related_name='detalles_ingreso',db_column='idorden')
    idproduct = models.ForeignKey(Articulos, on_delete=models.CASCADE,db_column='idproduct')
    unidad = models.CharField(max_length=10, blank=True, null=True)
    produccion = models.DecimalField(max_digits=10, decimal_places=3, blank=True, null=True)
    mermas = models.DecimalField(max_digits=10, decimal_places=3, blank=True, null=True)
    fecha = models.DateField(blank=True, null=True)
    costounip = models.DecimalField(max_digits=14, decimal_places=5, blank=True, null=True, default=0)
    total = models.DecimalField(max_digits=14, decimal_places=3, blank=True, null=True, default=0)

    class Meta:
        db_table = 'det_ordprod_in'
        
class GuiaCompra(models.Model):
    idgc = models.AutoField(primary_key=True)
    tipoguia = models.CharField(max_length=3, blank=True, null=True)
    numero = models.CharField(max_length=8, blank=True, null=True)
    serie = models.CharField(max_length=4, blank=True, null=True)
    fecha = models.DateField(blank=True, null=True)
    importe = models.DecimalField(max_digits=12, decimal_places=2,blank=True, null=True, default=0)
    idcompra = models.ForeignKey(Compras, models.CASCADE , db_column='idcompra',related_name='guias',blank=True, null=True)

    class Meta:
        db_table = 'guiacompra'


class DocGuiaRelaci(models.Model):
    tipo = models.CharField(max_length=2,blank=True, null=True)
    serie = models.CharField(max_length=4,blank=True, null=True)
    numero = models.CharField(max_length=8,blank=True, null=True)
    idguiar = models.ForeignKey(Guiarem, models.CASCADE , db_column='idguiar',blank=True, null=True, related_name="doc_relacionado")

    class Meta:
        db_table = 'docguiarelaci'



