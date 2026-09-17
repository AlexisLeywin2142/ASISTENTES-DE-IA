import { Component, OnInit, ViewChild } from '@angular/core';
import { AlertComponent } from '../objects/alert/alert/alert.component';
import { Title } from '@angular/platform-browser';
import { ALertOption } from 'src/app/Models/alert/alert-option';
import { Cliente } from 'src/app/Models/cliente/cliente';
import { Filtro } from 'src/app/Models/filtro/filtro';
import { TipoDocumento } from 'src/app/Models/tipodocumento/tipo-documento';
import { Transportista } from 'src/app/Models/transportista/transportista';
import { DataService } from 'src/app/Service/data.service';
import { LoadingComponent } from '../objects/loading/loading.component';
import { NothingComponent } from '../objects/nothing/nothing.component';
import { AddTransportistaComponent } from '../transportista/add-transportista/add-transportista.component';
import { AddVehiculoComponent } from './add-vehiculo/add-vehiculo.component';
import { Vehiculo } from 'src/app/Models/vehiculo/vehiculo';

@Component({
  selector: 'app-vehiculo',
  templateUrl: './vehiculo.component.html',
  styleUrls: ['./vehiculo.component.css']
})
export class VehiculoComponent implements OnInit {
  @ViewChild(LoadingComponent, null) public loading: LoadingComponent;
  @ViewChild(NothingComponent, null) public nothing: NothingComponent;
  @ViewChild(AlertComponent, null) public alert: AlertComponent;
  @ViewChild(AddVehiculoComponent, null) public fmraddvehiculo: AddVehiculoComponent;
  public cliente: Cliente = new Cliente();
  public vehiculos: Vehiculo[] = [];
  public tipodocumentos: TipoDocumento[] = [];
  public orden:string;
  public pgcliente= 0;
  public filtro: Filtro = new Filtro()
  constructor(private title: Title,private data: DataService) { }

  ngOnInit() {
    this.title.setTitle('Vehiculos | Sistema Venin');
    this.Getvehiculos()
  }

  Getvehiculos(){
    this.data.GetSimple(this.data.api.vehiculo).subscribe(
      (data)=>{
        this.vehiculos = data;
      },
      (error)=>{console.log(error);
      },
    )
  }

  SearchVehiculo(){
    this.data.GetFromValue(this.data.api.vehiculo,'like',this.filtro.placa).subscribe(r=>{
      console.log(r);
      if (r.status==='error') {
        this.vehiculos=[];
        console.log(r.message);
      }else{
        this.vehiculos=r;
      }
    },e=>{console.log(e.error);this.Getvehiculos()})
  }

  OrdenarItems(){
    if (this.orden=='ASC') {
      this.vehiculos.sort((a, b) => a.placa.localeCompare(b.placa));
    }else{
      this.vehiculos.sort((a, b) => b.placa.localeCompare(a.placa));
    }
  }

  ShowNewVehiculo(){
    this.fmraddvehiculo.vehiculo = new Vehiculo()
    this.fmraddvehiculo.isedit = false
    this.fmraddvehiculo.show(()=>{
      this.Getvehiculos()
    })
  }

  ShowEditVehiculo(i){
    this.fmraddvehiculo.vehiculo = i as Vehiculo
    this.fmraddvehiculo.isedit = true
    this.fmraddvehiculo.show(()=>{
      this.Getvehiculos()
    })
  }

  ShowDeleteVehiculo(i){
    const opciones:ALertOption = new ALertOption()
    opciones.showCancelButton = true
    this.data.notify("Desea eliminar este registro?","Atencion",this.data.alertType.warning,opciones,()=>{
      this.fmraddvehiculo.BorrarVehiculo(i as Vehiculo).subscribe(
        (data)=>{this.data.notify("Elemento eliminado","Exito",this.data.alertType.success,opciones,()=>{this.Getvehiculos()})},
        (error)=>{console.log(error);
        }
      )},
    ()=>{})
  }

}
