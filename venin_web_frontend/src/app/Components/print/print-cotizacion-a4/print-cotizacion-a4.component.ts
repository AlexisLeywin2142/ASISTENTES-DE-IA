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
  selector: 'app-print-cotizacion-a4',
  templateUrl: './print-cotizacion-a4.component.html',
  styleUrls: ['./print-cotizacion-a4.component.css']
})
export class PrintCotizacionA4Component implements OnInit {

  
  constructor(private title: Title, private data: DataService, private auth: AuthService, private route: ActivatedRoute, private router: Router) { }
  cotizacionID: string = '0';
  public cabecera: any = {}
  public detalle: any[] = [];
  public empresa: any;
  public qr: string = ''
  @ViewChild('pagina', null) public pagina: ElementRef;
  async ngOnInit() {

    // this.getEmpresa()
    // await this.getBoleta();
  }
  printer() {
    const doc = new jsPDF();
    console.log(this.pagina.nativeElement);
    doc.text("Hello world!", 10, 10);
    doc.save("a4.pdf");
  }

  async getCotizacion() {
    await this.data.AsyncGetFromId(this.data.api.cotizacion,this.cotizacionID).then(r => {
      console.log("Data obtenida: ", r);
      if (r != null) {
        this.cabecera = r;
        console.log(this.cabecera);

        //this.cabecera.fac_direccion = this.cabecera.fac_direccion.replace('\r\n', '<br>');
        this.detalle = r.detalles;
        console.log(this.detalle);
        // this.GenerarQR()
      }
    }).catch(e => { console.log(e) });
  }
  public isbutton: Boolean = true;
  click: boolean = false;

  truncarNombre(nombre: string): string {
    return nombre ? nombre.substring(0, 3) : nombre; // Trunca las tres primeras letras
  }

  GenerarQR() {
    this.qr = `${this.cabecera.fac_ruc} | 01 | ${this.cabecera.serie} | ${this.cabecera.numero} | ${this.cabecera.fac_igvt} | ${this.cabecera.fac_total} | ${this.cabecera.fac_fecha} | ${this.cabecera.fac_tipdoc} | ${this.cabecera.cli_ruc} `
    console.log("QR", this.qr);

  }


  printerCotizacion() {
    const doc = new jsPDF();
    const titulo = { text: 'ESTADO DE CUENTA', x: 80, y: 25 };


    // Función para agregar encabezado en cada página
    const addHeader = () => {
      doc.setFontSize(14);



      // Establecer el tamaño de la fuente


      // Insertar el texto dentro del recuadro



      const razonsocial = doc.splitTextToSize(this.cabecera.fac_empresa, 200);
      const direccion = doc.splitTextToSize(
        `${this.empresa.direccion} - ${this.empresa.telefono ? this.empresa.telefono : '-'} Email: ${this.empresa.email ? this.empresa.email : ''}`, 200);
      doc.setFontSize(9);
      doc.setFont("helvetica", "bold");
      doc.text(razonsocial, 10, 25);
      doc.setFont("helvetica", "normal");

      doc.text(direccion, 10, 32);
      //doc.text(`Telf: ${this.cabecera.fac_telefono?this.cabecera.fac_telefono:'-'}`, 10, 35);
      //doc.text(`Email: ${this.cabecera.fac_email?this.cabecera.fac_email:''}`, 50, 35); 


      if (this.empresa.logo) {
        doc.addImage(this.empresa.logo, 'PNG', 10, 8, 50, 10);  // Añade tu imagen
      }  // Añade tu imagen
      doc.setFontSize(10);
      doc.setLineWidth(0.5);
      doc.setFontSize(9);
      //cuadro datos facura
      doc.setLineWidth(0.5);
      const deudax = 140; // posición X inicial
      const deuday = 10;
      doc.roundedRect(deudax, deuday, 60, 25, 3, 3, 'S'); // dibujar el rectángulo con ancho y alto
      doc.setFontSize(12);
      doc.text(`RUC ${this.empresa.ruc}`, deudax + 13, deuday + 6);  // Ajustar el posicionamiento del texto
      doc.text(`BOLETA`, deudax + 23, deuday + 11);
      doc.text(`ELECTRONICA`, deudax + 15, deuday + 16);
      doc.text(`${this.cabecera.serie} - ${this.cabecera.numero} `, deudax + 22, deuday + 21);
      //cuadro cliente
      doc.setLineWidth(0.5);
      const clientex = 10; // posición X inicial
      const clientey = 40;
      doc.roundedRect(clientex, clientey, 125, 31, 3, 3, 'S'); // dibujar el rectángulo con ancho y alto
      doc.setFontSize(8);
      doc.setFont("helvetica", "bold");
      //
      doc.text('RUC', clientex + 5, clientey + 4);
      doc.text('DENOMINACION', clientex + 5, clientey + 10);
      doc.text('DIRECCION', clientex + 5, clientey + 19);
      doc.text('ORDEN DE COMPRA', clientex + 5, clientey + 28);
      // if (this.cabecera.fac_placa) {
      //   doc.text('PLACA', clientex + 75, clientey + 28);
      // }
      //info
      doc.setFont("helvetica", "normal");
      doc.text(this.cabecera.cliente.documento, clientex + 42, clientey + 4);
      doc.text(doc.splitTextToSize(this.cabecera.apellidos, 80), clientex + 42, clientey + 10);
      doc.text(doc.splitTextToSize(this.cabecera.direccion, 80), clientex + 42, clientey + 19);
      doc.text(this.cabecera.fac_ordcompra ? this.cabecera.fac_ordcompra : '', clientex + 42, clientey + 28);
      // if (this.cabecera.fac_placa) {
      //   doc.text(this.cabecera.fac_placa, clientex + 90, clientey + 28);
      // }
      //cuadro infodoc
      doc.setLineWidth(0.5);
      const docx = 140; // posición X inicial
      const docy = 40;
      doc.roundedRect(docx, docy, 60, 30, 3, 3, 'S'); // dibujar el rectángulo con ancho y alto
      doc.setFontSize(9);
      doc.setFont("helvetica", "bold");
      doc.text('FECHA ENMISION', docx + 5, docy + 5);
      doc.text('FECHA VENC.', docx + 5, docy + 10);
      doc.text('MONEDA', docx + 5, docy + 15);
      doc.text('TIPO DE CAMBIO', docx + 5, docy + 20);
      doc.text('TIPO OPERACION', docx + 5, docy + 25);
      //INFO 
      doc.setFont("helvetica", "normal");
      doc.text(this.cabecera.fecha ? this.cabecera.fecha : '', docx + 35, docy + 5);
      doc.text(this.cabecera.fvcto ? this.cabecera.fvcto : '', docx + 35, docy + 10);
      doc.text(this.cabecera.moneda, docx + 35, docy + 15);
      doc.text(`${this.cabecera.tcambio ? this.cabecera.tcambio : ''}`, docx + 35, docy + 20);
      doc.text(`${this.cabecera.tipo_ope == 'CRE' ? 'CREDITO' : 'CONTADO'}`, docx + 35, docy + 25);

    };



    // Columnas de la tabla
    const tableColumn = ['COD', 'DESCRIPCION', 'CANTIDAD', 'UM', 'V/U', 'P/U', 'IMPORTE'];
    const tableRows: any[] = [];



    // Obtener filas de una tabla HTML (ejemplo)
    const rows = document.querySelectorAll('#cotizacionA4 tbody tr');
    //const footer = document.querySelectorAll('#ECfacturas tfoot tr');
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
      startY: 75,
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
        halign: 'center',  // Centra solo el texto de los encabezados
        fontSize: 10,      // Tamaño de fuente para los encabezados
      },
      styles: {
        fontSize: 9,  // Controla el tamaño de fuente para todo el contenido de la tabla
        cellPadding: 1,  // Espaciado interno de las celdas
      },
      didDrawPage: (data: any) => {
        console.log(data.totalPages);

        addHeader();


      },
      didDrawCell: (data: any) => {
        if (data.row.index === tableRows.length - 1 && data.column.index === tableColumn.length - 1) {
          // Última celda de la tabla
          let finalY = data.cursor.y + 5; // Ajusta un margen de 10 después de la tabla
          doc.text(`SON: ${this.cabecera.fac_total_str} SOLES`, 10, finalY + 5);
          finalY = finalY + 5;
          if (this.cabecera.fac_referencia != '' && this.cabecera.fac_referencia != null) {
            doc.text(`REFERENCIA: ${this.cabecera.fac_referencia}`, 10, finalY + 5);
            finalY = finalY + 5;
          }

          const metodopago = doc.splitTextToSize(`Metodo de Pago: ${this.cabecera.fac_metodo_pago}`, 120);
          doc.text(metodopago, 10, finalY+5);
          finalY += metodopago.length * 5;
          //CREDITO POR PAGAR y otros detalles antes de los cuadros
          // if (this.cabecera.retencion_porcien) {
          //   let x = 10;
          //   let y = finalY + 5; // Usamos la nueva posición
          //   doc.setFontSize(9);
          //   doc.setFont("helvetica", "bold");
          //   doc.text(`OPERACION SUJETA A RETENCION DEL ${this.cabecera.retencion_porcien == 1 ? '3' : '4'}%: S/${(this.cabecera.retencion_total).toFixed(2)}`, x, y);
          //   doc.setFont("helvetica", "normal");
          //   finalY = finalY + 5; // Actualizamos finalY
          // }

          // if (this.cabecera.fac_dtrc_porcentaje) {
          //   let x = 10;
          //   let y = finalY + 5;
          //   doc.setFontSize(9);
          //   doc.setFont("helvetica", "bold");
          //   doc.text(`OPERACION SUJETA A DETRACCION DEL:${this.cabecera.fac_dtrc_porcentaje}%: S/${(this.cabecera.fac_dtrc_total).toFixed(2)}`, x, y);
          //   doc.setFont("helvetica", "normal");
          //   finalY = finalY + 5; // Actualizamos finalY
          // }
          // if (this.cabecera.fac_cuotas.length > 0) {
          //   let x = 10;
          //   let y = finalY + 5; // Usamos finalY como referencia para colocar este bloque de texto
          //   doc.setFontSize(9);
          //   doc.setFont("helvetica", "bold");
          //   doc.text('CREDITO POR PAGAR:', x, y);
          //   doc.text(`NUMERO DE CUOTAS: ${this.cabecera.fac_cuotas.length}`, x + 42, y);
          //   y = y + 5
          //   doc.setFont("helvetica", "normal");

          //   const cuotasTexto = this.cabecera.fac_cuotas.map(cuota =>
          //     `Cuota ${cuota.cuota_nrocuota}. Fecha vencimiento: ${cuota.cuota_fechapgo}. Monto Pendiente: S/${cuota.cuota_total.toFixed(2)}`
          //   );

          //   const cuotasLine = cuotasTexto.join(' | ');
          //   const lines = doc.splitTextToSize(cuotasLine, 150);

          //   lines.forEach(line => {
          //     doc.text(line, x + 42, y);
          //     y += 6;
          //   });

          //   finalY = y; // Actualizamos finalY después de este bloque de texto
          // }
          // if (this.cabecera.fac_guias.length > 0) {
          //   let x = 10;
          //   let y = finalY + 5; // Usamos finalY como referencia para colocar este bloque de texto
          //   doc.setFontSize(9);
          //   doc.setFont("helvetica", "bold");
          //   doc.text('GUIA DE REMISION:', x, y);
          //   doc.setFont("helvetica", "normal");

          //   const cuotasTexto = this.cabecera.fac_guias.map(guia =>
          //     `${guia.guia_serie == 'TTT1' ? 'REMITENTE' : 'TRANSPORTISTA'} ${guia.guia_serie} - ${guia.guia_numero}`
          //   );

          //   const cuotasLine = cuotasTexto.join(' | ');
          //   const lines = doc.splitTextToSize(cuotasLine, 150);

          //   lines.forEach(line => {
          //     doc.text(line, x + 42, y);
          //     y += 6;
          //   });
          //   doc.setFont("helvetica", "bold");
          //   doc.text('CUENTAS BANCARIAS:', x, y);
          //   doc.text(this.empresa.banco + ':' + this.empresa.cuenta, x + 40, y);
          //   doc.text('CCI:' + this.empresa.cci, x + 40, y + 5);
          //   doc.setFont("helvetica", "normal");

          //   finalY = finalY + 10; // Actualizamos finalY después de este bloque de texto
          // }



          // Cuadro de información de facturación
          const facturacionx = 20;
          const facturaciony = finalY + 10; // Dejamos un margen de 10 después del texto
          doc.setLineWidth(0.5);
          doc.roundedRect(facturacionx, facturaciony, 110, 25, 3, 3, 'S');
          doc.setFontSize(9);
          const txtfact = `Representación impresa de la FACTURA ELECTRÓNICA. Autorizado mediante Resolución de Intendencia No.034-005-0005315. Consultar su comprobante en: https://www.nubefact.com/${this.empresa.ruc}`;
          doc.text(doc.splitTextToSize(txtfact, 80), facturacionx + 5, facturaciony + 6);

          // Cuadro de QR
          // const qrx = 135;
          // const qry = facturaciony; // Colocamos el QR a la misma altura del cuadro de facturación
          // //doc.roundedRect(qrx, qry, 35, 35, 3, 3, 'S');
          // const qrCanvas = document.querySelector("#qrboleta canvas") as HTMLCanvasElement;
          // const imgData = qrCanvas.toDataURL('image/png');
          
          const slogan = this.empresa.refran; // Obtén el slogan de la base de datos
          let sloganx = 80;
          const formattedSlogan = slogan.split('.').map(line => line.trim()); // Separa las líneas por el punto y elimina espacios

          // let startY = qry + 45; // Ajusta la posición Y inicial

          // Dibuja cada línea por separado
          // formattedSlogan.forEach(line => {
          //   doc.text(line, sloganx, startY);
          //   sloganx += 9;
          //   startY += 5; // Incrementa la posición Y para el siguiente salto de línea
          // });

        }
      },
      didParseCell: (data: any) => {
        const rowIndex = data.row.index;
        const lastDataRowIndex = tableRows.length - 1;

        // Si estamos en una de las últimas filas de resumen (Gravada, Exonerado, etc.)
        if (rowIndex >= lastDataRowIndex - 4) {  // Ajusta el número de filas si cambian
          if (data.column.index < 4) {  // Deja vacías las primeras 4 columnas
            data.cell.styles.lineWidth = 0;
          }
        }
      },
      didDrawHeader: (data: any) => {

        doc.setFontSize(12);
        doc.text('COD', data.settings.margin.left + 60, data.cursor.y);
        doc.text('DESCRIPCION', data.settings.margin.left + 120, data.cursor.y);
        doc.text('CANTIDAD', data.settings.margin.left + 200, data.cursor.y);
        doc.text('UM', data.settings.margin.left + 260, data.cursor.y);
        doc.text('V/U', data.settings.margin.left + 320, data.cursor.y);
        doc.text('P/U', data.settings.margin.left + 380, data.cursor.y);
        doc.text('IMPORTE', data.settings.margin.left + 440, data.cursor.y);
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

  getEmpresa() {
    this.data.GetSimple(this.data.api.empresa).subscribe(r => {
      console.log("Empresa:", r);
      this.empresa = r[0];
    }), (error) => {
      console.log(error);

    };
  }

  printerBoletaA5() {
    const doc = new jsPDF({
      orientation: 'portrait', // Orientación: 'portrait' (vertical) o 'landscape' (horizontal)
      unit: 'mm',              // Unidad de medida: 'mm', 'cm', 'in', 'pt'
      format: [148, 210],      // Dimensiones personalizadas para A5: 148 mm × 210 mm
    });
    const titulo = { text: 'ESTADO DE CUENTA', x: 40, y: 25 };


    // Función para agregar encabezado en cada página
    const addHeader = () => {
      doc.setFontSize(14);

      const razonsocial = doc.splitTextToSize(this.cabecera.fac_empresa, 105);
      const direccion = doc.splitTextToSize(
        `${this.cabecera.fac_direccion} - Telf: ${this.cabecera.fac_telefono ? this.cabecera.fac_telefono : '-'} Email: ${this.cabecera.fac_email ? this.cabecera.fac_email : ''}`, 100);
      doc.setFontSize(9);
      doc.setFont("helvetica", "bold");
      doc.text(razonsocial, 10, 25);
      doc.setFont("helvetica", "normal");

      doc.text(direccion, 10, 32);


      doc.addImage(this.empresa.logo, 'PNG', 10, 8, 25, 9);  // Añade tu imagen
      doc.setFontSize(10);
      doc.setLineWidth(0.5);
      doc.setFontSize(9);
      //cuadro datos facura
      doc.setLineWidth(0.5);
      const deudax = 100; // posición X inicial
      const deuday = 10;
      doc.roundedRect(deudax, deuday, 35, 25, 3, 3, 'S'); // dibujar el rectángulo con ancho y alto
      doc.setFontSize(10);
      //doc.text(`RUC ${this.cabecera.fac_ruc}`, deudax + 13, deuday + 6);  // Ajustar el posicionamiento del texto
      doc.text(`BOLETA`, deudax + 10, deuday + 8);
      doc.text(`ELECTRÓNICA`, deudax + 4, deuday + 12);
      doc.text(`${this.cabecera.serie} - ${this.cabecera.numero} `, deudax + 10, deuday + 16);
      //cuadro cliente
      doc.setLineWidth(0.5);
      const clientex = 10; // posición X inicial
      const clientey = 40;
      doc.roundedRect(clientex, clientey, 85, 30, 3, 3, 'S'); // dibujar el rectángulo con ancho y alto
      doc.setFontSize(7);
      doc.setFont("helvetica", "bold");
      //
      doc.text('DOC', clientex + 3, clientey + 5);
      doc.text('DENOMINACION', clientex + 3, clientey + 10);
      doc.text('DIRECCION', clientex + 3, clientey + 16);
      doc.text('ORDEN DE COMPRA', clientex + 3, clientey + 25);
      if (this.cabecera.fac_placa) {
        doc.text('PLACA', clientex + 45, clientey + 25);
      }

      //info
      doc.setFont("helvetica", "normal");
      doc.text(this.cabecera.cli_ruc, clientex + 32, clientey + 4);
      doc.text(doc.splitTextToSize(this.cabecera.cli_nombre, 40), clientex + 32, clientey + 10);
      doc.text(doc.splitTextToSize(this.cabecera.cli_direccion, 40), clientex + 32, clientey + 16);
      doc.text(this.cabecera.fac_ordcompra ? this.cabecera.fac_ordcompra : '', clientex + 32, clientey + 25);
      if (this.cabecera.fac_placa) {
        doc.text(this.cabecera.fac_placa, clientex + 60, clientey + 25);

      }
      //cuadro infodoc
      doc.setLineWidth(0.5);
      const docx = 100; // posición X inicial
      const docy = 40;
      doc.roundedRect(docx, docy, 38, 30, 3, 3, 'S'); // dibujar el rectángulo con ancho y alto
      doc.setFontSize(6);
      doc.setFont("helvetica", "bold");
      doc.text('FECHA ENMISION', docx + 3, docy + 5);
      doc.text('FECHA VENC.', docx + 3, docy + 10);
      doc.text('MONEDA', docx + 3, docy + 15);
      doc.text('TIPO DE CAMBIO', docx + 3, docy + 20);
      doc.text('TIPO OPERACION', docx + 3, docy + 25);
      //INFO 
      doc.setFont("helvetica", "normal");
      doc.text(this.cabecera.fac_fecha ? this.cabecera.fac_fecha : '', docx + 25, docy + 5);
      doc.text(this.cabecera.fac_fvcto ? this.cabecera.fac_fvcto : '', docx + 25, docy + 10);
      doc.text(this.cabecera.fac_mon, docx + 25, docy + 15);
      doc.text(`${this.cabecera.fac_tcambio ? this.cabecera.fac_tcambio : ''}`, docx + 25, docy + 20);
      doc.text(`${this.cabecera.fac_tipo_ope == 'CRE' ? 'CREDITO' : 'CONTADO'}`, docx + 25, docy + 25);

    };



    // Columnas de la tabla
    const tableColumn = ['COD', 'DESCRIPCION', 'CANTIDAD', 'UM', 'V/U', 'P/U', 'IMPORTE'];
    const tableRows: any[] = [];



    // Obtener filas de una tabla HTML (ejemplo)
    const rows = document.querySelectorAll('#boletaA4 tbody tr');
    //const footer = document.querySelectorAll('#ECfacturas tfoot tr');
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
      startY: 75,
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
        halign: 'center',  // Centra solo el texto de los encabezados
        fontSize: 8,      // Tamaño de fuente para los encabezados
      },
      styles: {
        fontSize: 7,  // Controla el tamaño de fuente para todo el contenido de la tabla
        cellPadding: 1,  // Espaciado interno de las celdas
      },
      didDrawPage: (data: any) => {
        console.log(data.totalPages);

        addHeader();


      },
      didDrawCell: (data: any) => {
        if (data.row.index === tableRows.length - 1 && data.column.index === tableColumn.length - 1) {
          // Última celda de la tabla
          let finalY = data.cursor.y + 5; // Ajusta un margen de 10 después de la tabla
          const monedaTexto = this.cabecera.fac_mon === 'PEN' ? 'SOLES' : 'DÓLARES';
          doc.text(`SON: ${this.cabecera.fac_total_str} ${monedaTexto}`, 10, finalY + 5);
          finalY = finalY + 5;
          if (this.cabecera.fac_referencia != '' && this.cabecera.fac_referencia != null) {
            const referenciaRaw = this.cabecera.fac_referencia || '';

            // Paso 1: Dividir por saltos de línea explícitos (\n)
            const lineasOriginales = referenciaRaw.split(/\r?\n/);

            // Paso 2: Aplicar splitTextToSize a cada línea individual
            let referenciaFinal = [`REFERENCIA:`];
            lineasOriginales.forEach(linea => {
              const lineasDivididas = doc.splitTextToSize(linea, 180); // ajusta ancho visual según tu layout
              referenciaFinal.push(...lineasDivididas);
            });

            // Paso 3: Mostrar todas las líneas como bloque
            doc.text(referenciaFinal, 10, finalY + 5);

            // Paso 4: Ajustar finalY según la cantidad de líneas
            finalY += 5 + (referenciaFinal.length - 1) * 5;
          }
          //CREDITO POR PAGAR y otros detalles antes de los cuadros
          // if (this.cabecera.retencion_porcien) {
          //   let x = 10;
          //   let y = finalY + 5; // Usamos la nueva posición
          //   doc.setFontSize(9);
          //   doc.setFont("helvetica", "bold");
          //   doc.text(`OPERACION SUJETA A RETENCION DEL ${this.cabecera.retencion_porcien == 1 ? '3' : '4'}%: S/${(this.cabecera.retencion_total).toFixed(2)}`, x, y);
          //   doc.setFont("helvetica", "normal");
          //   finalY = finalY + 5; // Actualizamos finalY
          // }

          // if (this.cabecera.fac_dtrc_porcentaje) {
          //   let x = 10;
          //   let y = finalY + 5;
          //   doc.setFontSize(9);
          //   doc.setFont("helvetica", "bold");
          //   doc.text(`OPERACION SUJETA A DETRACCION DEL:${this.cabecera.fac_dtrc_porcentaje}%: S/${(this.cabecera.fac_dtrc_total).toFixed(2)}`, x, y);
          //   doc.setFont("helvetica", "normal");
          //   finalY = finalY + 5; // Actualizamos finalY
          // }
          // if (this.cabecera.fac_cuotas.length > 0) {
          //   let x = 10;
          //   let y = finalY + 5; // Usamos finalY como referencia para colocar este bloque de texto
          //   doc.setFontSize(9);
          //   doc.setFont("helvetica", "bold");
          //   doc.text('CREDITO POR PAGAR:', x, y);
          //   doc.text(`NUMERO DE CUOTAS: ${this.cabecera.fac_cuotas.length}`, x + 42, y);
          //   y = y + 5
          //   doc.setFont("helvetica", "normal");

          //   const cuotasTexto = this.cabecera.fac_cuotas.map(cuota =>
          //     `Cuota ${cuota.cuota_nrocuota}. Fecha vencimiento: ${cuota.cuota_fechapgo}. Monto Pendiente: S/${cuota.cuota_total.toFixed(2)}`
          //   );

          //   const cuotasLine = cuotasTexto.join(' | ');
          //   const lines = doc.splitTextToSize(cuotasLine, 150);

          //   lines.forEach(line => {
          //     doc.text(line, x + 42, y);
          //     y += 6;
          //   });

          //   finalY = y; // Actualizamos finalY después de este bloque de texto
          // }
          if (this.cabecera.fac_guias.length > 0) {
            let x = 10;
            let y = finalY + 5; // Usamos finalY como referencia para colocar este bloque de texto
            doc.setFontSize(9);
            doc.setFont("helvetica", "bold");
            doc.text('GUIA DE REMISION:', x, y);
            doc.setFont("helvetica", "normal");

            const cuotasTexto = this.cabecera.fac_guias.map(guia =>
              `${guia.guia_serie == 'TTT1' ? 'REMITENTE' : 'TRANSPORTISTA'} ${guia.guia_serie} - ${guia.guia_numero}`
            );

            const cuotasLine = cuotasTexto.join(' | ');
            const lines = doc.splitTextToSize(cuotasLine, 150);

            lines.forEach(line => {
              doc.text(line, x + 42, y);
              y += 6;
            });
            doc.setFont("helvetica", "bold");
            doc.text('CUENTAS BANCARIAS:', x, y);
            doc.text(this.empresa.banco + ':' + this.empresa.cuenta, x + 40, y);
            doc.text('CCI:' + this.empresa.cci, x + 40, y + 5);
            doc.setFont("helvetica", "normal");

            finalY = finalY + 10; // Actualizamos finalY después de este bloque de texto
          }



          // Cuadro de información de facturación
          const facturacionx = 20;
          const facturaciony = finalY + 10; // Dejamos un margen de 10 después del texto
          doc.setLineWidth(0.5);
          doc.roundedRect(facturacionx, facturaciony, 80, 25, 3, 3, 'S');
          doc.setFontSize(8);
          const txtfact = `Representación impresa de la BOLETA ELECTRÓNICA. Autorizado mediante Resolución de Intendencia No.034-005-0005315. Consultar su comprobante en: https://www.nubefact.com/${this.empresa.ruc}`;
          doc.text(doc.splitTextToSize(txtfact, 80), facturacionx + 5, facturaciony + 6);

          // Cuadro de QR
          // const qrx = 100;
          // const qry = facturaciony; // Colocamos el QR a la misma altura del cuadro de facturación
          // //doc.roundedRect(qrx, qry, 35, 35, 3, 3, 'S');
          // const qrCanvas = document.querySelector("#qrboleta canvas") as HTMLCanvasElement;
          // const imgData = qrCanvas.toDataURL('image/png');
          // doc.addImage(imgData, 'PNG', qrx, qry - 2, 30, 30); // Ajusta el QR dentro del cuadro
          // if (this.empresa.logo2 && this.empresa.logo3) {
          //   doc.addImage(this.empresa.logo3, 'PNG', 40, qry + 30 - 2, 10, 10);
          //   doc.addImage(this.empresa.logo2, 'PNG', 100, qry + 30 - 2, 10, 10);
          // }
          const slogan = this.empresa.refran; // Obtén el slogan de la base de datos
          let sloganx = 50;
          const formattedSlogan = slogan.split('.').map(line => line.trim()); // Separa las líneas por el punto y elimina espacios

          let startY =  45; // Ajusta la posición Y inicial

          // Dibuja cada línea por separado
          formattedSlogan.forEach(line => {
            doc.text(line, sloganx, startY);
            sloganx += 9;
            startY += 5; // Incrementa la posición Y para el siguiente salto de línea
          });

        }
      },
      didParseCell: (data: any) => {
        const rowIndex = data.row.index;
        const lastDataRowIndex = tableRows.length - 1;

        // Si estamos en una de las últimas filas de resumen (Gravada, Exonerado, etc.)
        if (rowIndex >= lastDataRowIndex - 4) {  // Ajusta el número de filas si cambian
          if (data.column.index < 4) {  // Deja vacías las primeras 4 columnas
            data.cell.styles.lineWidth = 0;
          }
        }
      },
      didDrawHeader: (data: any) => {

        doc.setFontSize(12);
        doc.text('COD', data.settings.margin.left + 60, data.cursor.y);
        doc.text('DESCRIPCION', data.settings.margin.left + 120, data.cursor.y);
        doc.text('CANTIDAD', data.settings.margin.left + 200, data.cursor.y);
        doc.text('UM', data.settings.margin.left + 260, data.cursor.y);
        doc.text('V/U', data.settings.margin.left + 320, data.cursor.y);
        doc.text('P/U', data.settings.margin.left + 380, data.cursor.y);
        doc.text('IMPORTE', data.settings.margin.left + 440, data.cursor.y);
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

  //V3
  // async print() {
  //   const backButton = document.getElementById('backButton');
  //   if (backButton) {
  //     backButton.style.display = 'none';
  //   }

  //   // Remover el iframe anterior si existe
  //   const existingIframe = document.querySelector('iframe');
  //   if (existingIframe) {
  //     document.body.removeChild(existingIframe);
  //   }

  //   const element = this.pagina.nativeElement;
  //   const canvas = await html2canvas(element, { scale: 2, useCORS: true });
  //   const imgData = canvas.toDataURL('image/png');

  //   // Definir las dimensiones del formato A4 en mm
  //   const pageWidth = 210; // Ancho de A4 en mm
  //   const pageHeight = 297; // Alto de A4 en mm
  //   const imgWidth = pageWidth;
  //   const imgHeight = (canvas.height * pageWidth) / canvas.width; // Proporción de altura basado en el ancho de A4

  //   const doc = new jsPDF({
  //     orientation: 'p',
  //     unit: 'mm',
  //     format: 'a4'
  //   });

  //   let position = 0;
  //   let heightLeft = imgHeight;

  //   // Añadir la primera página
  //   doc.addImage(imgData, 'PNG', 0, position, imgWidth, imgHeight);
  //   heightLeft -= pageHeight;

  //   // Añadir páginas adicionales si el contenido es más grande que una página
  //   while (heightLeft > 0) {
  //     position = heightLeft - imgHeight;
  //     doc.addPage();
  //     doc.addImage(imgData, 'PNG', 0, position, imgWidth, imgHeight);
  //     heightLeft -= pageHeight;
  //   }

  //   doc.autoPrint({ variant: 'non-conform' });

  //   const blob = doc.output('blob');
  //   const url = URL.createObjectURL(blob);

  //   const iframe = document.createElement('iframe');
  //   iframe.style.display = 'none';
  //   iframe.src = url;
  //   document.body.appendChild(iframe);

  //   iframe.onload = () => {
  //     if (iframe.contentWindow) {
  //       iframe.contentWindow.print();
  //     }
  //   };

  //   if (backButton) {
  //     backButton.style.display = 'block';
  //   }
  // }

  async print() {
    const backButton = document.getElementById('backButton');
    if (backButton) {
      backButton.style.display = 'none';
    }

    // Remover el iframe anterior si existe
    const existingIframe = document.querySelector('iframe');
    if (existingIframe) {
      document.body.removeChild(existingIframe);
    }

    const element = this.pagina.nativeElement;

    // Calcular el `scale` dinámicamente según el ancho de la pantalla
    const screenWidth = window.innerWidth;
    const scale = screenWidth > 768 ? 2 : 1;  // Escala mayor para pantallas grandes

    const canvas = await html2canvas(element, { scale: scale, useCORS: true });
    const imgData = canvas.toDataURL('image/png');

    // Definir las dimensiones del formato A4 en mm
    const pageWidth = 210; // Ancho de A4 en mm
    const pageHeight = 297; // Alto de A4 en mm
    const imgWidth = pageWidth;
    const imgHeight = (canvas.height * pageWidth) / canvas.width;

    const doc = new jsPDF({
      orientation: 'p',
      unit: 'mm',
      format: 'a4'
    });

    let position = 0;
    let heightLeft = imgHeight;

    // Añadir la primera página
    doc.addImage(imgData, 'PNG', 0, position, imgWidth, imgHeight);
    heightLeft -= pageHeight;

    // Añadir páginas adicionales si el contenido es más grande que una página
    while (heightLeft > 0) {
      position = heightLeft - imgHeight;
      doc.addPage();
      doc.addImage(imgData, 'PNG', 0, position, imgWidth, imgHeight);
      heightLeft -= pageHeight;
    }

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

    if (backButton) {
      backButton.style.display = 'block';
    }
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
