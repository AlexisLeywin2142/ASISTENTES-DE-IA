import { Component, Inject, OnInit } from '@angular/core';
import { MatDialog, MatDialogRef, MAT_DIALOG_DATA } from '@angular/material';
import * as moment from 'moment';
import { ALertOption } from 'src/app/Models/alert/alert-option';
import { Cliente } from 'src/app/Models/cliente/cliente';
import { Filtro } from 'src/app/Models/filtro/filtro';
import { Moneda } from 'src/app/Models/moneda/moneda';
import { Proveedor } from 'src/app/Models/proveedor/proveedor';
import { TipoDocumento } from 'src/app/Models/tipodocumento/tipo-documento';
import { Usuario } from 'src/app/Models/usuario/usuario';
import { AuthService } from 'src/app/Service/auth.service';
import { DataService } from 'src/app/Service/data.service';

@Component({
  selector: 'app-add-salida',
  templateUrl: './add-salida.component.html',
  styleUrls: ['./add-salida.component.css']
})
export class AddSalidaComponent implements OnInit {
  public funcion: Function;
  public isShow: boolean = false;
  public isedit: boolean = false;
  public fechaHoraActual: Date;
  public formapagos: any[] = [];
  public bancos: any[] = [];
  public medios_pago = [];
  public monedas: Moneda[] = [];
  public salida: any = {};
  public listaProveedores: any[] = [];
  public proveedor: Proveedor = new Proveedor();
  public filtro: Filtro = new Filtro();
  public options: ALertOption = new ALertOption();

  loadingProveedores: boolean = false;
  expandedStates: boolean[] = [false, false, false];
  public usuario: Usuario = new Usuario();
  public tipodocumentos: TipoDocumento[] = [];
  constructor(private dataService: DataService,
    private auth: AuthService, public dialog: MatDialog,
    public dialogRef: MatDialogRef<AddSalidaComponent>,
    @Inject(MAT_DIALOG_DATA) public data: any) {
    this.isedit = data ? data.isedit : false;
  }

  ngOnInit() {
    this.GetMonedas()
    this.getTipoDocumento()
    this.getTipoOpe()
    this.getBancos()
    this.getFormasPago()
    if (!this.data && !this.isedit) {
      this.salida.estado = "EMI"
      this.usuario = this.auth.getCurrentUser();
      this.salida.idsucursal = parseInt(this.dataService.getSucursalId());
      this.salida.tcambio = 1
      this.salida.moneda = 'PEN'
      this.salida.formapago = '10'
      this.salida.fecha = moment(new Date()).format('YYYY-MM-DD')
      this.salida.hora = moment(new Date()).format('HH:mm')

    } else {
      this.proveedor = this.data.salida ? this.data.salida.idproveedor : new Proveedor();
      this.salida = {
        ...this.data.salida,
        idproveedor: this.data.salida.idproveedor ? this.data.salida.idproveedor.idprovee : null,
        idsucursal: this.data.salida.idsucursal ? this.data.salida.idsucursal.idsucursal : this.dataService.getSucursalId(),
      }
      console.log("Salida recibida:", this.salida);

    }
  }

  GetMonedas() {
    this.dataService.GetSimple(this.dataService.api.moneda).subscribe(r => {
      this.monedas = r;
    })

  }

  getFormasPago() {
    this.dataService.GetSimple(this.dataService.api.mediopago).subscribe(r => {
      this.formapagos = r;
    })
  }

  getBancos() {
    this.dataService.GetSimple(this.dataService.api.bancos).subscribe(r => this.bancos = r)
  }


  getTipoDocumento() {

    this.dataService.GetSimple(this.dataService.api.tipodocumento).subscribe(r => {
      try {
        this.tipodocumentos = r;
      } catch (ex) { console.log(ex); }
    });
  }

  getTipoOpe() {
    this.dataService.GetSimple(this.dataService.api.tipo_ope).subscribe(r => this.medios_pago = r)
  }

  searchEntidad(){
    if (this.salida.ruc && this.salida.ruc.length > 0 && this.salida.ruc.length <12) {
      this.dataService.Consulta('ruc',this.salida.ruc)
      .then((response)=>{
        console.log(response);
        if (response.result =1) {
          const res = response.message;
          this.salida.razonsocial = res.razon_social;
          this.salida.tipodoc = this.salida.ruc.length == 8 ? '1' : '6';
        }
        
      })
      .catch((error)=>{
        this.salida.ruc = ''
        this.salida.razonsocial = ''
        this.dataService.notify("Error al buscar el RUC", "Error", this.dataService.alertType.error);
      })
    }else{
      this.dataService.notify("Ingrese un RUC válido", "Advertencia", this.dataService.alertType.warning);
    }
  }

  getTipocambio() {
    if (this.salida.moneda == 'PEN') {
      this.salida.tcambio = 1;
    } else {
      this.dataService.GetTipoCambio(this.salida.fecha).then(r => {
        console.log(r);
        this.salida.tcambio = r.venta;
      })
    }
  }


  onSearch(event: { term: string, items: any[] }) {
    const term = event.term;
    this.loadingProveedores = true;
    if (term.length < 1) {
      this.listaProveedores = [];
      this.loadingProveedores = false;
      return;
    }

    // Llamada al servicio para hacer la búsqueda en la API
    this.dataService.GetFromValue("proveedor", "like", term).subscribe(
      (data) => {
        console.log(data);

        this.listaProveedores = data;
        this.loadingProveedores = false;
      },
      (error) => {
        console.error(error);
        this.loadingProveedores = false;
      }
    );
  }

  onSelectOrden(proveedor: any) {
    console.log(proveedor);

    if (proveedor) {
      this.proveedor = proveedor;
      this.salida.idproveedor = proveedor.idprovee;
      console.log("Salida actual:", this.salida);

    }
  }

  Save() {
    if (!this.salida.ruc || this.salida.concepto == '' || this.salida.total == 0) {
      this.dataService.notify("Debe completar todos los campos", "Error", this.dataService.alertType.warning);
      return;
      
    }

    if (!this.isedit) {
      console.log(this.salida);
      this.GuardarSalida()


    } else {
      console.log("actualizando");
      this.ActualizarSalida()

    }

  }

  GuardarSalida() {
    this.dataService.Post('salida', this.salida).subscribe(r => {
      console.log(r);
      if (r.idsalida) {
        this.dataService.notify("Salida guardada correctamente", "Éxito", this.dataService.alertType.success,new ALertOption(),()=>{this.dialogRef.close();});
      } else {
        this.dataService.notify(r.message, "Error", this.dataService.alertType.error);
      }
    }, error => {
      console.error(error);
      this.dataService.notify("Error al guardar la salida", "Error", this.dataService.alertType.error);
    });
  }

  ActualizarSalida() {
    this.dataService.Put('salida', this.salida.idsalida, this.salida).subscribe(r => {
      console.log(r);
      if (r.status === 'success') {
        this.dataService.notify("Salida actualizada correctamente", "Éxito", this.dataService.alertType.success,new ALertOption(),()=>{this.dialogRef.close();});
      } else {
        this.dataService.notify(r.message, "Error", this.dataService.alertType.error);
      }
    }, error => {
      console.error(error);
      this.dataService.notify("Error al actualizar la salida", "Error", this.dataService.alertType.error);
    });
  }

  close() {
    this.dialogRef.close();
  }
}
