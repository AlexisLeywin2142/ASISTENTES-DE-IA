import { DatePipe } from '@angular/common';
import { Component, ElementRef, OnInit, ViewChild } from '@angular/core';
import { Title } from '@angular/platform-browser';
import { ActivatedRoute, Router } from '@angular/router';
import html2canvas from 'html2canvas';
import jsPDF from 'jspdf';
import 'jspdf-autotable';
import * as moment from 'moment';
import { Factura } from 'src/app/Models/factura/factura';
import { Filtro } from 'src/app/Models/filtro/filtro';
import { DetCajaIngreso } from 'src/app/Models/ingreso/detcajaing/det-caja-ingreso';
import { Ingreso } from 'src/app/Models/ingreso/ingreso';
import { Usuario } from 'src/app/Models/usuario/usuario';
import { AuthService } from 'src/app/Service/auth.service';
import { DataService } from 'src/app/Service/data.service';

@Component({
  selector: 'app-print-estado-cuenta',
  templateUrl: './print-estado-cuenta.component.html',
  styleUrls: ['./print-estado-cuenta.component.css'],
  providers: [DatePipe],
})
export class PrintEstadoCuentaComponent implements OnInit {

  public idcliente: any;
  public usuario: Usuario = new Usuario();
  public filtro: Filtro = new Filtro()
  public ingreso: Ingreso = new Ingreso()
  public estadoCuenta: any;
  public total: number = 0;
  public lista_detalles: DetCajaIngreso[] = []
  public empresa: any;
  public fechaHoraActual: Date = new Date()

  public pagventas: any = 0;
  @ViewChild('pagina', null) public pagina: ElementRef;
  deudaVencida: number = 0;
  deudaPorVencer: number = 0;
  constructor(private title: Title,private datePipe: DatePipe, private data: DataService,  private auth: AuthService, private route: ActivatedRoute, private router: Router, private activatedRoute: ActivatedRoute) { }

  ngOnInit() {
    this.idcliente = this.route.snapshot.paramMap.get('idcliente');
    this.GetEstadoCuenta()
    this.getEmpresa()
  }

  public isbutton: Boolean = true;
  click: boolean = false;
  // async print() {
  //   const doc = new jsPDF({ orientation: 'p', unit: 'px', format: [820, this.pagina.nativeElement.offsetHeight + 80] });
  //   doc.setDisplayMode('');
  //   let html = this.pagina.nativeElement;
  //   await doc.html(this.pagina.nativeElement, { margin: 0, x: 0, y: 0 });
  //   var blobPDF = new Blob([], { type: 'application/pdf' });
  //   var blobUrl = URL.createObjectURL(blobPDF);  //<--- THE ERROR APPEARS HERE
  //   console.log(blobUrl);
  //   window.open(blobUrl);  // will open a new tab
  //   doc.autoPrint({ variant: 'non-conform' });
  //   doc.save("informe_liquidacion.pdf");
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

  printerEstadoCuenta() {
    const doc = new jsPDF();
    const titulo = { text: 'ESTADO DE CUENTA', x: 80, y: 25 };


    // Función para agregar encabezado en cada página
    const addHeader = () => {
      doc.setFontSize(14);
      doc.text(titulo.text, titulo.x, titulo.y);
      const textWidth = doc.getTextWidth(titulo.text);  // Obtener el ancho del texto
      const lineY = titulo.y + 1;  // Posición Y de la línea (1 unidad por debajo del texto)

      doc.setLineWidth(0.5);  // Establecer el grosor de la línea
      doc.line(titulo.x, lineY, titulo.x + textWidth+1, lineY);
      doc.setFontSize(9);
      //cuadro deuda total
      doc.setLineWidth(0.5);
      const deudax = 10; // posición X inicial
      const deuday = 200;
      doc.rect(deudax, deuday, 100, 20); // dibujar el rectángulo con ancho y alto

      // Establecer el tamaño de la fuente
      doc.setFontSize(10);

      // Insertar el texto dentro del recuadro
      doc.text(`DEUDA VENCIDA AL ${this.formatFecha(this.fechaHoraActual,'dd-MM-yyy')}: ${this.deudaVencida}`, deudax + 2, deuday + 5);  // Ajustar el posicionamiento del texto
      doc.text(`DEUDA POR VENCER AL ${this.formatFecha(this.fechaHoraActual,'dd-MM-yyy')}: ${this.deudaPorVencer}`, deudax + 2, deuday + 10);
      doc.text(`TOTAL DEUDA: ${this.deudaVencida + this.deudaPorVencer}`, deudax + 2, deuday + 15);
      
      
      const razonsocial = doc.splitTextToSize(this.empresa.razonsocial.length > 80 
        ? this.empresa.razonsocial.substring(0, 80) + '...' 
        : this.empresa.razonsocial, 60);
      doc.text(razonsocial, 10, 23); 
      doc.text(this.empresa.ruc, 10, 35); 
      doc.text(`Generado el dia 12-12-2024}`, 150, 28);
      if (this.empresa.logo) {
        doc.addImage(this.empresa.logo, 'PNG', 10, 8, 37.5, 7.5); 
      } // Añade tu imagen  // Añade tu imagen
      doc.setFontSize(10);
      doc.setLineWidth(0.5);
      //añadir cuadro cuenta
      const xPos = 60; // posición X inicial
      const yPos = 250;
      doc.rect(xPos, yPos, 80, 20); // dibujar el rectángulo con ancho y alto

      // // Establecer el tamaño de la fuente
      doc.setFontSize(10);

      // Insertar el texto dentro del recuadro
      const razso = doc.splitTextToSize(this.empresa.razonsocial,20)
      doc.text(`${this.empresa.banco}`, xPos + 2, yPos + 5);  // Ajustar el posicionamiento del texto
      doc.text(`CTA. CTE. ${this.empresa.cuenta}`, xPos + 2, yPos + 10);
      doc.text(`CCI. ${this.empresa.cci}`, xPos + 2, yPos + 15);
      
    };
    doc.setFontSize(11);
    doc.text(this.estadoCuenta.nombre, 10, 42); 
    doc.setFontSize(9);
    const cliente_direccion = doc.splitTextToSize(this.estadoCuenta.direccion.length > 100 
      ? this.estadoCuenta.direccion.substring(0, 100) + '...' 
      : this.estadoCuenta.direccion, 60);

    doc.text(cliente_direccion, 10, 48); 
    doc.setFontSize(9)
    doc.text(`Fecha: ${this.formatFecha(this.fechaHoraActual,'dd-MM-yyyy')}`, 120, 42); 
    doc.text(`Parma: ${this.estadoCuenta.idcliente}`, 120, 46); 
    doc.text(`RUC: ${this.estadoCuenta.documento}`, 120, 50); 
    doc.text(`Contacto: ${this.estadoCuenta.contacto}`, 120, 54); 
    doc.text(`Telefono: ${this.estadoCuenta.telefono?this.estadoCuenta.telefono:''}`, 150, 42); 
    doc.text(`Email: ${this.estadoCuenta.email?this.estadoCuenta.email:''}`, 150, 46); 
    doc.text(`Vendedor: ${this.estadoCuenta.facturas[0].vendedor?this.estadoCuenta.facturas[0].vendedor:''}`, 150, 50); 
    

    // Columnas de la tabla
    const tableColumn = ['N° de Factura', 'Fecha', 'Fecha de Vencimiento', 'Importe', 'Días Vencidos', 'Ubicación', 'Producto', 'Estado'];
    const tableRows: any[] = [];

    // Obtener filas de una tabla HTML (ejemplo)
    const rows = document.querySelectorAll('#ECfacturas tbody tr');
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
      startY: 60,
      //endY:80,
      margin: { horizontal: 10, top:50,bottom:100 },
      theme: 'grid',
      columnStyles: {
        8: { halign: 'right' }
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
        doc.text(pagetext, 180, 15);  // numero de pagina
      },
      didDrawHeader: (data: any) => {
        doc.setFontSize(12);
        doc.text('N° de factura', data.settings.margin.left, data.cursor.y);
        doc.text('Fecha', data.cursor.x + 50, data.cursor.y);
        doc.text('Fecha de Vencimiento', data.cursor.x + 120, data.cursor.y);
        doc.text('Importe', data.cursor.x + 190, data.cursor.y);
        doc.text('Días Vencidos', data.cursor.x + 260, data.cursor.y);
        doc.text('Ubicación', data.cursor.x + 330, data.cursor.y);
        doc.text('Producto', data.cursor.x + 400, data.cursor.y);
        doc.text('Estado', data.cursor.x + 470, data.cursor.y);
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

  formatFecha(fecha: Date | string,format:string): string {
    // Formatear la fecha a 'dd-MM-yyyy'
    return this.datePipe.transform(fecha, format) || '';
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

  GetEstadoCuenta() {
    this.filtro.idcliente = this.idcliente
    this.data.Post('estadocuenta', this.filtro).subscribe(r => {
      console.log(r);
      this.estadoCuenta = r;
      this.GetDeudas()
    }, (e) => {
      console.log(e.error);
    })
  }

  getEmpresa() {
    this.data.GetSimple(this.data.api.empresa).subscribe(r => {
      console.log("Empresa:", r);
      this.empresa = r[0];
    }), (error) => {
      console.log(error);

    };
  }

  GetDiasVencidos(fvcto) {
    const fechaActual = moment(this.fechaHoraActual, 'YYYY-MM-DD');
    const fechaVencimiento = moment(fvcto);

    // Calcular la diferencia en días
    return fechaActual.diff(fechaVencimiento, 'days');
  }

  IsVencido(fvcto) {
    const fechaActual = moment(this.fechaHoraActual, 'YYYY-MM-DD');
    const fechaVencimiento = moment(fvcto);
    const res = fechaActual.diff(fechaVencimiento, 'days');
    // Calcular la diferencia en días
    return res <= 0?'Por vencer':'Vencido';
  }

  GetDeudas(){
    this.estadoCuenta.facturas.forEach(factura => {
      const fechaVencimiento = new Date(factura.fvcto);
    
      if (fechaVencimiento < this.fechaHoraActual) {
        // Si la fecha de vencimiento ya pasó
        this.deudaVencida += +factura.saldo;
        console.log("Deuda Vencida",this.deudaVencida);
        
      } else {
        // Si la fecha de vencimiento es futura o es hoy
        this.deudaPorVencer += +factura.saldo;
        console.log("Deuda a vencer",this.deudaPorVencer);
        
      }
    });
  }

  GetTotal(listafacturas: Factura[]) {
    let sumatotal = 0;
    if (listafacturas) {
      listafacturas.forEach(element => {
        if (element.documen == 'NCR') {
          sumatotal -= (+element.saldo)
        } else {
          sumatotal += (+element.saldo)
        }
      });
    }
    return sumatotal
  }



}
