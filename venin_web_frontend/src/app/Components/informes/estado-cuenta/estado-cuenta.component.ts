import { Component, ElementRef, OnInit, ViewChild } from '@angular/core';
import { jsPDF } from 'jspdf';
import 'jspdf-autotable';
import { Router } from '@angular/router';
import { Filtro } from 'src/app/Models/filtro/filtro';
import { Usuario } from 'src/app/Models/usuario/usuario';
import { AuthService } from 'src/app/Service/auth.service';
import { DataService } from 'src/app/Service/data.service';
import { InfoComponent } from '../../objects/info/info/info.component';
import { Cliente } from 'src/app/Models/cliente/cliente';
import { ModalComponent } from '../../objects/modal/modal/modal.component';
import { AlertComponent } from '../../objects/alert/alert/alert.component';
import { DatePipe } from '@angular/common';
import * as moment from 'moment';
import { Factura } from 'src/app/Models/factura/factura';
import { DetCajaIngreso } from 'src/app/Models/ingreso/detcajaing/det-caja-ingreso';
import { LoadingComponent } from '../../objects/loading/loading.component';
import { ALertOption } from 'src/app/Models/alert/alert-option';

@Component({
  selector: 'app-estado-cuenta',
  templateUrl: './estado-cuenta.component.html',
  styleUrls: ['./estado-cuenta.component.css'],
  providers: [DatePipe],
})
export class EstadoCuentaComponent implements OnInit {
  @ViewChild('btnclose', null) btnclose: ElementRef;
  @ViewChild('btnshow', null) btnshow: ElementRef;
  @ViewChild(InfoComponent, null) info: InfoComponent;
  @ViewChild(LoadingComponent, null) loading: LoadingComponent;
  @ViewChild(AlertComponent, null) alert: AlertComponent;
  public usuario: Usuario = new Usuario();
  public filtro: Filtro = new Filtro();
  public tipoinforme: string = "0";
  public funcion: Function = null;
  public isShow: boolean = false;
  public pagina: number = 0;
  public modal = "modal-lg";
  public zindex: number = 10000;
  public clientes: Cliente[] = []
  public pagventas:any = 0;
  public today = new Date();
  public totalcreditos = 0
  public estadoCuenta: any;
  deudaVencida: number = 0;
  deudaPorVencer: number = 0;
  public listacreditos: any[] = []
  public fechaHoraActual: Date = new Date()
  public empresa: any;
  constructor(private data: DataService,private datePipe: DatePipe, private route: Router, private auth: AuthService) { }

  ngOnInit() {
  }

  public show(affterfunction: Function = null) {
    this.funcion = affterfunction;
    this.isShow = true;
    this.showTab(1);
    this.getEmpresa()
    setTimeout(() => {
      this.btnshow.nativeElement.click();
      this.getClientes();
      this.info.hide();
    }, 10);
  }

  

  getEmpresa() {
    this.data.GetSimple(this.data.api.empresa).subscribe(r => {
      console.log("Empresa:", r);
      this.empresa = r[0];
    }), (error) => {
      console.log(error);

    };
  }

  GetEstadoCuenta() {
    this.data.Post('estadocuenta', this.filtro).subscribe(r => {
      console.log(r);
      this.estadoCuenta = r;
      this.GetDeudas()
    }, (e) => {
      console.log(e.error);
    })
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
  //CreditosaCobrar
  GetCreditosPorCobrar() {
    this.data.Post('creditosacobrar', this.filtro).subscribe(r => {
      console.log(r);
      this.listacreditos = r;
      this.GetTotalCreditos(this.listacreditos)
    }, (e) => {
      console.log(e.error);
    })
  }

  GetDiasVencidos(fvcto){
    const fechaActual = moment(this.fechaHoraActual, 'YYYY-MM-DD');
      const fechaVencimiento = moment(fvcto);

      // Calcular la diferencia en días
      return fechaActual.diff(fechaVencimiento, 'days');
  }

  GetTotalCreditos(listafacturas:Factura[]){
    let sumatotal = 0;
    if (listafacturas) {
      listafacturas.forEach(element => {
        if (element.documen == 'NCR') {
          sumatotal-=(+element.saldo)
        }else{
          sumatotal+=(+element.saldo)}
      });
    }
    this.totalcreditos = sumatotal
    
  }
  


  async getClientes() {
    console.log("obteniendo clientes");
    await this.data.AsyncGetSimple(this.data.api.cliente).then(r => {
      this.clientes = r;
      console.log('Clientes obtenidos', r);

    })
  }

  showTab(i) {
    this.pagina = i;
    if (this.pagina == 1) { this.modal = 'modal-lg'; }
    else { this.modal = ''; }
  }

  close() {
    this.btnclose.nativeElement.click();
  }

  imprimirDoc() {
    console.log("redirigiendo");

    switch (this.tipoinforme) {
      case '0':
        
        //this.route.navigate(['printer/estadocuenta/' + this.filtro.idcliente]);
        this.deudaVencida = 0
        this.deudaPorVencer = 0
        
        this.GetEstadoCuenta()
        setTimeout(() => {
          this.printerEstadoCuenta(); // Llama a printer después de 2 segundos
        }, 1500);
        break;
      case '1':
        this.filtro = new Filtro();
        this.route.navigate(['printer/listaestados']);
        break;
      case '2':
        //this.route.navigate(['printer/creditosacobrar']);
        this.totalcreditos = 0
        this.GetCreditosPorCobrar()
        setTimeout(() => {
          this.printerCreditos(); // Llama a printer después de 2 segundos
        }, 1500);
        break;
      default:
        break;
    }
  }

  GenerarExcel() {
    this.data.GenerateExcel('creditosacobrar', this.filtro).subscribe(r => {
      console.log(r);

      if (r.download_url) {
        window.open(this.data.api.apiBaseUrl + 'api/download_excel' + r.download_url, '_blank');
        setTimeout(() => {
          this.data.DeleteExcel(r.download_url).subscribe(r => console.log(r));
        }, 20000);
      }
    }, (error) => {
      this.data.notify("Error al generar excel", "Error", this.data.alertType.error);
    });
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
      doc.text(`Generado el dia 12-12-2024`, 150, 28);
      if (this.empresa.logo) {
        doc.addImage(this.empresa.logo, 'PNG', 10, 8, 37.5, 7.5); 
      } // Añade tu imagen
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
    doc.text(`Vendedor: ${this.estadoCuenta.facturas.length > 0?this.estadoCuenta.facturas[0].vendedor:''}`, 150, 50); 
    

    // Columnas de la tabla
    const tableColumn = ['N° de Factura', 'Doc', 'Fecha', 'Fecha de Vencimiento', 'Importe', 'Días Vencidos', 'Ubicación', 'Producto', 'Estado'];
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
        doc.text('Doc', data.settings.margin.left, data.cursor.y);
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
  printerCreditos() {
    const doc = new jsPDF('landscape');
    const titulo = { text: 'CREDITOS POR COBRAR', x: 120, y: 25 };


    // Función para agregar encabezado en cada página
    const addHeader = () => {
      doc.setFontSize(14);
      doc.text(titulo.text, titulo.x, titulo.y);
      const textWidth = doc.getTextWidth(titulo.text);  // Obtener el ancho del texto
      const lineY = titulo.y + 1;  // Posición Y de la línea (1 unidad por debajo del texto)

      doc.setLineWidth(0.5);  // Establecer el grosor de la línea
      doc.line(titulo.x, lineY, titulo.x + textWidth, lineY);
      doc.setFontSize(9);
      
      
      const razonsocial = doc.splitTextToSize(this.empresa.razonsocial.length > 80 
        ? this.empresa.razonsocial.substring(0, 80) + '...' 
        : this.empresa.razonsocial, 80);
      doc.text(razonsocial, 10, 23); 
      doc.text(this.empresa.ruc, 10, 30); 
      doc.text(`Generado el dia ${this.formatFecha(this.today, 'dd-MM-yyyy hh:mm')}`, 220, 28);
      if (this.empresa.logo) {
        doc.addImage(this.empresa.logo, 'PNG', 10, 8, 37.5, 7.5); 
      } // Añade tu imagen
      doc.setFontSize(12);
    };

    // Columnas de la tabla

    const tableColumn = ['Cliente', 'Fecha', 'Tipo doc', 'Serie', 'Numero', 'Fecha vencimiento', 'Dias vencidos', 'Moneda', 'Saldo Pendiente', 'Producto', 'Cantidad', 'Unidad'];
    const tableRows: any[] = [];

    // Obtener filas de una tabla HTML (ejemplo)
    const rows = document.querySelectorAll('#creditosacobrar tbody tr');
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
        doc.text(pagetext, 225, 15);  // numero de pagina
      },
      didDrawHeader: (data: any) => {
        doc.setFontSize(12);
        doc.text('Cliente', data.settings.margin.left, data.cursor.y);
        doc.text('Fecha', data.settings.margin.left, data.cursor.y);
        doc.text('Tipo doc', data.settings.margin.left + 30, data.cursor.y);
        doc.text('Serie', data.settings.margin.left + 70, data.cursor.y);
        doc.text('Numero', data.settings.margin.left + 110, data.cursor.y);
        doc.text('Fecha vencimiento', data.settings.margin.left + 150, data.cursor.y);
        doc.text('Dias vencidos', data.settings.margin.left + 200, data.cursor.y);
        doc.text('Moneda', data.settings.margin.left + 240, data.cursor.y);
        doc.text('Saldo Pendiente', data.settings.margin.left + 280, data.cursor.y);
        doc.text('Producto', data.settings.margin.left + 320, data.cursor.y);
        doc.text('Cantidad', data.settings.margin.left + 360, data.cursor.y);
        doc.text('Unidad', data.settings.margin.left + 400, data.cursor.y);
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
  IsVencido(fvcto) {
    const fechaActual = moment(this.fechaHoraActual, 'YYYY-MM-DD');
    const fechaVencimiento = moment(fvcto);
    const res = fechaActual.diff(fechaVencimiento, 'days');
    // Calcular la diferencia en días
    return res <= 0?'Por vencer':'Vencido';
  }

  EnviarCorreo() {
    if (this.tipoinforme == '1') {
      this.data.GetSimple('email_estadocuenta_general').subscribe(r => {
        console.log(r);
        const clientesNotificados = r.clientes_notificados;

        // Convertir la lista a un string con saltos de línea
        const clientesNotificadosStr = clientesNotificados.map(cliente =>
          `Nombre: ${cliente.nombre}, Email: ${cliente.email}`
        ).join('<br>');

        //console.log(clientesNotificadosStr);
        this.alert.show('Clientes notificados:'+'<br>'+clientesNotificadosStr,2,25000)
        

      }, (error) => {
        console.log(error);
      })
    } else {
      this.data.GetFromId('email_estado_cuenta', this.filtro.idcliente.toString()).subscribe(r => {
        console.log(r);

      }, (error) => {
        console.log(error);
      })
    }
  }

  SendEstadoCuenta() {
    this.loading.show('Enviando correo');
    this.deudaVencida = 0
        this.deudaPorVencer = 0
        this.GetEstadoCuenta()
        setTimeout(() => {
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
      } // Añade tu imagen // Añade tu imagen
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
    doc.text(`Vendedor: ${this.estadoCuenta.facturas.length > 0?this.estadoCuenta.facturas[0].vendedor:''}`, 150, 50); 
    

    // Columnas de la tabla
    const tableColumn = ['N° de Factura', 'Doc', 'Fecha', 'Fecha de Vencimiento', 'Importe', 'Días Vencidos', 'Ubicación', 'Producto', 'Estado'];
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
        doc.text('Doc', data.settings.margin.left, data.cursor.y);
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
    //doc.autoPrint({ variant: 'non-conform' });

    const blob = doc.output('blob');
    const opt:ALertOption = new ALertOption() 
    
    this.data.enviarPDF(blob, this.filtro.idcliente).subscribe(
      response => {
        console.log("PDF enviado exitosamente:", response);
        this.data.notify('Correo enviado exitosamente','Exito',this.data.alertType.success,opt,()=>{this.loading.hide();});
      },
      error => {
        this.data.notify('Error al enviar el correo','Error',this.data.alertType.warning,opt,()=>{this.loading.hide();});
      }
    ); // Llama a printer después de 2 segundos
        }, 1500);
    

  }

}
