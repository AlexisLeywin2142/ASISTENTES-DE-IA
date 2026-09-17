import { Component, ElementRef, OnInit, ViewChild } from '@angular/core';
import { Title } from '@angular/platform-browser';
import { ActivatedRoute, Router } from '@angular/router';
import html2canvas from 'html2canvas';
import { jsPDF } from 'jspdf';
import 'jspdf-autotable';
import { PrintDetail } from 'src/app/Models/print/print-detail';
import { PrintHeader } from 'src/app/Models/print/print-header';
import { AuthService } from 'src/app/Service/auth.service';
import { DataService } from 'src/app/Service/data.service';
import * as moment from 'moment';

@Component({
  selector: 'app-print-factura-a4',
  templateUrl: './print-factura-a4.component.html',
  styleUrls: ['./print-factura-a4.component.css']
})
export class PrintFacturaA4Component implements OnInit {

  constructor(private title: Title, private data: DataService, private auth: AuthService, private route: ActivatedRoute, private router: Router) { }
  facturaId: string = '0';
  public cabecera: PrintHeader = new PrintHeader();
  public detalle: PrintDetail[] = [];
  public empresa: any;
  public qr: string = '';
  @ViewChild('pagina', null) public pagina: ElementRef;

  async ngOnInit() {
    this.route.params.subscribe(params => {
      if (params['id']) {
        this.facturaId = params['id'];
        this.getFactura();
        this.getEmpresa();
      }
    });
  }

  printer() {
    const doc = new jsPDF();
    console.log(this.pagina.nativeElement);
    doc.text("Hello world!", 10, 10);
    doc.save("a4.pdf");
  }

  async getFactura() {
    await this.data.Print(this.facturaId).then(r => {
      console.log(r);
      if (r != null) {
        this.cabecera = r.cabezera;
        this.detalle = r.detalle;
        this.GenerarQR();
      }
    }).catch(e => { console.log(e) });
  }

  public isbutton: Boolean = true;
  click: boolean = false;

  truncarNombre(nombre: string): string {
    return nombre ? nombre.substring(0, 3) : nombre;
  }

  GenerarQR() {
    this.qr = `${this.cabecera.fac_ruc} | 01 | ${this.cabecera.serie} | ${this.cabecera.numero} | ${this.cabecera.fac_igvt} | ${this.cabecera.fac_total} | ${this.cabecera.fac_fecha} | ${this.cabecera.fac_tipdoc} | ${this.cabecera.cli_ruc} `;
  }

  printerFactura() {
    const doc = new jsPDF();

    const cabeceraAny = this.cabecera as any;
    let docType = 'FAC';
    if (cabeceraAny.documen) {
      docType = cabeceraAny.documen.toUpperCase();
    } else if (this.cabecera.fac_tipdoc === '03' || (this.cabecera.serie && this.cabecera.serie.startsWith('B'))) {
      docType = 'BOL';
    } else if (this.cabecera.fac_tipdoc === '07') {
      docType = 'NCR';
    } else if (this.cabecera.fac_tipdoc === '08') {
      docType = 'ND';
    }

    const empRuc = this.cabecera.fac_ruc ? this.cabecera.fac_ruc : '';
    const cotSerie = this.cabecera.serie ? this.cabecera.serie : 'F001';
    const cotNumero = this.cabecera.numero ? this.cabecera.numero : '';
    const nombreArchivo = `${docType}_${empRuc}_${cotSerie}_${cotNumero}`;

    doc.setProperties({ title: nombreArchivo });
    const originalTitle = document.title;
    document.title = nombreArchivo;

    const addHeader = () => {
      const totalPaginas = (doc as any).internal.pages.length - 1;
      doc.setPage(totalPaginas);
      
      const tieneDatos = (val: any): boolean => {
        if (val === null || val === undefined) return false;
        const str = val.toString().trim();
        return str !== '' && str !== 'null' && str !== 'undefined' && str !== '-';
      };

      if (this.empresa && this.empresa.logo) {
        doc.addImage(this.empresa.logo, 'PNG', 10, 6, 58, 14);
      } 
      
      let y = 26;

      // 1. Razón Social Dinámica
      if (this.cabecera && tieneDatos(this.cabecera.fac_empresa)) {
        doc.setFontSize(16);
        doc.setFont("helvetica", "bold");
        const razonsocial = doc.splitTextToSize(this.cabecera.fac_empresa.toUpperCase(), 110);
        doc.text(razonsocial, 10, y);
        y += razonsocial.length * 7;
      }

      doc.setFont("helvetica", "normal");
      doc.setFontSize(8.5);
      
      // 2. Dirección Limpia
      const empDireccion = (this.empresa && this.empresa.direccion) ? this.empresa.direccion : '';
      if (tieneDatos(empDireccion)) {
        const direccionLimpia = empDireccion.replace(/[\r\n]+/g, ' ').trim();
        const dir_principal = doc.splitTextToSize(direccionLimpia, 110);
        doc.text(dir_principal, 10, y);
        y += dir_principal.length * 4;
      }

      // 3. Teléfono y Email
      let contactoArray = [];
      const empTelefono = (this.empresa && this.empresa.telefono) ? this.empresa.telefono : this.cabecera.fac_telefono;
      if (tieneDatos(empTelefono)) {
        contactoArray.push(`Teléfono: ${empTelefono}`);
      }

      const empCelular = (this.empresa && this.empresa.celular) ? this.empresa.celular : this.cabecera.fac_telefono;
      if (tieneDatos(empCelular)) {
        contactoArray.push(`Celular: ${empCelular}`);
      }
      
      const empEmail = (this.empresa && this.empresa.email) ? this.empresa.email : this.cabecera.fac_email;
      if (tieneDatos(empEmail)) {
        contactoArray.push(`Email: ${empEmail}`);
      }

      if (contactoArray.length > 0) {
        const contactoStr = doc.splitTextToSize(contactoArray.join(' - '), 110);
        doc.text(contactoStr, 10, y);
        y += contactoStr.length * 4;
      }

      // 4. Sucursal
      const sucursalDir = this.cabecera.fac_direccion;
      if (tieneDatos(sucursalDir)) {
        const sucursalLimpia = sucursalDir.replace(/[\r\n]+/g, ' ').trim();
        const suc_str = doc.splitTextToSize(`Sucursal: ${sucursalLimpia}`, 110);
        doc.text(suc_str, 10, y);
        y += suc_str.length * 4;
      }

      if (y < 43) y = 43;

      doc.setLineWidth(0.5);

      // --- INICIO SOLUCIÓN: CÁLCULO DINÁMICO DE POSICIONES Y ALTURA ---
      doc.setFontSize(8);
      // Dividimos el nombre
      const splitNombre = doc.splitTextToSize(this.cabecera.cli_nombre || '', 93);
      // Calculamos la posición "Y" de la dirección basándonos en cuántas líneas tomó el nombre
      const dirY = y + 11 + ((splitNombre.length - 1) * 4) + 6; 
      
      // Dividimos la dirección
      const splitDireccion = doc.splitTextToSize(this.cabecera.cli_direccion || '', 93);
      // Calculamos la posición "Y" de la Orden de Compra (O/C)
      const mYReferencia = dirY + ((splitDireccion.length - 1) * 4) + 6;
      
      // Calculamos la altura total de la caja del cliente
      let boxHeight = (mYReferencia - y) + 5;
      if (boxHeight < 28) boxHeight = 28; // Mantenemos el mínimo en 28
      // --- FIN CÁLCULO DINÁMICO ---
      
      // 5. Cuadro derecho centrado (Documento)
      const deudax = 135; 
      const deuday = 10;
      const boxCenter = deudax + 32.5;

      doc.roundedRect(deudax, deuday, 65, 28, 3, 3, 'S'); 
      doc.setFontSize(11);
      doc.setFont("helvetica", "bold");
      doc.text(`RUC ${empRuc}`, boxCenter, deuday + 7, { align: "center" });  
      
      const nombreDocHTML = docType === 'BOL' ? 'BOLETA' : docType === 'NCR' ? 'NOTA DE CRÉDITO' : docType === 'ND' ? 'NOTA DE DÉBITO' : 'FACTURA';
      doc.text(nombreDocHTML, boxCenter, deuday + 14, { align: "center" });
      doc.text(`ELECTRÓNICA`, boxCenter, deuday + 20, { align: "center" });
      
      doc.setFontSize(10);
      doc.text(`${cotSerie} - ${cotNumero}`, boxCenter, deuday + 26, { align: "center" });
      
      // 6. Cuadro Cliente
      const clientex = 10; 
      let clientey = y;
      doc.roundedRect(clientex, clientey, 120, boxHeight, 2, 2, 'S'); // Altura dinámica

      doc.setFontSize(8);
      doc.setFont("helvetica", "bold");
      doc.text('RUC / DNI', clientex + 4, clientey + 5);
      doc.text('CLIENTE', clientex + 4, clientey + 11);
      doc.text('DIRECCIÓN', clientex + 4, dirY);

      doc.setFont("helvetica", "normal");
      doc.text(": " + (this.cabecera.cli_ruc || ''), clientex + 24, clientey + 5);
      doc.text(":", clientex + 24, clientey + 11);
      doc.text(splitNombre, clientex + 26, clientey + 11); // Imprimimos el nombre formateado
      
      doc.text(":", clientex + 24, dirY);
      doc.text(splitDireccion, clientex + 26, dirY);
      
      doc.setFont("helvetica", "bold");
      doc.text('O/C', clientex + 4, mYReferencia);
      doc.setFont("helvetica", "normal");
      doc.text(": " + (this.cabecera.fac_ordcompra || '-'), clientex + 24, mYReferencia);
      
      if (this.cabecera && tieneDatos(this.cabecera.fac_placa)) {
        doc.setFont("helvetica", "bold");
        doc.text('PLACA : ', clientex + 70, mYReferencia);
        doc.setFont("helvetica", "normal");
        doc.text(this.cabecera.fac_placa, clientex + 85, mYReferencia);
      }

      // 7. Cuadro Información derecha
      const docx = 135; 
      let docy = y;
      doc.roundedRect(docx, docy, 65, boxHeight, 2, 2, 'S'); // Altura dinámica emparejada

      doc.setFontSize(8);
      doc.setFont("helvetica", "bold");
      doc.text('FECHA EMISIÓN', docx + 4, docy + 6);
      doc.text('FECHA VENC.', docx + 4, docy + 13);
      doc.text('MONEDA', docx + 4, docy + 20);
      doc.text('CONDICIÓN', docx + 4, docy + 25);

      doc.setFont("helvetica", "normal");
      doc.text(": " + (this.cabecera.fac_fecha || ''), docx + 36, docy + 6);
      doc.text(": " + (this.cabecera.fac_fvcto || ''), docx + 36, docy + 13);
      doc.text(": " + (this.cabecera.fac_mon || ''), docx + 36, docy + 20);
      doc.text(": " + (this.cabecera.fac_tipo_ope === 'CRE' ? 'CRÉDITO' : 'CONTADO'), docx + 36, docy + 25);
    };

    const tableColumn = ['COD', 'DESCRIPCION', 'CANTIDAD', 'UM', 'V/U', 'P/U', 'IMPORTE'];
    const tableRows: any[] = [];

    const rows = document.querySelectorAll('#facturaA4 tbody tr');
    rows.forEach(row => {
      const cols = row.querySelectorAll('td');
      const data: any[] = [];
      cols.forEach(col => data.push(col.innerText));
      tableRows.push(data);
    });

    // --- CÁLCULO DINÁMICO DE LA POSICIÓN INICIAL DE LA TABLA ---
    let yCalculada = 26;
    const checkDatos = (val: any) => val && val.toString().trim() !== '' && val !== 'null' && val !== '-';

    if (this.cabecera && checkDatos(this.cabecera.fac_empresa)) {
      doc.setFontSize(16);
      yCalculada += doc.splitTextToSize(this.cabecera.fac_empresa.toUpperCase(), 110).length * 7;
    }
    
    doc.setFontSize(8.5);
    const dirEmp = (this.empresa && this.empresa.direccion) ? this.empresa.direccion : '';
    if (checkDatos(dirEmp)) {
      yCalculada += doc.splitTextToSize(dirEmp.replace(/[\r\n]+/g, ' ').trim(), 110).length * 4;
    }
    
    let contArr = [];
    const tel = (this.empresa && this.empresa.telefono) ? this.empresa.telefono : this.cabecera.fac_telefono;
    if (checkDatos(tel)) contArr.push(`Teléfono: ${tel}`);
    
    const eml = (this.empresa && this.empresa.email) ? this.empresa.email : this.cabecera.fac_email;
    if (checkDatos(eml)) contArr.push(`Email: ${eml}`);
    
    if (contArr.length > 0) {
      yCalculada += doc.splitTextToSize(contArr.join(' - '), 110).length * 4;
    }
    
    if (checkDatos(this.cabecera.fac_direccion)) {
      yCalculada += doc.splitTextToSize(`SUCURSAL: ${this.cabecera.fac_direccion.replace(/[\r\n]+/g, ' ').trim()}`, 110).length * 4;
    }
    
    if (yCalculada < 43) yCalculada = 43;

    // --- RECALCULAMOS LA ALTURA PARA DESPLAZAR LA TABLA ---
    doc.setFontSize(8);
    const tmpSplitNombre = doc.splitTextToSize(this.cabecera.cli_nombre || '', 93);
    const tmpDirY = yCalculada + 11 + ((tmpSplitNombre.length - 1) * 4) + 6;
    const tmpSplitDir = doc.splitTextToSize(this.cabecera.cli_direccion || '', 93);
    const tmpMYRef = tmpDirY + ((tmpSplitDir.length - 1) * 4) + 6;
    
    let tmpBoxHeight = (tmpMYRef - yCalculada) + 5;
    if (tmpBoxHeight < 28) tmpBoxHeight = 28;

    // Altura del recuadro del cliente dinámico + espaciado (5)
    const inicioTablaY = yCalculada + tmpBoxHeight + 5;

    // --- GENERACIÓN DE LA TABLA ---
    (doc as any).autoTable({
      head: [tableColumn],
      body: tableRows,
      startY: inicioTablaY, 
      margin: { horizontal: 10, top: inicioTablaY, bottom: 45 }, 
      theme: 'grid',
      styles: { fontSize: 8.5, cellPadding: 2, overflow: 'linebreak' },
      headStyles: { fillColor: [26, 188, 156], halign: 'center', fontSize: 9 },
      columnStyles: {
        0: { halign: 'center', cellWidth: 18 }, 
        1: { halign: 'left', cellWidth: 52 },  
        2: { halign: 'center', cellWidth: 28 }, 
        3: { halign: 'center', cellWidth: 18 }, 
        4: { halign: 'right', cellWidth: 24 },  
        5: { halign: 'center', cellWidth: 22 }, 
        6: { halign: 'right', cellWidth: 28 }   
      },
      didDrawPage: (data: any) => {
        addHeader();
      },
      willDrawCell: (data: any) => {
        if (data.row.index >= tableRows.length - 5 && data.column.index < 4) {
          data.cell.styles.lineWidth = 0;
          data.cell.styles.fillColor = [255, 255, 255];
        }
      },
      didDrawCell: (data: any) => {
        if (data.row.index >= tableRows.length - 5) {
          doc.setFont("helvetica", "bold");
        }
        
        if (data.row.index === tableRows.length - 1 && data.column.index === tableColumn.length - 1) {
          let finalY = data.cursor.y + 5; 
          const monedaTexto = this.cabecera.fac_mon === 'PEN' ? 'SOLES' : 'DÓLARES';
          doc.setFont("helvetica", "normal");
          doc.text(`SON: ${this.cabecera.fac_total_str || ''} ${monedaTexto}`, 10, finalY + 5);
          finalY = finalY + 5;
          
          if (this.cabecera.fac_metodo_pago) {
            const metodopago = doc.splitTextToSize(`Metodo de Pago: ${this.cabecera.fac_metodo_pago}`, 120);
            doc.text(metodopago, 10, finalY + 5);
            finalY += metodopago.length * 5;
          }

          if (this.cabecera.fac_referencia && this.cabecera.fac_referencia !== 'null' && this.cabecera.fac_referencia !== '-') {
            const referenciaRaw = this.cabecera.fac_referencia || '';
            const lineasOriginales = referenciaRaw.split(/\r?\n/);
            let referenciaFinal = [`REFERENCIA:`];
            lineasOriginales.forEach(linea => {
              if(linea.trim() !== '' && linea !== 'null') {
                const lineasDivididas = doc.splitTextToSize(linea, 180); 
                referenciaFinal.push(...lineasDivididas);
              }
            });
            if(referenciaFinal.length > 1) {
              doc.text(referenciaFinal, 10, finalY + 5);
              finalY += 5 + (referenciaFinal.length - 1) * 5;
            }
          }

          if (this.cabecera.retencion_total) {
            let y = finalY + 5; 
            doc.setFont("helvetica", "bold");
            doc.text(`OPERACION SUJETA A RETENCION DEL ${this.cabecera.retencion_porcien == 1 ? '3' : '4'}%: ${this.cabecera.fac_mon == 'PEN'? 'S/':'$'}${(this.cabecera.retencion_total).toFixed(2)}`, 10, y);
            doc.setFont("helvetica", "normal");
            finalY = finalY + 5; 
          }

          if (this.cabecera.fac_dtrc_total) {
            let y = finalY + 5;
            doc.setFont("helvetica", "bold");
            doc.text(`OPERACION SUJETA A DETRACCION DEL:${this.cabecera.fac_dtrc_porcentaje}%: ${this.cabecera.fac_mon == 'PEN'? 'S/':'$'}${(this.cabecera.fac_dtrc_total).toFixed(2)}`, 10, y);
            doc.setFont("helvetica", "normal");
            finalY = finalY + 5; 
          }

          if (this.cabecera.fac_cuotas && this.cabecera.fac_cuotas.length > 0) {
            let y = finalY + 5; 
            doc.setFont("helvetica", "bold");
            doc.text('CREDITO POR PAGAR:', 10, y);
            doc.text(`NUMERO DE CUOTAS: ${this.cabecera.fac_cuotas.length}`, 52, y);
            y = y + 5;
            doc.setFont("helvetica", "normal");

            const cuotasTexto = this.cabecera.fac_cuotas.map(cuota =>
              `Cuota ${cuota.cuota_nrocuota}. Fecha vencimiento: ${cuota.cuota_fechapgo}. Monto Pendiente: ${this.cabecera.fac_mon == 'PEN'? 'S/':'$'} ${cuota.cuota_total.toFixed(2)}`
            );

            const cuotasLine = cuotasTexto.join(' | ');
            const lines = doc.splitTextToSize(cuotasLine, 140);
            lines.forEach(line => {
              doc.text(line, 52, y);
              y += 5;
            });
            finalY = y; 
          }

          if (this.cabecera.fac_guias && this.cabecera.fac_guias.length > 0) {
            let y = finalY + 5; 
            doc.setFont("helvetica", "bold");
            doc.text('GUIA DE REMISION:', 10, y);
            doc.setFont("helvetica", "normal");

            const guiasTexto = this.cabecera.fac_guias.map(guia =>
              `${guia.guia_serie == 'TTT1' ? 'REMITENTE' : 'TRANSPORTISTA'} ${guia.guia_serie} - ${guia.guia_numero}`
            );

            const cuotasLine = guiasTexto.join(' | ');
            const lines = doc.splitTextToSize(cuotasLine, 140);
            lines.forEach(line => {
              doc.text(line, 52, y);
              y += 5;
            });
            
            if (this.empresa && this.empresa.banco && this.empresa.cuenta && this.empresa.cci) {
              doc.setFont("helvetica", "bold");
              doc.text('CUENTAS BANCARIAS:', 10, y);
              doc.text(this.empresa.banco + ':' + this.empresa.cuenta, 52, y);
              doc.text('CCI:' + this.empresa.cci, 52, y + 5);
              doc.setFont("helvetica", "normal");
              y += 10;
            }
            finalY = y; 
          }

          const facturacionx = 20;
          const facturaciony = finalY + 6; 
          doc.setLineWidth(0.3);
          doc.roundedRect(facturacionx, facturaciony, 110, 22, 1, 1, 'S');
          doc.setFontSize(8);
          const txtfact = `Representación impresa de la FACTURA ELECTRÓNICA. Autorizado mediante Resolución de Intendencia No.034-005-0005315. Consultar su comprobante en: https://www.nubefact.com/${empRuc}`;
          doc.text(doc.splitTextToSize(txtfact, 104), facturacionx + 4, facturaciony + 5);

          const qrx = 145;
          const qry = facturaciony; 
          const qrCanvas = document.querySelector('canvas');
          if (qrCanvas) {
            const imgData = qrCanvas.toDataURL('image/png');
            doc.addImage(imgData, 'PNG', qrx, qry - 2, 24, 25); 
          }
        }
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
        const restaurarTituloOriginal = () => {
          document.title = originalTitle;
          window.removeEventListener('focus', restaurarTituloOriginal);
        };
        window.addEventListener('focus', restaurarTituloOriginal);
      }
    };
  }

  printerFacturaA5() {
    const doc = new jsPDF({
      orientation: 'portrait',
      unit: 'mm',
      format: [148, 210], 
    });

    const cabeceraAny = this.cabecera as any;
    let docType = 'FAC';
    if (cabeceraAny.documen) {
      docType = cabeceraAny.documen.toUpperCase();
    } else if (this.cabecera.fac_tipdoc === '03' || (this.cabecera.serie && this.cabecera.serie.startsWith('B'))) {
      docType = 'BOL';
    } else if (this.cabecera.fac_tipdoc === '07') {
      docType = 'NCR';
    } else if (this.cabecera.fac_tipdoc === '08') {
      docType = 'ND';
    }

    const empRuc = this.cabecera.fac_ruc ? this.cabecera.fac_ruc : '';
    const cotSerie = this.cabecera.serie ? this.cabecera.serie : 'F001';
    const cotNumero = this.cabecera.numero ? this.cabecera.numero : '';
    const nombreArchivo = `${docType}_${empRuc}_${cotSerie}_${cotNumero}`;

    doc.setProperties({ title: nombreArchivo });
    const originalTitle = document.title;
    document.title = nombreArchivo;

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

      if (this.empresa && this.empresa.logo) {
        doc.addImage(this.empresa.logo, 'PNG', 10, 8, 25, 9);
      }
      
      const deudax = 100; 
      const deuday = 10;
      doc.setLineWidth(0.5);
      doc.roundedRect(deudax, deuday, 35, 25, 3, 3, 'S'); 
      doc.setFontSize(10);
      doc.text(`FACTURA`, deudax + 9, deuday + 8);
      doc.text(`ELECTRÓNICA`, deudax + 4, deuday + 12);
      doc.text(`${cotSerie} - ${cotNumero} `, deudax + 10, deuday + 16);
      
      const clientex = 10; 
      const clientey = 40;
      doc.roundedRect(clientex, clientey, 85, 30, 3, 3, 'S'); 
      doc.setFontSize(7);
      doc.setFont("helvetica", "bold");
      doc.text('DOC', clientex + 3, clientey + 5);
      doc.text('DENOMINACION', clientex + 3, clientey + 10);
      doc.text('DIRECCION', clientex + 3, clientey + 16);
      doc.text('ORDEN DE COMPRA', clientex + 3, clientey + 25);
      if (this.cabecera.fac_placa) {
        doc.text('PLACA', clientex + 45, clientey + 25);
      }
      
      doc.setFont("helvetica", "normal");
      doc.text(this.cabecera.cli_ruc, clientex + 32, clientey + 4);
      doc.text(doc.splitTextToSize(this.cabecera.cli_nombre, 40), clientex + 32, clientey + 10);
      doc.text(doc.splitTextToSize(this.cabecera.cli_direccion, 40), clientex + 32, clientey + 16);
      doc.text(this.cabecera.fac_ordcompra ? this.cabecera.fac_ordcompra : '', clientex + 32, clientey + 25);
      if (this.cabecera.fac_placa) {
        doc.text(this.cabecera.fac_placa, clientex + 60, clientey + 25);
      }

      const docx = 100; 
      const docy = 40;
      doc.roundedRect(docx, docy, 38, 30, 3, 3, 'S'); 
      doc.setFontSize(6);
      doc.setFont("helvetica", "bold");
      doc.text('FECHA ENMISION', docx + 3, docy + 5);
      doc.text('FECHA VENC.', docx + 3, docy + 10);
      doc.text('MONEDA', docx + 3, docy + 15);
      doc.text('TIPO DE CAMBIO', docx + 3, docy + 20);
      doc.text('TIPO OPERACION', docx + 3, docy + 25);
       
      doc.setFont("helvetica", "normal");
      doc.text(this.cabecera.fac_fecha ? this.cabecera.fac_fecha : '', docx + 25, docy + 5);
      doc.text(this.cabecera.fac_fvcto ? this.cabecera.fac_fvcto : '', docx + 25, docy + 10);
      doc.text(this.cabecera.fac_mon, docx + 25, docy + 15);
      doc.text(`${this.cabecera.fac_tcambio ? this.cabecera.fac_tcambio : ''}`, docx + 25, docy + 20);
      doc.text(`${this.cabecera.fac_tipo_ope == 'CRE' ? 'CREDITO' : 'CONTADO'}`, docx + 25, docy + 25);
    };

    const tableColumn = ['COD', 'DESCRIPCION', 'CANTIDAD', 'UM', 'V/U', 'P/U', 'IMPORTE'];
    const tableRows: any[] = [];

    const rows = document.querySelectorAll('#facturaA4 tbody tr');
    rows.forEach(row => {
      const cols = row.querySelectorAll('td');
      const data: any[] = [];
      cols.forEach(col => data.push(col.innerText));
      tableRows.push(data);
    });

    (doc as any).autoTable({
      head: [tableColumn],
      body: tableRows,
      startY: 75,
      margin: { horizontal: 10, top: 50, bottom: 100 },
      theme: 'grid',
      columnStyles: {
        2: { halign: 'center' },
        3: { halign: 'center' },
        4: { halign: 'right' },
        5: { halign: 'right' },
        6: { halign: 'right' }
      },
      headStyles: { halign: 'center', fontSize: 7 },
      styles: { fontSize: 6, cellPadding: 0.5 },
      didDrawPage: (data: any) => { addHeader(); },
      didDrawCell: (data: any) => {
        if (data.row.index === tableRows.length - 1 && data.column.index === tableColumn.length - 1) {
          let finalY = data.cursor.y + 5; 
          doc.setFontSize(7);
          const monedaTexto = this.cabecera.fac_mon == 'PEN' ? 'SOLES' : 'DÓLARES';
          doc.text(`SON: ${this.cabecera.fac_total_str} ${monedaTexto}`, 10, finalY + 5);
          finalY = finalY + 5;
          if (this.cabecera.fac_referencia != '' && this.cabecera.fac_referencia != null) {
            const referenciaRaw = this.cabecera.fac_referencia || '';
            const referenciaSinSaltos = referenciaRaw.replace(/\r?\n|\r/g, ' '); 
            const referenciaCompleta = `REFERENCIA: ${referenciaSinSaltos}`;
            const referenciaLineas = doc.splitTextToSize(referenciaCompleta, 120); 
            doc.text(referenciaLineas, 10, finalY + 5);
            finalY += 5 + (referenciaLineas.length - 1) * 5;
          }
          if (this.cabecera.retencion_porcien) {
            let y = finalY + 4; 
            doc.setFont("helvetica", "bold");
            doc.text(`OPERACION SUJETA A RETENCION DEL ${this.cabecera.retencion_porcien == 1 ? '3' : '4'}%: S/${(this.cabecera.retencion_total).toFixed(2)}`, 10, y);
            doc.setFont("helvetica", "normal");
            finalY = finalY + 4; 
          }
          if (this.cabecera.fac_dtrc_porcentaje) {
            let y = finalY + 4;
            doc.setFont("helvetica", "bold");
            doc.text(`OPERACION SUJETA A DETRACCION DEL:${this.cabecera.fac_dtrc_porcentaje}%: S/${(this.cabecera.fac_dtrc_total).toFixed(2)}`, 10, y);
            doc.setFont("helvetica", "normal");
            finalY = finalY + 4; 
          }
          if (this.cabecera.fac_cuotas.length > 0) {
            let y = finalY + 4; 
            doc.setFont("helvetica", "bold");
            doc.text('CREDITO POR PAGAR:', 10, y);
            doc.text(`NUMERO DE CUOTAS: ${this.cabecera.fac_cuotas.length}`, 52, y);
            y = y + 5;
            doc.setFont("helvetica", "normal");
            const cuotasTexto = this.cabecera.fac_cuotas.map(cuota =>
              `Cuota ${cuota.cuota_nrocuota}. Fecha vencimiento: ${cuota.cuota_fechapgo}. Monto Pendiente: S/${cuota.cuota_total.toFixed(2)}`
            );
            const cuotasLine = cuotasTexto.join(' | ');
            const lines = doc.splitTextToSize(cuotasLine, 130);
            lines.forEach(line => {
              doc.text(line, 10, y);
              y += 4;
            });
            finalY = y; 
          }
          if (this.cabecera.fac_guias.length > 0) {
            let y = finalY + 4; 
            doc.setFont("helvetica", "bold");
            doc.text('GUIA DE REMISION:', 10, y);
            doc.setFont("helvetica", "normal");
            const guiasTexto = this.cabecera.fac_guias.map(guia =>
              `${guia.guia_serie == 'TTT1' ? 'REMITENTE' : 'REMITENTE'} ${guia.guia_serie} - ${guia.guia_numero}`
            );
            const cuotasLine = guiasTexto.join(' | ');
            const lines = doc.splitTextToSize(cuotasLine, 120);
            lines.forEach(line => {
              doc.text(line, 52, y);
              y += 4;
            });
            doc.setFont("helvetica", "bold");
            doc.text('CUENTAS BANCARIAS:', 10, y);
            doc.text(this.empresa.banco + ':' + this.empresa.cuenta, 40, y);
            doc.text('CCI:' + this.empresa.cci, 40, y + 4);
            doc.setFont("helvetica", "normal");
            finalY = finalY + 5; 
          }
          const facturacionx = 20;
          const facturaciony = finalY + 10; 
          doc.setLineWidth(0.5);
          doc.roundedRect(facturacionx, facturaciony, 80, 20, 3, 3, 'S');
          const txtfact = `Representación impresa de la FACTURA ELECTRÓNICA. Consultar en: https://www.nubefact.com/${this.empresa.ruc}`;
          doc.text(doc.splitTextToSize(txtfact, 74), facturacionx + 4, facturaciony + 5);

          const qrx = 100;
          const qry = facturaciony; 
          const qrCanvas = document.querySelector("canvas") as HTMLCanvasElement;
          const imgData = qrCanvas.toDataURL('image/png');
          doc.addImage(imgData, 'PNG', qrx, qry - 2, 25, 25);
        }
      },
      didParseCell: (data: any) => {
        if (data.row.index >= tableRows.length - 5 && data.column.index < 4) {
          data.cell.styles.lineWidth = 0;
        }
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
        const restaurarTituloOriginal = () => {
          document.title = originalTitle;
          window.removeEventListener('focus', restaurarTituloOriginal);
        };
        window.addEventListener('focus', restaurarTituloOriginal);
      }
    };
  }

  getEmpresa() {
    this.data.GetSimple(this.data.api.empresa).subscribe(r => {
      console.log("Empresa:", r);
      this.empresa = r[0];
    }, (error) => { console.log(error); });
  }

  async print() {
    const backButton = document.getElementById('backButton');
    if (backButton) { backButton.style.display = 'none'; }

    const existingIframe = document.querySelector('iframe');
    if (existingIframe) { document.body.removeChild(existingIframe); }

    const element = this.pagina.nativeElement;
    const screenWidth = window.innerWidth;
    const scale = screenWidth > 768 ? 2 : 1;

    const canvas = await html2canvas(element, { scale: scale, useCORS: true });
    const imgData = canvas.toDataURL('image/png');

    const pageWidth = 210; 
    const pageHeight = 297; 
    const imgWidth = pageWidth;
    const imgHeight = (canvas.height * pageWidth) / canvas.width;

    const doc = new jsPDF({ orientation: 'p', unit: 'mm', format: 'a4' });
    let position = 0;
    let heightLeft = imgHeight;

    doc.addImage(imgData, 'PNG', 0, position, imgWidth, imgHeight);
    heightLeft -= pageHeight;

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
      if (iframe.contentWindow) { iframe.contentWindow.print(); }
    };

    if (backButton) { backButton.style.display = 'block'; }
  }

  mouseenter() {
    if (!this.click) { this.isbutton = true; } 
    else { this.isbutton = false; }
  }

  back() { window.history.back(); }
}