import { Component, ElementRef, OnInit, QueryList, ViewChild, ViewChildren } from '@angular/core';
import { AlertComponent } from '../../objects/alert/alert/alert.component';
import { DatePipe } from '@angular/common';
import * as moment from 'moment';
import { ALertOption } from 'src/app/Models/alert/alert-option';
import { AlertType } from 'src/app/Models/alert/alert-type';
import { Articulo } from 'src/app/Models/articulo/articulo';
import { Cliente } from 'src/app/Models/cliente/cliente';
import { Cuota } from 'src/app/Models/cuota/cuota';
import { DetalleFactura } from 'src/app/Models/factura/detallefactura/detalle-factura';
import { Factura } from 'src/app/Models/factura/factura';
import { Guia } from 'src/app/Models/guia/guia';
import { Moneda } from 'src/app/Models/moneda/moneda';
import { Numero } from 'src/app/Models/numero/numero';
import { TipoDocumento } from 'src/app/Models/tipodocumento/tipo-documento';
import { Usuario } from 'src/app/Models/usuario/usuario';
import { AuthService } from 'src/app/Service/auth.service';
import { DataService } from 'src/app/Service/data.service';
import { ArticuloDialogComponent } from '../../articulo/articulo-dialog/articulo-dialog.component';
import { ClienteDialogComponent } from '../../cliente/cliente-dialog/cliente-dialog.component';
import { ClienteEditComponent } from '../../cliente/cliente-edit/cliente-edit.component';
import { InfoComponent } from '../../objects/info/info/info.component';
import { LoadingComponent } from '../../objects/loading/loading.component';
import { Filtro } from 'src/app/Models/filtro/filtro';
import { ClienteDireccion } from 'src/app/Models/cliente/clientedireccion/cliente-direccion';

@Component({
  selector: 'app-add-nota-credito',
  templateUrl: './add-nota-credito.component.html',
  styleUrls: ['./add-nota-credito.component.css']
})

export class AddNotaCreditoComponent implements OnInit {

  public funcion: Function;
  public isShow: boolean = false;
  public factura: Factura = new Factura()
  public cliente: Cliente = new Cliente()
  public fechaHoraActual: Date;
  public cuotas: Cuota[] = [];
  public guias: Guia[] = [];
  public detfactus: DetalleFactura[] = [];

  public detallesAnteriores: DetalleFactura[] = [];
  public tipdetraccion: any[] = [];
  public tipooperaciones: any[] = [];
  public tipotransacciones: any[] = [];
  public formapagos: any[] = [];
  public numcuotas: number = 0;
  public monedas: Moneda[] = [];
  public alertType: AlertType = new AlertType();
  public options: ALertOption = new ALertOption();
  expandedStates: boolean[] = [false, false, false];
  submitted = false;
  public isenabled: Boolean = true;
  public serie_boleta: Numero = new Numero();
  public serie_factura: Numero = new Numero();
  public serie_notacredito: Numero = new Numero();
  public usuario: Usuario = new Usuario();
  public tipodocumentos: TipoDocumento[] = [];
  public motivos = [];
  public isSearchingFactura: boolean = false;

  // Variables para el redimensionamiento
  private resizingColumn: HTMLElement | null = null;
  private startX: number = 0;
  private startWidth: number = 0;
  @ViewChild('btnshowNotaCred', null) btnshowNotaCred: ElementRef;
  @ViewChild('btnclose', null) btnclose: ElementRef;
  @ViewChild('artloading', null) artloading: LoadingComponent;
  @ViewChild('artinfo', null) artinfo: InfoComponent;
  @ViewChild(AlertComponent, null) alert: AlertComponent;
  @ViewChild(ArticuloDialogComponent, null) newarticulo: ArticuloDialogComponent;
  @ViewChild(ClienteDialogComponent, null) newcliente: ClienteDialogComponent;
  @ViewChild(ClienteEditComponent, null) public fmclienteedit: ClienteEditComponent;
  @ViewChildren('icon0, icon1, icon2, icon3') icons: QueryList<ElementRef>;



  constructor(private data: DataService, private datepipe: DatePipe, private auth: AuthService) {
    this.fechaHoraActual = new Date();
    this.usuario = this.auth.getCurrentUser();
  }

  ngOnInit() {

  }

  public show(affterfunction: Function = null) {

    this.funcion = affterfunction;
    this.isShow = true;
    this.detallesAnteriores = []
    this.cuotas = []
    this.guias = []
    this.isenabled ? this.factura.tarjeta = '10' : null;
    this.isenabled ? this.cliente.documento = '1' : null;
    this.isenabled ? this.factura.moneda = 'PEN' : null;
    this.isenabled ? this.factura.estado = 'EMI' : null;
    this.isenabled ? this.factura.documen = 'NCR' : null;
    this.isenabled ? this.factura.clasepago = 'CON' : null;
    this.isenabled ? this.factura.tipo_ope = '01' : null;
    this.isenabled ? this.factura.diasletras = '0' : null;
    this.isenabled ? this.factura.tcambio = '1' : null;
    this.isenabled ? this.factura.tipo_ope = '1' : null;
    this.factura.igv = 18;
    this.isenabled ? this.factura.fecha = moment(this.fechaHoraActual).format('YYYY-MM-DD') : null;
    setTimeout(async () => {
      this.btnshowNotaCred.nativeElement.click();
      this.artloading.show('Cargando datos');
      console.log(this.factura.fecha);
      if (!this.isenabled) {
        this.getDetalles()
        this.GetCuotas()
        this.getGuias()
      }
      this.GetTipoDetracciones();
      this.GetTipo_Ope();
      this.getTipoDocumento();
      this.GetMonedas();
      this.GetMotivos()
      this.GetTipoTransacciones()
      this.getFormaPagos()

      //this.PrepararData();
      this.artloading.hide();
      console.log("mostrando series");
      console.log(this.serie_boleta);
      console.log(this.serie_factura);
    }, 10);
  }

  GetMonedas() {
    this.data.GetSimple(this.data.api.moneda).subscribe(r => {
      this.monedas = r;
    })

  }

  GetMotivos() {
    this.data.GetSimple(this.data.api.catalog10).subscribe(r => {
      this.motivos = r;
    })

  }

  getTipoDocumento() {

    this.data.GetSimple(this.data.api.tipodocumento).subscribe(r => {
      try {
        this.tipodocumentos = r;
      } catch (ex) { console.log(ex); }
    });
  }

  GetTipoDetracciones() {
    this.data.GetSimple(this.data.api.detraccion).subscribe(r => {
      this.tipdetraccion = r;
      console.log(this.tipdetraccion);

    })
  }

  GetTipoTransacciones() {
    this.data.GetSimple(this.data.api.catalog17).subscribe(r => {
      this.tipotransacciones = r;
    })
  }

  GetTipo_Ope() {
    this.data.GetSimple('tipo_ope').subscribe(r => {
      this.tipooperaciones = r;
    })
  }

  getFormaPagos() {
    this.data.GetSimple(this.data.api.mediopago).subscribe(r => this.formapagos = r)
  }

  getDetalles() {
    this.data.GetFromValue(this.data.api.detfactura, 'idfactura', this.factura.idfactura.toString()).subscribe(r => {
      console.log("Obteniendo detalles:", r);

      r.forEach(element => {
        let newdet = new DetalleFactura()
        newdet = element
        newdet.articulo = element.idproduct
        newdet.idunidad = element.idunidad.idunidad
        this.detfactus.push(newdet);
        this.detallesAnteriores.push(newdet);
      });
    })
  }

  GetCuotas() {
    let cuotafiltro: Filtro = new Filtro()
    cuotafiltro.idfactura = this.factura.idfactura
    this.data.Post('filtrardoc/DocCredito', cuotafiltro).subscribe(r => {
      console.log("Cuotas obtenidas", r);
      if (r.status == 'success') {
        this.cuotas = r.data;
      } else {
        this.cuotas = [];
      }
    }, (e) => { e.error })
  }

  getGuias() {
    let filtrocuota = new Filtro()
    filtrocuota.idfactura = this.factura.idfactura


    this.data.Post('filtrardoc/Docrelaci', filtrocuota).subscribe((r) => {
      console.log("Obteniendo guias", r);

      if (r.status == 'success') {
        this.guias = r.data;
      }
    }, (error) => console.log(error))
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
            this.cliente.idcliente = null
            this.cliente.nombre = r.message.razon_social
            this.cliente.direccion = r.message.domicilio_fiscal

          } else {
            console.log(r.message);
            this.cliente.idcliente = null
            this.data.notify("Usuario no encontrado", "Error", this.alertType.warning, this.options);

          }
        }).catch(e => { 
          this.cliente.idcliente = null
          this.data.notify("Usuario no encontrado", "Error", this.alertType.warning, this.options) });
      } else {
        console.log(r);
        this.cliente = r[0];

        this.factura.direccion = this.cliente.direccion;
        this.factura.idcliente = this.cliente.idcliente

      }
    }, e => {
      this.data.notify("Usuario no encontrado", "Error", this.alertType.error); console.log(e);
    })
  }

  gettipofac() {
    switch (this.factura.documen) {
      case 'BOL':
        this.serie_boleta = this.data.getSerieBoleta();
        this.factura.serie = this.serie_boleta.serie
        break;
      case 'FAC':
        this.serie_factura = this.data.getSerieFactura();
        this.factura.serie = this.serie_factura.serie
        break;
      default:
        break;
    }
  }

  AddCuota() {
    let newcuota: Cuota = new Cuota();
    newcuota.nrocuota = (this.cuotas.length + 1).toString();
    newcuota.fechapgo = moment(this.fechaHoraActual).format('YYYY-MM-DD');
    if (this.factura.total) {
      newcuota.total = this.factura.tot_reten ? this.factura.total - this.factura.tot_reten : this.factura.total;
    } else {
      newcuota.total = 0.00
    }
    this.cuotas.push(newcuota);
  }

  UpdateCuota(index: number, field: string, value: string) {
    this.cuotas[index][field] = value;
  }

  DeleteCuota() { this.cuotas.pop(); }

  removeCuota(index: number) {
    // Confirmación opcional
    this.data.notify("¿Está seguro de eliminar esta cuota?", "Atencion", this.data.alertType.warning, new ALertOption(), () => {
      this.data.Delete(this.data.api.cuota, (this.cuotas[index].id).toString()).subscribe(r => {
        if (r.status === 'success') {
          this.cuotas.splice(index, 1);
          this.data.notify("Cuota eliminada correctamente", "Éxito", this.data.alertType.success);
        } else {
          this.data.notify("Error al eliminar la cuota", "Error", this.data.alertType.error);
        }
      }, (error) => {
        console.error("Error al eliminar la cuota:", error);
        this.data.notify("Error al eliminar la cuota", "Error", this.data.alertType.error);
      })
    })
  }

  showaddcliente() {

    document.getElementById('frmnotacred').style.overflow = 'auto';
    document.body.style.overflow = 'auto';

    this.fmclienteedit.cliente = new Cliente();
    this.fmclienteedit.iseditable = false;
    this.fmclienteedit.clientedirecciones = [];
    this.fmclienteedit.show(() => {
      document.getElementById('frmnotacred').style.overflow = 'auto';
      document.body.style.overflow = 'auto';
      this.cliente = this.fmclienteedit.cliente;
    });
  }

  showcuotas() {
    console.log(this.cuotas);
  }
  mostrarcliente() {
    document.getElementById('frmnotacred').style.overflow = 'hidden';
    document.body.style.overflow = 'hidden';
    this.newcliente.cliente = new Cliente()
    this.newcliente.show(() => {
      document.getElementById('frmnotacred').style.overflow = 'auto';
      document.body.style.overflow = '';
      console.log("exito");
      this.cliente = this.newcliente.cliente;
    })
  }

  close() {
    this.detfactus = [];
    this.btnclose.nativeElement.click();
    setTimeout(() => { this.isShow = false; }, 500);
    setTimeout(() => { if (this.funcion != null) { this.funcion(); } }, 10);
  }

  CalcularDetfactu(index: number) {
    const item = this.detfactus[index];

    if (item.afectoigv === '6') {
      item.igv = '0.00'
      item.valorunit = item.preuni
      item.valgratui = (+item.valorunit * +item.cantidad).toFixed(2);
    } else {
      item.igv = (this.factura.igv).toString()
      !item.preuni ? item.preuni = (+item.valorunit * (1 + (+item.igv / 100))).toFixed(5) :
        item.valorunit = (+item.preuni / (1 + (+item.igv / 100))).toFixed(5);

      item.valgratui = '0.00'
    }
    item.impto_cbp === '1' ? item.icbp = (+item.cantidad) * 0.4 : item.icbp = 0
    item.totdscto = (+item.valorunit * +item.cantidad * (+item.descuento / 100)).toFixed(2);
    item.impneto = ((+item.valorunit * (+item.cantidad)) - (+item.totdscto)).toFixed(2);
    item.igvi = (((+item.valorunit * +item.cantidad) - (+item.totdscto)) * (+item.igv / 100)).toFixed(2);
    item.impnetoct = ((+item.preuni) * (+item.cantidad)).toFixed(2);
  }

  sumarDias(dias: number, fecha: string): moment.Moment {
    const fechaMoment = moment(fecha, 'YYYY-MM-DD');
    return fechaMoment.add(dias, 'days');
  }

  CalcularDias() {
    this.factura.fvcto = this.sumarDias(+this.factura.diasletras, this.factura.fecha).format('YYYY-MM-DD');
  }

  onDetraccionChange(selectedItem: any) {
    if (selectedItem) {
      this.factura.dtr_cod_bien = selectedItem.codigo;
      this.factura.dtr_porcien = selectedItem.porcien;
    } else {
      this.factura.dtr_cod_bien = null;
      this.factura.dtr_porcien = null;
    }
    this.factura.dtr_monto = this.factura.totalfactu * (this.factura.dtr_porcien / 100)
  }

  CalcularRetenciones() {
    switch (+this.factura.retporcien) {
      case 1:
        this.factura.tot_reten = this.factura.totalfactu * 0.03
        break;
      case 2:
        this.factura.tot_reten = this.factura.totalfactu * 0.04
        break;
      default:
        this.factura.tot_reten = 0
        break;
    }
  }

  // AddDetfactu() {
  //   document.getElementById('frmnotacred').style.overflow = 'hidden';
  //   document.body.style.overflow = 'hidden';
  //   this.newarticulo.articulo = new Articulo()
  //   this.newarticulo.show(() => {


  //     document.getElementById('frmnotacred').style.overflow = 'auto';
  //     document.body.style.overflow = '';
  //     if (this.newarticulo.articulo.idproduct != undefined && this.newarticulo.precio.preventa != undefined) {

  //       let newdetalle: DetalleFactura = new DetalleFactura();
  //       newdetalle.articulo = this.newarticulo.articulo;
  //       newdetalle.idproduct = this.newarticulo.articulo.idproduct;
  //       newdetalle.preuni = parseFloat(this.newarticulo.precio.preventa).toFixed(2);
  //       newdetalle.cantidad = this.newarticulo.cantidad.toString();
  //       newdetalle.afectoigv = this.newarticulo.articulo.afectoigv;
  //       newdetalle.impto_cbp = this.newarticulo.articulo.impto_cbp;
  //       newdetalle.descuento = '0.00'
  //       this.detfactus.push(newdetalle);

  //       this.CalcularDetfactu(this.detfactus.length - 1)
  //       this.CalcularSumas();

  //     } else {
  //       console.log("articlo no sleccionado");
  //     }


  //   });

  // }

  AddDetfactu() {
    document.getElementById('frmnotacred').style.overflow = 'hidden';
    document.body.style.overflow = 'hidden';
    this.newarticulo.articulo = new Articulo()
    // this.newarticulo.show(() => {


    //   document.getElementById('frmnotacred').style.overflow = 'auto';
    //   document.body.style.overflow = '';
    //   if (this.newarticulo.articulo.idproduct != undefined && this.newarticulo.precio.preventa != undefined) {

    //     let newdetalle: DetalleFactura = new DetalleFactura();
    //     newdetalle.articulo = this.newarticulo.articulo;
    //     newdetalle.idproduct = this.newarticulo.articulo.idproduct;
    //     newdetalle.preuni = parseFloat(this.newarticulo.precio.preventa).toFixed(2);
    //     newdetalle.cantidad = this.newarticulo.cantidad.toString();
    //     newdetalle.afectoigv = this.newarticulo.articulo.afectoigv;
    //     newdetalle.impto_cbp = this.newarticulo.articulo.impto_cbp;
    //     newdetalle.descuento = '0.00'
    //     this.detfactus.push(newdetalle);

    //     this.CalcularDetfactu(this.detfactus.length - 1)
    //     this.CalcularSumas();

    //   } else {
    //     console.log("articlo no sleccionado");
    //   }


    // });
    this.newarticulo.show();
    this.newarticulo.onArticuloSeleccionado = (data) => {
      this.agregarItemSeleccionado(data);
    };
  }

  agregarItemSeleccionado(data: { articulo: Articulo, precio: any }) {
    document.getElementById('frmnotacred').style.overflow = 'auto';
    document.body.style.overflow = '';
    const articulo = data.articulo;
    const precio = data.precio
    if (data.articulo.idproduct != undefined && data.precio.preventa != undefined) {
      let newdetalle: DetalleFactura = new DetalleFactura();
      newdetalle.articulo = articulo;
      newdetalle.idproduct = articulo.idproduct;
      newdetalle.unidad = articulo.unidad.unidad;
      newdetalle.preuni = parseFloat(precio.preventa).toFixed(2);
      newdetalle.cantidad = precio.cantidad.toString();
      newdetalle.afectoigv = articulo.afectoigv;
      newdetalle.impto_cbp = articulo.impto_cbp;
      newdetalle.descuento = '0.00'

      newdetalle.idunidad = precio.unidad.idunidad
      newdetalle.anticipo = articulo.codigo === '96' ? true : false;
      this.detfactus.push(newdetalle);

      this.CalcularDetfactu(this.detfactus.length - 1)
      this.CalcularSumas();
    }
  }

  UpdateDetfactu(index: number, field: string, value: string) {
    this.detfactus[index][field] = value;
    if (field === 'preuni' || field === 'valorunit' || field === 'cantidad' || field === 'descuento') {
      this.CalcularDetfactu(index);

    }

  }

  DeleteDetfactu(index: number) {
    this.detfactus.splice(index, 1);
    this.CalcularSumas();
  }

  AddGuia() {
    let newguia: Guia = new Guia();

    newguia.serie = '';
    newguia.numero = '';
    this.guias.push(newguia);
  }

  DeleteGuia() { this.guias.pop(); }

  UpdateGuia(index: number, field: string, value: string) {
    this.guias[index][field] = value;
  }


  getTotal(): number {
    return this.detfactus.reduce((total, detalle) => total + parseFloat(detalle.impnetoct), 0);
  }

  CalcularSumas() {
    this.factura.valorvta = 0
    this.factura.igvt = 0
    this.factura.impinafec = 0
    this.factura.impnogrv = 0
    this.factura.totaldscto = 0
    this.factura.totgratui = 0
    this.factura.tot_icbp = 0
    this.factura.total_anticipo = 0

    this.detfactus.forEach(detfactu => {
      switch (detfactu.afectoigv) {
        case '1':

          this.factura.valorvta = parseFloat((this.factura.valorvta + (+detfactu.impneto)).toFixed(2));
          console.log(this.factura.valorvta);
          this.factura.igvt = parseFloat((this.factura.igvt + (+detfactu.igvi)).toFixed(2))
          break;
        case '9':
        case '16':
          this.factura.impinafec = parseFloat((this.factura.impinafec + (+detfactu.impneto)).toFixed(2));
          break;
        case '8':
          this.factura.impnogrv = parseFloat((this.factura.impnogrv + (+detfactu.impneto)).toFixed(2));
          break;
        default:
          break;
      }
      this.factura.totaldscto = parseFloat((this.factura.totaldscto + (+detfactu.totdscto)).toFixed(2));
      this.factura.totgratui = parseFloat((this.factura.totgratui + (+detfactu.valgratui)).toFixed(2));
      //detfactu.anticipo? this.factura.total_anticipo = parseFloat((this.factura.total_anticipo + (+detfactu.impnetoct)).toFixed(2)):this.factura.total_anticipo;
      detfactu.impto_cbp == '1' ? this.factura.tot_icbp = +detfactu.icbp : detfactu.impto_cbp;
    });

    //this.factura.total = (+(this.factura.valorvta + this.factura.impinafec + this.factura.impnogrv + this.factura.igvt).toFixed(2))

    this.factura.total = parseFloat((this.detfactus.reduce((total, detalle) => total + parseFloat(detalle.impnetoct), 0)).toFixed(2));
    this.factura.totalfactu = (+(this.factura.total + this.factura.tot_icbp).toFixed(2));
    this.factura.efectivo = parseFloat((this.factura.total).toFixed(2))
    //this.calcularEfectivo();
    //this.calcularOtroMetodo();
    this.factura.tarjetachq = 0
  }

  CalcularTotalAnticipo() {
    let totalant: number = 0
    this.detfactus.forEach(detfactu => {
      const anticipo: number = Number(detfactu.impneto)
      if (detfactu.anticipo) {
        totalant += parseFloat(anticipo.toFixed(2))
      }
    });
    console.log(totalant);
    this.factura.total_anticipo = totalant

  }

  GuardarNumero(idnumero: any, numero: Numero) {
    numero.ultimo = (+numero.ultimo + 1)
    this.data.Put(this.data.api.numero, idnumero, numero).subscribe(r => {
      if (r.status != "success") {
        console.log(r);
      }
    }), (e => console.log(e))
  }

  GuardarGuia(guia: Guia) {
    this.data.Post(this.data.api.guia, guia).subscribe(r => {
    }), e => { };
  }

  GuardarCuota(cuota: Cuota) {
    this.data.Post(this.data.api.cuota, cuota).subscribe(r => {
    }), e => { };
  }

  // GuardarCuotas(idfactura) {
  //   this.cuotas.forEach(elem => {
  //     elem.idfactura = idfactura;
  //     this.GuardarCuota(elem);
  //   });
  // }

  ActualizarCuota(cuota: Cuota) {
    console.log("Guardando cuota", cuota);
    cuota.idfactura = cuota.idfactura.idfactura
    this.data.Put(this.data.api.cuota, cuota.id.toString(), cuota).subscribe(r => {
      console.log(r);

    }), e => { };
  }

  GuardarCuotas(idfactura: string) {
    if (this.cuotas.length > 0) {
      this.cuotas.forEach(elem => {
        // elem.fechapgo = moment(elem.fechapgo).format('YYYY-MM-DD');
        if (elem.id && !this.isenabled) {
          this.ActualizarCuota(elem);
        } else {
          elem.idfactura = idfactura;
          this.GuardarCuota(elem);
        }
      });
    }
  }


  PrepararData() {
    if (this.isenabled) {
      delete this.factura.idfactura;
      delete this.factura.numero;
    }

    this.factura.apellidos = this.cliente.nombre;
    this.factura.ruc = this.cliente.documento;
    this.factura.direccion = this.cliente.direccion
    this.factura.idcliente = this.cliente.idcliente
    this.factura.idsucursal = parseInt(this.data.getSucursalId());
    this.factura.documen = 'NCR'
    this.factura.idvende = parseInt(this.data.getPersonalId())
    this.factura.tip_iden = this.cliente.tipodocide

    // this.factura.serie = this.serie_notacredito.serie
    // this.factura.numero = (+this.serie_notacredito.ultimo + 1)
    this.CalcularSumas();
    // this.GuardarNumero(this.serie_factura.idnumero,this.serie_factura);
    //this.factura.total && this.detfactus.length > 0 && this.isenabled ? this.GuardarNumero(this.serie_notacredito.idnumero, this.serie_notacredito) : null;
    if (this.factura.tarjeta === '10') {
      this.factura.efectivo = this.factura.total
    } else {
      this.factura.tarjetachq = this.factura.total
    }
    if (this.factura.clasepago == 'CRE') {
      this.factura.saldo = this.factura.total
    }
    // if (this.factura.motivo == '01' || this.factura.motivo == '02') {
    //   this.factura.estado = 'ANU'
    // }

    this.CalcularTotalAnticipo()
  }

  isExpanded(index: number): boolean {
    return this.expandedStates[index];
  }

  toggleAccordion(index: number): void {
    this.expandedStates[index] = !this.expandedStates[index];
    this.toggleIcon(index);
  }

  toggleIcon(index: number): void {
    const icon = this.icons.toArray()[index].nativeElement;
    if (this.expandedStates[index]) {
      icon.classList.add('rotate-180');
    } else {
      icon.classList.remove('rotate-180');
    }
  }


  GuardarDetalle(detalle: any): Promise<any> {

    return new Promise((resolve, reject) => {
      if (!detalle.unidad) {
        detalle.unidad = detalle.articulo.unidad.unidad
      }
      this.data.Post(this.data.api.detfactura, detalle).subscribe(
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

  ActualizarDetalle(detalle: DetalleFactura, idfactura: string): Promise<any> {

    return new Promise((resolve, reject) => {
      if (!detalle.unidad) {
        detalle.unidad = detalle.articulo.unidad.unidad
      }
      detalle.idfactura = idfactura;
      this.data.Put(this.data.api.detfactura, detalle.id_det, detalle).subscribe(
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

      this.data.Delete(this.data.api.detfactura, detalle_id).subscribe(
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


  EnviarNubefact(faturaid) {

    this.data.GetFromId('data_factura', faturaid).subscribe((r) => {
      console.log("Enviando a nubefact");
      console.log(r);
      this.factura.respuesta = JSON.stringify(r);
      this.data.Put(this.data.api.factura, faturaid, this.factura).subscribe(r => {
        console.log("exito");
        this.artloading.hide();
        this.close();
      }), e => {
        console.log("Error al actualizar");
      }
    },
      (error) => {
        console.log(error);

        this.artloading.hide();
        this.data.notify("Error al enviar a nubefact", "Error", this.data.alertType.error, this.options, () => {
          this.close()
        })
      })
  }

  GuardarGuias(idfactura: string) {
    console.log("Guardando guias con el idfactura:", idfactura);

    if (this.guias.length > 0) {
      this.guias.forEach(elem => {
        elem.idfactura = idfactura;
        this.GuardarGuia(elem);
      });
    }
  }

  async GuardarDocumento() {
    //guardar el json en el campo texto de la factura
    this.artloading.show('Cargando datos');
    this.PrepararData();
    console.log("Factura enviada: ", this.factura);


    if ((this.factura.fecha && this.factura.total && this.factura.apellidos && this.factura.ruc)) {
      try {
        const response = await this.data.AsyncPost(this.data.api.factura, this.factura)
        for (const detallefactura of this.detfactus) {
          detallefactura.idfactura = response.idfactura.toString();
          console.log("guardando detalles");

          // Si ocurre un error aquí, lanzará una excepción y detendrá el proceso
          await this.GuardarDetalle(detallefactura);
        }

        if (this.factura.clasepago == 'CRE') {
          this.GuardarCuotas(response.idfactura);
        }
        if (this.guias.length > 0) {
          this.GuardarGuias(response.idfactura);
        }
        await new Promise(resolve => setTimeout(resolve, 500)).then(() => {
          this.data.notify("Guardado Exitoso", "Exito", this.alertType.success, this.options, () => { this.artloading.hide(); this.close() })
          //console.log("enviando a nubefact");
          //this.factura.documen != "PED"?this.EnviarNubefact(response.idfactura):this.close();

        }
        );
      } catch (error) {
        this.data.notify("Error al guardar los detalles o realizar el proceso.", "Error", this.alertType.error, this.options, () => this.artloading.hide())
      }
    } else {
      this.data.notify("Datos incompletos.", "Error", this.alertType.error, this.options, () => this.artloading.hide())
    }
  }

  async ActualizarDocumento() {
    //guardar el json en el campo texto de la factura
    this.artloading.show('Cargando datos');
    this.PrepararData();
    if (!(this.factura.fecha && this.factura.apellidos && this.factura.ruc && this.detfactus.length > 0)) {
      this.data.notify("Datos incompletos.", "Error", this.alertType.error, this.options, () => this.artloading.hide());
      return;
    }
    try {
      // 1) ACTUALIZAR cabecera
      const response = await this.data.AsyncPut(
        this.data.api.factura,
        this.factura.idfactura.toString(),
        this.factura
      );

      // 2) ELIMINAR detalles que ya no están
      const actualesIds = this.detfactus
        .filter(d => d.id_det)
        .map(d => d.id_det);
      for (const detOld of this.detallesAnteriores) {
        if (!actualesIds.includes(detOld.id_det)) {
          await this.EliminarDetalle(detOld.id_det.toString());
        }
      }

      // 3) ACTUALIZAR o CREAR restantes
      for (const detalle of this.detfactus) {
        detalle.idfactura = this.factura.idfactura.toString();
        if (detalle.id_det) {
          await this.ActualizarDetalle(detalle, this.factura.idfactura.toString());
        } else {
          await this.GuardarDetalle(detalle);
        }
      }

      // 4) CUOTAS si corresponde
      if (this.factura.clasepago === 'CRE') {
        await this.GuardarCuotas(this.factura.idfactura.toString());
      }

      // 5) Feedback y cierre
      await new Promise(res => setTimeout(res, 500));
      this.data.notify(
        "Guardado Exitoso",
        "Exito",
        this.alertType.success,
        this.options,
        () => {
          this.artloading.hide();
          this.close();
        }
      );

    } catch (error) {
      console.error('Error en ActualizarDocumento:', error);
      this.data.notify(
        "Error al guardar los detalles o la factura.",
        "Error",
        this.alertType.error,
        this.options,
        () => this.artloading.hide()
      );
    }
  }

  GetDetalles(idfact) {
    this.data.GetFromValue(this.data.api.detfactura, 'idfactura', idfact).subscribe(r => {
      console.log("Buscando detalles", r);
      r.forEach(element => {
        let detf: DetalleFactura = new DetalleFactura()
        detf = element
        detf.articulo = element.idproduct
        detf.idproduct = element.idproduct.idproduct
        detf.idunidad = element.idunidad.idunidad
        delete detf.id_det
        this.detfactus.push(detf)
      });
      console.log(this.detfactus);
      this.isSearchingFactura = false;
    }, (error) => {
      this.isSearchingFactura = false; 
    });
  }

  async GuardarCliente() {
    return this.data.AsyncPost(this.data.api.cliente, this.cliente)
  }

  SearchFactura() {
    if (!(this.factura.cserie && this.factura.cnumero)) {
      this.data.notify("Ingrese una serie / numero validos", "Error", this.data.alertType.warning)
    } else {
      this.isSearchingFactura = true;
      this.detfactus = []
      let filtro = new Filtro()
      filtro.serie = this.factura.cserie
      filtro.numero = this.factura.cnumero
      console.log("Buscando factura", filtro);
      const prefac = {...this.factura}
      this.data.Post('search_factura', filtro).subscribe(r => {
        
        if (r.status != 'success') {
          this.isSearchingFactura = false;
          this.data.notify("Documento no encontrada", "Error", this.data.alertType.warning)
          return
        }
        const res = r.data
        this.factura = res
        this.cliente = r.data.idcliente
        this.factura.cserie = this.factura.serie
        this.factura.serie = (res.documen == 'FAC' ? this.data.getSerieFactura().serie : this.data.getSerieBoleta().serie) || null
        this.factura.cnumero = this.factura.numero
        this.factura.dtr_cod_bien = null
        this.factura.dtr_mediopago = null
        this.factura.dtr_monto = null
        this.factura.dtr_porcien = null
        this.factura.retporcien = null
        this.factura.tot_reten = null
        this.GetDetalles(this.factura.idfactura);
        console.log("Imprimendo serie", this.serie_notacredito);
        if (this.factura.clasepago == 'CRE') {
          this.GetCuotas()
        }
        this.factura.respuesta = prefac.respuesta
        this.factura.idfactura = prefac.idfactura
        this.factura.estado = prefac.estado
        this.factura.numero = prefac.numero
        this.factura.cdoc = this.factura.documen
        this.factura.cfecha = this.factura.fecha
        this.factura.fecha = moment(this.fechaHoraActual).format('YYYY-MM-DD');
        this.factura.documen = 'NCR'
        console.log(r);

      }, (error) => {
        this.isSearchingFactura = false; 
        console.error(error);
      });
    }
    
  }

  // Guardar(){
  //   this.onSubmit()
  //   if (this.validateFields()) {
  //     this.GuardarDocumento();
  //   }else{
  //     this.data.notify("Complete datos faltantes","Atencion",this.data.alertType.warning)
  //   }

  //   if (this.cliente.idcliente) {
  //     this.GuardarDocumento();
  //   }else{
  //      this.GuardarCliente().then(
  //       r=>{
  //         this.cliente = r;
  //         this.GuardarDocumento();}
  //     ).catch(error=>console.log(error))
  //   }
  // }
  Guardar() {
    console.log("Guardando");

    const { documen } = this.factura;
    const { tipodocide } = this.cliente;

    const isFactura = documen === 'FAC';
    const isBoleta = documen === 'BOL';

    if (isFactura && tipodocide !== '6') {
      this.data.notify("Usar RUC para facturas.", "Atención", this.data.alertType.warning);
      return;
    }
    if (!this.factura.serie) {
      this.data.notify("Completar el campo serie.", "Atención", this.data.alertType.warning);
      return;
    }
    if (this.factura.clasepago == 'CRE' && this.factura.tarjeta !== '13') {
      this.data.notify("Forma de pago no valida.", "Atención", this.data.alertType.warning);
      return;
    }
    if (this.factura.dtr_monto && this.factura.tipo_ope !== '30') {
      this.data.notify("Si usa detracciones, tipo de operacion debe ser detraccion.", "Atención", this.data.alertType.warning);
      return;
    }

    this.onSubmit();

    if (!this.validateFields) {
      this.data.notify("Complete datos faltantes", "Atención", this.data.alertType.warning, this.options, () => { this.artloading.hide(); });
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

  validateFields(): boolean {
    return this.factura.fecha && this.factura.motivo != undefined && this.factura.motivonota != undefined;
  }

  onSubmit(): void {
    this.submitted = true;
    if (this.validateFields()) {
      console.log('Form Submitted!', this.factura);
    }
  }

  MostrarData() {
    console.log('mostrando Numero', this.serie_notacredito);

    this.PrepararData();
    console.log('mostrando factura');
    console.log(this.factura);
    console.log('mostrando detalles');
    console.log(this.detfactus);
    console.log('mostrando demas');
    console.log(this.cuotas);

  }

  seleccionarDireccion(dir: string) {
    const direccionActual = this.factura.direccion;

    if (direccionActual === dir) return;

    const existeDireccion = this.cliente.direcciones.some(d => d.direccion === direccionActual);

    if (direccionActual && !existeDireccion) {
      const nuevaDireccion: ClienteDireccion = {
        iddireccion: '0',
        direccion: direccionActual,
        idcliente: this.cliente.idcliente
      };
      this.cliente.direcciones.push(nuevaDireccion);
    }

    this.factura.direccion = dir;
  }

  onAnticipoChange(item: any): void {
    // Solo aplicar lógica si tipo_ope es '4'
    console.log("Tipo de operacion actual: ", this.factura.tipo_ope);

    if (this.factura.tipo_ope === '4') {
      const signo = item.anticipo ? -1 : 1;

      item.impneto = Math.abs(item.impneto) * signo;
      item.igvi = Math.abs(item.igvi) * signo;
      item.impnetoct = Math.abs(item.impnetoct) * signo;
      console.log(item);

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
