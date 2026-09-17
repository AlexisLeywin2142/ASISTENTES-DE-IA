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

@Component({
  selector: 'app-print-boleta-a4',
  templateUrl: './print-boleta-a4.component.html',
  styleUrls: ['./print-boleta-a4.component.css']
})
export class PrintBoletaA4Component implements OnInit {

  constructor(private title: Title, private data: DataService, private auth: AuthService, private route: ActivatedRoute, private router: Router) { }
  facturaId: string = '0';
  public cabecera: PrintHeader = new PrintHeader();
  public detalle: PrintDetail[] = [];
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

  async getBoleta() {
    await this.data.Print(this.facturaId).then(r => {
      console.log("Data obtenida: ", r);
      if (r != null) {
        this.cabecera = r.cabezera;
        console.log(this.cabecera);

        //this.cabecera.fac_direccion = this.cabecera.fac_direccion.replace('\r\n', '<br>');
        this.detalle = r.detalle;
        console.log(this.detalle);
        this.GenerarQR()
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


  printerFactura() {
    const doc = new jsPDF();

    const cabeceraAny = this.cabecera as any;
    let docType = 'BOL'; // Forzamos a que diga BOLETA
    if (cabeceraAny.documen) {
      docType = cabeceraAny.documen.toUpperCase();
    } else if (this.cabecera.fac_tipdoc === '01' || (this.cabecera.serie && this.cabecera.serie.startsWith('F'))) {
      docType = 'FAC';
    }

    const empRuc = this.cabecera.fac_ruc ? this.cabecera.fac_ruc : '';
    const cotSerie = this.cabecera.serie ? this.cabecera.serie : 'B001';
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

////////

      // 1. DIBUJAR RAZÓN SOCIAL (Solución a la superposición)
      if (this.cabecera && tieneDatos(this.cabecera.fac_empresa)) {
        doc.setFontSize(16);
        doc.setFont("helvetica", "bold");
        const razonsocial = doc.splitTextToSize(this.cabecera.fac_empresa.toUpperCase(), 110);
        doc.text(razonsocial, 10, y);
        // Multiplicamos la cantidad de líneas por 7 para bajar la "Y" correctamente
        y += razonsocial.length * 7; 
      }

      doc.setFont("helvetica", "normal");
      doc.setFontSize(8.5);
      
      // 2. DIRECCIÓN FISCAL PRINCIPAL (Limpiando saltos de línea ocultos)
      const empDireccion = (this.empresa && this.empresa.direccion) ? this.empresa.direccion : '';
      if (tieneDatos(empDireccion)) {
        const direccionLimpia = empDireccion.replace(/[\r\n]+/g, ' ').trim();
        const dir_principal = doc.splitTextToSize(direccionLimpia, 110);
        doc.text(dir_principal, 10, y);
        y += dir_principal.length * 4;
      }

      // 3. TELÉFONO Y EMAIL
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

      // 4. DIRECCIÓN SUCURSAL
      const sucursalDir = this.cabecera.fac_direccion;
      if (tieneDatos(sucursalDir)) {
        const sucursalLimpia = sucursalDir.replace(/[\r\n]+/g, ' ').trim();
        const suc_str = doc.splitTextToSize(`Sucursal: ${sucursalLimpia}`, 110);
        doc.text(suc_str, 10, y);
        y += suc_str.length * 4;
      }

      // Mantiene un espacio mínimo por si los textos de la izquierda son muy cortos
      if (y < 43) y = 43;

      doc.setLineWidth(0.5);
      
      // 5. CUADRO DERECHO CENTRADO (Boleta Electrónica)
      const deudax = 135; 
      const deuday = 10;
      const boxCenter = deudax + 32.5; // El centro del recuadro (135 de posición + la mitad del ancho 65)

      doc.roundedRect(deudax, deuday, 65, 28, 3, 3, 'S'); 
      doc.setFontSize(11);
      doc.setFont("helvetica", "bold");
      
      // Se utiliza { align: "center" } en la coordenada X central (boxCenter)
      doc.text(`RUC ${empRuc}`, boxCenter, deuday + 7, { align: "center" });  
      
      const nombreDocHTML = docType === 'BOL' ? 'BOLETA' : docType === 'NCR' ? 'NOTA DE CRÉDITO' : docType === 'ND' ? 'NOTA DE DÉBITO' : 'FACTURA';
      doc.text(nombreDocHTML, boxCenter, deuday + 14, { align: "center" });
      doc.text(`ELECTRÓNICA`, boxCenter, deuday + 20, { align: "center" });
      
      doc.setFontSize(10);
      doc.text(`${cotSerie} - ${cotNumero}`, boxCenter, deuday + 26, { align: "center" });
      
      const clientex = 10; 
      let clientey = y;
      doc.roundedRect(clientex, clientey, 120, 28, 2, 2, 'S'); 

      doc.setFontSize(8);
      doc.setFont("helvetica", "bold");
      doc.text('RUC / DNI', clientex + 4, clientey + 5);
      doc.text('CLIENTE', clientex + 4, clientey + 11);
      doc.text('DIRECCIÓN', clientex + 4, clientey + 17);

      doc.setFont("helvetica", "normal");
      doc.text(": " + (this.cabecera.cli_ruc || ''), clientex + 24, clientey + 5);
      doc.text(": " + (this.cabecera.cli_nombre || ''), clientex + 24, clientey + 11);
      doc.text(":", clientex + 24, clientey + 17);
      
      const splitDireccion = doc.splitTextToSize(this.cabecera.cli_direccion || '', 93);
      doc.text(splitDireccion, clientex + 26, clientey + 17);
      
      const mYReferencia = splitDireccion.length > 1 ? clientey + 24.5 : clientey + 23;
      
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

      const docx = 135; 
      let docy = y;
      doc.roundedRect(docx, docy, 65, 28, 2, 2, 'S'); 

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

    // Capturamos el selector del HTML de boleta
    const rows = document.querySelectorAll('#boletaA4 tbody tr'); 
    rows.forEach(row => {
      const cols = row.querySelectorAll('td');
      const data: any[] = [];
      cols.forEach(col => data.push(col.innerText));
      tableRows.push(data);
    });
    let yCalculada = 26;
    const checkDatos = (val: any) => val && val.toString().trim() !== '' && val !== 'null' && val !== '-';

    if (this.cabecera && checkDatos(this.cabecera.fac_empresa)) {
      doc.setFontSize(16); // Importante para simular el tamaño real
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

    // Altura del cuadro (28) + un margen de separación (5)
    const inicioTablaY = yCalculada + 33;

    (doc as any).autoTable({
      head: [tableColumn],
      body: tableRows,
      startY: inicioTablaY,
      margin: { horizontal: 10, top: 75, bottom: 45 },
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

          const facturacionx = 20;
          const facturaciony = finalY + 6; 
          doc.setLineWidth(0.3);
          doc.roundedRect(facturacionx, facturaciony, 110, 22, 1, 1, 'S');
          doc.setFontSize(8);
          const txtfact = `Representación impresa de la BOLETA ELECTRÓNICA. Autorizado mediante Resolución de Intendencia No.034-005-0005315. Consultar su comprobante en: https://www.nubefact.com/${empRuc}`;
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
          const qrx = 100;
          const qry = facturaciony; // Colocamos el QR a la misma altura del cuadro de facturación
          //doc.roundedRect(qrx, qry, 35, 35, 3, 3, 'S');
          const qrCanvas = document.querySelector("#qrboleta canvas") as HTMLCanvasElement;
          const imgData = qrCanvas.toDataURL('image/png');
          doc.addImage(imgData, 'PNG', qrx, qry - 2, 30, 30); // Ajusta el QR dentro del cuadro
          // if (this.empresa.logo2 && this.empresa.logo3) {
          //   doc.addImage(this.empresa.logo3, 'PNG', 40, qry + 30 - 2, 10, 10);
          //   doc.addImage(this.empresa.logo2, 'PNG', 100, qry + 30 - 2, 10, 10);
          // }
          const slogan = this.empresa.refran; // Obtén el slogan de la base de datos
          let sloganx = 50;
          const formattedSlogan = slogan.split('.').map(line => line.trim()); // Separa las líneas por el punto y elimina espacios

          let startY = qry + 45; // Ajusta la posición Y inicial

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
