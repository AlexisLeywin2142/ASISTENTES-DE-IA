import { Component, ElementRef, OnInit, ViewChild } from '@angular/core';
import { Title } from '@angular/platform-browser';
import { ActivatedRoute, Router } from '@angular/router';
import jsPDF from 'jspdf';
import { Filtro } from 'src/app/Models/filtro/filtro';
import { DetalleGuiaElec } from 'src/app/Models/guia-electronica/detalle-guia-elec';
import { AuthService } from 'src/app/Service/auth.service';
import { DataService } from 'src/app/Service/data.service';

@Component({
  selector: 'app-print-guia',
  templateUrl: './print-guia.component.html',
  styleUrls: ['./print-guia.component.css']
})
export class PrintGuiaComponent implements OnInit {

  constructor(private title: Title, private data: DataService, private auth: AuthService, private route: ActivatedRoute, private router: Router) { }
  GuiaId: string = '0';
  filtro: Filtro = new Filtro()
  guia: any;
  QR: string = 'empty';
  public empresa: any;
  detallesguia: DetalleGuiaElec[] = []
  @ViewChild('pagina', null) public pagina: ElementRef;
  async ngOnInit() {
    //this.title.setTitle('Impresión de Guia');
    //this.GuiaId = this.route.snapshot.paramMap.get('guiaid');

    // console.log(this.GuiaId);
    // this.filtro.idguiar = parseInt(this.GuiaId)
    // this.getEmpresa()
    // this.GetGuia();
    // this.GetDetGuia();
  }
  printer() {
    const doc = new jsPDF();
    console.log(this.pagina.nativeElement);
    doc.text("Hello world!", 10, 10);
    doc.save("a4.pdf");
  }

  GetGuia() {
    this.filtro.idguiar = parseInt(this.GuiaId)
    this.data.GetFromId('imprime/guia', this.GuiaId).subscribe(
      (data) => {
        console.log("GUIA:", data);
        this.guia = data
        this.QR = this.guia.enlace_qr
      },
      (error) => { }
    )
  }

  GetDetGuia() {
    this.data.Post('filtrardoc/Detguia', this.filtro).subscribe(
      (data) => {
        console.log(data);
        this.detallesguia = data.data
      },
      (error) => { }
    )
  }

  getEmpresa() {
    this.data.GetSimple(this.data.api.empresa).subscribe(r => {
      console.log("Empresa:", r);
      this.empresa = r[0];
    }), (error) => {
      console.log(error);

    };
  }



  public isbutton: Boolean = true;
  click: boolean = false;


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

  printerGuia() {
    const doc = new jsPDF();
    let currentY = 40;
    // Función para agregar encabezado en cada página
    const addHeader = () => {
      doc.setFontSize(14);

      const razonsocial = doc.splitTextToSize(this.guia.nombre_empresa, 200);
      const direccion = doc.splitTextToSize(
        `${this.guia.idsucursal.direccion} - Telf: ${this.guia.idsucursal.telefono ? this.guia.idsucursal.telefono : '-'} Email: ${this.guia.idsucursal.email ? this.guia.idsucursal.email : ''}`, 200);
      doc.setFontSize(9);
      doc.setFont("helvetica", "bold");
      doc.text(razonsocial, 10, 25);
      doc.setFont("helvetica", "normal");

      doc.text(direccion, 10, 32);
      //doc.text(`Telf: ${this.cabecera.fac_telefono?this.cabecera.fac_telefono:'-'}`, 10, 35);
      //doc.text(`Email: ${this.cabecera.fac_email?this.cabecera.fac_email:''}`, 50, 35); 


      if (this.empresa.logo) {
        doc.addImage(this.empresa.logo, 'PNG', 10, 8, 37.5, 7.5);  // Añade tu imagen
      }  // Añade tu imagen
      doc.setFontSize(10);
      doc.setLineWidth(0.5);
      doc.setFontSize(9);
      //cuadro datos facura
      doc.setLineWidth(0.5);
      const deudax = 140; // posición X inicial
      const deuday = 10;
      doc.roundedRect(deudax, deuday, 60, 25, 3, 3, 'S'); // dibujar el rectángulo con ancho y alto
      doc.setFontSize(11);
      doc.setFont("helvetica", "bold");
      doc.text(`RUC ${this.guia.ruc_empresa}`, deudax + 13, deuday + 6);  // Ajustar el posicionamiento del texto
      if (this.guia.docum === 'GRE') {
        doc.text(`GUÍA DE REMISIÓN`, deudax + 11, deuday + 11);
        doc.text(`REMITENTE ELECTRÓNICA`, deudax + 4, deuday + 16);
      } else {
        doc.text(`NOTA DE SALIDA`, deudax + 11, deuday + 11);
      }
      doc.text(`${this.guia.serie} - ${this.guia.numero} `, deudax + 22, deuday + 21);
      doc.setFont("helvetica", "normal");

    };



    // Columnas de la tabla
    const destinatarioData = [
      { campo: 'RUC:', valor: this.guia.idcliente.documento },
      { campo: 'DENOMINACION:', valor: this.guia.idcliente.nombre },
    ];

    // Para la tabla de datos del traslado
    const trasladoData = [
      { campo: 'FECHA EMISIÓN:', valor: this.guia.fecha },
      { campo: 'FECHA DE ENTREGA DE BIENES AL TRANSPORTISTA:', valor: this.guia.fectras },
      { campo: 'MOTIVO DE TRASLADO:', valor: this.guia.motivo },
      { campo: 'MODALIDAD DE TRANSPORTE:', valor: this.guia.tipo_trans },
      { campo: `PESO BRUTO TOTAL (${this.guia.unidad}):`, valor: this.guia.pesobruto },
      { campo: 'NÚMERO DE BULTOS:', valor: this.guia.num_bulto },
    ];

    // Para la tabla de datos del transporte
    const transporteData = [
      { campo: 'TRANSPORTISTA:', valor: `${this.guia.idtrans ? this.guia.idtrans.ruc : ''} - ${this.guia.idtrans ? this.guia.idtrans.razonsocial : ''}` },
      { campo: 'VEHÍCULO PRINCIPAL:', valor: this.guia.tra_pla },
      { campo: 'LICENCIA DE CONDUCIR DEL CONDUCTOR PRINCIPAL:', valor: `${this.guia.licencia} - ${this.guia.cond_nombre}` },
    ];

    // Para la tabla de datos del punto de partida y llegada
    const puntosData = [
      { campo: 'PUNTO DE PARTIDA:', valor: `(${this.guia.ptopt_ubig}) ${this.guia.ubigeopart} - ${this.guia.dirptopar}` },
      { campo: 'PUNTO DE LLEGADA:', valor: `(${this.guia.ptollg_ubig}) ${this.guia.ubigeolleg} - ${this.guia.dirllegada}` },
      { campo: 'OBSERVACIONES:', valor: `${this.guia.observa}` },
      this.guia.docsrelaci && this.guia.docsrelaci.length
        ? { campo: 'DOCS RELACIONADO:', valor: `${this.guia.docsrelaci[0].serie} - ${this.guia.docsrelaci[0].numero}` }
        : null
    ].filter(item => item !== null); // 🔥 Aquí se eliminan los `null`



    // Función para agregar una tabla
    const addTable = (title: string, data: Array<{ campo: string, valor: string }>, doc: jsPDF) => {
      doc.setFontSize(9);

      // Verifica si hay tablas anteriores y ajusta la posición Y
      //const startY = (doc as any).autoTable.previous ? (doc as any).autoTable.previous.finalY  : 40; // Si no hay tablas anteriores, empieza desde Y = 50
      const startY = currentY;
      // Crear las filas de la tabla
      const tableRows = data.map(item => [item.campo, item.valor]);

      // Usar autoTable para generar la tabla
      (doc as any).autoTable({
        head: [[title, '']], // Usar el título como encabezado de la tabla
        body: tableRows,
        startY: startY, // Ajusta la posición Y para la tabla
        margin: { horizontal: 10 },
        theme: 'grid',

        styles: {
          cellPadding: 1, // Ajusta el espaciado interno de las celdas
          fontSize: 9,
        },
        columnStyles: {
          0: { cellWidth: 95 }, // Ancho fijo para la primera columna
          1: { cellWidth: 95 }, // Ancho fijo para la segunda columna
        },
        headStyles: {
          fillColor: [22, 160, 133], // Color de fondo del encabezado (opcional)
          textColor: [255, 255, 255], // Color del texto del encabezado (opcional)
          halign: 'start', // Alineación horizontal del texto del encabezado
        },
      });
      currentY = (doc as any).autoTable.previous.finalY;
    };

    // Llama a la función para agregar las tablas
    addTable('DESTINATARIO', destinatarioData, doc);
    addTable('DATOS DEL TRASLADO', trasladoData, doc);
    addTable('DATOS DEL TRANSPORTE', transporteData, doc);
    addTable('PUNTO DE PARTIDA Y LLEGADA', puntosData, doc);

    // Ahora agregamos la tabla de detalles
    const addDetailTable = (doc: jsPDF) => {
      const tableColumn = ['Nro', 'Cod', 'Descripcion', 'U/M', 'Cantidad'];
      const tableRows: any[] = [];

      // Obtener filas de una tabla HTML (ejemplo)
      const rows = document.querySelectorAll('#detguia tbody tr');
      rows.forEach(row => {
        const cols = row.querySelectorAll('td');
        const data: any[] = [];
        cols.forEach(col => data.push(col.innerText));
        tableRows.push(data);
      });

      // Usar autoTable para generar la tabla
      const previousAutoTable = (doc as any).autoTable.previous;
      const startY = previousAutoTable ? previousAutoTable.finalY + 5 : 75; // Ajusta la posición Y

      (doc as any).autoTable({
        head: [tableColumn],
        body: tableRows,
        startY: startY, // Coloca la tabla justo después de la anterior
        margin: { horizontal: 10, top: 50, bottom: 85 },
        theme: 'grid',
        columnStyles: {
          2: { halign: 'center' },
          3: { halign: 'center' },
          4: { halign: 'right' },
          5: { halign: 'right' }
        },
        headStyles: {
          halign: 'center',  // Centra solo el texto de los encabezados
          fontSize: 10,      // Tamaño de fuente para los encabezados
        },
        styles: {
          fontSize: 10,  // Controla el tamaño de fuente para todo el contenido de la tabla
          cellPadding: 1, // Espaciado interno de las celdas
        },
        didDrawPage: (data: any) => {
          console.log(data.totalPages);
          addHeader(); // Llama a tu función para agregar encabezados, si es necesario
        },
        didDrawCell: (data: any) => {
          if (data.row.index === tableRows.length - 1 && data.column.index === tableColumn.length - 1) {
            // Última celda de la tabla
            let finalY = data.cursor.y + 5; // Ajusta un margen de 10 después de la tabla

            // Cuadro de información de facturación
            const facturacionx = 20;
            const facturaciony = finalY + 10; // Dejamos un margen de 10 después del texto
            doc.setLineWidth(0.5);
            doc.roundedRect(facturacionx, facturaciony, 110, 25, 3, 3, 'S');
            doc.setFontSize(9);
            const txtfact = 'Representación impresa de la GUIA DE REMISION REMITENTE ELECTRÓNICA. Autorizado mediante Resolución de Intendencia No.034-005-0005315';
            doc.text(doc.splitTextToSize(txtfact, 80), facturacionx + 5, facturaciony + 6);

            // Cuadro de QR
            const qrx = 135;
            const qry = facturaciony; // Colocamos el QR a la misma altura del cuadro de facturación
            //doc.roundedRect(qrx, qry, 35, 35, 3, 3, 'S');
            const qrCanvas = document.querySelector('canvas');
            const imgData = qrCanvas.toDataURL('image/png');
            doc.addImage(imgData, 'PNG', qrx, qry - 2, 30, 30); // Ajusta el QR dentro del cuadro
            const slogan = this.empresa.refran; // Obtén el slogan de la base de datos
            let sloganx = 80;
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
        didDrawHeader: (data: any) => {
          doc.setFontSize(11);
          const x = data.settings.margin.left;
          const y = data.cursor.y;
          doc.text('Nro', x + 60, y);
          doc.text('Cod', x + 120, y);
          doc.text('Descripcion', x + 180, y);
          doc.text('U/M', x + 240, y);
          doc.text('Cantidad', x + 300, y);
        }
      });
    };

    // Llamar a la función para agregar la tabla de detalles
    addDetailTable(doc);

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
