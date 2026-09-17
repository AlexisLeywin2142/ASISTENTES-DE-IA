import { DatePipe } from '@angular/common';
import { Component, ElementRef, OnInit, ViewChild } from '@angular/core';
import { FormGroup, FormBuilder, Validators } from '@angular/forms';
import { ALertOption } from 'src/app/Models/alert/alert-option';
import { Vehiculo } from 'src/app/Models/vehiculo/vehiculo';
import { AuthService } from 'src/app/Service/auth.service';
import { DataService } from 'src/app/Service/data.service';
import { LoadingComponent } from '../../objects/loading/loading.component';

@Component({
  selector: 'app-add-vehiculo',
  templateUrl: './add-vehiculo.component.html',
  styleUrls: ['./add-vehiculo.component.css']
})
export class AddVehiculoComponent implements OnInit {
  @ViewChild('artloading', null) artloading: LoadingComponent;
  @ViewChild('btnshowvehi', null) btnshowvehi: ElementRef;
  @ViewChild('btnclose', null) btnclose: ElementRef;
  public funcion: Function;
  public isShow: boolean = false;
  public VehiculoForm: FormGroup;
  public vehiculo:Vehiculo = new Vehiculo();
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
      this.btnshowvehi.nativeElement.click();
      this.artloading.show('Cargando datos');
      if (this.isedit) {
        this.GetVehiculo()
      }
      this.artloading.hide();
      console.log("mostrando series");
    }, 10);
  }

  inicializarFormulario() {
    
    this.VehiculoForm = this.fb.group({
      idvehiculo:[''],
      placa:['', Validators.required],
      certifica:['', Validators.required],
      confvehi:['', Validators.required],
      color:[''],
      anio:['', Validators.required],
    });

  }

  GetVehiculo(){
    this.VehiculoForm.patchValue({
      idvehiculo:this.vehiculo.idvehiculo,
      placa:this.vehiculo.placa,
      certifica:this.vehiculo.certifica,
      confvehi:this.vehiculo.confvehi,
      color:this.vehiculo.color,
      anio:this.vehiculo.anio,
    })
  }

  Searchvehiculo(){
    const documento = this.VehiculoForm.get('ruc');
    console.log(documento);
    
    this.data.Consulta('ruc',documento.value).then(
      (data)=>{
        this.VehiculoForm.get('razonsocial').setValue(data.message.razon_social)
        this.VehiculoForm.get('direccion').setValue(data.message.domicilio_fiscal)
        if (documento.value.length > 8) {
          this.VehiculoForm.get('tipo_doc').setValue('6')
        }else{
          this.VehiculoForm.get('tipo_doc').setValue('1')
        }
        console.log(data)})
  }

  getValidationClass(controlName: string): string {
    const control = this.VehiculoForm.get(controlName);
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
    const formValue = this.VehiculoForm.value;

    // Crear una nueva instancia de Factura usando los valores del formulario
    this.vehiculo = {
      ...formValue,
    } as Vehiculo;
    console.log(this.vehiculo);

  }

  GuardarVehiculo(){
    this.data.Post(this.data.api.vehiculo,this.vehiculo).subscribe(
      (data)=>{
        console.log(data);
        this.data.notify("Operacion exitosa","Exito",this.data.alertType.success,this.alertoption,()=>{this.close()});
      },
      (error)=>{})
  }

  ActualizarVehiculo(){
    this.data.Put(this.data.api.vehiculo,this.vehiculo.idvehiculo.toString(),this.vehiculo).subscribe(
      (data)=>{
        console.log(data);
        this.data.notify("Operacion exitosa","Exito",this.data.alertType.success,this.alertoption,()=>{this.close()});
      },
      (error)=>{})
  }

  BorrarVehiculo(trans:Vehiculo){
    return this.data.Delete(this.data.api.vehiculo,trans.idvehiculo.toString())
  }

  Guardar(){
    this.PreparaData();
    if (this.isedit) {
      this.ActualizarVehiculo()
    }else{
      this.GuardarVehiculo();
    }
  }

}
