import { Component, ElementRef, OnInit, ViewChild } from '@angular/core';
import { Factura } from 'src/app/Models/factura/factura';
import { Usuario } from 'src/app/Models/usuario/usuario';
import { InfoComponent } from '../../objects/info/info/info.component';
import { LoadingComponent } from '../../objects/loading/loading.component';
import { NothingComponent } from '../../objects/nothing/nothing.component';
import { AlertComponent } from '../../objects/alert/alert/alert.component';
import { RangoFechas } from 'src/app/Models/rangofechas/rango-fechas';
import * as moment from 'moment';
import { jsPDF } from 'jspdf';
import 'jspdf-autotable';
import * as saveAs from 'file-saver';
import { Router } from '@angular/router';
import { AuthService } from 'src/app/Service/auth.service';
import { DataService } from 'src/app/Service/data.service';
import { Cliente } from 'src/app/Models/cliente/cliente';
import { HttpResponse } from '@angular/common/http';
import { AlertType } from 'src/app/Models/alert/alert-type';
import { DatePipe } from '@angular/common';
import { DetalleFactura } from 'src/app/Models/factura/detallefactura/detalle-factura';
import { Filtro } from 'src/app/Models/filtro/filtro';
import { PrintVentasDiariasComponent } from '../../print-ventas-diarias/print-ventas-diarias.component';
import { ReporteVentasCajaComponent } from '../../reporte-ventas-caja/reporte-ventas-caja.component';

@Component({
  selector: 'app-ventas',
  templateUrl: './ventas.component.html',
  styleUrls: ['./ventas.component.css'],
  providers: [DatePipe]
})
export class VentasComponent implements OnInit {

  @ViewChild('btnclose', null) btnclose: ElementRef;
  @ViewChild('btnshow', null) btnshow: ElementRef;
  @ViewChild(AlertComponent, null) alert: AlertComponent;
  @ViewChild(LoadingComponent, null) loading: LoadingComponent;
  @ViewChild(NothingComponent, null) public nothing: NothingComponent;
  @ViewChild(InfoComponent, null) info: InfoComponent;
  @ViewChild(VentasComponent, null) impventas: VentasComponent;
  @ViewChild(PrintVentasDiariasComponent, null) print_ventasdiarias: PrintVentasDiariasComponent;
  @ViewChild(ReporteVentasCajaComponent, null) print_ventasdiariascaja: ReporteVentasCajaComponent;
  public usuario: Usuario = new Usuario();
  public rangofechas: RangoFechas = new RangoFechas();
  public tipoinforme = 0;
  public funcion: Function = null;
  public isShow: boolean = false;
  public pagina: number = 0;
  public modal = "modal-lg";
  public zindex: number = 10000;
  public cliente: Cliente = new Cliente;
  public listclientes: Cliente[] = [];
  public alertType: AlertType = new AlertType();
  public facturas: Factura[] = [];
  public detfactus: DetalleFactura[] = [];
  public totalventas: number = 0;
  public totalefectivo: number = 0;
  public totaltarjetas: number = 0;
  public sumacantidad: number = 0;
  public sumatotalSoles: number = 0;
  public sumatotalDolares: number = 0;
  public empresa: any;
  public pagventas: any = 0;
  public today = new Date();
  totalVentasSoles = 0;
  totalVentasDolares = 0;
  totalValorvtaSoles = 0;
  totalImpinafecSoles = 0;
  totalImpnogrvSoles = 0;
  totalIgvSoles = 0;
  totalValorvtaDolares = 0;
  totalImpinafecDolares = 0;
  totalImpnogrvDolares = 0;
  totalIgvDolares = 0;
  public fechaHoraActual: Date = new Date()

  totalesPorPago: Record<string, { PEN: number; USD: number }> = {}; filtro: Filtro = new Filtro()
  formapagos: any[] = [];
  constructor(private data: DataService, private datePipe: DatePipe, private route: Router, private auth: AuthService) { }


  ngOnInit() {
    this.getClientes();
    this.getEmpresa()

  }

  async Ventas() {

    await this.GetData();
    // Llama a GetTotalVentas solo después de que GetData se haya completado
    await this.GetTotalVentas();
  }

  async VentasDetallado() {

    await this.GetDataDet();
    // Llama a GetTotalVentas solo después de que GetData se haya completado
    await this.GetTotalVentasDet();
  }

  public show(affterfunction: Function = null) {
    this.funcion = affterfunction;
    this.isShow = true;
    this.showTab(1);
    this.setInitialDates();
    setTimeout(() => {
      this.btnshow.nativeElement.click();
      this.info.hide();
    }, 10);
  }

  showTab(i) {
    this.pagina = i;
    if (this.pagina == 1) { this.modal = 'modal-lg'; }
    else { this.modal = ''; }
  }


  setInitialDates() {
    const today = new Date();
    this.rangofechas.fecfin = this.formatearFechas(today);

    // Obtener el primer día del mes
    const firstDayOfMonth = new Date(today.getFullYear(), today.getMonth(), 1);
    this.rangofechas.fecini = this.formatearFechas(firstDayOfMonth);
  }

  formatearFechas(fecha) {
    const parsedDate = moment(fecha, 'DD-MM-YYYY');
    fecha = parsedDate.format('YYYY-MM-DD');
    return fecha;
  }

  setRango() {
    let fechainicio = this.formatearFechas(this.rangofechas.fecini);
    let fechafin = this.formatearFechas(this.rangofechas.fecfin);
    this.rangofechas.fecini = fechainicio;
    this.rangofechas.fecfin = fechafin;
  }

  getEmpresa() {
    this.data.GetSimple(this.data.api.empresa).subscribe(r => {
      //console.log("Empresa:", r);
      this.empresa = r[0];
    }), (error) => {
      console.log(error);

    };
  }

  async GetData() {
    try {
      // 1) Cargar métodos de pago
      this.formapagos = await this.getFormaPagos();

      // 2) Cargar facturas
      const respuesta = await this.data.PrintP(this.data.api.factura, this.rangofechas);
      this.facturas = Array.isArray(respuesta) ? respuesta : [];

      // 3) Inicializar totales
      this.totalVentasSoles = 0;
      this.totalValorvtaSoles = 0;
      this.totalImpinafecSoles = 0;
      this.totalImpnogrvSoles = 0;
      this.totalIgvSoles = 0;
      this.totalVentasDolares = 0;
      this.totalValorvtaDolares = 0;
      this.totalImpinafecDolares = 0;
      this.totalImpnogrvDolares = 0;
      this.totalIgvDolares = 0;
      this.totalesPorPago = {};

      // 4) Recorrer facturas y acumular
      this.facturas.forEach(f => {
        // Convertir a números
        if (f.estado === 'ANU') {
          f.total     = 0;
          f.valorvta  = 0;
          f.impinafec = 0;
          f.impnogrv  = 0;
          f.igvt      = 0;
        } else {
          // 1) Aplicar negativo en caso de NCR, o convertir a número normal
          f.total     = f.documen === 'NCR' ? -f.total     : +f.total;
          f.valorvta  = f.documen === 'NCR' ? -f.valorvta  : +f.valorvta;
          f.impinafec = f.documen === 'NCR' ? -f.impinafec : +f.impinafec;
          f.impnogrv  = f.documen === 'NCR' ? -f.impnogrv  : +f.impnogrv;
          f.igvt      = f.documen === 'NCR' ? -f.igvt      : +f.igvt;
        }

        // Totales generales
        if (f.moneda == 'PEN') {
          this.totalVentasSoles += f.total;
          this.totalValorvtaSoles += f.valorvta;
          this.totalImpinafecSoles += f.impinafec;
          this.totalImpnogrvSoles += f.impnogrv;
          this.totalIgvSoles += f.igvt;
        } else if (f.moneda == 'USD') {
          this.totalVentasDolares += f.total;
          this.totalValorvtaDolares += f.valorvta;
          this.totalImpinafecDolares += f.impinafec;
          this.totalImpnogrvDolares += f.impnogrv;
          this.totalIgvDolares += f.igvt;
        }


        // Total por código de forma de pago
        const cod = f.tarjeta;
        let monto = 0;

        if (cod) {
          if (cod === '10') {
            monto = parseFloat(f.efectivo.toString()) || 0;
          } else {
            monto = parseFloat(f.tarjetachq.toString()) || 0;
          }

          // this.totalesPorPago[cod] = (this.totalesPorPago[cod] || 0) + monto;

          if (f.documen === 'NCR') {
            monto = -monto;
          }

          if (f.estado === 'ANU') {
            monto = 0
          }

          if (!this.totalesPorPago[cod]) {
            this.totalesPorPago[cod] = { PEN: 0, USD: 0 };
          }

          if (f.moneda === 'PEN') {
            this.totalesPorPago[cod].PEN += monto;
          } else if (f.moneda === 'USD') {
            this.totalesPorPago[cod].USD += monto;
          }
        }
      });

    } catch (err) {
      console.error("Error cargando datos:", err);
    }
  }

  async GetDataDet() {
    await this.data.PrintP(this.data.api.detfactura, this.rangofechas).then(r => {
      console.log(r);
      if (r.length < 1) {
        console.error("Error");
      } else {
        this.detfactus = r;
        this.detfactus.forEach((det:any) => {
          det.idfactura.documen && det.idfactura.documen === 'NCR' ? det.impnetoct = -det.impnetoct : det.impnetoct = +det.impnetoct;
        });
      }
    }).catch(e => { console.log(e) });
  }

  async getFormaPagos() {
    return this.data.AsyncGetSimple(this.data.api.mediopago)
  }

  async GetTotalVentas() {
    this.facturas.forEach(factura => {
      this.totalventas += +factura.total
      this.totalefectivo += +factura.efectivo
      this.totaltarjetas += +factura.tarjetachq
    });
  }

  async GetTotalVentasDet() {
    this.sumacantidad = 0;
    this.sumatotalSoles = 0;
    this.sumatotalDolares = 0;

    this.detfactus.forEach(detalle => {
      // 1) Sumar cantidades (no varía por moneda)
      this.sumacantidad += +detalle.cantidad;

      // 2) Tomar importe neto y aplicarle signo si es NCR
      let importe = +detalle.impnetoct;
      const factura: any = detalle.idfactura;
       // tu objeto cabecera
      
      if (factura.estado === 'ANU') {
        importe = 0;
      }
      
      // 3) Sumar al total según la moneda de la factura
      if (factura.moneda === 'PEN') {
        this.sumatotalSoles += importe;
      } else if (factura.moneda === 'USD') {
        this.sumatotalDolares += importe;
      }
    });

  }

  async imprimirVenta() {
    this.loading.show("Generando...")
    console.log(this.rangofechas);
    const myobj = JSON.stringify(this.rangofechas);
    console.log(myobj);
    this.facturas = []
    this.detfactus = []
    this.sumatotalSoles = 0
    this.sumatotalDolares = 0
    this.sumacantidad = 0
    this.totalefectivo = 0
    this.totaltarjetas = 0
    this.totalventas = 0
    if (this.tipoinforme == 1) {
      
      await this.VentasDetallado()
      setTimeout(() => {
        this.printerVentasDetallado();
        this.loading.hide()
        // Llama a printer después de 2 segundos
      }, 1500);
    } else if (this.tipoinforme == 0) {

      await this.Ventas()
      setTimeout(() => {
        this.printerVentas();
        this.loading.hide() // Llama a printer después de 2 segundos
      }, 1500);

    } else if (this.tipoinforme == 2) {
      console.log(this.rangofechas);

      this.filtro.fecini = this.rangofechas.fecini
      this.filtro.fecfin = this.rangofechas.fecfin
      this.filtro.idsucursal = this.data.getSucursalId()

      if (!this.filtro.fecini || !this.filtro.fecfin) {
        this.data.notify("Seleccione fecha de inicio y fin", "Error", this.alertType.error);
        return
      }

      this.filtro.idsucursal = this.data.getSucursalId()
      this.filtro.idpersonal = this.data.getPersonalId()
      const respuesta = this.print_ventasdiarias.GetData(this.filtro);
      this.loading.hide()
    } else if (this.tipoinforme == 3) {
      console.log(this.rangofechas);

      this.filtro.fecini = this.rangofechas.fecini
      this.filtro.fecfin = this.rangofechas.fecfin
      this.filtro.idsucursal = this.data.getSucursalId()

      if (!this.filtro.fecini || !this.filtro.fecfin) {
        this.data.notify("Seleccione fecha de inicio y fin", "Error", this.alertType.error);
        return
      }

      this.filtro.idsucursal = this.data.getSucursalId()
      this.filtro.idpersonal = this.data.getPersonalId()
      const respuesta = this.print_ventasdiariascaja.GetData(this.filtro);
      this.loading.hide()
    }
  }



  async getClientes() {
    console.log("obteniendo clientes");
    await this.data.AsyncGetSimple(this.data.api.cliente).then(r => {
      this.listclientes = r;
    })
  }

  close() {
    this.btnclose.nativeElement.click();
  }

  printerVentas() {
    const doc = new jsPDF('landscape');
    const titulo = { text: 'INFORME DE VENTAS', x: 120, y: 20 };


    // Función para agregar encabezado en cada página
    const addHeader = () => {
      doc.setFontSize(14);
      doc.text(titulo.text, titulo.x, titulo.y);
      const textWidth = doc.getTextWidth(titulo.text);  // Obtener el ancho del texto
      const lineY = titulo.y + 1;  // Posición Y de la línea (1 unidad por debajo del texto)

      doc.setLineWidth(0.5);  // Establecer el grosor de la línea
      doc.line(titulo.x, lineY, titulo.x + textWidth, lineY);
      doc.setFontSize(11);
      doc.text(`Del periodo ${this.formatFecha(this.rangofechas.fecini, 'dd-MM-yyyy')} al periodo ${this.formatFecha(this.rangofechas.fecfin, 'dd-MM-yyyy')}`, 10, 28);
      doc.text(`Generado el dia ${this.formatFecha(this.today, 'dd-MM-yyyy hh:mm')}`, 225, 28);
      if (this.empresa.logo) {
        doc.addImage(this.empresa.logo, 'PNG', 10, 8, 37.5, 7.5);
      }// Añade tu imagen
      doc.setFontSize(12);
    };

    // Columnas de la tabla

    const tableColumn = [
      'Fecha',
      'Doc',
      'Serie',
      'Número',
      'Razón Social',
      'Estado',
      'Mon',
      'Tipo de cambio',
      // inserta aquí todas las formas de pago dinámicas

      // columnas extra siempre al final
      'Gravado',
      'Inafecto',
      'No gravado',
      'IGV',

      'Total',
      ...this.formapagos.map(fp => {
        const nombre = fp.nombre;
        return nombre.length > 10 ? nombre.slice(0, 10) + '…' : nombre;
      })
    ];
    const tableRows: any[] = [];

    // Obtener filas de una tabla HTML (ejemplo)
    const rows = document.querySelectorAll('#ventas tbody tr');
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
        1: { halign: 'center', cellWidth: 10 },
        2: { halign: 'center', cellWidth: 10 },
        4: { cellWidth: 40 },
        5: { halign: 'center' },
        6: { halign: 'center' },
        7: { halign: 'right' },
        8: { halign: 'right' },
        9: { halign: 'right' },
        10: { halign: 'right' },
        11: { halign: 'right' },
        12: { halign: 'right' },
        13: { halign: 'right' },
        14: { halign: 'right' },
        15: { halign: 'right' },
        16: { halign: 'right' },
        17: { halign: 'right' },
        18: { halign: 'right' },
        19: { halign: 'right' },
        20: { halign: 'right' }
        // Alinear la columna "Cantidad" (índice 3) a la derecha
      },
      styles: {
        fontSize: 7,  // Controla el tamaño de fuente para todo el contenido de la tabla
        cellPadding: 1,  // Espaciado interno de las celdas
      },
      didDrawPage: (data: any) => {
        // Encabezado en cada página

        const pageNumber = data.pageNumber;  // Obtener el número de página
        //const pageCount = doc.getNumberOfPages();

        console.log(data.totalPages);

        if (pageNumber == 1) {
          addHeader();
        }
        const pagetext = `Página ${pageNumber} `;
        doc.setFontSize(10);
        doc.text(pagetext, 260, 15);  // Añade tu imagen
      },
      didDrawHeader: (data: any) => {
        doc.setFontSize(10);
        doc.text('Fecha', data.settings.margin.left, data.cursor.y);
        doc.text('Doc', data.settings.margin.left, data.cursor.y);
        doc.text('Serie', data.settings.margin.left, data.cursor.y);
        doc.text('Numero', data.settings.margin.left, data.cursor.y);
        doc.text('Razon Social', data.settings.margin.left + 40, data.cursor.y);
        doc.text('Estado', data.settings.margin.left + 90, data.cursor.y);
        doc.text('Moneda', data.settings.margin.left + 90, data.cursor.y);
        doc.text('Tipo de cambio', data.settings.margin.left + 90, data.cursor.y);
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

  printerVentasDetallado() {
    const doc = new jsPDF('landscape');
    const titulo = { text: 'INFORME DE VENTAS DETALLADO', x: 100, y: 20 };
    
    // Función para agregar encabezado en cada página
    const addHeader = () => {
      doc.setFontSize(14);
      doc.text(titulo.text, titulo.x, titulo.y);
      const textWidth = doc.getTextWidth(titulo.text);
      const lineY = titulo.y + 1;
      doc.setLineWidth(0.5);
      doc.line(titulo.x, lineY, titulo.x + textWidth, lineY);
      doc.setFontSize(11);
      doc.text(`Del periodo ${this.formatFecha(this.rangofechas.fecini, 'dd-MM-yyyy')} al periodo ${this.formatFecha(this.rangofechas.fecfin, 'dd-MM-yyyy')}`, 10, 28);
      doc.text(`Generado el dia ${this.formatFecha(this.today, 'dd-MM-yyyy hh:mm')}`, 225, 28);
      if (this.empresa.logo) {
        doc.addImage(this.empresa.logo, 'PNG', 10, 8, 37.5, 7.5);
      }
      doc.setFontSize(12);
    };
    
    // Columnas de la tabla
    const tableColumn = ['Fecha', 'Doc', 'Serie', 'Numero', 'Estado', 'Codigo', 'Producto', 'Unidad', 'Cantidad', 'Precio', 'Moneda', 'Total', 'Referencia'];
    const tableRows: any[] = [];
    
    // Obtener filas de una tabla HTML
    const rows = document.querySelectorAll('#ventasdetallado tbody tr');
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
        0: { cellWidth: 18 },     // Fecha
        1: { cellWidth: 12 },     // Doc
        2: { cellWidth: 12 },     // Serie
        3: { cellWidth: 15 },     // Numero
        4: { cellWidth: 15 },     // Estado
        5: { cellWidth: 15 },     // Codigo
        6: { cellWidth: 55 },     // Producto (aumentado de 40 a 55)
        7: { cellWidth: 12 },     // Unidad
        8: { halign: 'right', cellWidth: 16 },   // Cantidad
        9: { halign: 'right', cellWidth: 16 },   // Precio
        10: { cellWidth: 14 },    // Moneda
        11: { halign: 'right', cellWidth: 18 },  // Total
        12: { cellWidth: 38 }     // Referencia (aumentado de 30 a 38)
      },
      styles: {
        fontSize: 7,           // Reducido de 10 a 7
        cellPadding: 1.2,      // Aumentado de 0.8 a 1.2 para más altura
        overflow: 'linebreak',
        cellWidth: 'wrap',
        valign: 'middle'       // Centrado vertical
      },
      headStyles: {
        fontStyle: 'bold',
        fontSize: 7,           // Reducido también el encabezado
        cellPadding: 1
      },
      didDrawPage: (data: any) => {
        const pageNumber = data.pageNumber;
        addHeader();
        const pagetext = `Página ${pageNumber}`;
        doc.text(pagetext, 260, 15);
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
  }

  formatFecha(fecha: Date | string, format: string): string {
    // Formatear la fecha a 'dd-MM-yyyy'
    return this.datePipe.transform(fecha, format) || '';
  }
  GenerarExcel() {
    let ruta = ""
    let obj = {}
    this.loading.show("Generando...")
    if (this.tipoinforme == 0) {
      ruta = this.data.api.factura;
      obj = this.rangofechas
    } else if (this.tipoinforme == 1) {
      ruta = this.data.api.detfactura;
      obj = this.rangofechas
    } else if (this.tipoinforme == 2) {
      ruta = 'rep_diario';
      this.filtro.fecini = this.rangofechas.fecini;
      this.filtro.fecfin = this.rangofechas.fecfin;
      this.filtro.idsucursal = this.data.getSucursalId();
      this.filtro.idpersonal = this.data.getPersonalId();
      obj = this.filtro
    } else if (this.tipoinforme == 3) {
      ruta = 'rep_caja';
      this.filtro.fecini = this.rangofechas.fecini;
      this.filtro.fecfin = this.rangofechas.fecfin;
      this.filtro.idsucursal = this.data.getSucursalId();
      this.filtro.idpersonal = this.data.getPersonalId();
      obj = this.filtro
    } else {
      this.loading.hide();
      this.data.notify("Seleccione un tipo de informe", "Error", this.alertType.error);
      return;
    }
    this.data.GenerateExcel(ruta, obj).subscribe(r => {
      console.log(r);

      if (r.download_url) {
        window.open(this.data.api.apiBaseUrl + 'api/download_excel' + r.download_url, '_blank');
        this.loading.hide();
        // Establecer un retraso antes de eliminar el archivo
        setTimeout(() => {
          this.data.DeleteExcel(r.download_url).subscribe(r => console.log(r));
        }, 20000); // 10000 milisegundos = 10 segundos
      }
    }, (error) => {
      this.loading.hide();
      this.data.notify("Error al generar excel", "Error", this.alertType.error);
    });
  }
}
