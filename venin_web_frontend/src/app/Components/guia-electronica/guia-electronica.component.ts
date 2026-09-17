import { Component, ElementRef, OnInit, ViewChild } from '@angular/core';
import { AlertComponent } from '../objects/alert/alert/alert.component';
import { Title } from '@angular/platform-browser';
import { Router } from '@angular/router';
import * as moment from 'moment';
import { AlertType } from 'src/app/Models/alert/alert-type';
import { Cliente } from 'src/app/Models/cliente/cliente';
import { Filtro } from 'src/app/Models/filtro/filtro';
import { Usuario } from 'src/app/Models/usuario/usuario';
import { AuthService } from 'src/app/Service/auth.service';
import { DataService } from 'src/app/Service/data.service';
import { ClienteDialogComponent } from '../cliente/cliente-dialog/cliente-dialog.component';
import { AddNotaCreditoComponent } from '../facturacion/add-nota-credito/add-nota-credito.component';
import { AnularFacturaComponent } from '../facturacion/anular-factura/anular-factura.component';
import { InfoComponent } from '../objects/info/info/info.component';
import { LoadingComponent } from '../objects/loading/loading.component';
import { AddGuiaComponent } from './add-guia/add-guia.component';
import { GuiaElectronica } from 'src/app/Models/guia-electronica/guia-electronica';
import { PrintGuiaComponent } from '../print/print-guia/print-guia.component';
import { ALertOption } from 'src/app/Models/alert/alert-option';

@Component({
  selector: 'app-guia-electronica',
  templateUrl: './guia-electronica.component.html',
  styleUrls: ['./guia-electronica.component.css']
})
export class GuiaElectronicaComponent implements OnInit {

  @ViewChild('btnshow', null) btnshow: ElementRef;
  @ViewChild('btnclose', null) btnclose: ElementRef;
  @ViewChild(AlertComponent, null) alert: AlertComponent;
  @ViewChild(LoadingComponent, null) loading: LoadingComponent;
  @ViewChild(InfoComponent, null) info: InfoComponent;
  @ViewChild('txtdireccion', null) txtdireccion: ElementRef;
  @ViewChild(AddGuiaComponent, null) newguia: AddGuiaComponent;
  @ViewChild(AddNotaCreditoComponent, null) newnotacred: AddNotaCreditoComponent;
  @ViewChild(ClienteDialogComponent, null) newcliente: ClienteDialogComponent;
  @ViewChild(AnularFacturaComponent, null) frmAnulacion: AnularFacturaComponent;
  @ViewChild(PrintGuiaComponent, null) printguia: PrintGuiaComponent;
  public usuario: Usuario = new Usuario();
  public guias: any[] = [];
  public pagarticulo: any = 0;
  public tipo_filtro: number = 0;
  public filtro: Filtro = new Filtro();
  public clientes: Cliente[] = []
  public cliente: Cliente = new Cliente();
  public fechaHoraActual = new Date();
  public search = { top: 10, clase: 0, subclase: 0, subgrupo: 0, nombre: '', codigo: '', opcion: 'nombre', scale: 'DESC', fechaprogd: this.data.DateNowCurrent(), fechaprogh: this.data.DateNowCurrent() }
  public alertType: AlertType = new AlertType();

  constructor(private title: Title, private data: DataService, private auth: AuthService, private route: Router) {
    const firstDayOfMonth = new Date(this.fechaHoraActual.getFullYear(), this.fechaHoraActual.getMonth(), 1);
    this.filtro.fecini = moment(firstDayOfMonth).format('YYYY-MM-DD');
    this.filtro.fecfin = moment(this.fechaHoraActual).format('YYYY-MM-DD');
    this.filtro.idsucursal = this.data.getSucursalId()
    this.mostrarFiltro()
  }

  ngOnInit() {
    this.title.setTitle('Guias Electrónicas | Sistema Venin');
    this.usuario = this.auth.getCurrentUser();
    this.getClientes()
    //this.getFacturas();
  }

  getClientes() {
    this.data.GetSimple(this.data.api.cliente).subscribe(r => { this.clientes = r; })
  }



  getFacturas() {
    this.data.GetSimple(this.data.api.factura).subscribe(r => {
      console.log(r);

      this.guias = r;
    })
  }
  reiniciarFiltro() {
    this.filtro = {
      ...this.reiniciarObjetoFiltro(this.filtro), // Copia los campos tipofecha, fecini, fecfin
    };
  }

  // Función para reiniciar el objeto filtro manteniendo tipofecha, fecini, fecfin
  private reiniciarObjetoFiltro(obj: Filtro): Partial<Filtro> {
    const { tipofecha, fecini, fecfin } = obj;
    return { tipofecha, fecini, fecfin };
  }

  showfrmcliente() {
    this.newcliente.show(() => {
      this.cliente = this.newcliente.cliente;
    })
  }

  VerGuia(item: GuiaElectronica) {

    this.GetGuia(item.idguiar.toString(), (guia) => {
      this.newguia.guia = new GuiaElectronica()
      this.newguia.guia = guia;
      this.newguia.isedit = true;

      this.newguia.show(() => {
        this.mostrarFiltro();
        console.log("cerrado");
      });
    });
  }

  GetGuia(idguia: string, callback: (guia: GuiaElectronica) => void): void {
    this.data.GetFromId(this.data.api.guiarem, idguia).subscribe(
      (r: GuiaElectronica) => {
        console.log("Gui Obtenida: ", r);
        callback(r);
      },
      (error) => {
        console.error(error);
        callback(new GuiaElectronica());
      }
    );
  }

  mostrarFiltro() {
    console.log(this.filtro);
    this.data.Post('filtrardoc/Guiarem', this.filtro).subscribe(r => {
      console.log(r);
      if (r.status === 'error') {
        this.guias = [];
        //this.data.notify(r.message,"Error",this.alertType.error);
        console.log(r.message);
      } else {
        this.guias = r.data;
      }


    }), (e => { this.data.notify(e.message, "Error", this.alertType.error); })

  }

  GuardarNubefact(guiaid: string) {
    this.data.wait('Espere un momento, enviando a Nubefact', 'Enviando');
    this.data.GetFromId('data_guia', guiaid).subscribe(r => {
      console.log("enviado a nubefact");
      this.data.notifyClose();
      this.data.notify("Exito", "Enviado a nubefact", this.data.alertType.success, new ALertOption(), () => { this.mostrarFiltro() });
    }, (error) => {
      console.log(error);
      this.data.notify("Error", "Error al enviar a nubefact", this.data.alertType.error, new ALertOption(), () => { this.mostrarFiltro() })
    })
  };

  Send(guiaid: string) {
    const opt = new ALertOption()
    opt.showCancelButton = true
    this.data.notify("Desea enviar este documento a Nubefact?", "Atencion", this.data.alertType.question, opt, () => this.GuardarNubefact(guiaid))

  }

  Consulta(guiaid: string) {
    this.data.GetFromId('qr_guia', guiaid).subscribe(r => {
      console.log("Consulta QR: ", r);
       this.data.notify("QR Consultado", "Exito", this.data.alertType.success, new ALertOption(), () => { this.mostrarFiltro() });
    }, (error) => {
      console.error("Error al consultar QR: ", error);
      this.data.notify("Error al consultar QR", "Error", this.data.alertType.error, new ALertOption(), () => { this.mostrarFiltro() });
    });
  }




  print(guia: GuiaElectronica) {
    // this.route.navigateByUrl('/printer/guia/' + guia.idguiar);
    this.printguia.detallesguia = [];
    this.printguia.GuiaId = guia.idguiar.toString();
    this.printguia.getEmpresa()
    this.printguia.GetGuia();
    this.printguia.GetDetGuia();
    setTimeout(() => {
      this.printguia.printerGuia();
    }, 3000);
  }


  showfrmnewguia() {
    // this.newguia.serie_boleta=this.data.getSerieBoleta();
    // this.newguia.serie_factura=this.data.getSerieFactura();
    this.newguia.isedit = false
    this.newguia.guia = new GuiaElectronica()
    this.newguia.cliente = new Cliente()
    this.newguia.show(() => {
      this.mostrarFiltro();
      console.log("cerrado");
    })
  }

  copiarAlPortapapeles(texto: string) {
  if (!texto) return;
  
  navigator.clipboard.writeText(texto).then(() => {
    // Aquí usamos tu servicio de notificaciones que ya tienes inyectado
    this.data.notify("Enlace QR copiado al portapapeles", "Copiado", this.alertType.success);
  }).catch(err => {
    console.error('Error al copiar: ', err);
  });
}

}
