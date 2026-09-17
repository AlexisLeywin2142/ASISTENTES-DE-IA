import { DatePipe } from '@angular/common';
import { ChangeDetectorRef, Component, OnInit } from '@angular/core';
import { jsPDF } from 'jspdf';
import 'jspdf-autotable';
import { Observable, of } from 'rxjs';
import { tap, catchError } from 'rxjs/operators';
import { Filtro } from 'src/app/Models/filtro/filtro';
import { DataService } from 'src/app/Service/data.service';
import * as XLSX from 'xlsx'; // <-- Importar SheetJS

@Component({
  selector: 'app-reporte-general-oc',
  templateUrl: './reporte-general-oc.component.html',
  styleUrls: ['./reporte-general-oc.component.css']
})
export class ReporteGeneralOCComponent implements OnInit  {
  ordenes: any[] = [];
  today = new Date();
  filtro: Filtro = new Filtro();
  
  constructor(private data: DataService, private datePipe: DatePipe, private cdr: ChangeDetectorRef) { }

  ngOnInit(){
    const primerDiaMes = new Date(this.today.getFullYear(), this.today.getMonth(), 1);
    this.filtro.fecini = this.formatFecha(primerDiaMes,'yyyy-MM-dd')
    this.filtro.fecfin = this.formatFecha(this.today,'yyyy-MM-dd')
    this.cdr.detectChanges();
  }

  formatFecha(fecha: Date | string, format: string): string {
    return this.datePipe.transform(fecha, format) || '';
  }

  getOrdenesCompra():Observable<any> {
    return this.data.Post("filtrardoc/OrdenCompra", this.filtro).pipe(
      tap(res => {
        if (res.status === 'error') {
          this.ordenes = [];
        } else {
          this.ordenes = res.data;
        }
      }),
      catchError(e => {
        console.error("Error al procesar Ordenes: ", e);
        return of(null);
      })
    );
  }

  // Modificado para aceptar 'pdf' o 'excel'
  generarReporte(accion: 'pdf' | 'excel'){
    this.getOrdenesCompra().subscribe(()=>{
      this.cdr.detectChanges();

      if (accion === 'pdf') {
        setTimeout(() => {
          this.printReporte();
        }, 0);
      } else if (accion === 'excel') {
        this.exportarExcel();
      }
    })
  }

  // NUEVA FUNCIÓN: Generar Excel en el Frontend
  exportarExcel() {
    if (this.ordenes.length === 0) {
      // Opcional: Mostrar alerta si no hay datos
      console.warn("No hay datos para exportar");
      return;
    }

    // 1. Mapear los datos al formato de columnas exacto para el Excel
    const excelData = this.ordenes.map(item => ({
      'Serie': item.serie,
      'Número': item.numero,
      'Fecha': item.fecha,
      'Solicitante': item.solicitante,
      'Proveedor': item.proveedor,
      'RUC Proveedor': item.proveedor_ruc,
      'Estado': item.estado_liberacion,
      'Cond. Pago': item.cond_pago,
      'Referencia': item.referencia,
      'Moneda': item.moneda,
      'Tipo Cambio': Number(item.tcambio),
      'Total': Number(item.total)
    }));

    // 2. Crear la hoja de cálculo y el libro de trabajo
    const ws: XLSX.WorkSheet = XLSX.utils.json_to_sheet(excelData);
    const wb: XLSX.WorkBook = XLSX.utils.book_new();
    XLSX.utils.book_append_sheet(wb, ws, 'Ordenes de Compra');

    // 3. Ajustar el ancho de las columnas para mejor lectura
    ws['!cols'] = [
      { wch: 10 }, // Serie
      { wch: 12 }, // Número
      { wch: 15 }, // Fecha
      { wch: 30 }, // Solicitante
      { wch: 40 }, // Proveedor
      { wch: 15 }, // RUC
      { wch: 15 }, // Estado
      { wch: 15 }, // Cond Pago
      { wch: 20 }, // Referencia
      { wch: 10 }, // Moneda
      { wch: 15 }, // TC
      { wch: 15 }  // Total
    ];

    // 4. Descargar el archivo
    const nombreArchivo = `Ordenes_Compra_${this.formatFecha(this.filtro.fecini, 'yyyyMMdd')}_al_${this.formatFecha(this.filtro.fecfin, 'yyyyMMdd')}.xlsx`;
    XLSX.writeFile(wb, nombreArchivo);
  }

  printReporte() {
    const doc = new jsPDF('landscape');
    const titulo = { text: 'LISTA DE ORDENES DE COMPRA', x: 110, y: 20 };

    const addHeader = () => {
      doc.setFontSize(14);
      doc.text(titulo.text, titulo.x, titulo.y);
      const textWidth = doc.getTextWidth(titulo.text);
      const lineY = titulo.y + 1;

      doc.setLineWidth(0.5);
      doc.line(titulo.x, lineY, titulo.x + textWidth, lineY);
      doc.setFontSize(11);
      doc.text(`Generado el dia ${this.formatFecha(this.today, 'dd-MM-yyyy hh:mm')}`, 220, 28);
      doc.setFontSize(12);
    };

    const tableColumn = ['Serie', 'Numero','Fecha', 'Solicitante','Proveedor','RUC Proveedor','Estado','Cond. Pago', 'Referencia','Moneda', 'Tipo cambio', 'Total'];
    const tableRows: any[] = [];

    const rows = document.querySelectorAll('#ordenesCompra tbody tr');
    rows.forEach(row => {
      const cols = row.querySelectorAll('td');
      const data: any[] = [];
      cols.forEach(col => data.push(col.innerText));
      tableRows.push(data);
    });

    (doc as any).autoTable({
      head: [tableColumn],
      body: tableRows,
      startY: 35,
      margin: { horizontal: 10, vertical: 30 },
      theme: 'grid',
      columnStyles: {
        11: { halign: 'right' }
      },
      styles: {
        fontSize: 9,
        cellPadding: 2,
      },
      didDrawPage: (data: any) => {
        const pageNumber = data.pageNumber;
        addHeader();
        const pagetext = `Página ${pageNumber} `;
        doc.text(pagetext, 270, 15);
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