import { ChangeDetectorRef, Component, ElementRef, OnInit, ViewChild } from '@angular/core';
import { Router } from '@angular/router';
import { Usuario } from 'src/app/Models/usuario/usuario';
import { AuthService } from 'src/app/Service/auth.service';
import { DataService } from 'src/app/Service/data.service';
import { InfoComponent } from '../objects/info/info/info.component';
import { LoadingComponent } from '../objects/loading/loading.component';
import { AlertComponent } from '../objects/alert/alert/alert.component';
import { Factura } from 'src/app/Models/factura/factura';
import { AddFacturaComponent } from './add-factura/add-factura.component';
import { Filtro } from 'src/app/Models/filtro/filtro';
import { Cliente } from 'src/app/Models/cliente/cliente';
import { AlertType } from 'src/app/Models/alert/alert-type';
import { ClienteDialogComponent } from '../cliente/cliente-dialog/cliente-dialog.component';
import { Title } from '@angular/platform-browser';
import * as moment from 'moment';
import { AnularFacturaComponent } from './anular-factura/anular-factura.component';
import { AddNotaCreditoComponent } from './add-nota-credito/add-nota-credito.component';
import { PrintFacturaA4Component } from '../print/print-factura-a4/print-factura-a4.component';
import { PrintNotaCreditoA4Component } from '../print/print-nota-credito-a4/print-nota-credito-a4.component';
import { PrintBoletaA4Component } from '../print/print-boleta-a4/print-boleta-a4.component';
import { ALertOption } from 'src/app/Models/alert/alert-option';
import { PrintPedidoA4Component } from '../print-pedido-a4/print-pedido-a4.component';
import { PrintPedidoComponent } from '../print/print-pedido/print-pedido.component';
import { PrintBoletaComponent } from '../print/print-boleta/print-boleta.component';
import { PrintFacturaComponent } from '../print/print-factura/print-factura.component';
import { PrintNotaCreditoComponent } from '../print/print-nota-credito/print-nota-credito.component';

@Component({
  selector: 'app-facturacion',
  templateUrl: './facturacion.component.html',
  styleUrls: ['./facturacion.component.css']
})
export class FacturacionComponent implements OnInit {
  @ViewChild('btnshow', null) btnshow: ElementRef;
  @ViewChild('btnclose', null) btnclose: ElementRef;
  @ViewChild(AlertComponent, null) alert: AlertComponent;
  @ViewChild(LoadingComponent, null) loading: LoadingComponent;
  @ViewChild(InfoComponent, null) info: InfoComponent;
  @ViewChild('txtdireccion', null) txtdireccion: ElementRef;
  @ViewChild(AddFacturaComponent, null) newfactura: AddFacturaComponent;
  @ViewChild(AddNotaCreditoComponent, null) newnotacred: AddNotaCreditoComponent;
  @ViewChild(ClienteDialogComponent, null) newcliente: ClienteDialogComponent;
  @ViewChild(AnularFacturaComponent, null) frmAnulacion: AnularFacturaComponent;
  @ViewChild(PrintFacturaA4Component, null) printfacturaa4: PrintFacturaA4Component;
  @ViewChild(PrintNotaCreditoA4Component, null) printnotacreditoa4: PrintNotaCreditoA4Component;
  @ViewChild(PrintBoletaA4Component, null) printboletaa4: PrintBoletaA4Component;
  @ViewChild(PrintPedidoA4Component, null) printpedidoa4: PrintPedidoA4Component;
  @ViewChild(PrintFacturaComponent, null) printfactura: PrintFacturaComponent;
  @ViewChild(PrintBoletaComponent, null) printboleta: PrintBoletaComponent;
  @ViewChild(PrintPedidoComponent, null) printpedido: PrintPedidoComponent;
  @ViewChild(PrintNotaCreditoComponent, null) printnotacredito: PrintNotaCreditoComponent;
  public usuario: Usuario = new Usuario();
  public suc: any;
  public facturas: any[] = [];
  public pagarticulo: any = 0;
  public tipo_filtro: number = 0;
  public filtro: Filtro = new Filtro();
  public clientes: Cliente[] = []
  public cliente: Cliente = new Cliente();
  public fechaHoraActual = new Date();
  public search = { top: 10, clase: 0, subclase: 0, subgrupo: 0, nombre: '', codigo: '', opcion: 'nombre', scale: 'DESC', fechaprogd: this.data.DateNowCurrent(), fechaprogh: this.data.DateNowCurrent() }
  public alertType: AlertType = new AlertType();

  constructor(private title: Title, private data: DataService, private auth: AuthService, private route: Router, private cdRef: ChangeDetectorRef) {
    const firstDayOfMonth = new Date(this.fechaHoraActual.getFullYear(), this.fechaHoraActual.getMonth(), 1);
    this.filtro.fecini = moment(firstDayOfMonth).format('YYYY-MM-DD');
    this.filtro.fecfin = moment(this.fechaHoraActual).format('YYYY-MM-DD');
    this.filtro.idsucursal = this.data.getSucursalId()
    this.GetSucursal()


    this.mostrarFiltro()
  }

  ngOnInit() {
    this.title.setTitle('Facturación | Sistema Venin');
    this.usuario = this.auth.getCurrentUser();

    this.getClientes()
    //this.getFacturas();
  }

  getClientes() {
    this.data.GetSimple(this.data.api.cliente).subscribe(r => { this.clientes = r; })
  }

  GetSucursal() {
    this.data.getSucursalObj().subscribe(
      (res) => {
        this.suc = res;
      }, (error) => { }
    )
  }


  getFacturas() {
    this.data.GetSimple(this.data.api.factura).subscribe(r => {
      console.log(r);

      this.facturas = r;
    })
  }
  reiniciarFiltro() {
    this.filtro = {
      ...this.reiniciarObjetoFiltro(this.filtro), // Copia los campos tipofecha, fecini, fecfin
    };
  }

  // Función para reiniciar el objeto filtro manteniendo tipofecha, fecini, fecfin
  private reiniciarObjetoFiltro(obj: Filtro): Partial<Filtro> {
    const { tipofecha, fecini, fecfin, idsucursal } = obj;
    return { tipofecha, fecini, fecfin, idsucursal };
  }

  showfrmcliente() {
    this.newcliente.show(() => {
      this.cliente = this.newcliente.cliente;
    })
  }

  mostrarFiltro() {
    console.log(this.filtro);
    this.data.Post('search_facturas', this.filtro).subscribe(r => {
      console.log(r);
      if (r.status === 'error') {
        this.facturas = [];
        //this.data.notify(r.message,"Error",this.alertType.error);
        console.log(r.message);
      } else {
        this.facturas = r.data;
      }


    }), (e => { this.data.notify(e.message, "Error", this.alertType.error); })

  }


  // print(factura: Factura) {
  //   if (factura) {
  //     switch (factura.documen) {
  //       case 'BOL':
  //         if (this.suc.tam_boleta == 'A4') {
  //           //this.route.navigateByUrl('/printer/facturaA4/' + factura.idfactura);
  //           this.printboletaa4.qr = ''
  //           this.printboletaa4.facturaId = factura.idfactura.toString();
  //           this.printboletaa4.getEmpresa();
  //           this.printboletaa4.getBoleta();
  //           setTimeout(() => {
  //             this.printboletaa4.printerFactura();
  //           }, 3000);
  //         } else if (this.suc.tam_boleta == 'A5') {
  //           //this.route.navigateByUrl('/printer/facturaA4/' + factura.idfactura);
  //           this.printboletaa4.qr = ''
  //           this.printboletaa4.facturaId = factura.idfactura.toString();
  //           this.printboletaa4.getEmpresa();
  //           this.printboletaa4.getBoleta();
  //           setTimeout(() => {
  //             this.printboletaa4.printerBoletaA5();
  //           }, 3000);
  //         } else {
  //           this.printboleta.facturaId = factura.idfactura.toString();
  //           this.printboleta.getEmpresa()
  //             .then(() => this.printboleta.getFactura())
  //             .then(() => {
  //               this.cdRef.detectChanges(); // Forzar detección de cambios
  //               return new Promise(resolve => setTimeout(resolve, 0)); // Esperar ciclo de eventos
  //             })
  //             .then(() => this.printboleta.generarTicket())
  //             .catch(error => {
  //               console.error("Error en el flujo:", error);
  //             });
  //         }
  //         break;
  //       case 'FAC':
  //         if (this.suc.tam_factura == 'A4') {
  //           this.printfacturaa4.qr = 'test'
  //           //this.route.navigateByUrl('/printer/facturaA4/' + factura.idfactura);
  //           this.printfacturaa4.facturaId = factura.idfactura.toString();
  //           this.printfacturaa4.getEmpresa();
  //           this.printfacturaa4.getFactura();
  //           setTimeout(() => {
  //             this.printfacturaa4.printerFactura();
  //           }, 2000);
  //         } else if (this.suc.tam_factura == 'A5') {
  //           this.printfacturaa4.qr = 'test'
  //           //this.route.navigateByUrl('/printer/facturaA4/' + factura.idfactura);
  //           this.printfacturaa4.facturaId = factura.idfactura.toString();
  //           this.printfacturaa4.getEmpresa();
  //           this.printfacturaa4.getFactura();
  //           setTimeout(() => {
  //             this.printfacturaa4.printerFacturaA5();
  //           }, 2000);
  //         } else {
  //           this.printfactura.facturaId = factura.idfactura.toString();

  //           this.printfactura.getEmpresa()
  //             .then(() => this.printfactura.getFactura())
  //             .then(() => {
  //               this.cdRef.detectChanges(); // Forzar detección de cambios
  //               return new Promise(resolve => setTimeout(resolve, 0)); // Esperar ciclo de eventos
  //             })
  //             .then(() => this.printfactura.generarTicket())
  //             .catch(error => {
  //               console.error("Error en el flujo:", error);
  //             });
  //         }
  //         break;
  //       case 'PED':
  //         if (this.suc.tam_pedido == 'A4') {
  //           //this.route.navigateByUrl('/printer/facturaA4/' + factura.idfactura);
  //           this.printpedidoa4.qr = 'nolink'
  //           this.printpedidoa4.facturaId = factura.idfactura.toString();
  //           this.printpedidoa4.getEmpresa();
  //           this.printpedidoa4.getBoleta();
  //           setTimeout(() => {
  //             this.printpedidoa4.printerPedidoA4();
  //           }, 3000);
  //         }
  //         else if (this.suc.tam_pedido == 'A5') {
  //           //this.route.navigateByUrl('/printer/facturaA4/' + factura.idfactura);
  //           this.printpedidoa4.qr = 'nolink'
  //           this.printpedidoa4.facturaId = factura.idfactura.toString();
  //           this.printpedidoa4.getEmpresa();
  //           this.printpedidoa4.getBoleta();
  //           setTimeout(() => {
  //             this.printpedidoa4.printerPedidoA5();
  //           }, 3000);
  //         } else {
  //           this.printpedido.facturaId = factura.idfactura.toString();
  //           this.printpedido.getFactura()
  //             .then(() => {
  //               this.cdRef.detectChanges(); // Forzar detección de cambios
  //               return new Promise(resolve => setTimeout(resolve, 0)); // Esperar ciclo de eventos
  //             })
  //             .then(() => this.printpedido.generarTicket())
  //             .catch(error => {
  //               console.error("Error en el flujo:", error);
  //             });
  //         }


  //         break;
  //       case 'NCR':
  //         if (this.suc.tam_factura == 'A4') {
  //           this.printnotacreditoa4.qr = 'test'
  //           //this.route.navigateByUrl('/printer/facturaA4/' + factura.idfactura);
  //           this.printnotacreditoa4.facturaId = factura.idfactura.toString();
  //           this.printnotacreditoa4.getEmpresa();
  //           this.printnotacreditoa4.getFactura();
  //           setTimeout(() => {
  //             this.printnotacreditoa4.printerFactura();
  //           }, 2000);
  //         } else if (this.suc.tam_factura == 'A5') {
  //           this.printnotacreditoa4.qr = 'test'
  //           //this.route.navigateByUrl('/printer/facturaA4/' + factura.idfactura);
  //           this.printnotacreditoa4.facturaId = factura.idfactura.toString();
  //           this.printnotacreditoa4.getEmpresa();
  //           this.printnotacreditoa4.getFactura();
  //           setTimeout(() => {
  //             this.printnotacreditoa4.printerFactura();
  //           }, 2000);
  //         } else {
  //           this.printnotacreditoa4.qr = 'test'
  //           //this.route.navigateByUrl('/printer/facturaA4/' + factura.idfactura);
  //           this.printnotacreditoa4.facturaId = factura.idfactura.toString();
  //           this.printnotacreditoa4.getEmpresa();
  //           this.printnotacreditoa4.getFactura();
  //           setTimeout(() => {
  //             this.printnotacreditoa4.printerFactura();
  //           }, 2000);
  //         }
  //         break;
  //       default:
  //         break;
  //     }
  //   } else {
  //     this.data.notify("Error al imprimir", "Error", this.data.alertType.error)
  //   }
  // }

  print(factura: Factura,tamano: string) {
    if (factura) {
      switch (factura.documen) {
        case 'BOL':
          if (tamano == 'A4') {
            //this.route.navigateByUrl('/printer/facturaA4/' + factura.idfactura);
            this.printboletaa4.qr = ''
            this.printboletaa4.facturaId = factura.idfactura.toString();
            this.printboletaa4.getEmpresa();
            this.printboletaa4.getBoleta();
            setTimeout(() => {
              this.printboletaa4.printerFactura();
            }, 3000);
          } else if (tamano == 'A5') {
            //this.route.navigateByUrl('/printer/facturaA4/' + factura.idfactura);
            this.printboletaa4.qr = ''
            this.printboletaa4.facturaId = factura.idfactura.toString();
            this.printboletaa4.getEmpresa();
            this.printboletaa4.getBoleta();
            setTimeout(() => {
              this.printboletaa4.printerBoletaA5();
            }, 3000);
          } else {
            this.printboleta.facturaId = factura.idfactura.toString();
            this.printboleta.getEmpresa()
              .then(() => this.printboleta.getFactura())
              .then(() => {
                this.cdRef.detectChanges(); // Forzar detección de cambios
                return new Promise(resolve => setTimeout(resolve, 0)); // Esperar ciclo de eventos
              })
              .then(() => this.printboleta.generarTicket())
              .catch(error => {
                console.error("Error en el flujo:", error);
              });
          }
          break;
        case 'FAC':
          if (tamano == 'A4') {
            this.printfacturaa4.qr = 'test'
            //this.route.navigateByUrl('/printer/facturaA4/' + factura.idfactura);
            this.printfacturaa4.facturaId = factura.idfactura.toString();
            this.printfacturaa4.getEmpresa();
            this.printfacturaa4.getFactura();
            setTimeout(() => {
              this.printfacturaa4.printerFactura();
            }, 2000);
          } else if (tamano == 'A5') {
            this.printfacturaa4.qr = 'test'
            //this.route.navigateByUrl('/printer/facturaA4/' + factura.idfactura);
            this.printfacturaa4.facturaId = factura.idfactura.toString();
            this.printfacturaa4.getEmpresa();
            this.printfacturaa4.getFactura();
            setTimeout(() => {
              this.printfacturaa4.printerFacturaA5();
            }, 2000);
          } else {
            this.printfactura.facturaId = factura.idfactura.toString();

            this.printfactura.getEmpresa()
              .then(() => this.printfactura.getFactura())
              .then(() => {
                this.cdRef.detectChanges(); // Forzar detección de cambios
                return new Promise(resolve => setTimeout(resolve, 0)); // Esperar ciclo de eventos
              })
              .then(() => this.printfactura.generarTicket())
              .catch(error => {
                console.error("Error en el flujo:", error);
              });
          }
          break;
        case 'PED':
          if (tamano == 'A4') {
            //this.route.navigateByUrl('/printer/facturaA4/' + factura.idfactura);
            this.printpedidoa4.qr = 'nolink'
            this.printpedidoa4.facturaId = factura.idfactura.toString();
            this.printpedidoa4.getEmpresa();
            this.printpedidoa4.getBoleta();
            setTimeout(() => {
              this.printpedidoa4.printerPedidoA4();
            }, 3000);
          }
          else if (tamano == 'A5') {
            //this.route.navigateByUrl('/printer/facturaA4/' + factura.idfactura);
            this.printpedidoa4.qr = 'nolink'
            this.printpedidoa4.facturaId = factura.idfactura.toString();
            this.printpedidoa4.getEmpresa();
            this.printpedidoa4.getBoleta();
            setTimeout(() => {
              this.printpedidoa4.printerPedidoA5();
            }, 3000);
          } else {
            this.printpedido.facturaId = factura.idfactura.toString();
            this.printpedido.getFactura()
              .then(() => {
                this.cdRef.detectChanges(); // Forzar detección de cambios
                return new Promise(resolve => setTimeout(resolve, 0)); // Esperar ciclo de eventos
              })
              .then(() => this.printpedido.generarTicket())
              .catch(error => {
                console.error("Error en el flujo:", error);
              });
          }


          break;
        case 'NCR':
          if (tamano == 'A4') {
            this.printnotacreditoa4.qr = 'test'
            //this.route.navigateByUrl('/printer/facturaA4/' + factura.idfactura);
            this.printnotacreditoa4.facturaId = factura.idfactura.toString();
            this.printnotacreditoa4.getEmpresa();
            this.printnotacreditoa4.getFactura();
            setTimeout(() => {
              this.printnotacreditoa4.printerFactura();
            }, 2000);
          } else if (tamano == 'A5') {
            this.printnotacreditoa4.qr = 'test'
            //this.route.navigateByUrl('/printer/facturaA4/' + factura.idfactura);
            this.printnotacreditoa4.facturaId = factura.idfactura.toString();
            this.printnotacreditoa4.getEmpresa();
            this.printnotacreditoa4.getFactura();
            setTimeout(() => {
              this.printnotacreditoa4.printerFactura();
            }, 2000);
          } else {
            this.printnotacredito.qr = 'test'
            //this.route.navigateByUrl('/printer/facturaA4/' + factura.idfactura);
            this.printnotacredito.facturaId = factura.idfactura.toString();
            this.printnotacredito.getEmpresa();
            this.printnotacredito.getFactura();
            setTimeout(() => {
              this.printnotacredito.generarTicket();
            }, 2000);
          }
          break;
        default:
          break;
      }
    } else {
      this.data.notify("Error al imprimir", "Error", this.data.alertType.error)
    }
  }

  Send(factura: Factura) {
    if (factura.documen == 'PED') {
      this.data.notify("El documento es un pedido", "Error", this.data.alertType.warning)
    } else {
      const opt = new ALertOption()
      opt.showCancelButton = true
      this.data.notify("Desea enviar este documento a Nubefact?", "Atencion", this.data.alertType.question, opt, () => this.EnviarNubefact(factura))
    }

  }

  EnviarNubefact(factura: Factura) {
    this.data.wait('Espere un momento, enviando a Nubefact', 'Enviando');
    this.data.GetFromId('data_factura', factura.idfactura.toString()).subscribe((r) => {
      console.log("Enviando a nubefact");
      console.log(r);
      // factura.respuesta = JSON.stringify(r);
      this.data.notifyClose();
      this.data.notify("Enviado a nubefact", "Exito", this.data.alertType.success,new ALertOption(),()=>{this.mostrarFiltro()})

    },
      (error) => {
        console.log(error);

        this.data.notify("Error al enviar a nubefact", "Error", this.data.alertType.error,new ALertOption(),()=>{this.mostrarFiltro()})
      })
  }

  habilitar(factura:Factura){
    this.data.wait('Habilitando documento');
    if (!factura.idfactura) {
      this.data.notifyClose();
      this.data.notify("Error en el documento","Error",this.data.alertType.warning)
      return
    }
    const payload = { habilitado: true , idsucursal: this.data.getSucursalId()}
    
    this.data.Put(this.data.api.factura,factura.idfactura.toString(),payload).subscribe(
      (r)=>{
      this.data.notifyClose();
      this.data.notify("Actualizado","Exito",this.data.alertType.success)
      },
      error=>{this.data.notify("Error al actualizar","Error",this.data.alertType.warning)}
    )
  }

  getCliente() {
    this.newfactura.serie_boleta = this.data.getSerieBoleta();
    this.newfactura.serie_factura = this.data.getSerieFactura();
    this.newfactura.show(() => {
      console.log("cerrado");

    })
  }

  showfrmfactura() {
    this.newfactura.serie_boleta = this.data.getSerieBoleta();
    this.newfactura.serie_factura = this.data.getSerieFactura();
    this.newfactura.factura = new Factura()
    this.newfactura.cliente = new Cliente()
    this.newfactura.filtroguia = new Filtro()
    this.newfactura.iseditable = true;
    this.newfactura.detfactus = []
    this.newfactura.guias = []
    this.newfactura.cuotas = []
    this.newfactura.isenabled = true
    this.newfactura.show(() => {
      this.mostrarFiltro();
      console.log("cerrado");
    })
  }

  showViewfactura(i) {
    console.log(i);
    this.newfactura.serie_boleta = this.data.getSerieBoleta();
    this.newfactura.serie_factura = this.data.getSerieFactura();
    this.newfactura.factura = new Factura()
    this.newfactura.cliente = new Cliente()
    this.newfactura.iseditable = true;
    this.newfactura.detfactus = []
    this.newfactura.factura = i as Factura
    this.newfactura.cliente = i.idcliente
    this.newfactura.isenabled = false

    this.newfactura.show(() => {
      this.mostrarFiltro();
      console.log("cerrado");
    })
  }

  showViewNotaCredito(i) {
    console.log("Obteniendo datos a enviar: ", i);
    this.newnotacred.serie_boleta = this.data.getSerieBoleta();
    this.newnotacred.serie_factura = this.data.getSerieFactura();
    this.newnotacred.factura = new Factura()
    this.newnotacred.cliente = new Cliente()
    this.newnotacred.detfactus = []
    this.newnotacred.factura = i as Factura
    this.newnotacred.cliente = i.idcliente
    this.newnotacred.isenabled = false
    console.log("Enviando datos: ", this.newnotacred.factura);

    this.newnotacred.show(() => {
      this.mostrarFiltro();
      console.log("cerrado");
    })
  }

  showfrmnotacred() {
    this.newnotacred.serie_boleta = this.data.getSerieBoleta();
    this.newnotacred.serie_factura = this.data.getSerieFactura();
    this.newnotacred.factura = new Factura()
    this.newnotacred.cliente = new Cliente()
    this.newnotacred.detfactus = []
    this.newnotacred.cuotas = []
    this.newnotacred.isenabled = true
    this.newnotacred.show(() => {
      this.mostrarFiltro();
      console.log("cerrado");
    })
  }

  showanularfactura(i) {
    this.frmAnulacion.factura = i
    this.frmAnulacion.show(() => {
      this.mostrarFiltro();
      console.log("cerrado");
    })
  }

  getDocColor(doc: string): string {
    const colors: any = {
      'FAC': 'factura',
      'BOL': 'boleta',
      'PED': 'pedido',
    };
    return colors[doc] || '';
  }

  getEstadoColor(estado: string): string {
    switch (estado) {
      case 'EMI': return 'badge-emi';      // Azul suave/grisáceo
      case 'ANU': return 'badge-anulado';  // Rojo/Naranja suave
      default: return 'badge-default';
    }
  }

// Lógica para colores de Moneda (Colores que contrasten pero armonicen)
getMonedaColor(moneda: string): string {
  switch (moneda) {
    case 'PEN': return 'badge-soles';    // Un azul intermedio
    case 'USD': return 'badge-dolares';  // Un verde azulado (teal)
    default: return 'badge-default';
  }
}

}
