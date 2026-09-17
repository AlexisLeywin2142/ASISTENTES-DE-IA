import { Component, ElementRef, OnInit, ViewChild } from '@angular/core';
import { Router } from '@angular/router';

import { AlertType } from 'src/app/Models/alert/alert-type';
import { Cliente } from 'src/app/Models/cliente/cliente';
import { Numero } from 'src/app/Models/numero/numero';
import { RangoFechas } from 'src/app/Models/rangofechas/rango-fechas';
import { AuthService } from 'src/app/Service/auth.service';
import { DataService } from 'src/app/Service/data.service';
import { LoadingComponent } from '../objects/loading/loading.component';
import { NothingComponent } from '../objects/nothing/nothing.component';
import { AlertComponent } from '../objects/alert/alert/alert.component';

@Component({
  selector: 'app-herramientas',
  templateUrl: './herramientas.component.html',
  styleUrls: ['./herramientas.component.css']
})
export class HerramientasComponent implements OnInit {

  @ViewChild('btnclose', null) btnclose: ElementRef;
  @ViewChild('btnshow', null) btnshow: ElementRef;
  @ViewChild(AlertComponent, null) alert: AlertComponent;
  @ViewChild(LoadingComponent, null) loading: LoadingComponent;
  @ViewChild(NothingComponent, null) public nothing: NothingComponent;
  public usuario: any;
  public rangofechas: RangoFechas = new RangoFechas();
  public tipoinforme = 0;
  public funcion: Function = null;
  public isShow: boolean = false;
  public pagina: number = 0;
  public sucursal: number;
  public modal = "modal-lg";
  opcion: string = '0';
  public zindex: number = 10000;
  public cliente: Cliente = new Cliente;
  public serie_boleta: Numero = new Numero;
  public serie_factura: Numero = new Numero;
  public listclientes: Cliente[] = [];
  public sucursales: any = [];
  public alertType: AlertType = new AlertType();
  constructor(private data: DataService, private route: Router, private auth: AuthService) { }


  ngOnInit() {
  }

  public show(affterfunction: Function = null) {
    this.funcion = affterfunction;
    this.isShow = true;
    this.showTab(1);
    this.usuario = this.auth.getCurrentUser();
    this.sucursal = parseInt(this.data.getSucursalId())
    this.GetSucursales()
    setTimeout(() => {
      this.btnshow.nativeElement.click();
      //console.log(this.sucursal);

    }, 10);
  }

  showTab(i) {
    this.pagina = i;
    if (this.pagina == 1) { this.modal = 'modal-lg'; }
    else { this.modal = ''; }
  }

  GetSucursales() {
    this.data.GetSimple(this.data.api.sucursal).subscribe(
      (data: any[]) => {
        // Creamos el nuevo array con "Todos" al principio
        this.sucursales = [
          // { idsucursal: null, nombre: 'Todos' },
          ...data
        ];

        // Opcional: inicializar el select en "Todos"
        this.sucursal = null;
      },
      (error) => {
        console.error(error);
        this.sucursales = [];
      }
    );
  }


  close() { this.btnclose.nativeElement.click(); }


  Procesar() {
    switch (this.opcion) {
      case '0':
        this.ActualizarSaldosFisicos();
        break;
      case '1':
        if (!this.sucursal) {
          return this.data.notify("Seleccione una sucursal", "Atencion", this.data.alertType.info)
        }
        this.ActualizandoCostosGuias();
        break;
      default:
        break;
    }
  }

  ActualizarSaldosFisicos() {
    const payload = { idsucursal: this.sucursal || null };
    console.log("Actualizand Saldos Fisicos: ",payload);
    this.loading.show("Actualizando Saldos Fisicos...");
    this.data.Post('actualizar_saldos', payload).subscribe(
      (data) => {
        console.log(data);
        this.loading.hide();
        this.data.notify("Saldos Fisicos Actualizados", "Exito", this.data.alertType.success)
      },
      (error) => {
        console.log(error);
        this.loading.hide();
        this.data.notify("Error al actualizar saldos fisicos", "Error", this.data.alertType.error)
      })
  }

  ActualizandoCostosGuias(){
    const payload = { 
      idsucursal: this.sucursal || null,
      fecha_inicio: this.rangofechas.fecini,
      fecha_fin: this.rangofechas.fecfin
    };
    console.log("Actualizand Costos en Guias: ",payload);
    this.loading.show("Actualizando Costos en Guias...");
    this.data.Post('actualizar_costos_guias', payload).subscribe(
      (data) => {
        console.log(data);
        this.loading.hide();
        this.data.notify("Costos en Guias Actualizados", "Exito", this.data.alertType.success)
      },
      (error) => {
        console.log(error);
        this.loading.hide();
        this.data.notify("Error al actualizar costos en guias", "Error", this.data.alertType.error)
      })
  }

}
