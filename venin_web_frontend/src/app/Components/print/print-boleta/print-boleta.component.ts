import { Component, ElementRef, OnInit, ViewChild } from '@angular/core';
import { Title } from '@angular/platform-browser';
import { ActivatedRoute, Router } from '@angular/router';
import jsPDF from 'jspdf';
import { PrintDetail } from 'src/app/Models/print/print-detail';
import { PrintHeader } from 'src/app/Models/print/print-header';
import { AuthService } from 'src/app/Service/auth.service';
import { DataService } from 'src/app/Service/data.service';
import html2canvas from 'html2canvas';
@Component({
  selector: 'app-print-boleta',
  templateUrl: './print-boleta.component.html',
  styleUrls: ['./print-boleta.component.css']
})
export class PrintBoletaComponent implements OnInit {
  qrData: string = 'Este es el contenido de mi código QR';
  constructor(private title: Title, private data: DataService, private auth: AuthService, private route: ActivatedRoute, private router: Router) { }
  facturaId: string = '0';
  public qr: string = 'empty'
  public cabecera: PrintHeader = new PrintHeader();
  public detalle: PrintDetail[] = [];
  public empresa: any;
  @ViewChild('pagina', null) public pagina: ElementRef;
  async ngOnInit() {
    // this.title.setTitle('Impresión de Boleta');
    // this.facturaId = this.route.snapshot.paramMap.get('facturaId');
    // console.log(this.facturaId);
    // this.getFactura();
    // this.getEmpresa()
  }
  printer() {
    const doc = new jsPDF();
    console.log(this.pagina.nativeElement);
    doc.text("Hello world!", 10, 10);
    doc.save("a4.pdf");
  }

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


  truncarNombre(nombre: string): string {
    return nombre ? nombre.substring(0, 3) : nombre;
  }

  getFactura(): Promise<void> {
    return new Promise((resolve, reject) => {
      this.data.Print(this.facturaId).then(
        (r) => {
          if (r.status == "success") {
            this.cabecera = r.cabezera;
            this.detalle = r.detalle;
            this.GenerarQR();
            resolve(); 
          } else {
            console.error("Error: ", r);
          }
        }).catch((e) => {
          console.log(e);
          reject(e);
        });
    });
  }

  GenerarQR() {
    this.qr = `${this.cabecera.fac_ruc} | 03 | ${this.cabecera.serie} | ${this.cabecera.numero} | ${this.cabecera.fac_igvt} | ${this.cabecera.fac_total} | ${this.cabecera.fac_fecha} | ${this.cabecera.fac_tipdoc} | ${this.cabecera.cli_ruc} `
    console.log("QR", this.qr);

  }

  public isbutton: Boolean = true;
  click: boolean = false;


  async generarTicket() {

    const cabecera = this.cabecera;
    const detalle = this.detalle;
    const altoBase = 185; 
    const altoLogo = this.empresa.logo ? 15 : 0;
    const altoSlogan = this.empresa.refran ? 15 : 0;
    const altoDetalle = (detalle && detalle.length) ? detalle.length * 10 : 0;
    const altoRUC = (cabecera.fac_nombrecom && cabecera.fac_direccion) ? (cabecera.fac_direccion.length / 46) * 8 : 0;
    const altoDireccion = cabecera.fac_direccion ? (cabecera.fac_direccion.length / 56) * 8 : 0;
    
    const altoRef = (cabecera.fac_referencia && cabecera.fac_referencia.length > 80) ? cabecera.fac_referencia.length / 5 : 0;
    const altoplaca = cabecera.fac_placa ? 10 : 0;
    const altoTotal = altoBase + altoLogo + altoDetalle + altoRef + altoplaca + altoDireccion + altoRUC + altoSlogan;

    const doc = new jsPDF({
      unit: "mm",
      format: [80, altoTotal],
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
    const nombreEmpresa = this.empresa.nombre || this.empresa.razon_social || cabecera.fac_nombrecom || '';
    if (nombreEmpresa) {
      doc.setFontSize(10);
      doc.setFont("helvetica", "bold");
      const nom_com = doc.splitTextToSize(nombreEmpresa, 60);
      doc.text(nom_com, 36, y, { align: "center" });
      y += nom_com.length * 4;
      doc.setFont("helvetica", "normal");
    }

    doc.setFontSize(10);
    doc.text(`RUC: ${cabecera.fac_ruc}`, 36, y, { align: "center" });
    y += 4;

    // 2. Dirección fiscal
    doc.setFontSize(7);
    
    if (this.empresa.direccion && this.empresa.direccion !== 'null') {
      const direccion_fis = doc.splitTextToSize(this.empresa.direccion, 60);
      doc.text(direccion_fis, 36, y, { align: "center" });
      y += direccion_fis.length * 3;
    }

   // 2.1 Celular y Email en líneas separadas
    let telefonosArray = [];

    if (this.empresa.telefono && this.empresa.telefono !== 'null') {
      telefonosArray.push(`Tel.: ${this.empresa.telefono}`);
    }

    if (this.empresa.celular && this.empresa.celular !== 'null') {
      telefonosArray.push(`Cel.: ${this.empresa.celular}`);
    }

    if (telefonosArray.length > 0) {
      const telefonoStr = doc.splitTextToSize(telefonosArray.join(' - '), 60);
      doc.text(telefonoStr, 36, y, { align: "center" });
      y += telefonoStr.length * 3;
    }

    if (this.empresa.email && this.empresa.email !== 'null') {
      const emailStr = doc.splitTextToSize(`Email: ${this.empresa.email}`, 60);
      doc.text(emailStr, 36, y, { align: "center" });
      y += emailStr.length * 3;
    }

    const direccion = doc.splitTextToSize(`Sucursal: ${cabecera.fac_direccion || ''}`, 60);    doc.text(direccion, 36, y, { align: "center" });
    y += direccion.length * 3;


    // 3. Corrección de campos "null" para Teléfono 
    if (cabecera.fac_telefono && cabecera.fac_telefono !== 'null') {
      const telefonoSucursañ = doc.splitTextToSize(`Tel. Sucursal: ${cabecera.fac_telefono}`, 60);
      doc.text(telefonoSucursañ, 36, y, { align: "center" });
      y += telefonoSucursañ.length * 3;
    }

    doc.setFontSize(7);

    // Corrección de campo "null" para observaciones
    if (this.empresa.observacion && this.empresa.observacion !== 'null') {
      const observa = doc.splitTextToSize(this.empresa.observacion, 60);
      doc.text(observa, 36, y, { align: "center" });
      y += observa.length * 3;
    }

    doc.setDrawColor(0); // Color negro
    doc.setLineWidth(0.5);
    doc.line(6, y, 66, y); // Coordenadas: (x1, y1, x2, y2)
    y += 5;

    doc.setFontSize(10);
    doc.text("BOLETA DE VENTA ELECTRÓNICA", 36, y, { align: "center" });
    y += 4;


    doc.setFontSize(10);
    doc.text(`${cabecera.serie} - ${cabecera.numero}`, 36, y, { align: "center" });
    y += 4;

    doc.setDrawColor(0);
    doc.setLineWidth(0.5);
    doc.line(6, y, 66, y);
    y += 5;

    // Vendedor
    doc.setFont("helvetica", "normal");
    doc.text(`Vendedor: ${cabecera.fac_personal}`, 6, y);
    y += 5;

    // Cliente 
    const cliente = doc.splitTextToSize(`Cliente: ${cabecera.cli_nombre}`, 60);
    doc.text(cliente, 6, y);
    y += cliente.length * 5;
    //y += 5;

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
      const referencia = doc.splitTextToSize(`Referencia: ${cabecera.fac_referencia || ''}`, 60);
      doc.text(referencia, 6, y);
      y += referencia.length * 4;
    }

    doc.text(`Condicion:`, 6, y); // Etiqueta a la izquierda
    doc.text(`${this.cabecera.fac_tipo_ope == 'CRE' ? 'CREDITO' : 'CONTADO'}`, 25, y);
    y += 5;

    doc.text(`Metodo de Pago:`, 6, y); // Etiqueta a la izquierda

    const metodopago = doc.splitTextToSize(`Metodo de Pago: ${this.cabecera.fac_metodo_pago || ''}`, 60);
    doc.text(metodopago, 6, y);
    y += metodopago.length * 4;

    doc.setDrawColor(0);
    doc.setLineWidth(0.5);
    doc.line(6, y, 66, y);
    y += 4;
    //Lista de detalles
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
        fontSize: 7,
        cellPadding: 1,
        fontStyle: "bold",
        fillColor: [255, 255, 255],
        textColor: [0, 0, 0],
        lineWidth: 0.20, // Grosor de las líneas
        lineColor: [0, 0, 0],
      },
      headStyles: {
        fillColor: [255, 255, 255],
        textColor: [0, 0, 0],
        //fontStyle: "bold",        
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

    doc.setDrawColor(0);
    doc.setLineWidth(0.5);
    doc.line(6, y, 66, y);
    y += 5;
    // Totales  
    const anchoTicket = 80; // Ancho total del ticket en mm
    const margenDerecho = 6; // Margen derecho en mm
    const posicionX = anchoTicket - margenDerecho; // Posición X alineada a la derecha


    // Importe Total
    doc.text(`Importe Total:`, 6, y);
    doc.text(`S/ ${parseFloat(cabecera.fac_total).toFixed(2)}`, posicionX - 8, y, { align: "right" });
    y += 4;

    doc.setDrawColor(0);
    doc.setLineWidth(0.5);
    doc.line(6, y, 66, y);
    y += 5;

    //total en letras
    doc.setFontSize(10);
    const total_str = doc.splitTextToSize(`SON ${cabecera.fac_total_str} SOLES`, 60);

    doc.text(total_str, 6, y);
    y += total_str.length * 4;
    doc.setFont("helvetica", "normal");

    //QR
    const qrCanvas = document.querySelector("#qrboleta canvas") as HTMLCanvasElement;
    const imgData = qrCanvas.toDataURL('image/png');
    doc.addImage(imgData, 'PNG', 20, y - 2, 30, 30);
    y += 30
    const msg = doc.splitTextToSize('Representacion impresa de la BOLETA ELECTRONICA puede ser consultada en www.nubefact.com/' + cabecera.fac_ruc, 60);
    doc.text(msg, 35, y, { align: "center" });
    y += msg.length * 4;

    doc.setDrawColor(0);
    doc.setLineWidth(0.5);
    doc.line(6, y, 66, y);
    y += 5;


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
    //Mostrar vista previa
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
