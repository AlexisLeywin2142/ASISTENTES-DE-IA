import { DatePipe } from '@angular/common';
import { ChangeDetectorRef, Component, OnInit } from '@angular/core';
import { Title } from '@angular/platform-browser';
import { Filtro } from 'src/app/Models/filtro/filtro';
import { Personal } from 'src/app/Models/personal/personal';
import { DataService } from 'src/app/Service/data.service';
import jsPDF from 'jspdf';

@Component({
  selector: 'app-reporte-ventas-caja',
  templateUrl: './reporte-ventas-caja.component.html',
  styleUrls: ['./reporte-ventas-caja.component.css']
})
export class ReporteVentasCajaComponent implements OnInit {

  constructor(private title: Title, private data: DataService, private datePipe: DatePipe, private cdr: ChangeDetectorRef) { }
  mes: string = '1';
  idvende: string = '1';
  public detfactus: any[] = [];
  public columnas: any[] = [];
  totalcantidad: number = 0;
  totalefectivo: number = 0;
  totalfise: number = 0;
  totalyape: number = 0;
  totaltarjetacredito: number = 0;
  totalcredito: number = 0;
  totalgeneral: number = 0;
  public personal: Personal = new Personal()
  public today = new Date();
  public fecinicio: any;
  public fecfin: any;
  public filtro: Filtro = new Filtro()
  public sucursal: number;

  ngOnInit() {
  }

  GetData(filtro: Filtro) {
    this.columnas = []
    this.data.Post('rep_diario_caja', filtro).subscribe({
      next: (r) => {
        console.log(r);
        if (r.message === "success") {
          this.detfactus = r.data;
          this.columnas = r.columnas;
          this.fecinicio = filtro.fecini;
          this.fecfin = filtro.fecfin;
          // this.GetTotalVentas();
          this.cdr.detectChanges();
          setTimeout(() => {
            this.printerVentasDiarias();
          }, 0); // Espera a que el DOM se actualice
        } else {
          this.detfactus = [];
          console.warn("No se pudo obtener datos. Mensaje:", r.message);
          this.printerVentasDiarias();
        }
      },
      error: (err) => {
        console.error("Error al obtener datos del reporte diario:", err);
        this.detfactus = [];
        this.printerVentasDiarias();
      }
    });
  }

  getTituloColumna(nombre: string): string {
    const maxLen = 30;
    const legible = nombre
      .replace(/_/g, ' ')
      .replace(/\b\w/g, c => c.toUpperCase()); // Capitaliza cada palabra

    return legible.length > maxLen
      ? legible.slice(0, maxLen - 3) + '...'
      : legible;
  }


  formatFecha(fecha: Date | string, format: string): string {
    // Formatear la fecha a 'dd-MM-yyyy'
    return this.datePipe.transform(fecha, format) || '';
  }

  printerVentasDiarias() {
    const doc = new jsPDF('landscape');
    const titulo = { text: 'REPORTE DIARIO CAJA', x: 120, y: 20 };


    // Función para agregar encabezado en cada página
    const addHeader = () => {
      doc.setFontSize(14);
      doc.text(titulo.text, titulo.x, titulo.y);
      const textWidth = doc.getTextWidth(titulo.text);  // Obtener el ancho del texto
      const lineY = titulo.y + 1;  // Posición Y de la línea (1 unidad por debajo del texto)

      doc.setLineWidth(0.5);  // Establecer el grosor de la línea
      doc.line(titulo.x, lineY, titulo.x + textWidth, lineY);
      doc.setFontSize(11);
      // doc.text(`Vendedor:  ${this.personal.nombre}`, 10, 28);
      doc.text(`Del periodo ${this.formatFecha(this.fecinicio, 'dd-MM-yyyy')} al periodo ${this.formatFecha(this.fecfin, 'dd-MM-yyyy')}`, 10, 33);
      doc.text(`Generado el dia ${this.formatFecha(this.today, 'dd-MM-yyyy hh:mm')}`, 220, 33);
      //doc.addImage(this.empresa.logo, 'PNG', 10, 8, 20, 9);  // Añade tu imagen
      doc.setFontSize(12);
    };

    // Columnas de la tabla

    const fixedOrder = [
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
    ];

    // 2. Construye los encabezados traducidos (usa tu getTituloColumna excepto para 'Sucursal')
    const tableColumn: string[] = fixedOrder.map(key =>
      key === 'Sucursal'
        ? 'Sucursal'
        : this.getTituloColumna(key)
    );

    // 3. Construye las filas recorriendo directamente fixedOrder
    const tableRows: any[] = [];
    for (let i = 0; i < this.detfactus.length; i++) {
      const item = this.detfactus[i];
      const fila: any[] = [];

      for (let j = 0; j < fixedOrder.length; j++) {
        const key = fixedOrder[j];
        if (key === 'Sucursal') {
          fila.push(item.sucursal_nombre || '');
        } 
        else if (key === 'Moneda') {
          fila.push(item.moneda || '');
        }
        else {
          // usa 0 si no existe el campo
          fila.push(item[key] != null ? item[key] : 0);
        }
      }

      tableRows.push(fila);
    }


    // Verificación por consola
    console.log("Columnas PDF:", tableColumn);
    console.log("Filas PDF:", tableRows);

    // Usar autoTable para generar la tabla
    (doc as any).autoTable({
      head: [tableColumn],
      body: tableRows,
      startY: 35,
      margin: { horizontal: 10, vertical: 30 },
      theme: 'grid',
      headStyles: {
        halign: 'center', // Centra los textos de los encabezados
      },
      columnStyles: {
        1: { halign: 'center' },
        2: { halign: 'center' },
        3: { halign: 'center' },
        4: { halign: 'center' },
        5: { halign: 'center' },
        6: { halign: 'center' },
        7: { halign: 'center' },
        8: { halign: 'center' },
        9: { halign: 'center' }
        // Alinear la columna "Cantidad" (índice 3) a la derecha
      },
      styles: {
        fontSize: 8,  // Controla el tamaño de fuente para todo el contenido de la tabla
        cellPadding: 1,  // Espaciado interno de las celdas
      },
      didDrawPage: (data: any) => {
        // Encabezado en cada página

        const pageNumber = data.pageNumber;  // Obtener el número de página
        //const pageCount = doc.getNumberOfPages();

        console.log(data.totalPages);

        addHeader();
        const pagetext = `Página ${pageNumber} `;
        doc.text(pagetext, 230, 15);  // Añade tu imagen
      },
      didDrawHeader: (data: any) => {
        doc.setFontSize(10);
        doc.text('VENDEDOR', data.settings.margin.left, data.cursor.y);
        doc.text('CANTIDAD', data.settings.margin.left + 30, data.cursor.y);
        doc.text('EFECTIVO', data.settings.margin.left + 60, data.cursor.y);
        // doc.text('FISE', data.settings.margin.left + 90, data.cursor.y);
        doc.text('YAPE', data.settings.margin.left + 120, data.cursor.y);
        doc.text('TARJETA CRED.', data.settings.margin.left + 150, data.cursor.y);
        doc.text('A CREDITO', data.settings.margin.left + 180, data.cursor.y);
        doc.text('TOTAL', data.settings.margin.left + 210, data.cursor.y);

      }
    });

    // Guardar el archivo PDF
    doc.autoPrint({ variant: 'non-conform' });

    const blob = doc.output('blob');
    const url = URL.createObjectURL(blob);

    const iframe = document.createElement('iframe');
    iframe.style.display = 'none';
    iframe.src = url;
    document.body.appendChild(iframe);

    iframe.onload = () => {
      if (iframe.contentWindow) {
        iframe.contentWindow.print();
      }
    };
    //doc.save('informe.pdf');

  }
}
