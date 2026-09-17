import { DatePipe } from '@angular/common';
import { ChangeDetectorRef, Component, ElementRef, OnInit, ViewChild } from '@angular/core';
import { Title } from '@angular/platform-browser';
import jsPDF from 'jspdf';
import { Filtro } from 'src/app/Models/filtro/filtro';
import { Personal } from 'src/app/Models/personal/personal';
import { DataService } from 'src/app/Service/data.service';

@Component({
  selector: 'app-print-ventas-diarias',
  templateUrl: './print-ventas-diarias.component.html',
  styleUrls: ['./print-ventas-diarias.component.css']
})
export class PrintVentasDiariasComponent implements OnInit {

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
  @ViewChild('pagina', null) public pagina: ElementRef;

  ngOnInit() {
  }

  GetData(filtro: Filtro) {
    this.columnas = []
    this.data.Post('reporte_diario', filtro).subscribe({
      next: (r) => {
        console.log(r);
        if (r.message === "success") {
          this.detfactus = r.data;
          this.columnas = r.columnas;
          this.fecinicio = filtro.fecini;
          this.fecfin = filtro.fecfin;
          this.GetTotalVentas();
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
    const maxLen = 15;
  const legible = nombre
    .replace(/_/g, ' ')
    .replace(/\b\w/g, c => c.toUpperCase()); // Capitaliza cada palabra

  return legible.length > maxLen
    ? legible.slice(0, maxLen - 3) + '...'
    : legible;
  }

  GetTotalVentas() {
    this.totalcantidad = 0;
    this.totalefectivo = 0;
    this.totalfise = 0;
    this.totalyape = 0;
    this.totaltarjetacredito = 0;
    this.totalcredito = 0;
    this.totalgeneral = 0;

    for (const item of this.detfactus) {

      this.totalcantidad += item.total_cantidad || 0;
      this.totalefectivo += item.total_efectivo || 0;
      //this.totalfise += item.total_fise || 0;
      this.totalyape += item.total_yape || 0;
      this.totaltarjetacredito += item.total_tarjeta_credito || 0;
      this.totalcredito += item.total_credito || 0;
      this.totalgeneral += item.total_general || 0;
    }

  }

  formatFecha(fecha: Date | string, format: string): string {
    // Formatear la fecha a 'dd-MM-yyyy'
    return this.datePipe.transform(fecha, format) || '';
  }

  printerVentasDiarias() {
    const doc = new jsPDF('landscape');
    const titulo = { text: 'REPORTE DIARIO', x: 120, y: 20 };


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

    const tableColumn = ['Sucursal'];
    for (let i = 0; i < this.columnas.length; i++) {
      const titulo = this.getTituloColumna(this.columnas[i]);
      tableColumn.push(titulo);
    }
    tableColumn.push('Total');

    // Filas de datos
    const tableRows: any[] = [];
    for (let i = 0; i < this.detfactus.length; i++) {
      const item = this.detfactus[i];
      const fila = [];

      fila.push(item.sucursal_nombre || '');

      for (let j = 0; j < this.columnas.length; j++) {
        const key = this.columnas[j];
        fila.push(item[key] !== undefined ? item[key] : 0);
      }

      fila.push(item.total || 0);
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
        8: { halign: 'center' }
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
