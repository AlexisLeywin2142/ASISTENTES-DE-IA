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
import { AddConductorComponent } from './add-conductor/add-conductor.component';
import { Conductor } from 'src/app/Models/conductor/conductor';

@Component({
  selector: 'app-conductor',
  templateUrl: './conductor.component.html',
  styleUrls: ['./conductor.component.css']
})
export class ConductorComponent implements OnInit {

  @ViewChild(LoadingComponent, null) public loading: LoadingComponent;
  @ViewChild(NothingComponent, null) public nothing: NothingComponent;
  @ViewChild(AlertComponent, null) public alert: AlertComponent;
  @ViewChild(AddConductorComponent, null) public frmaddcond: AddConductorComponent;
  public cliente: Cliente = new Cliente();
  public conductores: Conductor[] = [];
  public nombre:string = "";
  public tipodocumentos: TipoDocumento[] = [];
  public orden:string;
  public pgcliente= 0;
  public filtro: Filtro = new Filtro()
  constructor(private title: Title,private data: DataService) { }

  ngOnInit() {
    this.title.setTitle('Conductores | Sistema Venin');
    this.GetConductores()
  }

  GetConductores(){
    this.data.GetSimple(this.data.api.conductor).subscribe(
      (data)=>{
        this.conductores = data;
      },
      (error)=>{console.log(error);
      },
    )
  }

  SearchConductor(){
    this.data.GetFromValue(this.data.api.conductor,'like',this.nombre).subscribe(r=>{
      console.log(r);
      if (r.status==='error') {
        this.conductores=[];
        console.log(r.message);
      }else{
        this.conductores=r;
      }
    },e=>{console.log(e.error);this.GetConductores()})
  }

  OrdenarItems(){
    if (this.orden=='ASC') {
      this.conductores.sort((a, b) => a.nombre.localeCompare(b.nombre));
    }else{
      this.conductores.sort((a, b) => b.nombre.localeCompare(a.nombre));
    }
  }

  ShowNewTransporte(){
    this.frmaddcond.conductor = new Conductor()
    this.frmaddcond.isedit = false
    this.frmaddcond.show(()=>{
      this.GetConductores()
    })
  }

  ShowEditTransporte(i){
    this.frmaddcond.conductor = i as Conductor
    this.frmaddcond.isedit = true
    this.frmaddcond.show(()=>{
      this.GetConductores()
    })
  }

  ShowDeleteTransporte(i){
    const opciones:ALertOption = new ALertOption()
    opciones.showCancelButton = true
    this.data.notify("Desea eliminar este registro?","Atencion",this.data.alertType.warning,opciones,()=>{
      this.frmaddcond.BorrarConductor(i as Conductor).subscribe(
        (data)=>{this.data.notify("Elemento eliminado","Exito",this.data.alertType.success,opciones,()=>{this.GetConductores()})},
        (error)=>{console.log(error);
        }
      )},
    ()=>{})
  }

}
