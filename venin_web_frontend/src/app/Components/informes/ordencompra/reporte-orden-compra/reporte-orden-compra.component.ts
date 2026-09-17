import { DatePipe } from '@angular/common';
import { ChangeDetectorRef, Component, OnInit } from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import jsPDF from 'jspdf';
import autoTable from 'jspdf-autotable';
import { Observable } from 'rxjs';
import { map } from 'rxjs/operators';
import { AuthService } from 'src/app/Service/auth.service';
import { DataService } from 'src/app/Service/data.service';

@Component({
  selector: 'app-reporte-orden-compra',
  templateUrl: './reporte-orden-compra.component.html',
  styleUrls: ['./reporte-orden-compra.component.css']
})
export class ReporteOrdenCompraComponent implements OnInit {

  constructor(private data: DataService, private auth: AuthService, private cdr: ChangeDetectorRef) { }
  idordencompra: string = "";
  empresa: any;
  ordencompra: any;
  detalles: any[] = [];
  ngOnInit() {
  }

  getEmpresa(): Observable<any> {
    return this.data.GetSimple(this.data.api.empresa).pipe(
      map(r => r[0])  // Usamos map para transformar el resultado
    );
  }


  getOrdenCompra() {
    if (!this.idordencompra) {
      console.log('ID de orden de compra no proporcionado');
      return;
    }

    this.getEmpresa().subscribe(empresa => {
      this.empresa = empresa;
      console.log("Empresa:", this.empresa);

      this.data.GetFromId("orden_compra", this.idordencompra).subscribe(
        (res) => {
          this.ordencompra = res;
          console.log(this.ordencompra);
          this.detalles = this.ordencompra.detalles;
          console.log('Detalles', this.detalles);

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


  generatePDF() {
    const doc = new jsPDF();

    function setBold(doc) {
      doc.setFont(undefined, 'bold');
    }

    function setNormal(doc) {
      doc.setFont(undefined, 'normal');
    }

    if (this.empresa.logo) {
      doc.addImage(this.empresa.logo, 'PNG', 10, 5, 80, 16);
    }

    // Encabezado
    doc.setFontSize(12);
    setBold(doc);
    doc.text('ORDEN DE COMPRA', 157.5, 15);
    doc.setLineWidth(0.5); // Opcional: grosor de línea
    doc.line(95, 17, 200, 17); // Línea horizontal
    doc.setFontSize(7);

    let startLeftY = 30;
    //Parte izquierda
    doc.text('SEÑORES: ', 10, startLeftY);
    setNormal(doc);
    doc.text(this.ordencompra.proveedor, 45, startLeftY);
    startLeftY += 5

    setBold(doc);
    doc.text('LE SOLICITAMOS PROCEDER A EJECUTAR EL SIGUIENTE SERVICIO', 10, startLeftY);
    startLeftY += 5


    doc.text('LO SIGUIENTE: ', 10, startLeftY);
    setNormal(doc);
    // doc.text('XXXXXXXXXXXXXXXX', 45, startLeftY);
    startLeftY += 5

    setBold(doc);
    doc.text('REFERENCIA: ', 10, startLeftY);
    setNormal(doc);
    doc.text(this.ordencompra.referencia, 45, startLeftY);
    startLeftY += 5

    setBold(doc);
    doc.text('A: ', 10, startLeftY);
    setNormal(doc);
    doc.text(this.ordencompra.contacto, 45, startLeftY);
    startLeftY += 10

    setBold(doc);
    doc.text('DIRECCIÓN: ', 10, startLeftY);
    setNormal(doc);
    const address = this.ordencompra.proveedor_direccion? this.ordencompra.proveedor_direccion : '';
    const addressLines = doc.splitTextToSize(address, 40);
    doc.text(addressLines, 45, startLeftY);
    startLeftY += 15

    setBold(doc);
    doc.text('PROVEEDOR: ', 10, startLeftY);
    setNormal(doc);
    const proveedor = `${this.ordencompra.proveedor}\nTeléfono: ${this.ordencompra.proveedor_telefono? this.ordencompra.proveedor_telefono:''}\nEmail: ${this.ordencompra.proveedor_email? this.ordencompra.proveedor_email:''}`;
    const proveedorLines = doc.splitTextToSize(proveedor, 50);
    doc.text(proveedorLines, 45, startLeftY);
    startLeftY += proveedorLines.length * 3;

    setBold(doc);
    doc.text('RUC: ', 10, startLeftY);
    setNormal(doc);
    const rucproveedor = this.ordencompra.proveedor_ruc? this.ordencompra.proveedor_ruc : '';
    doc.text(rucproveedor, 45, startLeftY);
    startLeftY += 10

    //Parte derecha
    let startRightY = 30;
    let startRightX = 105;
    doc.text(`${this.ordencompra.serie} - ${this.ordencompra.numero}`, startRightX + 35, startRightY);
    startRightY += 10

    setBold(doc); 
    doc.text('FECHA: ', startRightX + 35, startRightY);
    setNormal(doc);
    
    const fecha = this.ordencompra.fecha? this.ordencompra.fecha : '';
    const datePipe = new DatePipe('es-ES'); // idioma español
    const fechaLarga = datePipe.transform(fecha, 'd \'de\' MMMM \'de\' y');
    
    doc.text(fechaLarga, startRightX + 50, startRightY);
    startRightY += 10

    setBold(doc);
    doc.text('FACTURAR A: ', startRightX, startRightY);
    setNormal(doc);
    const rsempresa = doc.splitTextToSize(this.empresa.razonsocial, 50);
    doc.text(rsempresa, startRightX + 35, startRightY);
    startRightY += 10;

    setBold(doc);
    doc.text('DIRECCIÓN: ', startRightX, startRightY);
    setNormal(doc);
    const direccionempresa = doc.splitTextToSize(`${this.empresa.direccion}\nTelefono: ${this.empresa.telefono? this.empresa.telefono:''}\nEmail: ${this.empresa.email? this.empresa.email:''}`, 60);
    doc.text(direccionempresa, startRightX + 35, startRightY);
    startRightY += 15

    setBold(doc);
    doc.text('MONEDA: ', startRightX, startRightY);
    setNormal(doc);
    doc.text(this.ordencompra.moneda, startRightX + 35, startRightY);
    startRightY += 5

    setBold(doc);
    doc.text('RUC: ', startRightX, startRightY);
    setNormal(doc);
    doc.text(this.empresa.ruc, startRightX + 35, startRightY);
    startRightY += 5

    // Columnas de la tabla
    const tableColumn = ['ITEM','NOMBRE', 'CANTIDAD','UNIDAD','P/U','DESCRIPCION', 'IMPORTE TOTAL'];
    const tableRows: any[] = [];



    // Obtener filas de una tabla HTML (ejemplo)
    const rows = document.querySelectorAll('#ordencompra tbody tr');
    //const footer = document.querySelectorAll('#ECfacturas tfoot tr');
    rows.forEach(row => {
      const cols = row.querySelectorAll('td');
      const data: any[] = [];
      cols.forEach(col => {
        const colSpan = parseInt(col.getAttribute('colspan') || '1');
        data.push({ content: col.innerText, colSpan: colSpan })
      });
      tableRows.push(data);
    });


    // Usar autoTable para generar la tabla
    (doc as any).autoTable({
      head: [tableColumn],
      body: tableRows,
      startY: startLeftY,
      //endY:80,
      margin: { horizontal: 10, top: 50, bottom: 100 },
      theme: 'grid',
      columnStyles: {
        2: { halign: 'center' },
        3: { halign: 'center' },
        4: { halign: 'right' },
        5: { halign: 'right' },
        6: { halign: 'right' }
        // Alinear la columna "Cantidad" (índice 3) a la derecha
      },
      headStyles: {
        halign: 'center',
        valign: 'middle',  // Centra solo el texto de los encabezados
        fontSize: 10,      // Tamaño de fuente para los encabezados
      },
      styles: {
        fontSize: 9,  // Controla el tamaño de fuente para todo el contenido de la tabla
        cellPadding: 1.5,  // Espaciado interno de las celdas
      }
    })

    // Subtotales
    let finalY = (doc as any).lastAutoTable.finalY || 30;
    

    // Condiciones
    finalY += 7.5;
    doc.setFont(undefined, 'bold');
    doc.text('CONDICIONES DE LA COMPRA', 10, finalY);
    doc.setFont(undefined, 'normal');
    finalY += 7.5;
    doc.text('TIEMPO DE ENTREGA DEL SERVICIO:', 10, finalY);
    doc.text((this.ordencompra.dias_entrega).toString(), 70, finalY);
    finalY += 7.5;
    doc.text('LUGAR DE ENTREGA:', 10, finalY);
    doc.text(this.ordencompra.lugar_entrega, 70, finalY);
    finalY += 7.5;
    doc.text('FORMA DE PAGO:', 10, finalY);
    doc.text(this.ordencompra.cond_pago, 70, finalY);
    finalY += 7.5;
    doc.setFontSize(8);
    doc.text('* LOS MONTOS INDICADOS INCLUYEN EL IMPUESTO GENERAL A LAS VENTAS.', 10, finalY);
    finalY += 50;

    doc.setFontSize(8);
    setBold(doc);
    doc.setLineWidth(0.5); // Opcional: grosor de línea
    doc.line(145, finalY-5, 187, finalY-5); // Línea horizontal
    setNormal(doc);
    doc.text('Firma autoriza la compra',150 , finalY);
    doc.text(this.ordencompra.solicitante.toUpperCase(), 165, finalY + 4, { align: 'center' });
    
    // doc.setFontSize(7);
    // Preview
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
