import { Component, ElementRef, OnInit, ViewChild } from '@angular/core';
import { AlertComponent } from '../../objects/alert/alert/alert.component';
import { ALertOption } from 'src/app/Models/alert/alert-option';
import { Cliente } from 'src/app/Models/cliente/cliente';
import { Factura } from 'src/app/Models/factura/factura';
import { Filtro } from 'src/app/Models/filtro/filtro';
import { Usuario } from 'src/app/Models/usuario/usuario';
import { ArticuloDialogComponent } from '../../articulo/articulo-dialog/articulo-dialog.component';
import { ClienteDialogComponent } from '../../cliente/cliente-dialog/cliente-dialog.component';
import { ClienteEditComponent } from '../../cliente/cliente-edit/cliente-edit.component';
import { LoadingComponent } from '../../objects/loading/loading.component';
import { DatePipe } from '@angular/common';
import { AuthService } from 'src/app/Service/auth.service';
import { DataService } from 'src/app/Service/data.service';
import * as moment from 'moment';
import { Cotizacion } from 'src/app/Models/cotizacion/cotizacion';
import { DetCotiza } from 'src/app/Models/cotizacion/det-cotiza';
import { Moneda } from 'src/app/Models/moneda/moneda';
import { TipoDocumento } from 'src/app/Models/tipodocumento/tipo-documento';
import { Articulo } from 'src/app/Models/articulo/articulo';

@Component({
  selector: 'app-add-cotizacion',
  templateUrl: './add-cotizacion.component.html',
  styleUrls: ['./add-cotizacion.component.css']
})
export class AddCotizacionComponent implements OnInit {
  public funcion: Function;
  public isShow: boolean = false;
  public cotizacion: Cotizacion = new Cotizacion()

  public detallescotiza: DetCotiza[] = [];
  submitted = false;

  public tipodocumentos: TipoDocumento[] = [];
  public cliente: Cliente = new Cliente()
  public fechaHoraActual: Date;
  public tipotransacciones: any[] = [];
  public monedas: Moneda[] = [];
  public listapersonal: any[] = [];
  public options: ALertOption = new ALertOption();
  public usuario: Usuario = new Usuario();
  public isenabled: Boolean = true;
  public filtroguia: Filtro = new Filtro()

  public detallesAnteriores: DetCotiza[] = [];

  // Variables para el redimensionamiento
  private resizingColumn: HTMLElement | null = null;
  private startX: number = 0;
  private startWidth: number = 0;
  @ViewChild('btnshowCotizacion', null) btnshowCotizacion: ElementRef;
  @ViewChild('btnclose', null) btnclose: ElementRef;
  @ViewChild('loading', null) loading: LoadingComponent;
  @ViewChild(AlertComponent, null) alert: AlertComponent;
  @ViewChild(ArticuloDialogComponent, null) newarticulo: ArticuloDialogComponent;
  @ViewChild(ClienteDialogComponent, null) newcliente: ClienteDialogComponent;
  @ViewChild(ClienteEditComponent, null) public fmclienteedit: ClienteEditComponent;
  constructor(private data: DataService, private datepipe: DatePipe, private auth: AuthService) {
    this.fechaHoraActual = new Date();
    this.usuario = this.auth.getCurrentUser();
  }

  ngOnInit() {
  }

  public show(affterfunction: Function = null) {
    this.funcion = affterfunction;
    this.isShow = true;
    this.detallesAnteriores = [];

    if (this.isenabled) {
      this.cliente.documento = '1';
      this.cotizacion.moneda = 'PEN';
      this.cotizacion.serie = this.data.get_serie_cotizacion();
      this.cotizacion.estado = 'EMI';
      this.cotizacion.documen = 'COT';
      this.cotizacion.clasepago = 'CON';
      this.cotizacion.tipo_ope = '01'; 
      this.cotizacion.diasletras = '0';
      this.cotizacion.tcambio = '1';
      this.cotizacion.idvende = parseInt(this.data.getPersonalId());
      this.cotizacion.igv = 18;
      this.cotizacion.fecha = moment(this.fechaHoraActual).format('YYYY-MM-DD');
    }

    setTimeout(async () => {
      this.btnshowCotizacion.nativeElement.click();
      this.loading.show('Cargando datos');

      this.getTipoDocumento();
      this.GetPersonal();
      this.GetMonedas();
      this.GetTipoTransacciones();

      if (!this.isenabled) {
        this.getCotizacion();
      } else {
        this.PrepararData(); 
      }

      this.loading.hide();
    }, 10);
  }

  GetMonedas() {
    this.data.GetSimple(this.data.api.moneda).subscribe(r => {
      this.monedas = r;
    })

  }

  GetPersonal() {
    this.data.GetSimple(this.data.api.personal).subscribe(r => {
      this.listapersonal = r;
    })

  }

  getTipoDocumento() {

    this.data.GetSimple(this.data.api.tipodocumento).subscribe(r => {
      try {
        this.tipodocumentos = r;
      } catch (ex) { console.log(ex); }
    });
  }

  GetTipoTransacciones() {
    this.data.GetSimple(this.data.api.catalog17).subscribe(r => {
      this.tipotransacciones = r;
    })
  }

  getCotizacion() {
    this.data.GetFromId(this.data.api.cotizacion, this.cotizacion.idcotiza.toString()).subscribe(r => {
      console.log("Cotizacion obtenida", r);

      this.cotizacion = r;
      // this.cliente.documento = r.ruc;
      // this.cliente.nombre = r.apellidos;
      // this.cliente.direccion = r.direccion;
      this.cliente = r.cliente;
      this.detallescotiza = r.detalles
      this.detallesAnteriores = r.detalles.map(d => ({ ...d })); // Crear una copia profunda de los detalles originales

    }, e => {
      this.data.notify("Error al obtener la cotizacion", "Error", this.data.alertType.error, this.options);
      console.log(e);
    })
  }

  async GetCliente() {
    console.log("buscando cliente");
    await this.data.AsyncGetFromValue(this.data.api.cliente, 'documento', this.cliente.documento).then(async r => {
      console.log(r);

      if (r.length < 1) {
        console.log("buscando en sunat");
        await this.data.Consulta('ruc', this.cliente.documento).then(r => {
          console.log(r);
          if (r.result != 0 && r.message.razon_social != null) {
            this.cliente.nombre = r.message.razon_social
            this.cliente.direccion = r.message.domicilio_fiscal
            this.cotizacion.direccion = r.message.domicilio_fiscal

          } else {
            console.log(r.message);
            this.data.notify("Usuario no encontrado", "Error", this.data.alertType.warning, this.options);

          }
        }).catch(e => { this.data.notify("Usuario no encontrado", "Error", this.data.alertType.warning, this.options) });
      } else {
        console.log(r);
        this.cliente = r[0];
        this.cotizacion.idcliente = this.cliente.idcliente
        this.cotizacion.direccion = this.cliente.direccion

      }
    }, e => {
      this.data.notify("Usuario no encontrado", "Error", this.data.alertType.error); console.log(e);
    })
  }

  mostrarcliente() {
    document.getElementById('frmcotiza').style.overflow = 'hidden';
    document.body.style.overflow = 'hidden';
    this.newcliente.cliente = new Cliente()
    this.newcliente.show(() => {
      document.getElementById('frmcotiza').style.overflow = 'auto';
      document.body.style.overflow = '';
      console.log("exito");
      this.cliente = this.newcliente.cliente;
      this.cotizacion.idcliente = this.cliente.idcliente
      this.cotizacion.direccion = this.cliente.direccion
    })
  }

  showaddcliente() {

    document.getElementById('frmcotiza').style.overflow = 'auto';
    document.body.style.overflow = 'auto';

    this.fmclienteedit.cliente = new Cliente();
    this.fmclienteedit.iseditable = false;
    this.fmclienteedit.clientedirecciones = [];
    this.fmclienteedit.show(() => {
      document.getElementById('frmcotiza').style.overflow = 'auto';
      document.body.style.overflow = 'auto';
      this.cliente = this.fmclienteedit.cliente;
      this.cotizacion.idcliente = this.cliente.idcliente
      console.log("Nuevo cliente obtenido", this.cliente);

    });
  }

  CalcularDetCotiza(index: number) {
    const item: DetCotiza = this.detallescotiza[index];

    if (item.afectoigv === '6') {
      item.igv = '0.00'
      item.valorunit = item.preuni
      item.valgratui = (+item.valorunit * +item.cantidad).toFixed(2);
    } else {
      item.igv = (this.cotizacion.igv).toString()
      !item.preuni ? item.preuni = (+item.valorunit * (1 + (+item.igv / 100))).toFixed(5) :
        item.valorunit = (+item.preuni / (1 + (+item.igv / 100))).toFixed(5);

      item.valgratui = '0.00'
    }
    item.totdscto = (+item.valorunit * +item.cantidad * (+item.descuento / 100)).toFixed(2);
    item.impneto = ((+item.valorunit * (+item.cantidad)) - (+item.totdscto)).toFixed(2);
    item.igvi = (((+item.valorunit * +item.cantidad) - (+item.totdscto)) * (+item.igv / 100)).toFixed(2);
    item.impnetoct = ((+item.preuni) * (+item.cantidad)).toFixed(2);
  }

  AddDetCotiza() {
    document.getElementById('frmcotiza').style.overflow = 'hidden';
    document.body.style.overflow = 'hidden';
    this.newarticulo.articulo = new Articulo()
    this.newarticulo.origin = 'ventas'
    this.newarticulo.show();
    this.newarticulo.onArticuloSeleccionado = (data) => {
      this.agregarItemSeleccionado(data);

    };
    document.getElementById('frmcotiza').style.overflow = 'auto';
    document.body.style.overflow = '';

  }

  agregarItemSeleccionado(data: { articulo: Articulo, precio: any }) {
    // document.getElementById('frmfactura').style.overflow = 'auto';
    // document.body.style.overflow = '';
    const articulo = data.articulo;
    const precio = data.precio
    if (data.articulo.idproduct != undefined && data.precio.preventa != undefined) {
      let newdetalle: DetCotiza = new DetCotiza();
      newdetalle.articulo = articulo;
      newdetalle.idproduct = articulo.idproduct;
      newdetalle.unidad = precio.unidad.unidad;
      newdetalle.preuni = parseFloat(precio.preventa).toFixed(2);
      newdetalle.cantidad = precio.cantidad.toString();
      newdetalle.afectoigv = articulo.afectoigv;
      newdetalle.descuento = '0.00'
      // newdetalle.idunidad = precio.unidad.idunidad
      newdetalle.anticipo = articulo.nombre === 'ANTICIPO' ? true : false;
      // newdetalle.preciomin = precio.preciomin
      this.detallescotiza.push(newdetalle);
      console.log("Detalles actuales: ", this.detallescotiza);

      this.CalcularDetCotiza(this.detallescotiza.length - 1)
      this.CalcularSumas();
    }
  }

  UpdateDetCotiza(index: number, field: string, value: string) {
    this.detallescotiza[index][field] = value;
    if (field === 'preuni' || field === 'valorunit' || field === 'cantidad' || field === 'descuento') {
      this.CalcularDetCotiza(index);

    }

  }

  DeleteDetCotiza(index: number) {
    this.detallescotiza.splice(index, 1);
    this.CalcularSumas();
  }

  CalcularSumas() {
    this.cotizacion.valorvta = 0
    this.cotizacion.igvt = 0
    this.cotizacion.impinafec = 0
    this.cotizacion.impnogrv = 0
    this.cotizacion.totaldscto = 0
    this.cotizacion.totgratui = 0
    this.cotizacion.tot_icbp = 0

    this.detallescotiza.forEach(detfactu => {
      switch (detfactu.afectoigv) {
        case '1':

          this.cotizacion.valorvta = parseFloat((this.cotizacion.valorvta + (+detfactu.impneto)).toFixed(2));
          console.log(this.cotizacion.valorvta);
          this.cotizacion.igvt = parseFloat((this.cotizacion.igvt + (+detfactu.igvi)).toFixed(2))
          break;
        case '9':
        case '16':
          this.cotizacion.impinafec = parseFloat((this.cotizacion.impinafec + (+detfactu.impneto)).toFixed(2));
          break;
        case '8':
          this.cotizacion.impnogrv = parseFloat((this.cotizacion.impnogrv + (+detfactu.impneto)).toFixed(2));
          break;
        default:
          this.cotizacion.valorvta = parseFloat((this.cotizacion.valorvta + (+detfactu.impneto)).toFixed(2));
          console.log(this.cotizacion.valorvta);
          this.cotizacion.igvt = parseFloat((this.cotizacion.igvt + (+detfactu.igvi)).toFixed(2))
          break;
      }
      this.cotizacion.totaldscto = parseFloat((this.cotizacion.totaldscto + (+detfactu.totdscto)).toFixed(2));
      this.cotizacion.totgratui = parseFloat((this.cotizacion.totgratui + (+detfactu.valgratui)).toFixed(2));
      detfactu.impto_cbp == '1' ? this.cotizacion.tot_icbp = +detfactu.icbp : detfactu.impto_cbp;
    });

    this.cotizacion.total = parseFloat((this.detallescotiza.reduce((total, detalle) => total + parseFloat(detalle.impnetoct), 0)).toFixed(2));
    this.cotizacion.totalfactu = (+(this.cotizacion.total + this.cotizacion.tot_icbp).toFixed(2));
    this.cotizacion.efectivo = parseFloat((this.cotizacion.total).toFixed(2))
    this.cotizacion.tarjetachq = 0
  }

  async GuardarCliente() {
    return this.data.AsyncPost(this.data.api.cliente, this.cliente)
  }

  GuardarDetalle(detalle: any): Promise<any> {

    return new Promise((resolve, reject) => {
      if (!detalle.unidad) {
        detalle.unidad = detalle.articulo.unidad.unidad
      }
      // detalle.idproduct = detalle.idproduct.idproduct
      this.data.Post(this.data.api.detcotiza, detalle).subscribe(
        (r) => {
          resolve(r);
        },
        (error) => {
          console.error("Error al guardar el detalle:", error);
          reject(error);
        }
      );
    })

  }

  ActualizarDetalle(detalle: DetCotiza, idcotiza: string): Promise<any> {

    return new Promise((resolve, reject) => {
      if (!detalle.unidad) {
        detalle.unidad = detalle.idproduct.unidad.unidad
      }

      this.data.Put(this.data.api.detcotiza, detalle.id_det, detalle).subscribe(
        (r) => {

          // Si el guardado es exitoso, resolver la promesa
          resolve(r);
        },
        (error) => {
          // Si ocurre un error, rechazar la promesa
          console.error("Error al guardar el detalle:", error);
          reject(error);
        }
      );
    })
  }

  EliminarDetalle(detalle_id: string) {
    return new Promise((resolve, reject) => {

      this.data.Delete(this.data.api.detcotiza, detalle_id).subscribe(
        (r) => {

          // Si el guardado es exitoso, resolver la promesa
          resolve(r);
        },
        (error) => {
          // Si ocurre un error, rechazar la promesa
          console.error("Error al guardar el detalle:", error);
          reject(error);
        }
      );
    })
  }

  PrepararData() {
    console.log("Cliente antes de preparar data", this.cotizacion.idcliente);

    this.cotizacion.apellidos = this.cliente.nombre;
    this.cotizacion.ruc = this.cliente.documento;
    this.cotizacion.direccion = this.cliente.direccion
    // this.cotizacion.idcliente = this.cliente.idcliente
    this.cotizacion.idsucursal = parseInt(this.data.getSucursalId());
    this.cotizacion.idvende = parseInt(this.data.getPersonalId())
    this.cotizacion.tip_iden = this.cliente.tipodocide
    console.log("Cliente despues de preparar data", this.cotizacion.idcliente);
    console.log(this.cotizacion);

  }

  validateFields(): boolean {

    return this.cotizacion.fecha && this.cotizacion.apellidos != '';
  }

  onSubmit(): void {
    this.submitted = true;
    if (this.validateFields()) {
      console.log('Data enviada!', this.cotizacion, this.detallescotiza);
    }
  }

  // async GuardarDocumento() {
  //   //guardar el json en el campo texto de la factura
  //   this.loading.show('Cargando datos');
  //   this.PrepararData();

  //   if ((this.cotizacion.fecha && this.cotizacion.total && this.cotizacion.apellidos && this.cotizacion.ruc)) {
  //     try {
  //       const response = await this.data.AsyncPost(this.data.api.cotizacion, this.cotizacion)
  //       console.log("cabezera cotizacion guardada", response);

  //       for (const detallecotizacion of this.detallescotiza) {
  //         detallecotizacion.idcotiza = response.idcotiza;
  //         console.log("guardando detalles");

  //         // Si ocurre un error aquí, lanzará una excepción y detendrá el proceso
  //         await this.GuardarDetalle(detallecotizacion);
  //       }

  //       await new Promise(resolve => setTimeout(resolve, 500)).then(() => {
  //         this.data.notify("Guardado Exitoso", "Exito", this.data.alertType.success, this.options, () => { this.loading.hide(); this.close() })
  //         //this.cotizacion.documen != "PED"?this.EnviarNubefact(response.idcotiza):this.close();

  //       }
  //       );
  //     } catch (error) {
  //       console.log(error);

  //       this.data.notify("Error al guardar los detalles o realizar el proceso.", "Error", this.data.alertType.error, this.options, () => this.loading.hide())
  //     }
  //   } else {
  //     this.data.notify("Datos incompletos.", "Error", this.data.alertType.error, this.options, () => this.loading.hide())
  //   }
  // }

  // async ActualizarDocumento() {
  //   //guardar el json en el campo texto de la factura
  //   this.loading.show('Cargando datos');
  //   this.PrepararData();  

  //   if ((this.cotizacion.fecha && this.cotizacion.total && this.cotizacion.apellidos && this.cotizacion.ruc)) {
  //     try {
  //       const response = await this.data.AsyncPut(this.data.api.cotizacion,this.cotizacion.idcotiza.toString(), this.cotizacion)
  //       for (const detallecotizacion of this.detallescotiza) {
  //         detallecotizacion.idcotiza = this.cotizacion.idcotiza.toString();
  //         console.log("guardando detalles");

  //         // Si ocurre un error aquí, lanzará una excepción y detendrá el proceso 
  //         await this.ActualizarDetalle(detallecotizacion,this.cotizacion.idcotiza.toString());
  //       }

  //       // if (this.guias.length>0) {
  //       //   this.GuardarGuias(this.cotizacion.idcotizacion.toString());
  //       // }
  //       await new Promise(resolve => setTimeout(resolve, 500)).then(() => {
  //         console.log("enviando a nubefact");
  //         this.data.notify("Guardado Exitoso", "Exito", this.data.alertType.success, this.options, () => {this.loading.hide();this.close()})
  //         //this.cotizacion.documen != "PED"?this.EnviarNubefact(response.idcotiza):this.close();

  //       }
  //       );
  //     } catch (error) {
  //       this.data.notify("Error al guardar los detalles o realizar el proceso.", "Error", this.data.alertType.error, this.options, () => this.loading.hide())
  //     }
  //   } else {
  //     this.data.notify("Datos incompletos.", "Error", this.data.alertType.error, this.options, () => this.loading.hide())
  //   }
  // }
  async GuardarDocumento() {
    //guardar el json en el campo texto de la factura
    this.loading.show('Cargando datos');
    this.PrepararData();

    if ((this.cotizacion.fecha && this.cotizacion.apellidos && this.cotizacion.ruc && this.detallescotiza.length > 0)) {
      try {

        const response = await this.data.AsyncPost(this.data.api.cotizacion, this.cotizacion)
        for (const detallefactura of this.detallescotiza) {
          detallefactura.idcotiza = response.idcotiza.toString();
          console.log("guardando detalles");

          // Si ocurre un error aquí, lanzará una excepción y detendrá el proceso
          await this.GuardarDetalle(detallefactura);
        }

        // if (this.cotizacion.clasepago == 'CRE') {
        //   this.GuardarCuotas(response.idcotiza);
        // }
        // if (this.guias.length > 0) {
        //   this.GuardarGuias(response.idcotiza);
        // }
        await new Promise(resolve => setTimeout(resolve, 500)).then(() => {
          console.log("enviando a nubefact");
          this.data.notify("Guardado Exitoso", "Exito", this.data.alertType.success, this.options, () => { this.loading.hide(); this.close() })
          //this.cotizacion.documen != "PED"?this.EnviarNubefact(response.idcotiza):this.close();

        }
        );
      } catch (error) {
        this.data.notify("Error al guardar los detalles o realizar el proceso.", "Error", this.data.alertType.error, this.options, () => this.loading.hide())
      }
    } else {
      this.data.notify("Datos incompletos.", "Error", this.data.alertType.error, this.options, () => this.loading.hide())
    }
  }

  async ActualizarDocumento() {
    //guardar el json en el campo texto de la factura
    this.loading.show('Cargando datos');
    this.PrepararData();
    if (!(this.cotizacion.fecha && this.cotizacion.apellidos && this.cotizacion.ruc && this.detallescotiza.length > 0)) {
      this.data.notify("Datos incompletos.", "Error", this.data.alertType.error, this.options, () => this.loading.hide());
      return;
    }
    try {
      // 1) ACTUALIZAR cabecera
      // if (!this.usuario.aprobador) { //permitir edicion
      //   this.cotizacion.habilitado = false
      // }
      const response = await this.data.AsyncPut(
        this.data.api.cotizacion,
        this.cotizacion.idcotiza.toString(),
        this.cotizacion
      );

      // 3) Preparar los tres grupos de detalles
      // 3a) IDs actuales (los que vienen con id_det)
      const actualesIds = this.detallescotiza
        .filter(d => d.id_det)
        .map(d => d.id_det);

      // 3b) IDs anteriores (los que teníamos guardados al cargar la factura)
      const antiguosIds = this.detallesAnteriores.map(d => d.id_det);

      // 3c) Detalles a borrar (estaban antes y ya no están)
      const detallesParaBorrar = this.detallesAnteriores
        .filter(d => !actualesIds.includes(d.id_det));

      // 3d) Detalles a actualizar (siguen presentes)
      const detallesParaActualizar = this.detallescotiza
        .filter(d => d.id_det && antiguosIds.includes(d.id_det));

      // 3e) Detalles a insertar (nuevos, sin id_det)
      const detallesParaInsertar = this.detallescotiza
        .filter(d => !d.id_det);

      // 4) Ejecutar borrados
      for (const det of detallesParaBorrar) {
        await this.EliminarDetalle(det.id_det.toString());
      }

      // 5) Ejecutar actualizaciones
      for (const det of detallesParaActualizar) {
        det.idcotiza = this.cotizacion.idcotiza.toString();
        await this.ActualizarDetalle(det, this.cotizacion.idcotiza.toString());
      }

      // 6) Ejecutar inserciones
      for (const det of detallesParaInsertar) {
        det.idcotiza = this.cotizacion.idcotiza.toString();
        await this.GuardarDetalle(det);
      }

      // 6) CUOTAS si corresponde
      // if (this.cotizacion.clasepago === 'CRE') {
      //   await this.GuardarCuotas(this.cotizacion.idcotiza.toString());
      // }

      // if (this.guias.length > 0) {
      //   this.GuardarGuias(this.cotizacion.idcotiza.toString());
      // }

      // 7) Feedback y cierre
      await new Promise(res => setTimeout(res, 500));
      this.data.notify(
        "Guardado Exitoso",
        "Exito",
        this.data.alertType.success,
        this.options,
        () => {
          this.loading.hide();
          this.close();
        }
      );

    } catch (error) {
      console.error('Error en ActualizarDocumento:', error);
      this.data.notify(
        "Error al guardar los detalles o la factura.",
        "Error",
        this.data.alertType.error,
        this.options,
        () => this.loading.hide()
      );
    }
  }

  Guardar() {
    console.log("Guardando");
    // this.PrepararData()
    this.onSubmit();

    if (!this.validateFields) {
      this.data.notify("Complete datos faltantes", "Atención", this.data.alertType.warning, this.options, () => { this.loading.hide(); });
      return;
    }

    if (this.cliente.idcliente) {
      this.isenabled ? this.GuardarDocumento() : this.ActualizarDocumento();
    } else {
      this.GuardarCliente().then(
        r => {
          this.cliente = r;
          this.isenabled ? this.GuardarDocumento() : this.ActualizarDocumento();
        }
      ).catch(error => console.log(error))
    }
  }
  close() {
    this.detallescotiza = [];
    this.btnclose.nativeElement.click();
    setTimeout(() => {
      this.isShow = false;
      this.isenabled = true;
    }, 500);
    setTimeout(() => { if (this.funcion != null) { this.funcion(); } }, 10);
  }
  onDocumentoChange(valor: string) {
    if (!valor) return;

    const documentoLimpio = valor.trim();

    if (documentoLimpio.length === 8) {
      this.cliente.tipodocide = '1';
    } else if (documentoLimpio.length === 11) {
      this.cliente.tipodocide = '6'; 
    }
  }
  
  onResizeStart(event: MouseEvent, thElement: HTMLElement) {
    event.preventDefault();
    event.stopPropagation(); 
    
    this.resizingColumn = thElement;
    this.startX = event.clientX;
    this.startWidth = thElement.offsetWidth;

    const resizerDiv = event.target as HTMLElement;
    resizerDiv.classList.add('resizing');

    const onMouseMove = (e: MouseEvent) => {
      if (this.resizingColumn) {
        const diff = e.clientX - this.startX;
        const newWidth = Math.max(60, this.startWidth + diff); 
        
        this.resizingColumn.style.width = `${newWidth}px`;
        this.resizingColumn.style.minWidth = `${newWidth}px`;
        this.resizingColumn.style.maxWidth = `${newWidth}px`;
      }
    };

    const onMouseUp = () => {
      resizerDiv.classList.remove('resizing');
      window.removeEventListener('mousemove', onMouseMove);
      window.removeEventListener('mouseup', onMouseUp);
      this.resizingColumn = null;
    };

    window.addEventListener('mousemove', onMouseMove);
    window.addEventListener('mouseup', onMouseUp);
  }
}



