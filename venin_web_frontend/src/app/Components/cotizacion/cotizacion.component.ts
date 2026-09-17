import { ChangeDetectorRef, Component, OnInit, ViewChild } from '@angular/core';
import { Title } from '@angular/platform-browser';
import { Router } from '@angular/router';
import * as moment from 'moment';
import { AlertType } from 'src/app/Models/alert/alert-type';
import { Cliente } from 'src/app/Models/cliente/cliente';
import { Filtro } from 'src/app/Models/filtro/filtro';
import { Usuario } from 'src/app/Models/usuario/usuario';
import { AuthService } from 'src/app/Service/auth.service';
import { DataService } from 'src/app/Service/data.service';
import { InfoComponent } from '../objects/info/info/info.component';
import { LoadingComponent } from '../objects/loading/loading.component';
import { AlertComponent } from '../objects/alert/alert/alert.component';
import { Cotizacion } from 'src/app/Models/cotizacion/cotizacion';
import { AddCotizacionComponent } from './add-cotizacion/add-cotizacion.component';
import { PrintCotizacionA4Component } from '../print/print-cotizacion-a4/print-cotizacion-a4.component';

@Component({
  selector: 'app-cotizacion',
  templateUrl: './cotizacion.component.html',
  styleUrls: ['./cotizacion.component.css']
})
export class CotizacionComponent implements OnInit {
  @ViewChild(AlertComponent, null) alert: AlertComponent;
  @ViewChild(LoadingComponent, null) loading: LoadingComponent;
  @ViewChild(InfoComponent, null) info: InfoComponent;

  @ViewChild(PrintCotizacionA4Component, null) printcotizacion: PrintCotizacionA4Component;
  @ViewChild(AddCotizacionComponent, null) newcotiza: AddCotizacionComponent;
  public usuario: Usuario = new Usuario();
  public suc: any;
  public cotizaciones: any[] = [];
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
    this.title.setTitle('Cotizaciones | Sistema Venin');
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

      this.cotizaciones = r;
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


  mostrarFiltro() {
    console.log(this.filtro);
    this.data.Post('filtrardoc/Cotizacion', this.filtro).subscribe(r => {
      console.log(r);
      if (r.status === 'error') {
        this.cotizaciones = [];
        //this.data.notify(r.message,"Error",this.alertType.error);
        console.log(r.message);
      } else {
        this.cotizaciones = r.data;
      }


    }), (e => { this.data.notify(e.message, "Error", this.alertType.error); })

  }

  showaddcotizacion() {
    this.newcotiza.cotizacion = new Cotizacion()
    this.newcotiza.cliente = new Cliente()
    this.newcotiza.filtroguia = new Filtro()
    this.newcotiza.detallescotiza = []
    this.newcotiza.isenabled = true
    this.newcotiza.show(() => {
      this.mostrarFiltro();
      console.log("cerrado");
    })

  }

  showviewcotizacion(cot: Cotizacion) {
    console.log("mostrando modal view cotizacion", cot);
    this.newcotiza.cotizacion = new Cotizacion()
    this.newcotiza.cliente = new Cliente()
    this.newcotiza.filtroguia = new Filtro()
    this.newcotiza.detallescotiza = []
    this.newcotiza.isenabled = false
    this.newcotiza.cotizacion = cot
    this.newcotiza.show(() => {
      this.mostrarFiltro();
      console.log("cerrado");
    })

  }

  print(cot: Cotizacion, tamano: string) {
    console.log("Imprimiendo cotizacion", cot);
    
    if (tamano == 'A4') {
      //this.route.navigateByUrl('/printer/facturaA4/' + factura.idfactura);
      this.printcotizacion.qr = ''
      this.printcotizacion.cotizacionID = cot.idcotiza.toString();
      this.printcotizacion.getEmpresa();
      this.printcotizacion.getCotizacion();
      setTimeout(() => {
        this.printcotizacion.printerCotizacion();
      }, 3000);
    } else {
      // this.printcotizacion.cotizacionID = cot.idcotiza.toString();
      // this.printcotizacion.getEmpresa()
      //   .then(() => this.printcotizacion.getCotizacion())
      //   .then(() => {
      //     this.cdRef.detectChanges(); // Forzar detección de cambios
      //     return new Promise(resolve => setTimeout(resolve, 0)); // Esperar ciclo de eventos
      //   })
      //   .then(() => this.printcotizacion.getCotizacion())
      //   .catch(error => {
      //     console.error("Error en el flujo:", error);
      //   });
    }

  }

}
