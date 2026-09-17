import { DatePipe } from '@angular/common';
import { ChangeDetectorRef, Component, OnInit } from '@angular/core';

import { map } from 'rxjs/operators';
import jsPDF from 'jspdf';
import { Observable } from 'rxjs';
import { DataService } from 'src/app/Service/data.service';

@Component({
  selector: 'app-reporte-orden-produccion',
  templateUrl: './reporte-orden-produccion.component.html',
  styleUrls: ['./reporte-orden-produccion.component.css']
})
export class ReporteOrdenProduccionComponent implements OnInit {


  idordenprod: string;
  empresa: any;
  ordenprod: any;
  detallesingreso: any[] = [];
  detallessalida: any[] = [];
  suma_costo:number = 0
  suma_mermas:number = 0
  today = new Date();
  constructor(private data: DataService, private datePipe: DatePipe, private cdr: ChangeDetectorRef) {
    this.idordenprod = ''
    this.suma_costo = 0
    this.suma_mermas = 0
  }
  ngOnInit() {
  }

  getEmpresa(): Observable<any> {
    return this.data.GetSimple(this.data.api.empresa).pipe(
      map(r => r[0])  // Usamos map para transformar el resultado
    );
  }

  getOrdenProd() {
    console.log(this.idordenprod);
    this.getEmpresa().subscribe(empresa => {
      this.empresa = empresa;
      console.log("Empresa:", this.empresa);
      this.data.GetFromId('ordenproduccion', this.idordenprod).subscribe(
        (res) => {
          console.log("Orden obtenida: ", res);

          this.ordenprod = res;
          this.detallesingreso = res.detalles_ingreso
          this.detallessalida = res.detalles_salida
          this.detallessalida.forEach(det => {
            this.suma_costo += Number(det.costototal)
            this.suma_mermas += Number(det.valormerma)
          });

          // Forzar la actualización de la vista
          this.cdr.detectChanges();

          // Generar el PDF
          this.generatePDF();
        },
        (error) => {
          console.log(error.error.message);
          this.data.notify("Error al cargar la orden de compra", "Error", this.data.alertType.error);
        }
      );
    }, (error) => {
      console.log(error);
      this.data.notify("Error al cargar la empresa", "Error", this.data.alertType.error);
    });

  }

  formatFecha(fecha: Date | string, format: string): string {
    // Formatear la fecha a 'dd-MM-yyyy'
    return this.datePipe.transform(fecha, format) || '';
  }

  extractTableData(tableSelector: string): string[][] {
    const tableRows: string[][] = [];
    const rows = document.querySelectorAll(`${tableSelector} tbody tr`);

    rows.forEach(row => {
      const cols = row.querySelectorAll('td');
      const data: string[] = [];
      cols.forEach(col => data.push(col.innerText.trim()));
      tableRows.push(data);
    });

    return tableRows;
  }

  generatePDF() {
    const doc = new jsPDF();
    const titulo = { text: 'ORDEN DE PRODUCCIÓN', x: 135, y: 30 };

    // Función para agregar encabezado
    const addHeader = (pageNumber: number) => {
      if (pageNumber === 1) {
        const boxX = titulo.x - 5;
        const boxY = titulo.y - 7;
        const boxWidth = 70;
        const boxHeight = 20;
        doc.setDrawColor(0);  // Color negro
        doc.setLineWidth(0.5);
        doc.rect(boxX, boxY, boxWidth, boxHeight);
        doc.setFontSize(14);
        doc.text(titulo.text, titulo.x, titulo.y);
        doc.text(`Nro ${this.ordenprod.idorden}`, titulo.x + 30, titulo.y + 8, {align: 'center'})
        doc.setFontSize(10);

        let y = 10
        const razsoc = doc.splitTextToSize(`Razon Social: ${this.empresa.razonsocial}`, 125)
        doc.text(razsoc, 10, y);
        y += razsoc.length * 5;
        doc.text(`RUC: ${this.empresa.ruc}`, 10, y)
        y += 10;
        doc.text(`Fecha: ${this.formatFecha(this.ordenprod.fecha,'dd-MM-yyyy')}`, 10, y)
        y += 5;
        doc.text(`Estado: ${this.ordenprod.estado}`, 10, y)
        y += 5;
        doc.text(`Operador: ${this.ordenprod.operador.nombre}`, 10, y)
        y += 5;
        const referencia = doc.splitTextToSize(`Referencia: ${this.ordenprod.referencia}`, 110)
        doc.text(referencia, 10, y);
        y += referencia.length * 5;

      }


      // doc.text(`Generado el día ${this.formatFecha(this.today, 'dd-MM-yyyy hh:mm')}`, 130, 28);
      // doc.addImage(this.empresa.logo, 'PNG', 10, 8, 20, 9);
    };

    // === TABLA 1: DETALLES DE SALIDAS ===
    const salidaColumn = ['Item', 'Producto', 'Unidad', 'Cantidad Salida'];
    const salidaRows: any[] = [];

    document.querySelectorAll('#detallessalidas tbody tr').forEach(row => {
      const cols = row.querySelectorAll('td');
      const data: any[] = [];
      cols.forEach(col => data.push(col.innerText));
      salidaRows.push(data);
    });

    // Añadir título antes de tabla de salidas
    doc.setFontSize(12);
    doc.setFont(undefined, 'bold');
    doc.text('Materia Prima, Envases y Suministros', 10, 57);
    doc.setFont(undefined, 'normal');

    (doc as any).autoTable({
      head: [salidaColumn],
      body: salidaRows,
      startY: 60,
      margin: { horizontal: 10 },
      theme: 'grid',
      styles: { fontSize: 9, cellPadding: 2 },
      headStyles: {
        halign: 'center',
        valign: 'middle'
      },
      columnStyles: {
        3: { halign: 'center' }
      },
      didDrawPage: (data: any) => {
        addHeader(data.pageNumber);
        doc.setFontSize(10);
        doc.text(`Página ${data.pageNumber}`, 185, 15);
      }
    });

    const finalY = (doc as any).lastAutoTable.finalY || 45;

    // === TABLA 2: DETALLES DE INGRESOS ===
    const ingresoColumn = ['Item', 'Producto', 'Unidad', 'Orden Prod.', 'Producción', 'Fecha'];
    const ingresoRows: any[] = [];

    document.querySelectorAll('#detallesingresos tbody tr').forEach(row => {
      const cols = row.querySelectorAll('td');
      const data: any[] = [];
      cols.forEach(col => data.push(col.innerText));
      ingresoRows.push(data);
    });

    // Título antes de segunda tabla
    const ingresoStartY = finalY + 10;
    doc.setFontSize(12);
    doc.setFont(undefined, 'bold');
    doc.text('Producto Terminado', 10, ingresoStartY);
    doc.setFont(undefined, 'normal');

    (doc as any).autoTable({
      head: [ingresoColumn],
      body: ingresoRows,
      startY: ingresoStartY + 3,
      margin: { horizontal: 10 },
      theme: 'grid',
      styles: { fontSize: 9, cellPadding: 2 },
      headStyles: {
        halign: 'center',
        valign: 'middle'
      },
      columnStyles: {
        3: { halign: 'right' },
        4: { halign: 'right' },
        5: { halign: 'right' },
      },
      didDrawPage: (data: any) => {
        addHeader(data.pageNumber);
        doc.setFontSize(10);
        doc.text(`Página ${data.pageNumber}`, 185, 15);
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
