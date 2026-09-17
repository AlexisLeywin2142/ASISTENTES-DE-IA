import { Component, ElementRef, OnInit, ViewChild } from '@angular/core';
import { Title } from '@angular/platform-browser';
import { ActivatedRoute, Router } from '@angular/router';
import html2canvas from 'html2canvas';
import jsPDF from 'jspdf';
import { PrintDetail } from 'src/app/Models/print/print-detail';
import { PrintHeader } from 'src/app/Models/print/print-header';
import { AuthService } from 'src/app/Service/auth.service';
import { DataService } from 'src/app/Service/data.service';

@Component({
  selector: 'app-print-nota-credito',
  templateUrl: './print-nota-credito.component.html',
  styleUrls: ['./print-nota-credito.component.css']
})
export class PrintNotaCreditoComponent implements OnInit {

  constructor(private title: Title, private data: DataService, private auth: AuthService, private route: ActivatedRoute, private router: Router) { }
  facturaId: string = '0';
  public cabecera: PrintHeader = new PrintHeader();
  public detalle: PrintDetail[] = [];
  public empresa: any;
  public qr: string = 'empty'

  @ViewChild('pagina', null) public pagina: ElementRef;
  async ngOnInit() {
    // this.title.setTitle('Impresión de Factura');
    // this.facturaId = this.route.snapshot.paramMap.get('facturaId');
    // console.log(this.facturaId);
    // this.getEmpresa()
    // await this.getFactura();
  }
  printer() {
    const doc = new jsPDF();
    console.log(this.pagina.nativeElement);
    doc.text("Hello world!", 10, 10);
    doc.save("a4.pdf");
  }

  getFactura(): Promise<void> {
    return new Promise((resolve, reject) => {
      this.data.Print(this.facturaId).then(
        (r) => {
          if (r.status == "success") {
            this.cabecera = r.cabezera;
            this.detalle = r.detalle;
            this.GenerarQR();
            resolve(); // Resuelve cuando se completa
          } else {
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
  
  getEmpresa(): Promise<void> {
    return new Promise((resolve, reject) => {
      this.data.GetSimple(this.data.api.empresa).subscribe(
        (r) => {
          this.empresa = r[0];
          resolve(); // Resuelve la promesa cuando se completa
        },
        (error) => {
          console.log(error);
          reject(error);
        }
      );
    });
  }

GenerarQR() {
    this.qr = `${this.cabecera.fac_ruc} | 01 | ${this.cabecera.serie} | ${this.cabecera.numero} | ${this.cabecera.fac_igvt} | ${this.cabecera.fac_total} | ${this.cabecera.fac_fecha} | ${this.cabecera.fac_tipdoc} | ${this.cabecera.cli_ruc} `
    console.log("QR", this.qr);

  }

  truncarNombre(nombre: string): string {
    return nombre ? nombre.substring(0, 3) : nombre; // Trunca las tres primeras letras
  }

  
  generarTicket() {

    const cabecera = this.cabecera;
    const detalle = this.detalle;

    // Calcular el alto del documento basado en el contenido
    const altoBase = 230; // Alto fijo para encabezado y pie
    const altoLogo = this.empresa.logo ? 15 : 0;
    const altoDetalle = detalle.length * 10;
    const altoCuotas = cabecera.fac_cuotas.length ? cabecera.fac_cuotas.length * 9 : 0;
    const altoRef = cabecera.fac_referencia && cabecera.fac_referencia.length > 80 ? cabecera.fac_referencia.length / 5 : 0;
    const altoplaca = cabecera.fac_placa ? 10 : 0;
    const altoGuias = cabecera.fac_guias.length ? cabecera.fac_guias.length * 5 : 0;
    const altoRetencion = cabecera.fac_dtrc_total ? 5 : 0;
    const altoDetraccion = cabecera.retencion_porcien ? 5 : 0;
    const altoTotal = altoBase + altoLogo + altoDetalle + altoCuotas + altoGuias + altoRetencion + altoDetraccion + altoRef + altoplaca; // Sumar el contenido total

    // Crear un nuevo documento con alto dinámico
    const doc = new jsPDF({
      unit: "mm",
      format: [80, altoTotal], // Ajustar el alto dinámicamente
    });

    let y = 10; // Posición inicial en Y

    if (this.empresa.logo) {
      doc.addImage(this.empresa.logo, 'PNG', 10, y - 5, 50, 10);
      y += 10;
    }
    // Título principal
    // doc.setFontSize(12);
    // doc.setFont("helvetica", "bold");
    // const nom_com = doc.splitTextToSize(cabecera.fac_nombrecom, 46);

    // doc.text(nom_com, 36, y, { align: "center" });
    // y += nom_com.length * 5;

    doc.setFontSize(10);
    doc.text(`RUC: ${cabecera.fac_ruc}`, 36, y, { align: "center" });
    y += 4;

    // Dirección fiscal
    doc.setFontSize(7);

    const direccion_fis = doc.splitTextToSize(`${this.empresa.direccion} - Cel: ${this.empresa.telefono}`, 60);
    doc.text(direccion_fis, 36, y, { align: "center" });
    y += direccion_fis.length * 3;

    doc.setFontSize(7);

    const direccion = doc.splitTextToSize(`SUCURSAL: ${cabecera.fac_direccion}`, 60);
    doc.text(direccion, 36, y, { align: "center" });
    y += direccion.length * 3;

    doc.text(`${cabecera.fac_telefono} - ${cabecera.fac_fax ? cabecera.fac_fax: ''}`, 36, y, { align: "center" });
    y += 4;

    doc.setFontSize(7);

    const observa = doc.splitTextToSize(this.empresa.observacion, 60);

    doc.text(observa, 36, y, { align: "center" });
    y += observa.length * 3;

    doc.setDrawColor(0); // Color negro
    doc.setLineWidth(0.5); // Grosor de la línea
    doc.line(6, y, 66, y); // Coordenadas: (x1, y1, x2, y2)
    y += 5;
    // Nota de Pedido
    doc.setFontSize(10);
    doc.text("NOTA DE CRÉDITO", 36, y, { align: "center" });
    y += 4;

    // Serie y número
    doc.setFontSize(10);
    doc.text(`${cabecera.serie} - ${cabecera.numero}`, 36, y, { align: "center" });
    y += 4;

    doc.setDrawColor(0); // Color negro
    doc.setLineWidth(0.5); // Grosor de la línea
    doc.line(6, y, 66, y); // Coordenadas: (x1, y1, x2, y2)
    y += 5;

    // Vendedor
    doc.setFont("helvetica", "normal");
    doc.text(`Vendedor: ${cabecera.fac_personal}`, 6, y);
    y += 5;

    // Cliente y dirección
    const cliente = doc.splitTextToSize(`Cliente: ${cabecera.cli_nombre}`, 60);
    doc.text(cliente, 6, y);
    y += cliente.length * 5;
    //y += 5;
    const direccionCliente = doc.splitTextToSize(`Dirección: ${cabecera.cli_direccion}`, 60);
    doc.text(direccionCliente, 6, y);
    y += direccionCliente.length * 5;

    // DNI
    let tipodoc = '';
    switch (cabecera.fac_tipdoc) {
      case '1':
        tipodoc = 'DNI'
        break;
      case '6':
        tipodoc = 'RUC'
        break;
      case '4':
        tipodoc = 'CE'
        break;
      default:
        tipodoc = 'OTROS'
        break;
    }
    doc.text(`Tipo Doc: ${tipodoc}`, 6, y);
    y += 5;

    // DNI
    doc.text(`N° Doc: ${cabecera.cli_ruc}`, 6, y);
    y += 5;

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

    doc.setDrawColor(0); // Color negro
    doc.setLineWidth(0.5); // Grosor de la línea
    doc.line(6, y, 66, y); // Coordenadas: (x1, y1, x2, y2)
    y += 4;
    //const tableColumn = ['Fecha','Doc','Serie','N°','Razon Social','Estado','Mon','Total','Tarjeta','Efectivo'];
    const tableRows: any[] = [];

    // Obtener filas de una tabla HTML (ejemplo)
    const rows = document.querySelectorAll('#detallesfactu tbody tr');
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
        cellPadding: 1,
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

    // OP. Gravado
    doc.text(`OP. Gravado:`, 6, y); // Etiqueta a la izquierda
    doc.text(`S/ ${parseFloat(cabecera.fac_valorvta).toFixed(2)}`, posicionX - 8, y, { align: "right" }); // Valor alineado a la derecha
    y += 5;

    // OP. Exonerado
    doc.text(`OP. Exonerado:`, 6, y); // Etiqueta a la izquierda
    doc.text(`S/ ${parseFloat(cabecera.fac_exonerado).toFixed(2)}`, posicionX - 8, y, { align: "right" }); // Valor alineado a la derecha
    y += 5;

    // OP. Inafecto
    doc.text(`OP. Inafecto:`, 6, y); // Etiqueta a la izquierda
    doc.text(`S/ ${parseFloat(cabecera.fac_inafecto).toFixed(2)}`, posicionX - 8, y, { align: "right" }); // Valor alineado a la derecha
    y += 5;

    //IGV
    doc.text(`% IGV:`, 6, y);
    doc.text(`18.00`, posicionX - 8, y, { align: "right" });
    y += 5;

    // Valor IGV
    doc.text(`Valor IGV:`, 6, y);
    doc.text(`S/ ${parseFloat(cabecera.fac_igvt).toFixed(2)}`, posicionX - 8, y, { align: "right" });
    y += 5;

    // Importe Total
    doc.setFontSize(11);
    doc.setFont("helvetica", "bold");
    doc.text(`Importe Total:`, 6, y);
    doc.text(`S/ ${parseFloat(cabecera.fac_total).toFixed(2)}`, posicionX - 8, y, { align: "right" });
    doc.setFontSize(10);
    doc.setFont("helvetica", "normal");
    y += 4;


    doc.setDrawColor(0); // Color negro
    doc.setLineWidth(0.5); // Grosor de la línea
    doc.line(6, y, 66, y); // Coordenadas: (x1, y1, x2, y2)
    y += 5;

    //total en letras
    doc.setFontSize(10);
    const total_str = doc.splitTextToSize(`SON ${cabecera.fac_total_str} SOLES`, 60);

    doc.text(total_str, 6, y);
    y += total_str.length * 4;
    doc.setFont("helvetica", "normal");


    //QR
    const qrCanvas = document.querySelector("#qrfactura canvas") as HTMLCanvasElement;
    const imgData = qrCanvas.toDataURL('image/png');
    doc.addImage(imgData, 'PNG', 20, y - 2, 30, 30);
    y += 30
    const msg = doc.splitTextToSize('Representacion impresa de la FACTURA ELECTRONICA puede ser consultada en www.nubefact.com/' + cabecera.fac_ruc, 60);
    doc.text(msg, 35, y, { align: "center" });
    y += msg.length * 4;

    doc.setDrawColor(0); // Color negro
    doc.setLineWidth(0.5); // Grosor de la línea
    doc.line(6, y, 66, y); // Coordenadas: (x1, y1, x2, y2)
    y += 4;

    if (cabecera.fac_dtrc_total) {
      doc.text(`Detraccion ${cabecera.fac_dtrc_porcentaje}%:`, 6, y);
      doc.text(`S/ ${cabecera.fac_dtrc_total.toFixed(2)}`, posicionX - 8, y, { align: "right" });
      y += 4;
    }
    // Retencion
    if (cabecera.retencion_porcien) {
      doc.text(`Retencion ${cabecera.retencion_porcien == 1 ? '3' : '4'}%:`, 6, y);
      doc.text(`S/ ${cabecera.retencion_total.toFixed(2)}`, posicionX - 8, y, { align: "right" });
      y += 4;
    }

    if (cabecera.fac_guias.length > 0) {

      doc.setFontSize(9);
      doc.setFont("helvetica", "bold");
      doc.text('Guias de remision:', 6, y);
      y += 4;
      doc.text(`N° DE GUIAS: ${this.cabecera.fac_guias.length}`, 6, y);
      y += 4;
      doc.setFont("helvetica", "normal");

      const cuotasTexto = this.cabecera.fac_guias.map(guia =>
        `${guia.guia_serie == 'TTT1' ? 'REMITENTE' : 'TRANSPORTISTA'} ${guia.guia_serie} - ${guia.guia_numero}`
      );

      const cuotasLine = cuotasTexto.join(' | ');
      const lines = doc.splitTextToSize(cuotasLine, 55);

      lines.forEach(line => {
        doc.text(line, 6, y);
        y += 4;
      });
    }

    if (cabecera.fac_cuotas.length > 0) {

      doc.setFontSize(9);
      doc.setFont("helvetica", "bold");
      doc.text('CREDITO POR PAGAR:', 6, y);
      y += 4;
      doc.text(`NUMERO DE CUOTAS: ${this.cabecera.fac_cuotas.length}`, 6, y);
      y += 4;
      doc.setFont("helvetica", "normal");

      const cuotasTexto = this.cabecera.fac_cuotas.map(cuota =>
        `Cuota ${cuota.cuota_nrocuota}. Fecha Venc: ${cuota.cuota_fechapgo}. Monto: S/${cuota.cuota_total.toFixed(2)}\n`
      );

      const cuotasLine = cuotasTexto.join('');
      const lines = doc.splitTextToSize(cuotasLine, 55);

      lines.forEach(line => {
        doc.text(line, 6, y);
        y += 4;
      });
      y -= 4
    }

    if (cabecera.fac_dtrc_total || cabecera.retencion_porcien || cabecera.fac_cuotas.length > 0 || cabecera.fac_guias.length > 0) {
      doc.setDrawColor(0); // Color negro
      doc.setLineWidth(0.5); // Grosor de la línea
      doc.line(6, y, 66, y); // Coordenadas: (x1, y1, x2, y2)
      y += 4;
    }
    // Mensaje final
    if (this.empresa.refran) {
      doc.setFontSize(10);

      const slogan = doc.splitTextToSize(this.empresa.refran, 60);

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
