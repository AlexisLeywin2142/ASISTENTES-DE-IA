import { Component, ElementRef, OnInit, ViewChild } from '@angular/core';
import { LoadingComponent } from '../../objects/loading/loading.component';
import { DatePipe } from '@angular/common';
import { FormBuilder, FormGroup, Validators } from '@angular/forms';
import { AuthService } from 'src/app/Service/auth.service';
import { DataService } from 'src/app/Service/data.service';
import { Transportista } from 'src/app/Models/transportista/transportista';
import { ALertOption } from 'src/app/Models/alert/alert-option';

@Component({
  selector: 'app-add-transportista',
  templateUrl: './add-transportista.component.html',
  styleUrls: ['./add-transportista.component.css']
})
export class AddTransportistaComponent implements OnInit {
  @ViewChild('artloading', null) artloading: LoadingComponent;
  @ViewChild('btnshowtransport', null) btnshowtransport: ElementRef;
  @ViewChild('btnclose', null) btnclose: ElementRef;
  public funcion: Function;
  public isShow: boolean = false;
  public TransportForm: FormGroup;
  public transporte:Transportista = new Transportista();
  alertoption:ALertOption= new ALertOption()
  public isedit:boolean = false;
  constructor(private data: DataService, private datepipe: DatePipe, private auth: AuthService, private fb: FormBuilder) { }

  ngOnInit() {
  }

  public show(affterfunction: Function = null) {

    this.funcion = affterfunction;
    this.isShow = true;
    this.inicializarFormulario()
    //this.GetDatos()
    setTimeout(async () => {
      this.btnshowtransport.nativeElement.click();
      this.artloading.show('Cargando datos');
      if (this.isedit) {
        this.GetTransportista()
      }
      this.artloading.hide();
      console.log("mostrando series");
    }, 10);
  }

  inicializarFormulario() {
    
    this.TransportForm = this.fb.group({
      idtransporte:[''],
      razonsocial:['', Validators.required],
      ruc:['', Validators.required],
      direccion:['', Validators.required],
      provincia:[''],
      codpostal:['', Validators.required],
      region:[''],
      telefono:[''],
      email:[''],
      nacion:['1', Validators.required],
      nota:[''],
      tipo_doc:['', Validators.required],
    });

  }

  GetTransportista(){
    this.TransportForm.patchValue({
      idtransporte:this.transporte.idtransporte,
      razonsocial:this.transporte.razonsocial,
      ruc:this.transporte.ruc,
      direccion:this.transporte.direccion,
      provincia:this.transporte.provincia,
      codpostal:this.transporte.codpostal,
      region:this.transporte.region,
      telefono:this.transporte.telefono,
      fax:this.transporte.fax,
      nacion:this.transporte.nacion,
      nota:this.transporte.nota,
      tipo_doc:this.transporte.tipo_doc
    })
  }

  SearchTransporte(){
    const documento = this.TransportForm.get('ruc');
    console.log(documento);
    
    this.data.Consulta('ruc',documento.value).then(
      (data)=>{
        this.TransportForm.get('razonsocial').setValue(data.message.razon_social)
        this.TransportForm.get('direccion').setValue(data.message.domicilio_fiscal)
        if (documento.value.length > 8) {
          this.TransportForm.get('tipo_doc').setValue('6')
        }else{
          this.TransportForm.get('tipo_doc').setValue('1')
        }
        console.log(data)})
  }

  getValidationClass(controlName: string): string {
    const control = this.TransportForm.get(controlName);
    if (control && control.touched) {
      return control.valid ? 'is-valid' : 'is-invalid';
    }
    return '';
  }

  close() {

    this.btnclose.nativeElement.click();
    setTimeout(() => {
      this.isShow = false;
    }, 500);
    setTimeout(() => { if (this.funcion != null) { this.funcion(); } }, 10);
  }

  PreparaData() {
    const formValue = this.TransportForm.value;

    // Crear una nueva instancia de Factura usando los valores del formulario
    this.transporte = {
      ...formValue,
    } as Transportista;
    console.log(this.transporte);

  }

  GuardarTransportista(){
    this.data.Post(this.data.api.transportista,this.transporte).subscribe(
      (data)=>{
        console.log(data);
        this.data.notify("Operacion exitosa","Exito",this.data.alertType.success,this.alertoption,()=>{this.close()});
      },
      (error)=>{})
  }

  ActualizarTransportista(){
    this.data.Put(this.data.api.transportista,this.transporte.idtransporte.toString(),this.transporte).subscribe(
      (data)=>{
        console.log(data);
        this.data.notify("Operacion exitosa","Exito",this.data.alertType.success,this.alertoption,()=>{this.close()});
      },
      (error)=>{})
  }

  BorrarTransportista(trans:Transportista){
    return this.data.Delete(this.data.api.transportista,trans.idtransporte.toString())
  }

  Guardar(){
    this.PreparaData();
    if (this.isedit) {
      this.ActualizarTransportista()
    }else{
      this.GuardarTransportista();
    }
  }
}
