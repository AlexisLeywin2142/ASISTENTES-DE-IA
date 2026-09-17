import { Component, ElementRef, OnInit, ViewChild } from '@angular/core';
import { Title } from '@angular/platform-browser';
import { Router } from '@angular/router';
import * as moment from 'moment';
import { AlertType } from 'src/app/Models/alert/alert-type';
import { Cliente } from 'src/app/Models/cliente/cliente';
import { Filtro } from 'src/app/Models/filtro/filtro';
import { Ingreso } from 'src/app/Models/ingreso/ingreso';
import { Usuario } from 'src/app/Models/usuario/usuario';
import { AuthService } from 'src/app/Service/auth.service';
import { DataService } from 'src/app/Service/data.service';
import { AlertComponent } from '../objects/alert/alert/alert.component';
import { InfoComponent } from '../objects/info/info/info.component';
import { LoadingComponent } from '../objects/loading/loading.component';
import { AddIngresoComponent } from './add-ingreso/add-ingreso.component';

@Component({
  selector: 'app-ingreso',
  templateUrl: './ingreso.component.html',
  styleUrls: ['./ingreso.component.css']
})
export class IngresoComponent implements OnInit {
  @ViewChild(AlertComponent, null) alert: AlertComponent;
  @ViewChild(LoadingComponent, null) loading: LoadingComponent;
  @ViewChild(InfoComponent, null) info: InfoComponent;
  @ViewChild('txtdireccion', null) txtdireccion: ElementRef;
  @ViewChild(AddIngresoComponent, null) frmingreso: AddIngresoComponent;
  
  public usuario: Usuario = new Usuario();
  public ingresos: Ingreso[] = [];
  public pagarticulo: any = 0;
  public tipo_filtro: number = 0;
  public filtro: Filtro = new Filtro();
  public clientes: Cliente[] = []
  public cliente: Cliente = new Cliente();
  public fechaHoraActual = new Date();
  public medios_pago: any[] = [];
  public search = { top: 10, clase: 0, subclase: 0, subgrupo: 0, nombre: '', codigo: '', opcion: 'nombre', scale: 'DESC', fechaprogd: this.data.DateNowCurrent(), fechaprogh: this.data.DateNowCurrent() }
  public alertType: AlertType = new AlertType();

  constructor(private title: Title, private data: DataService,  private auth: AuthService, private route: Router) {
    const firstDayOfMonth = new Date(this.fechaHoraActual.getFullYear(), this.fechaHoraActual.getMonth(), 1);
    this.filtro.fecini = moment(firstDayOfMonth).format('YYYY-MM-DD');
    this.filtro.fecfin = moment(this.fechaHoraActual).format('YYYY-MM-DD');
    this.filtro.idsucursal = this.data.getSucursalId()
    this.mostrarFiltro()
  }

  ngOnInit() {
    this.title.setTitle('Caja Cobranzas | Sistema Venin');
    this.usuario = this.auth.getCurrentUser();
    this.getClientes()
    //this.getFacturas();
  }

  getClientes() {
    this.data.GetSimple(this.data.api.cliente).subscribe(r => this.clientes = r)
  }

  

  reiniciarFiltro() {
    this.filtro = {
      ...this.reiniciarObjetoFiltro(this.filtro), // Copia los campos tipofecha, fecini, fecfin
    };
  }

  private reiniciarObjetoFiltro(obj: Filtro): Partial<Filtro> {
    const { tipofecha, fecini, fecfin } = obj;
    return { tipofecha, fecini, fecfin };
  }

  showfrmingreso() {
    this.frmingreso.isedit=false
    this.frmingreso.ingreso = new Ingreso()
    this.frmingreso.list_detIng = []
    this.frmingreso.show(()=>{
      console.log("Cerrado");
      this.mostrarFiltro()
    })
  }

  showeditingreso(item:Ingreso) {
    
    this.frmingreso.ingreso = new Ingreso()
    this.frmingreso.ingreso = item
    this.frmingreso.isedit=true
    this.frmingreso.cliente = item.idcliente
    this.frmingreso.show(()=>{
      console.log("Cerrado");
      this.mostrarFiltro()
    })
  }

  mostrarFiltro() {
    console.log(this.filtro);
    this.data.Post('filtrardoc/Ingreso', this.filtro).subscribe(r => {
      console.log(r);
      if (r.status === 'error') {
        this.ingresos = [];
        console.log(r.message);
        
        //this.data.notify(r.message, "Error", this.alertType.error);

      } else {
        this.ingresos = r.data;
      }


    }), (e => { this.data.notify(e.message, "Error", this.alertType.error); })

  }

  print(idingreso:any){
    this.route.navigateByUrl('/printer/ingreso/' + idingreso);
  }
}
