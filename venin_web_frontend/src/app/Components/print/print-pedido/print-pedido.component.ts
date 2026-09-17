import { Component, ElementRef, OnInit, ViewChild } from '@angular/core';
import { ActivatedRoute, Router } from '@angular/router';
import { Title } from '@angular/platform-browser';
import { jsPDF } from 'jspdf';
import 'jspdf-autotable';
import { AuthService } from 'src/app/Service/auth.service';
import { DataService } from 'src/app/Service/data.service';
import { PrintHeader } from 'src/app/Models/print/print-header';
import { PrintDetail } from 'src/app/Models/print/print-detail';
import html2canvas from 'html2canvas';
@Component({
  selector: 'app-print-pedido',
  templateUrl: './print-pedido.component.html',
  styleUrls: ['./print-pedido.component.css']
})
export class PrintPedidoComponent implements OnInit {


constructor(private title: Title, private data: DataService,  private auth: AuthService, private route: ActivatedRoute, private router: Router) { }
  facturaId: string = '0';
  public cabecera: PrintHeader = new PrintHeader();
  public detalle: PrintDetail[] = [];
  @ViewChild('pagina', null) public pagina: ElementRef;
  async ngOnInit() {
    // this.title.setTitle('Impresión de Pedido');
    // this.facturaId = this.route.snapshot.paramMap.get('facturaId');
    // console.log(this.facturaId);
    // await this.getFactura();
  }
  printer() {
    const doc = new jsPDF();
    console.log(this.pagina.nativeElement);
    doc.text("Hello world!", 10, 10);
    doc.save("a4.pdf");
  }

  // getEmpresa(): Promise<void> {
  //   return new Promise((resolve, reject) => {
  //     this.data.GetSimple(this.data.api.empresa).subscribe(
  //       (r) => {
  //         this.empresa = r[0];
  //         resolve(); // Resuelve la promesa cuando se completa
  //       },
  //       (error) => {
  //         console.log(error);
  //         reject(error);
  //       }
  //     );
  //   });
  // }

  getFactura(): Promise<void> {
    return new Promise((resolve, reject) => {
      this.data.Print(this.facturaId).then(
        (r) => {
          if (r.status == "success") {
            this.cabecera = r.cabezera;
            this.detalle = r.detalle;
            resolve(); // Resuelve cuando se completa
          }else{
            console.error("Error: ", r);
          }
        }).catch((e) => {
          console.log(e);
          reject(e);
        });
    });
  }
  public isbutton: Boolean = true;
  click: boolean = false;

  truncarNombre(nombre: string): string {
    return nombre ? nombre.substring(0, 3) : nombre; // Trunca las tres primeras letras
  }
  

  generarTicket() {
    
    const cabecera = this.cabecera;
    const detalle = this.detalle;
  
    // Calcular el alto del documento basado en el contenido
    const altoBase = 115; // Alto fijo para encabezado y pie
    const altoRUC = cabecera.fac_nombrecom ? (cabecera.fac_direccion.length / 46) * 8 : 0;
    const altoDireccion = cabecera.fac_direccion ? (cabecera.fac_direccion.length / 56) * 8 : 0;
    const altoDetalle = (detalle && detalle.length) ? detalle.length * 10 : 0;
    const altoplaca = cabecera.fac_placa ?10:0;
    const altoTotal = altoBase +altoDireccion + altoRUC + altoDetalle + altoplaca; // Sumar el contenido total
  
    // Crear un nuevo documento con alto dinámico
    const doc = new jsPDF({
      unit: "mm",
      format: [80, altoTotal], // Ajustar el alto dinámicamente
    });
  
    let y = 10; // Posición inicial en Y
  
    // Título principal
    doc.setFontSize(12);
    doc.setFont("helvetica", "bold");
    const nom_com = doc.splitTextToSize(cabecera.fac_nombrecom, 46); // Ajusta 60 al ancho disponible

    doc.text(nom_com, 36, y, { align: "center" });
    y += nom_com.length * 5;
  
    // Dirección
    doc.setFontSize(10);
    const direccion = doc.splitTextToSize(cabecera.fac_direccion, 56); // Ajusta 60 al ancho disponible
    doc.text(direccion, 36, y, { align: "center" });
    y += direccion.length * 4.2;

    doc.setDrawColor(0); // Color negro
    doc.setLineWidth(0.5); // Grosor de la línea
    doc.line(6, y, 66, y); // Coordenadas: (x1, y1, x2, y2)
    y += 5;
    // Nota de Pedido
    doc.setFontSize(10);
    doc.text("NOTA DE PEDIDO", 36, y, { align: "center" });
    y += 4;
  
    // Serie y número
    doc.setFontSize(10);
    doc.text(`${cabecera.serie} - ${cabecera.numero}`, 36, y, { align: "center" });
    y += 5;

    doc.setDrawColor(0); // Color negro
    doc.setLineWidth(0.5); // Grosor de la línea
    doc.line(6, y, 66, y); // Coordenadas: (x1, y1, x2, y2)
    y += 5;
  
    // Vendedor
    doc.setFont("helvetica", "normal");
    doc.text(`Vendedor: ${cabecera.fac_personal}`, 6, y);
    y += 5;
  
    // Cliente y dirección
    const cliente = doc.splitTextToSize(`Cliente: ${cabecera.cli_nombre}`, 66);
    doc.text(cliente, 6, y);
    y += cliente.length * 5;
    //y += 5;
    const direccionCliente = doc.splitTextToSize(`Dirección: ${cabecera.cli_direccion}`, 60);
    doc.text(direccionCliente, 6, y);
    y += direccionCliente.length * 5;
  
    // DNI
    doc.text(`N° DNI: ${cabecera.cli_ruc}`, 6, y);
    y += 5;

    //placa
    if (cabecera.fac_placa) {
      doc.text(`Placa: ${cabecera.fac_placa}`, 6, y);
      y += 5;
    }
  
    // Fecha de emisión
    doc.text(`Fecha de emisión: ${cabecera.fac_fecha}`, 6, y);
    y += 5;
    if (cabecera.fac_referencia) {
      const referencia = doc.splitTextToSize(`Referencia: ${cabecera.fac_referencia}`, 60);
      doc.text(referencia, 6, y);
      y += referencia.length * 4;
    }

    doc.text(`Condicion:`, 6, y); // Etiqueta a la izquierda
    doc.text(`${this.cabecera.fac_tipo_ope == 'CRE' ? 'CREDITO' : 'CONTADO'}`, 25, y);
    y += 5;

    doc.text(`Metodo de Pago:`, 6, y); // Etiqueta a la izquierda

    const metodopago = doc.splitTextToSize(`Metodo de Pago: ${this.cabecera.fac_metodo_pago}`, 60);
    doc.text(metodopago, 6, y);
    y += metodopago.length * 4;

    doc.setDrawColor(0); // Color negro
    doc.setLineWidth(0.5); // Grosor de la línea
    doc.line(6, y, 66, y); // Coordenadas: (x1, y1, x2, y2)
    y += 5;
    //const tableColumn = ['Fecha','Doc','Serie','N°','Razon Social','Estado','Mon','Total','Tarjeta','Efectivo'];
    const tableRows: any[] = [];

    // Obtener filas de una tabla HTML (ejemplo)
    const rows = document.querySelectorAll('#detalles tbody tr');
    rows.forEach(row => {
      const cols = row.querySelectorAll('td');
      const data: any[] = [];
      cols.forEach(col => data.push(col.innerText));
      tableRows.push(data);
    });
    // Tabla de detalle
    (doc as any).autoTable({
      startY: y,
      head: [["CAN", "UNI", "DESCRIPCIÓN", "P.U.", "TOTAL"]],
      body: tableRows,
      styles: { 
        fontSize: 8,
        cellPadding: 1 ,
        fontStyle: "bold",
        fillColor: [255, 255, 255],
        textColor: [0, 0, 0], 
        lineWidth: 0.20, // Grosor de las líneas
        lineColor: [0, 0, 0],     
      },
      headStyles: {
        fillColor: [255, 255, 255], // Color blanco en formato RGB
        textColor: [0, 0, 0],       // Texto negro
        //fontStyle: "bold",          // Negrita opcional
      },
      columnStyles: {
        3: { halign: 'right' },
        4: { halign: 'right' }
          // Alinear la columna "Cantidad" (índice 3) a la derecha
      },
      theme: "grid",
      margin: { left: 6, right: 6 },
      tableWidth: 60,
    });
  
    // Actualizar posición Y después de la tabla
    y = (doc as any).lastAutoTable.finalY + 2;
  
    doc.setDrawColor(0); // Color negro
    doc.setLineWidth(0.5); // Grosor de la línea
    doc.line(6, y, 66, y); // Coordenadas: (x1, y1, x2, y2)
    y += 5;
    // Totales  
    const anchoTicket = 80; // Ancho total del ticket en mm
    const margenDerecho = 6; // Margen derecho en mm
    const posicionX = anchoTicket - margenDerecho; // Posición X alineada a la derecha

    // Importe Total
    doc.text(`Importe Total:`, 6, y);
    doc.text(`S/ ${parseFloat(cabecera.fac_total).toFixed(2)}`, posicionX-8, y, { align: "right" });
    y += 5;
    
    
    doc.setDrawColor(0); // Color negro
    doc.setLineWidth(0.5); // Grosor de la línea
    doc.line(6, y, 66, y); // Coordenadas: (x1, y1, x2, y2)
    y += 5;
    // Mensaje final
    if (cabecera.fac_refran) {
      doc.setFontSize(10);

      const slogan = doc.splitTextToSize(cabecera.fac_refran, 60);

      doc.text(slogan, 36, y, { align: "center" });

    } else {

      doc.setFontSize(10);
      doc.text("GRACIAS POR SU PREFERENCIA", 36, y, { align: "center" });
    }
  
    // Descargar el PDF
    //doc.save("ticket.pdf");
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

  //print del sistem
  // print() {
  //   window.print();  // Llama al diálogo de impresión del navegador
  // }

  mouseenter() {
    if (!this.click) {
      this.isbutton = true;
    } else {
      this.isbutton = false;
    }
  }

  back() {
    window.history.back();
  }

}
