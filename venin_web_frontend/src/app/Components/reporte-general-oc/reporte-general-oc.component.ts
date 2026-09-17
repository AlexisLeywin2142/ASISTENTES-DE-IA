import { DatePipe } from '@angular/common';
import { AfterViewInit, ChangeDetectorRef, Component, OnInit } from '@angular/core';
import { jsPDF } from 'jspdf';
import 'jspdf-autotable';
import { Observable, of } from 'rxjs';
import { tap, catchError } from 'rxjs/operators';
import { Filtro } from 'src/app/Models/filtro/filtro';
import { DataService } from 'src/app/Service/data.service';

@Component({
  selector: 'app-reporte-general-oc',
  templateUrl: './reporte-general-oc.component.html',
  styleUrls: ['./reporte-general-oc.component.css']
})
export class ReporteGeneralOCComponent implements OnInit  {
  ordenes: any[] = [];
  today = new Date();
  filtro: Filtro = new Filtro();
  constructor(private data: DataService, private datePipe: DatePipe,private cdr: ChangeDetectorRef) { }

  ngOnInit(){
    
    const primerDiaMes = new Date(this.today.getFullYear(), this.today.getMonth(), 1);
    this.filtro.fecini = this.formatFecha(primerDiaMes,'yyyy-MM-dd')
    this.filtro.fecfin = this.formatFecha(this.today,'yyyy-MM-dd')
    console.log(this.filtro);
    
    this.cdr.detectChanges();
    
  }

  formatFecha(fecha: Date | string, format: string): string {
    // Formatear la fecha a 'dd-MM-yyyy'
    return this.datePipe.transform(fecha, format) || '';
  }

  getOrdenesCompra():Observable<any> {
    return this.data.Post("filtrardoc/OrdenCompra", this.filtro).pipe(
      tap(res => {
        console.log(res);
        
        if (res.status === 'error') {
          this.ordenes = [];
          console.log(res.message);
        } else {
          this.ordenes = res.data;
        }
      }),
      catchError(e => {
        console.error("Error al procesar Ordenes: ", e);
        return of(null); // Devuelve un observable para que no rompa
      })
    );
  }

  generarReporte(){
    console.log("Generando reporte");
    
    this.getOrdenesCompra().subscribe(()=>{
      this.cdr.detectChanges();

      setTimeout(() => {
        this.printReporte();
      }, 0);
    })
  }

  printReporte() {
    const doc = new jsPDF('landscape');
    const titulo = { text: 'LISTA DE ORDENES DE COMPRA', x: 110, y: 20 };

    const addHeader = () => {
      doc.setFontSize(14);
      doc.text(titulo.text, titulo.x, titulo.y);
      const textWidth = doc.getTextWidth(titulo.text);  // Obtener el ancho del texto
      const lineY = titulo.y + 1;  // Posición Y de la línea (1 unidad por debajo del texto)

      doc.setLineWidth(0.5);  // Establecer el grosor de la línea
      doc.line(titulo.x, lineY, titulo.x + textWidth, lineY);
      doc.setFontSize(11);
      //doc.text(`Del periodo ${this.formatFecha(this.rangofechas.fecini, 'dd-MM-yyyy')} al periodo ${this.formatFecha(this.rangofechas.fecfin, 'dd-MM-yyyy')}`, 10, 28);
      doc.text(`Generado el dia ${this.formatFecha(this.today, 'dd-MM-yyyy hh:mm')}`, 220, 28);
      //doc.addImage(this.empresa.logo, 'PNG', 10, 8, 20, 9);  // Añade tu imagen
      doc.setFontSize(12);
    };
    // Columnas de la tabla

    const tableColumn = ['Serie', 'Numero','Fecha', 'Solicitante','Proveedor','RUC Proveedor','Estado','Cond. Pago', 'Referencia','Moneda', 'Tipo cambio', 'Total'];
    const tableRows: any[] = [];

    // Obtener filas de una tabla HTML (ejemplo)
    const rows = document.querySelectorAll('#ordenesCompra tbody tr');
    rows.forEach(row => {
      const cols = row.querySelectorAll('td');
      const data: any[] = [];
      cols.forEach(col => data.push(col.innerText));
      tableRows.push(data);
    });

    // Usar autoTable para generar la tabla
    (doc as any).autoTable({
      head: [tableColumn],
      body: tableRows,
      startY: 35,
      margin: { horizontal: 10, vertical: 30 },
      theme: 'grid',
      columnStyles: {
        11: { halign: 'right' }
        // Alinear la columna "Cantidad" (índice 3) a la derecha
      },
      styles: {
        fontSize: 9,  // Controla el tamaño de fuente para todo el contenido de la tabla
        cellPadding: 2,  // Espaciado interno de las celdas
      },
      didDrawPage: (data: any) => {
        // Encabezado en cada página

        const pageNumber = data.pageNumber;  // Obtener el número de página
        //const pageCount = doc.getNumberOfPages();

        console.log(data.totalPages);

        addHeader();
        const pagetext = `Página ${pageNumber} `;
        doc.text(pagetext, 270, 15);  // Añade tu imagen
      },
      didDrawHeader: (data: any) => {
        doc.setFontSize(10);

        doc.text('Serie', data.settings.margin.left, data.cursor.y);
        doc.text('Numero', data.settings.margin.left, data.cursor.y);
        doc.text('Fecha', data.settings.margin.left, data.cursor.y);
        doc.text('Solicitante', data.settings.margin.left, data.cursor.y);
        doc.text('Proveedor', data.settings.margin.left, data.cursor.y);
        doc.text('RUC Proveedor', data.settings.margin.left, data.cursor.y);
        doc.text('Estado', data.settings.margin.left, data.cursor.y);
        doc.text('Cond. Pago', data.settings.margin.left, data.cursor.y);
        doc.text('Referencia', data.settings.margin.left, data.cursor.y);
        doc.text('Moneda', data.settings.margin.left, data.cursor.y);
        doc.text('Tipo cambio', data.settings.margin.left, data.cursor.y);
        doc.text('Total', data.settings.margin.left, data.cursor.y);
      }
    });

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
  }
}
