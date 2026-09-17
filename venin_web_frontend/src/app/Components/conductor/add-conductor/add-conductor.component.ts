import { DatePipe } from '@angular/common';
import { Component, ElementRef, OnInit, ViewChild } from '@angular/core';
import { FormGroup, FormBuilder, Validators } from '@angular/forms';
import { ALertOption } from 'src/app/Models/alert/alert-option';
import { Conductor } from 'src/app/Models/conductor/conductor';
import { AuthService } from 'src/app/Service/auth.service';
import { DataService } from 'src/app/Service/data.service';
import { LoadingComponent } from '../../objects/loading/loading.component';
import { Cliente } from 'src/app/Models/cliente/cliente';
import { AddVehiculoComponent } from '../../vehiculo/add-vehiculo/add-vehiculo.component';
import { Vehiculo } from 'src/app/Models/vehiculo/vehiculo';

@Component({
  selector: 'app-add-conductor',
  templateUrl: './add-conductor.component.html',
  styleUrls: ['./add-conductor.component.css']
})
export class AddConductorComponent implements OnInit {

  @ViewChild('artloading', null) artloading: LoadingComponent;
  @ViewChild('btnshowtransport', null) btnshowtransport: ElementRef;
  @ViewChild('btnclose', null) btnclose: ElementRef;
  @ViewChild(AddVehiculoComponent, null) public fmraddvehiculo: AddVehiculoComponent;
  public funcion: Function;
  public isShow: boolean = false;
  public ChoferForm: FormGroup;
  public conductor:Conductor = new Conductor();
  public vehiculos:Vehiculo[] = [];
  alertoption:ALertOption= new ALertOption()
  public isedit:boolean = false;
  constructor(private data: DataService, private datepipe: DatePipe, private auth: AuthService, private fb: FormBuilder) { }

  ngOnInit() {
  }

  public show(affterfunction: Function = null) {

    this.funcion = affterfunction;
    this.isShow = true;
    this.GetVehiculos()
    this.inicializarFormulario()
    //this.GetDatos()
    setTimeout(async () => {
      this.btnshowtransport.nativeElement.click();
      this.artloading.show('Cargando datos');
      if (this.isedit) {
        this.GetConductor()
      }
      this.artloading.hide();
      console.log("mostrando series");
    }, 10);
  }

  GetVehiculos(){
    this.data.GetSimple(this.data.api.vehiculo).subscribe(
      (data)=>{this.vehiculos = data},
      (error)=>{}
    )
  }

  inicializarFormulario() {
    
    this.ChoferForm = this.fb.group({
      idchofer:[''],
      nombre:['', Validators.required],
      apellidos:['', Validators.required],
      licencia:['', Validators.required],
      tipo_doc:[''],
      dni:['', Validators.required],
      idvehiculo:['1', Validators.required]
    });

  }

  showaddvehiculo() {

    // document.getElementById('frmfactura').style.overflow = 'auto';
    // document.body.style.overflow = 'auto';
    this.fmraddvehiculo.vehiculo = new Vehiculo()
    this.fmraddvehiculo.show(() => {
      // document.getElementById('frmfactura').style.overflow = 'auto';
      // document.body.style.overflow = '';
      console.log("exito");
      this.GetVehiculos()
      this.ChoferForm.get('idvehiculo').patchValue({
        idvehiculo: this.fmraddvehiculo.vehiculo.idvehiculo,
      });

    })
  }

  GetConductor(){
    this.ChoferForm.patchValue({
      idchofer:this.conductor.idchofer,
      nombre:this.conductor.nombre,
      apellidos:this.conductor.apellidos,
      licencia:this.conductor.licencia,
      tipo_doc:this.conductor.tipo_doc,
      dni:this.conductor.dni,
      idvehiculo:this.conductor.idvehiculo.idvehiculo,
    })
  }

  SearchConductor(){
    const documento = this.ChoferForm.get('dni');
    console.log(documento);
    
    this.data.Consulta('ruc',documento.value).then(
      (data)=>{
        console.log(data);
        
        // this.ChoferForm.get('razonsocial').setValue(data.message.razon_social)
        // this.ChoferForm.get('direccion').setValue(data.message.domicilio_fiscal)
        if (documento.value.length > 8) {
          this.ChoferForm.get('tipo_doc').setValue('6')
        }else{
          this.ChoferForm.get('tipo_doc').setValue('1')
        }
        console.log(data)})
  }

  getValidationClass(controlName: string): string {
    const control = this.ChoferForm.get(controlName);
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
    const formValue = this.ChoferForm.value;

    // Crear una nueva instancia de Factura usando los valores del formulario
    this.conductor = {
      ...formValue,
      idvehiculo: formValue.idvehiculo
    } as Conductor;
    console.log(this.conductor);

  }

  GuardarConductor(){
    this.data.Post(this.data.api.conductor,this.conductor).subscribe(
      (data)=>{
        console.log(data);
        this.data.notify("Operacion exitosa","Exito",this.data.alertType.success,this.alertoption,()=>{this.close()});
      },
      (error)=>{})
  }

  ActualizarConductor(){
    this.data.Put(this.data.api.conductor,this.conductor.idchofer.toString(),this.conductor).subscribe(
      (data)=>{
        console.log(data);
        this.data.notify("Operacion exitosa","Exito",this.data.alertType.success,this.alertoption,()=>{this.close()});
      },
      (error)=>{})
  }

  BorrarConductor(cond:Conductor){
    return this.data.Delete(this.data.api.conductor,cond.idchofer.toString())
  }

  Guardar(){
    this.PreparaData();
    if (this.isedit) {
      this.ActualizarConductor()
    }else{
      this.GuardarConductor();
    }
  }

}
