"""
Management command para calcular y prorratear el campo 'otros' en Detcompra
basándose en los totales de DetCompraDoc

Ubicación: tu_app/management/commands/prorratear_otros_compras.py
"""

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Sum, Count
from decimal import Decimal, InvalidOperation
from datetime import datetime
from app_venin_web_new1.models import Compras, Detcompra, DetCompraDoc  # Ajusta 'tu_app'


class Command(BaseCommand):
    help = 'Calcula y proratee el campo "otros" en Detcompra basándose en DetCompraDoc'

    def add_arguments(self, parser):
        # Opción para dry-run (no guardar cambios)
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Ejecuta sin guardar cambios (solo muestra qué haría)',
        )
        
        # Opción para filtrar por rango de fechas
        parser.add_argument(
            '--fecha-inicio',
            type=str,
            help='Fecha inicio (YYYY-MM-DD) para filtrar compras',
        )
        
        parser.add_argument(
            '--fecha-fin',
            type=str,
            help='Fecha fin (YYYY-MM-DD) para filtrar compras',
        )
        
        # Opción para procesar una compra específica
        parser.add_argument(
            '--idcompra',
            type=int,
            help='ID de compra específica a procesar',
        )
        
        # Opción para modo verbose
        parser.add_argument(
            '--verbose',
            action='store_true',
            help='Muestra información detallada de cada operación',
        )
        
        # Opción para resetear (poner otros en 0)
        parser.add_argument(
            '--reset',
            action='store_true',
            help='Resetea el campo "otros" a 0 antes de calcular',
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        fecha_inicio = options.get('fecha_inicio')
        fecha_fin = options.get('fecha_fin')
        idcompra_especifico = options.get('idcompra')
        verbose = options['verbose']
        reset = options['reset']

        # Encabezado
        self.stdout.write(self.style.SUCCESS('='*70))
        self.stdout.write(self.style.SUCCESS('  PRORRATEO DE CAMPO "OTROS" EN DETCOMPRA'))
        self.stdout.write(self.style.SUCCESS('='*70))
        
        if dry_run:
            self.stdout.write(self.style.WARNING('⚠️  MODO DRY-RUN: No se guardarán cambios\n'))
        
        # Construir queryset de compras
        compras_queryset = Compras.objects.all()
        
        # Filtros opcionales
        if idcompra_especifico:
            compras_queryset = compras_queryset.filter(idcompra=idcompra_especifico)
            self.stdout.write(f'📌 Procesando solo compra ID: {idcompra_especifico}\n')
        
        if fecha_inicio:
            try:
                fecha_inicio_obj = datetime.strptime(fecha_inicio, '%Y-%m-%d').date()
                compras_queryset = compras_queryset.filter(fecemi__gte=fecha_inicio_obj)
                self.stdout.write(f'📅 Desde: {fecha_inicio}')
            except ValueError:
                raise CommandError('Formato de fecha_inicio inválido. Use YYYY-MM-DD')
        
        if fecha_fin:
            try:
                fecha_fin_obj = datetime.strptime(fecha_fin, '%Y-%m-%d').date()
                compras_queryset = compras_queryset.filter(fecemi__lte=fecha_fin_obj)
                self.stdout.write(f'📅 Hasta: {fecha_fin}')
            except ValueError:
                raise CommandError('Formato de fecha_fin inválido. Use YYYY-MM-DD')
        
        # Excluir compras anuladas
        compras_queryset = compras_queryset.exclude(estado='ANU').order_by('idcompra')
        
        total_compras = compras_queryset.count()
        self.stdout.write(f'\n📦 Total de compras a procesar: {total_compras}\n')
        
        if total_compras == 0:
            self.stdout.write(self.style.WARNING('No hay compras para procesar.'))
            return
        
        # Resetear si se solicita
        if reset:
            self.stdout.write(self.style.WARNING('🔄 Reseteando campo "otros" a 0...'))
            if not dry_run:
                detalles_a_resetear = Detcompra.objects.filter(
                    idcompra__in=compras_queryset
                )
                cantidad_reseteo = detalles_a_resetear.update(otros=Decimal('0'))
                self.stdout.write(self.style.SUCCESS(f'   ✅ {cantidad_reseteo} detalles reseteados\n'))
            else:
                self.stdout.write(self.style.WARNING('   (No ejecutado por dry-run)\n'))
        
        # Estadísticas
        stats = {
            'procesadas': 0,
            'con_docs': 0,
            'sin_docs': 0,
            'sin_detalles': 0,
            'errores': 0,
            'detalles_actualizados': 0,
            'monto_total_prorrateado': Decimal('0')
        }
        
        # Procesar cada compra
        for compra in compras_queryset:
            try:
                resultado = self.procesar_compra(compra, dry_run, verbose)
                
                stats['procesadas'] += 1
                
                if resultado['tiene_docs']:
                    stats['con_docs'] += 1
                else:
                    stats['sin_docs'] += 1
                
                if resultado['tiene_detalles']:
                    stats['detalles_actualizados'] += resultado['detalles_actualizados']
                    stats['monto_total_prorrateado'] += resultado['suma_docs']
                else:
                    stats['sin_detalles'] += 1
                
            except Exception as e:
                stats['errores'] += 1
                self.stdout.write(
                    self.style.ERROR(f'❌ Error en compra {compra.idcompra}: {str(e)}')
                )
                if verbose:
                    import traceback
                    self.stdout.write(traceback.format_exc())
        
        # Reporte final
        self.stdout.write('\n' + '='*70)
        self.stdout.write(self.style.SUCCESS('  RESUMEN DE EJECUCIÓN'))
        self.stdout.write('='*70)
        self.stdout.write(f'✅ Compras procesadas:        {stats["procesadas"]}')
        self.stdout.write(f'📄 Con documentos adicionales: {stats["con_docs"]}')
        self.stdout.write(f'⚪ Sin documentos adicionales:  {stats["sin_docs"]}')
        self.stdout.write(f'⚠️  Sin detalles:               {stats["sin_detalles"]}')
        self.stdout.write(f'❌ Con errores:                {stats["errores"]}')
        self.stdout.write(f'🔢 Detalles actualizados:      {stats["detalles_actualizados"]}')
        self.stdout.write(f'💰 Monto total prorrateado:    {stats["monto_total_prorrateado"]:.2f}')
        self.stdout.write('='*70 + '\n')
        
        if dry_run:
            self.stdout.write(
                self.style.WARNING('⚠️  Ejecución en modo DRY-RUN: ningún cambio fue guardado.')
            )
            self.stdout.write(
                self.style.WARNING('   Ejecute sin --dry-run para aplicar los cambios.\n')
            )
        else:
            self.stdout.write(self.style.SUCCESS('✅ Proceso completado exitosamente.\n'))

    def procesar_compra(self, compra, dry_run, verbose):
        """
        Procesa una compra individual: suma DetCompraDoc y proratee en Detcompra
        """
        resultado = {
            'tiene_docs': False,
            'tiene_detalles': False,
            'suma_docs': Decimal('0'),
            'detalles_actualizados': 0
        }
        
        # 1. Obtener suma de documentos adicionales (DetCompraDoc)
        docs = DetCompraDoc.objects.filter(idcompra=compra)
        suma_docs = docs.aggregate(total=Sum('total'))['total'] or Decimal('0')
        
        resultado['suma_docs'] = suma_docs
        resultado['tiene_docs'] = suma_docs > 0
        
        if verbose:
            self.stdout.write(f'\n📦 Compra: {compra.idcompra} | Fecha: {compra.fecemi}')
            self.stdout.write(f'   Serie-Número: {compra.serie}-{compra.numero}')
            self.stdout.write(f'   Docs adicionales: {docs.count()} | Suma: {suma_docs:.2f}')
        
        # Si no hay documentos adicionales, no hay nada que prorratear
        if suma_docs <= 0:
            if verbose:
                self.stdout.write('   ⚪ Sin documentos adicionales para prorratear')
            return resultado
        
        # 2. Obtener detalles de la compra
        detalles = Detcompra.objects.filter(idcompra=compra).select_related('idproduct')
        
        if not detalles.exists():
            if verbose:
                self.stdout.write('   ⚠️  Compra sin detalles')
            return resultado
        
        resultado['tiene_detalles'] = True
        
        # 3. Calcular suma total de cantidades
        suma_cantidades = sum(
            self.to_decimal_safe(d.cantidad) for d in detalles
        )
        
        if verbose:
            self.stdout.write(f'   Detalles: {detalles.count()} | Suma cantidades: {suma_cantidades}')
        
        # Si la suma de cantidades es 0, no se puede prorratear
        if suma_cantidades <= 0:
            if verbose:
                self.stdout.write('   ⚠️  Suma de cantidades = 0, no se puede prorratear')
            return resultado
        
        # 4. Prorratear y actualizar cada detalle
        if verbose:
            self.stdout.write('   🔄 Prorrateando...')
        
        for detalle in detalles:
            cantidad = self.to_decimal_safe(detalle.cantidad)
            
            # Calcular prorrateo proporcional
            if suma_cantidades > 0:
                proporcion = cantidad / suma_cantidades
                otros_calculado = (suma_docs * proporcion).quantize(Decimal('0.000001'))
            else:
                otros_calculado = Decimal('0')
            
            # Guardar o mostrar
            if not dry_run:
                with transaction.atomic():
                    detalle.otros = otros_calculado
                    detalle.save(update_fields=['otros'])
            
            resultado['detalles_actualizados'] += 1
            
            if verbose:
                producto_info = f'{detalle.idproduct.codigo} - {detalle.idproduct.nombre}' if detalle.idproduct else 'N/A'
                self.stdout.write(
                    f'      • {producto_info[:50]:<50} | '
                    f'Cant: {cantidad:>8.2f} | '
                    f'Otros: {otros_calculado:>10.2f}'
                )
        
        if verbose:
            self.stdout.write(f'   ✅ {resultado["detalles_actualizados"]} detalles actualizados')
        
        return resultado

    def to_decimal_safe(self, value):
        """Convierte valores a Decimal de forma segura"""
        if value is None or value == '':
            return Decimal('0')
        if isinstance(value, Decimal):
            return value
        try:
            return Decimal(str(value))
        except (InvalidOperation, TypeError, ValueError):
            return Decimal('0')


# ============================================================================
# EJEMPLO DE USO
# ============================================================================

"""
# 1. Ver qué haría sin ejecutar (dry-run)
python manage.py prorratear_otros_compras --dry-run --verbose

# 2. Ejecutar para todas las compras
python manage.py prorratear_otros_compras

# 3. Ejecutar solo para un rango de fechas
python manage.py prorratear_otros_compras --fecha-inicio 2024-01-01 --fecha-fin 2024-12-31

# 4. Ejecutar para una compra específica con detalle
python manage.py prorratear_otros_compras --idcompra 12345 --verbose

# 5. Resetear y recalcular todo
python manage.py prorratear_otros_compras --reset --verbose

# 6. Dry-run con reset para ver qué cambiaría
python manage.py prorratear_otros_compras --reset --dry-run --verbose
"""


# ============================================================================
# SCRIPT DE VERIFICACIÓN POST-EJECUCIÓN
# ============================================================================

"""
-- SQL para verificar resultados

-- 1. Ver compras con documentos adicionales y sus totales prorrateados
SELECT 
    c.idcompra,
    c.serie,
    c.numero,
    c.fecemi,
    COUNT(DISTINCT dcd.id_det) as docs_adicionales,
    SUM(dcd.total) as suma_docs,
    COUNT(dc.id_det) as detalles,
    SUM(dc.otros) as suma_otros_prorrateado,
    ABS(SUM(dcd.total) - SUM(dc.otros)) as diferencia
FROM compras c
LEFT JOIN detcompradoc dcd ON dcd.idcompra = c.idcompra
LEFT JOIN detcompra dc ON dc.idcompra = c.idcompra
WHERE c.estado != 'ANU'
GROUP BY c.idcompra, c.serie, c.numero, c.fecemi
HAVING COUNT(DISTINCT dcd.id_det) > 0
ORDER BY c.fecemi DESC;

-- 2. Verificar que la suma de 'otros' coincida con suma de docs
SELECT 
    c.idcompra,
    SUM(dcd.total) as total_docs,
    SUM(dc.otros) as total_otros,
    ABS(SUM(dcd.total) - SUM(dc.otros)) as diferencia
FROM compras c
INNER JOIN detcompradoc dcd ON dcd.idcompra = c.idcompra
INNER JOIN detcompra dc ON dc.idcompra = c.idcompra
WHERE c.estado != 'ANU'
GROUP BY c.idcompra
HAVING ABS(SUM(dcd.total) - SUM(dc.otros)) > 0.01;  -- Diferencias mayores a 0.01
"""


# ============================================================================
# PRUEBA UNITARIA (OPCIONAL)
# ============================================================================

"""
# tests/test_prorratear_otros.py

from django.test import TestCase
from django.core.management import call_command
from decimal import Decimal
from tu_app.models import Compras, Detcompra, DetCompraDoc, Articulos

class ProrratearOtrosTestCase(TestCase):
    
    def setUp(self):
        # Crear datos de prueba
        self.articulo = Articulos.objects.create(
            codigo='ART001',
            nombre='Artículo Test'
        )
        
        self.compra = Compras.objects.create(
            serie='001',
            numero='00001',
            fecemi='2024-01-01',
            estado='EMI'
        )
        
        # Crear detalles con cantidades: 10, 20, 30 (total = 60)
        self.detalle1 = Detcompra.objects.create(
            idcompra=self.compra,
            idproduct=self.articulo,
            cantidad=Decimal('10'),
            precio=Decimal('100')
        )
        
        self.detalle2 = Detcompra.objects.create(
            idcompra=self.compra,
            idproduct=self.articulo,
            cantidad=Decimal('20'),
            precio=Decimal('100')
        )
        
        self.detalle3 = Detcompra.objects.create(
            idcompra=self.compra,
            idproduct=self.articulo,
            cantidad=Decimal('30'),
            precio=Decimal('100')
        )
        
        # Crear documento adicional con total = 120
        DetCompraDoc.objects.create(
            idcompra=self.compra,
            total=Decimal('120')
        )
    
    def test_prorrateo_correcto(self):
        # Ejecutar comando
        call_command('prorratear_otros_compras', '--idcompra', self.compra.idcompra)
        
        # Refrescar desde BD
        self.detalle1.refresh_from_db()
        self.detalle2.refresh_from_db()
        self.detalle3.refresh_from_db()
        
        # Verificar prorrateo:
        # Detalle1: (10/60) * 120 = 20
        # Detalle2: (20/60) * 120 = 40
        # Detalle3: (30/60) * 120 = 60
        
        self.assertEqual(self.detalle1.otros, Decimal('20'))
        self.assertEqual(self.detalle2.otros, Decimal('40'))
        self.assertEqual(self.detalle3.otros, Decimal('60'))
        
        # Verificar que la suma sea correcta
        suma_otros = self.detalle1.otros + self.detalle2.otros + self.detalle3.otros
        self.assertEqual(suma_otros, Decimal('120'))
"""