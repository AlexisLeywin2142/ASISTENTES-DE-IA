import { Component, ElementRef, OnInit, ViewChild, ViewEncapsulation } from '@angular/core';
import { Title } from '@angular/platform-browser';
import { ActivatedRoute, Router } from '@angular/router';

import * as pdfMake from 'pdfmake/build/pdfmake';
import * as pdfFonts from 'pdfmake/build/vfs_fonts';
import { Factura } from 'src/app/Models/factura/factura';
import { PrintDetail } from 'src/app/Models/print/print-detail';
import { PrintHeader } from 'src/app/Models/print/print-header';
import { RangoFechas } from 'src/app/Models/rangofechas/rango-fechas';
import { AuthService } from 'src/app/Service/auth.service';
import { DataService } from 'src/app/Service/data.service';
import * as moment from 'moment';
import { jsPDF } from 'jspdf';
import 'jspdf-autotable';
import { DatePipe } from '@angular/common';

pdfMake.vfs = pdfFonts.pdfMake.vfs;

@Component({
  selector: 'app-print-ventas',
  templateUrl: './print-ventas.component.html',
  styleUrls: ['./print-ventas.component.css'],
  providers: [DatePipe],
  encapsulation: ViewEncapsulation.None,
})
export class PrintVentasComponent implements OnInit {

  constructor(private title: Title, private data: DataService, private datePipe: DatePipe, private auth: AuthService, private route: ActivatedRoute, private router: Router, private activatedRoute: ActivatedRoute) { }
  facturaId: string = '0';
  public cabecera: PrintHeader = new PrintHeader();
  public detalle: PrintDetail[] = [];
  public facturas: Factura[] = [];
  public totalventas: number = 0;
  public totalefectivo: number = 0;
  public totaltarjetas: number = 0;
  public fechaHoraActual: Date = new Date()
  public rangofechas: RangoFechas = new RangoFechas();
  public today = new Date();

  public empresa: any;
  public pagventas: any = 0;
  @ViewChild('pagina', null) public pagina: ElementRef;
  async ngOnInit() {
    this.title.setTitle('Informe de ventas');
    // this.activatedRoute.queryParams.subscribe(p => {
    //   console.log(p);
    //   if (p['data']) {
    //     const jsonObjeto = p['data'];
    //     this.rangofechas = JSON.parse(jsonObjeto);
    //   }
    // });

    this.getEmpresa()
    this.rangofechas = this.data.getFechas();
    console.log(this.rangofechas);
    await this.GetData().then(() => this.GetTotalVentas());
  }

  formatFecha(fecha: Date | string,format:string): string {
    // Formatear la fecha a 'dd-MM-yyyy'
    return this.datePipe.transform(fecha, format) || '';
  }

  printer() {
    const doc = new jsPDF();
    const titulo = {text:'INFORME DE VENTAS',x: 80, y: 20};
    

    // Función para agregar encabezado en cada página
    const addHeader = () => {
      doc.setFontSize(14);
      doc.text(titulo.text, titulo.x, titulo.y);
      const textWidth = doc.getTextWidth(titulo.text);  // Obtener el ancho del texto
      const lineY = titulo.y + 1;  // Posición Y de la línea (1 unidad por debajo del texto)
      
      doc.setLineWidth(0.5);  // Establecer el grosor de la línea
      doc.line(titulo.x, lineY, titulo.x + textWidth, lineY); 
      doc.setFontSize(11);
      doc.text(`Del periodo ${this.formatFecha(this.rangofechas.fecini,'dd-MM-yyyy')} al periodo ${this.formatFecha(this.rangofechas.fecfin,'dd-MM-yyyy')}`, 10, 28);
      doc.text(`Generado el dia ${this.formatFecha(this.today,'dd-MM-yyyy hh:mm')}`, 140, 28);
      doc.addImage(this.empresa.logo, 'PNG', 10, 8, 37.5, 7.5);  // Añade tu imagen
      doc.setFontSize(12);
    };

    // Columnas de la tabla
    
    const tableColumn = ['Fecha','Doc','Serie','N°','Razon Social','Estado','Mon','Total','Tarjeta','Efectivo'];
    const tableRows: any[] = [];

    // Obtener filas de una tabla HTML (ejemplo)
    const rows = document.querySelectorAll('#contenido tbody tr');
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
      startY: 35,
      margin: { horizontal: 10, vertical: 30 },
      theme: 'grid',
      columnStyles: {
        7: { halign: 'right' },
        8: { halign: 'right' },
        9: { halign: 'right' }
          // Alinear la columna "Cantidad" (índice 3) a la derecha
      },
      styles: {
        fontSize: 10,  // Controla el tamaño de fuente para todo el contenido de la tabla
        cellPadding: 2,  // Espaciado interno de las celdas
      },
      didDrawPage: (data: any) => {
        // Encabezado en cada página
        
        const pageNumber = data.pageNumber;  // Obtener el número de página
        //const pageCount = doc.getNumberOfPages();

        console.log(data.totalPages);
        
        addHeader();  
        const pagetext = `Página ${pageNumber} `;
        doc.text(pagetext,170, 15);  // Añade tu imagen
      },
      didDrawHeader: (data: any) => {
        doc.setFontSize(12);
        doc.text('Fecha', data.settings.margin.left, data.cursor.y);
        doc.text('Doc', data.settings.margin.left, data.cursor.y);
        doc.text('Serie', data.settings.margin.left, data.cursor.y);
        doc.text('Numero', data.settings.margin.left, data.cursor.y);
        doc.text('Razon Social', data.settings.margin.left + 40, data.cursor.y);
        doc.text('Estado', data.settings.margin.left + 90, data.cursor.y);
        doc.text('Moneda', data.settings.margin.left + 90, data.cursor.y);
        doc.text('Total', data.settings.margin.left + 140, data.cursor.y);
        doc.text('Tarjetas', data.settings.margin.left + 190, data.cursor.y);
        doc.text('Efectivo', data.settings.margin.left + 240, data.cursor.y);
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
  //para tickets
  // async generatePdf() {

  //   const imageUrl = this.empresa.logo;
  //   const base64Image = await this.getBase64ImageFromURL(imageUrl);
  //   const documentDefinition = {
  //     header: function (currentPage, pageCount) {
  //       return {
  //         columns: [
  //           {
  //             image: base64Image, // Reemplaza con la ruta de tu imagen
  //             width: 80,
  //             alignment: 'left'
  //           },
  //           {
  //             stack: [
  //               { text: 'INFORME DE VENTAS', style: 'headerTitle', alignment: 'center' },
  //               { text: 'Periodo: 01-10-2024 al 23-10-2024', style: 'headerSubtitle' },
  //               { text: 'Generado el 23-10-2024 18:55', style: 'headerSubtitle', alignment: 'right' }
  //             ],
  //             margin: [0, 10, 0, 0]
  //           }
  //         ]
  //       };
  //     },
  //     content: [
  //       {
  //         style: 'tableExample',
  //         table: {
  //           headerRows: 1,
  //           widths: ['auto', 'auto', 'auto', 'auto', 'auto', 'auto', 'auto', 'auto', 'auto', 'auto'],
  //           body: [
  //             ['FECHA', 'TIPO DOC', 'SERIE', 'NUMERO', 'RAZON SOCIAL', 'ESTADO', 'MONEDA', 'TOTAL', 'TARJETAS', 'EFECTIVO'],
  //             ...this.facturas.map(item => [
  //               item.fecha,
  //               item.documen,
  //               item.serie,
  //               item.numero,
  //               item.apellidos,
  //               item.estado,
  //               item.moneda,
  //               item.total,
  //               item.tarjetachq,
  //               item.efectivo
  //             ])
  //           ]
  //         },
  //         layout: 'lightHorizontalLines', // Agrega líneas horizontales a la tabla
  //       }
  //     ],
  //     styles: {
  //       headerTitle: {
  //         fontSize: 20,
  //         bold: true,
  //         alignment: 'center'
  //       },
  //       headerSubtitle: {
  //         fontSize: 12,
  //         alignment: 'center'
  //       },
  //       tableExample: {
  //         margin: [0, 50, 15, 15],
  //         fontSize: 10
  //       }
  //     }
  //   };


  //   pdfMake.createPdf(documentDefinition).open();
  // }

  async GetData() {
    await this.data.PrintP(this.data.api.factura, this.rangofechas).then(r => {
      console.log(r);
      if (r.length < 1) {
        console.error("Error");
      } else {
        this.facturas = r;
      }
    }).catch(e => { console.log(e) });
  }

  GetTotalVentas() {
    this.facturas.forEach(factura => {
      this.totalventas += +factura.total
      this.totalefectivo += +factura.efectivo
      this.totaltarjetas += +factura.tarjetachq
    });
  }

  public isbutton: Boolean = true;
  click: boolean = false;
  


  formatDate(date: Date) {
    const options: Intl.DateTimeFormatOptions = { year: 'numeric', month: '2-digit', day: '2-digit' };
    return date.toLocaleDateString('es-PE', options);
  }



  getBase64ImageFromURL(url: string): Promise<string> {
    return fetch(url)
      .then(response => response.blob())
      .then(blob => {
        return new Promise((resolve, reject) => {
          const reader = new FileReader();
          reader.onloadend = () => resolve(reader.result as string);
          reader.onerror = reject;
          reader.readAsDataURL(blob);
        });
      });
  }



  mouseenter() {
    if (!this.click) {
      this.isbutton = true;
    } else {
      this.isbutton = false;
    }
  }

  back() {
    this.router.navigateByUrl("/");
  }
}
