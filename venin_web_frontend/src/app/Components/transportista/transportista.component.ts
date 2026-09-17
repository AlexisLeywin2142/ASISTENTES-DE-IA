import { Component, OnInit, ViewChild } from '@angular/core';
import { AlertComponent } from '../objects/alert/alert/alert.component';
import { Title } from '@angular/platform-browser';
import { Cliente } from 'src/app/Models/cliente/cliente';
import { TipoDocumento } from 'src/app/Models/tipodocumento/tipo-documento';
import { DataService } from 'src/app/Service/data.service';
import { ClienteEditComponent } from '../cliente/cliente-edit/cliente-edit.component';
import { LoadingComponent } from '../objects/loading/loading.component';
import { NothingComponent } from '../objects/nothing/nothing.component';
import { Transportista } from 'src/app/Models/transportista/transportista';
import { Filtro } from 'src/app/Models/filtro/filtro';
import { AddTransportistaComponent } from './add-transportista/add-transportista.component';
import { ALertOption } from 'src/app/Models/alert/alert-option';

@Component({
  selector: 'app-transportista',
  templateUrl: './transportista.component.html',
  styleUrls: ['./transportista.component.css']
})
export class TransportistaComponent implements OnInit {
  @ViewChild(LoadingComponent, null) public loading: LoadingComponent;
  @ViewChild(NothingComponent, null) public nothing: NothingComponent;
  @ViewChild(AlertComponent, null) public alert: AlertComponent;
  @ViewChild(AddTransportistaComponent, null) public frmaddtrans: AddTransportistaComponent;
  public cliente: Cliente = new Cliente();
  public transportistas: Transportista[] = [];
  public tipodocumentos: TipoDocumento[] = [];
  public orden:string;
  public pgcliente= 0;
  public filtro: Filtro = new Filtro()
  constructor(private title: Title,private data: DataService) { }

  ngOnInit() {
    this.title.setTitle('Transportistas | Sistema Venin');
    this.GetTransportistas()
  }

  GetTransportistas(){
    this.data.GetSimple(this.data.api.transportista).subscribe(
      (data)=>{
        this.transportistas = data;
      },
      (error)=>{console.log(error);
      },
    )
  }

  SearchTransportista(){
    this.data.GetFromValue(this.data.api.transportista,'like',this.filtro.razonsocial).subscribe(r=>{
      console.log(r);
      if (r.status==='error') {
        this.transportistas=[];
        console.log(r.message);
      }else{
        this.transportistas=r;
      }
    },e=>{console.log(e.error);this.GetTransportistas()})
  }

  OrdenarItems(){
    if (this.orden=='ASC') {
      this.transportistas.sort((a, b) => a.razonsocial.localeCompare(b.razonsocial));
    }else{
      this.transportistas.sort((a, b) => b.razonsocial.localeCompare(a.razonsocial));
    }
  }

  ShowNewTransporte(){
    this.frmaddtrans.transporte = new Transportista()
    this.frmaddtrans.isedit = false
    this.frmaddtrans.show(()=>{
      this.GetTransportistas()
    })
  }

  ShowEditTransporte(i){
    this.frmaddtrans.transporte = i as Transportista
    this.frmaddtrans.isedit = true
    this.frmaddtrans.show(()=>{
      this.GetTransportistas()
    })
  }

  ShowDeleteTransporte(i){
    const opciones:ALertOption = new ALertOption()
    opciones.showCancelButton = true
    this.data.notify("Desea eliminar este registro?","Atencion",this.data.alertType.warning,opciones,()=>{
      this.frmaddtrans.BorrarTransportista(i as Transportista).subscribe(
        (data)=>{this.data.notify("Elemento eliminado","Exito",this.data.alertType.success,opciones,()=>{this.GetTransportistas()})},
        (error)=>{console.log(error);
        }
      )},
    ()=>{})
  }
}
