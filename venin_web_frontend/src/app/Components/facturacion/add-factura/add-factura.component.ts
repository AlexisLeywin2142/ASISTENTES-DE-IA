import { Component, ElementRef, OnInit, QueryList, ViewChild, ViewChildren } from '@angular/core';
import { DataService } from 'src/app/Service/data.service';
import { InfoComponent } from '../../objects/info/info/info.component';
import { LoadingComponent } from '../../objects/loading/loading.component';
import { Factura } from 'src/app/Models/factura/factura';
import { Cliente } from 'src/app/Models/cliente/cliente';
import { Cuota } from 'src/app/Models/cuota/cuota';
import { DatePipe } from '@angular/common';
import { DetalleFactura } from 'src/app/Models/factura/detallefactura/detalle-factura';
import { Guia } from 'src/app/Models/guia/guia';
import { ArticuloDialogComponent } from '../../articulo/articulo-dialog/articulo-dialog.component';
import * as moment from 'moment';
import { AlertType } from 'src/app/Models/alert/alert-type';
import { AlertComponent } from '../../objects/alert/alert/alert.component';
import { ALertOption } from 'src/app/Models/alert/alert-option';
import { Numero } from 'src/app/Models/numero/numero';
import { Moneda } from 'src/app/Models/moneda/moneda';
import { AuthService } from 'src/app/Service/auth.service';
import { Usuario } from 'src/app/Models/usuario/usuario';
import { ClienteDialogComponent } from '../../cliente/cliente-dialog/cliente-dialog.component';
import { TipoDocumento } from 'src/app/Models/tipodocumento/tipo-documento';
import { ClienteEditComponent } from '../../cliente/cliente-edit/cliente-edit.component';
import { Articulo } from 'src/app/Models/articulo/articulo';
import { Filtro } from 'src/app/Models/filtro/filtro';
import { ClienteDireccion } from 'src/app/Models/cliente/clientedireccion/cliente-direccion';
import { SelectCotizacionComponent } from '../select-cotizacion/select-cotizacion.component';
import { Cotizacion } from 'src/app/Models/cotizacion/cotizacion';

@Component({
  selector: 'app-add-factura',
  templateUrl: './add-factura.component.html',
  styleUrls: ['./add-factura.component.css']
})
export class AddFacturaComponent implements OnInit {
  public funcion: Function;
  public isShow: boolean = false;
  public iseditable: boolean;
  public factura: Factura = new Factura()
  public cliente: Cliente = new Cliente()
  public cliente_estado: string = '';
  public fechaHoraActual: Date;
  public cuotas: Cuota[] = [];
  public guias: Guia[] = [];
  public detfactus: DetalleFactura[] = [];
  public detallesAnteriores: DetalleFactura[] = [];
  public tipdetraccion: any[] = [];
  public formapagos: any[] = [];
  public tipotransacciones: any[] = [];
  public tipooperaciones: any[] = [];
  public numcuotas: number = 0;
  public monedas: Moneda[] = [];
  public alertType: AlertType = new AlertType();
  public options: ALertOption = new ALertOption();
  submitted = false;
  expandedStates: boolean[] = [false, false, false];
  usuarioEditoSerie: boolean = false;
  seriePorDefecto: string = '';
  public serie_boleta: Numero = new Numero();
  public serie_factura: Numero = new Numero();
  public serie_pedido: Numero = new Numero();
  public usuario: Usuario = new Usuario();
  public tipodocumentos: TipoDocumento[] = [];
  public isenabled: Boolean = true;
  public filtroguia: Filtro = new Filtro()
  public aprobaciones: any[] = []
  private resizingColumn: HTMLElement | null = null;
  private startX: number = 0;
  private startWidth: number = 0;
  displayedColumns: string[] = ['documento', 'aprobador', 'estado'];
  @ViewChild('btnshowFactura', null) btnshowFactura: ElementRef;
  @ViewChild('btnclose', null) btnclose: ElementRef;
  @ViewChild('artloading', null) artloading: LoadingComponent;
  @ViewChild('artinfo', null) artinfo: InfoComponent;
  @ViewChild(AlertComponent, null) alert: AlertComponent;
  @ViewChild(ArticuloDialogComponent, null) newarticulo: ArticuloDialogComponent;
  @ViewChild(ClienteDialogComponent, null) newcliente: ClienteDialogComponent;
  @ViewChild(ClienteEditComponent, null) public fmclienteedit: ClienteEditComponent;
  @ViewChild(SelectCotizacionComponent, null) public fmselectcot: SelectCotizacionComponent;
  @ViewChildren('icon0, icon1, icon2, icon3, icon4') icons: QueryList<ElementRef>;

  constructor(private data: DataService, private datepipe: DatePipe, private auth: AuthService) {
    this.fechaHoraActual = new Date();
    this.usuario = this.auth.getCurrentUser();
  }

  ngOnInit() {}

  public show(affterfunction: Function = null) {
    this.funcion = affterfunction;
    this.isShow = true;
    this.usuarioEditoSerie = false;
    this.seriePorDefecto = '';

    // Agrupamos las asignaciones por defecto para un nuevo documento
    if (this.isenabled) {
      this.factura.tarjeta = '10';
      this.cliente.documento = '1';
      this.factura.moneda = 'PEN';
      this.factura.estado = 'EMI';
      this.factura.documen = 'BOL';
      this.factura.clasepago = 'CON';
      this.factura.tipo_ope = '01'; 
      this.factura.diasletras = '0';
      this.factura.tcambio = '1';
      this.factura.fecha = moment(this.fechaHoraActual).format('YYYY-MM-DD');
    }

    this.factura.retporcien = 0;
    this.factura.idcotiza && typeof this.factura.idcotiza === 'object' ? this.factura.idcotiza = this.factura.idcotiza.idcotiza : null;
    this.factura.igv = 18;
    this.detallesAnteriores = [];
    this.cuotas = [];
    this.guias = [];

    setTimeout(async () => {
      this.btnshowFactura.nativeElement.click();
      this.artloading.show('Cargando datos');
      this.usuario = this.auth.getCurrentUser();

      if (!this.isenabled) {
        this.getFactura();
        this.getDetalles();
        this.getCuotas();
        this.getGuias();
        this.GetAprobaciones();
      } else {
        // SOLUCIÓN: Llamamos a la función para que genere la serie de la boleta automáticamente
        this.gettipofac();
      }

      this.GetTipoDetracciones();
      this.GetTipo_Ope();
      this.getTipoDocumento();
      this.GetMonedas();
      this.GetTipoTransacciones();
      this.getFormaPagos();
      this.artloading.hide();
    }, 10);
  }

  getFactura() {
    this.data.GetFromId(this.data.api.factura, this.factura.idfactura.toString()).subscribe(
      (res) => {
        this.factura = res;
        if (this.cliente.documento.length > 8) {
          this.factura.documen = 'FAC'
        }
        this.gettipofac();
        this.getDetalles();
        this.getCuotas();
        this.getGuias();
      },
      (error) => { console.log(error); }
    )
  }

  GetMonedas() {
    this.data.GetSimple(this.data.api.moneda).subscribe(r => { this.monedas = r; })
  }

  GetAprobaciones() {
    this.data.GetFromValue("aprobaciones_documento", "factura", this.factura.idfactura.toString()).subscribe(r => { this.aprobaciones = r; })
  }

  getTipoDocumento() {
    this.data.GetSimple(this.data.api.tipodocumento).subscribe(r => {
      try { this.tipodocumentos = r; } catch (ex) { console.log(ex); }
    });
  }

  GetTipoDetracciones() {
    this.data.GetSimple(this.data.api.detraccion).subscribe(r => { this.tipdetraccion = r; })
  }

  GetTipoTransacciones() {
    this.data.GetSimple(this.data.api.catalog17).subscribe(r => { this.tipotransacciones = r; })
  }

  GetTipo_Ope() {
    this.data.GetSimple('tipo_ope').subscribe(r => { this.tipooperaciones = r; })
  }

  getFormaPagos() {
    this.data.GetSimple(this.data.api.mediopago).subscribe(r => this.formapagos = r)
  }

  getDetalles() {
    this.data.GetFromValue(this.data.api.detfactura, 'idfactura', this.factura.idfactura.toString()).subscribe(r => {
      this.detfactus = [];
      this.detallesAnteriores = [];
      r.forEach(element => {
        let newdet = new DetalleFactura()
        newdet = element
        newdet.articulo = element.idproduct
        this.detfactus.push(newdet);
        this.detallesAnteriores.push(newdet);
      });
    })
  }

  getCuotas() {
    let filtrocuota = new Filtro()
    filtrocuota.idfactura = this.factura.idfactura
    this.data.Post('filtrardoc/DocCredito', filtrocuota).subscribe((r) => {
      if (r.status == 'success') { this.cuotas = r.data; }
    })
  }

  getGuias() {
    let filtrocuota = new Filtro()
    filtrocuota.idfactura = this.factura.idfactura
    this.data.Post('filtrardoc/Docrelaci', filtrocuota).subscribe((r) => {
      if (r.status == 'success') { this.guias = r.data; }
    }, (error) => console.log(error))
  }

  async GetCliente() {
    console.log("buscando cliente");
    await this.data.AsyncGetFromValue(this.data.api.cliente, 'documento', this.cliente.documento).then(async r => {
      if (r.length < 1) {
        console.log("buscando en sunat");
        await this.data.Consulta('ruc', this.cliente.documento).then(r => {
          if (r.result != 0 && r.message.razon_social != null) {
            this.cliente.idcliente = null
            this.cliente.nombre = r.message.razon_social
            this.cliente.direccion = r.message.domicilio_fiscal
            this.factura.direccion = r.message.domicilio_fiscal

            this.usuarioEditoSerie = false; // 🟢 Liberamos la edición para recalcular serie limpia

            if (this.cliente.documento.length > 8) {
              this.cliente.tipodocide = '6'
              this.factura.documen = 'FAC'
              this.cliente_estado = r.message.estado
            } else {
              this.cliente.tipodocide = '1'
              this.factura.documen = 'BOL'
              this.cliente_estado = null
            }

            // 🟢 SOLUCIÓN AL BUG: Sincroniza la serie correcta inmediatamente en pantalla
            this.gettipofac();

          } else {
            this.cliente.idcliente = null
            this.cliente_estado = null
            this.data.notify("Usuario no encontrado", "Error", this.alertType.warning, this.options);
          }
        }).catch(e => { 
          this.cliente.idcliente = null
          this.data.notify("Usuario no encontrado", "Error", this.alertType.warning, this.options) 
        });
      } else {
        this.cliente = r[0];
        this.usuarioEditoSerie = false; // 🟢 Liberamos la edición para recalcular serie limpia

        if (this.cliente.documento.length > 8) {
          this.factura.documen = 'FAC'
        } else {
          this.factura.documen = 'BOL'
        }

        // 🟢 SOLUCIÓN AL BUG: Sincroniza la serie correcta inmediatamente en pantalla
        this.gettipofac();

        this.factura.direccion = this.cliente.direccion;
        this.factura.idcliente = this.cliente.idcliente
      }
    }, e => {
      this.data.notify("Usuario no encontrado", "Error", this.alertType.warning, this.options) 
    })
  }

  gettipofac() {
    switch (this.factura.documen) {
      case 'BOL':
        this.serie_boleta = this.data.getSerieBoleta();
        if (!this.usuarioEditoSerie) {
          this.factura.serie = this.serie_boleta.serie;
        }
        this.seriePorDefecto = this.serie_boleta.serie;
        break;

      case 'FAC':
        this.serie_factura = this.data.getSerieFactura();
        if (!this.usuarioEditoSerie) {
          this.factura.serie = this.serie_factura.serie;
        }
        this.seriePorDefecto = this.serie_factura.serie;
        break;

      case 'PED':
        this.data.getSeriePedido().subscribe((r) => {
          this.serie_pedido = r;
          if (!this.usuarioEditoSerie) {
            this.factura.serie = r.serie;
          }
          this.seriePorDefecto = r.serie;
          this.factura.tarjeta = "10";
          this.factura.efectivo = this.factura.total || 0;
          this.factura.tarjetachq = 0;
        });
        break;
    }
  }

  esPedido(): boolean { return this.factura.documen == "PED"; }

  onSerieManualChange() {
    this.usuarioEditoSerie = this.factura.serie !== this.seriePorDefecto;
  }

  onTipoDocumentoChange() {
    this.usuarioEditoSerie = false; // 🟢 Limpiamos el seguro si el usuario cambia el combo a mano
    this.gettipofac();
  }

  BuscarGuia() {
    if (!this.cliente.idcliente) {
      this.data.notify("Seleccione un cliente primero", "Atencion", this.data.alertType.info)
    } else {
      this.data.Post('filtrardoc/Guiarem', this.filtroguia).subscribe(
        (data) => {
          if (data.status == "success") {
            const resguia = data.data[0];
            if (resguia.idcliente.idcliente != this.cliente.idcliente) {
              this.data.notify("La guia no corresponde al cliente seleccinoado", "Error", this.data.alertType.warning)
            } else {
              let guia: Guia = new Guia();
              guia.serie = resguia.serie
              guia.numero = resguia.numero
              this.guias.push(guia);
              this.BuscarDetalle(resguia.idguiar)
            }
          } else {
            this.data.notify(data.message, "Error", this.data.alertType.info)
          }
        },
        (error) => { console.log(error.error) })
    }
  }

  BuscarDetalle(idguia) {
    let filtrodetg: Filtro = new Filtro()
    filtrodetg.idguiar = idguia;
    this.data.Post("filtrardoc/Detguia", filtrodetg).subscribe(
      (data) => {
        if (data.status == "success") {
          data.data.forEach(guia => {
            let newdetalle: DetalleFactura = new DetalleFactura();
            newdetalle.articulo = guia.idproduct;
            newdetalle.unidad = guia.unidad;
            newdetalle.idproduct = guia.idproduct.idproduct;
            newdetalle.preuni = guia.precio;
            newdetalle.cantidad = guia.cantidad
            newdetalle.afectoigv = '1'
            newdetalle.impto_cbp = '0.00'
            newdetalle.descuento = '0.00'
            this.detfactus.push(newdetalle);
          });
        }
      },
      (error) => { console.log(error); }
    )
  }

  AddCuota() {
    if (this.detfactus.length > 0) {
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
  }

  UpdateCuota(index: number, field: string, value: string) { this.cuotas[index][field] = value; }
  DeleteCuota() { this.cuotas.pop(); }

  removeCuota(index: number) {
    this.data.notify("¿Está seguro de eliminar esta cuota?", "Atencion", this.data.alertType.warning, new ALertOption(), () => {
      this.data.Delete(this.data.api.cuota, (this.cuotas[index].id).toString()).subscribe(r => {
        if (r.status === 'success') {
          this.cuotas.splice(index, 1);
          this.data.notify("Cuota eliminada correctamente", "Éxito", this.data.alertType.success);
        } else {
          this.data.notify("Error al eliminar la cuota", "Error", this.data.alertType.error);
        }
      }, (error) => { this.data.notify("Error al eliminar la cuota", "Error", this.data.alertType.error); })
    })
  }

  showaddcliente() {
    document.getElementById('frmfactura').style.overflow = 'auto';
    document.body.style.overflow = 'auto';
    this.fmclienteedit.cliente = new Cliente();
    this.fmclienteedit.iseditable = false;
    this.fmclienteedit.clientedirecciones = [];
    this.fmclienteedit.show(() => {
      document.getElementById('frmfactura').style.overflow = 'auto';
      document.body.style.overflow = 'auto';
      this.cliente = this.fmclienteedit.cliente;
      if (this.cliente.documento.length > 8) { this.factura.documen = 'FAC' }
      this.gettipofac();
    });
  }

  showcuotas() { console.log(this.cuotas); }
  
  mostrarcliente() {
    document.getElementById('frmfactura').style.overflow = 'hidden';
    document.body.style.overflow = 'hidden';
    this.newcliente.cliente = new Cliente()
    this.newcliente.show(() => {
      document.getElementById('frmfactura').style.overflow = 'auto';
      document.body.style.overflow = '';
      this.cliente = this.newcliente.cliente;
      this.factura.idcliente = this.cliente.idcliente;
      this.factura.direccion = this.cliente.direccion;
      if (this.cliente.documento.length > 8 && this.isenabled) { this.factura.documen = 'FAC' }
      this.gettipofac();
    })
  }

  close() {
    this.detfactus = [];
    this.btnclose.nativeElement.click();
    setTimeout(() => {
      this.isShow = false;
      this.isenabled = true;
    }, 500);
    setTimeout(() => { if (this.funcion != null) { this.funcion(); } }, 10);
  }

  CalcularDetfactu(index: number) {
    const item = this.detfactus[index];

    if (item.afectoigv === '8' || item.afectoigv === '9' || item.afectoigv === '16' || item.afectoigv === '6') {
      item.igv = '0.00';
      item.valorunit = item.preuni;
      if (item.afectoigv === '6') {
        item.valgratui = (+item.valorunit * +item.cantidad).toFixed(2);
      } else {
        item.valgratui = '0.00';
      }
    } else {
      item.igv = (this.factura.igv).toString();
      !item.preuni ? item.preuni = (+item.valorunit * (1 + (+item.igv / 100))).toFixed(5) :
        item.valorunit = (+item.preuni / (1 + (+item.igv / 100))).toFixed(5);
      item.valgratui = '0.00';
    }

    item.impto_cbp === '1' ? item.icbp = (+item.cantidad) * 0.4 : item.icbp = 0;
    item.totdscto = (+item.valorunit * +item.cantidad * (+item.descuento / 100)).toFixed(2);
    item.impneto = ((+item.valorunit * (+item.cantidad)) - (+item.totdscto)).toFixed(2);
    item.igvi = (((+item.valorunit * +item.cantidad) - (+item.totdscto)) * (+item.igv / 100)).toFixed(2);
    item.impnetoct = ((+item.preuni) * (+item.cantidad)).toFixed(2);
  }

  onDetraccionChange(selectedItem: any) {
    if (selectedItem) {
      this.factura.dtr_cod_bien = selectedItem.codigo;
      this.factura.dtr_porcien = selectedItem.porcien;
    } else {
      this.factura.dtr_cod_bien = null;
      this.factura.dtr_porcien = null;
    }
    this.factura.dtr_monto = this.data.numberFormat(this.factura.totalfactu * (this.factura.dtr_porcien / 100), 2)
  }

  CalcularRetenciones() {
    switch (+this.factura.retporcien) {
      case 1:
        this.factura.tot_reten = this.data.numberFormat(this.factura.totalfactu * 0.03, 2)
        break;
      case 2:
        this.factura.tot_reten = this.data.numberFormat(this.factura.totalfactu * 0.06, 2)
        break;
      default:
        this.factura.tot_reten = 0
        break;
    }
  }

  AddDetfactu() {
    document.getElementById('frmfactura').style.overflow = 'hidden';
    document.body.style.overflow = 'hidden';
    this.newarticulo.articulo = new Articulo()
    this.newarticulo.origin = 'ventas'
    this.newarticulo.show();
    this.newarticulo.onArticuloSeleccionado = (data) => { this.agregarItemSeleccionado(data); };
    document.getElementById('frmfactura').style.overflow = 'auto';
    document.body.style.overflow = '';
  }

  agregarItemSeleccionado(data: { articulo: Articulo, precio: any }) {
    const articulo = data.articulo;
    const precio = data.precio
    if (data.articulo.idproduct != undefined && data.precio.preventa != undefined) {
      let newdetalle: DetalleFactura = new DetalleFactura();
      newdetalle.articulo = articulo;
      newdetalle.idproduct = articulo.idproduct;
      newdetalle.unidad = precio.unidad.unidad;
      newdetalle.preuni = parseFloat(precio.preventa).toFixed(2);
      newdetalle.cantidad = precio.cantidad.toString();
      newdetalle.afectoigv = articulo.afectoigv;
      newdetalle.impto_cbp = articulo.impto_cbp;
      newdetalle.descuento = '0.00'
      newdetalle.idunidad = precio.unidad.idunidad
      newdetalle.anticipo = articulo.nombre === 'ANTICIPO' ? true : false;
      newdetalle.preciomin = precio.preciomin
      this.detfactus.push(newdetalle);

      this.CalcularDetfactu(this.detfactus.length - 1)
      this.CalcularSumas();
    }
  }

  esPrecioInvalidoItem(item: any): boolean {
    if (!item || item.preuni === undefined || item.preciomin === undefined) { return false; }
    const precio = parseFloat(item.preuni);
    const precioMin = parseFloat(item.preciomin);
    return precio < precioMin;
  }

  UpdateDetfactu(index: number, field: string, value: string) {
    this.detfactus[index][field] = value;
    if (field === 'preuni' || field === 'valorunit' || field === 'cantidad' || field === 'descuento') {
      this.CalcularDetfactu(index);
      const item: DetalleFactura = this.detfactus[index];
      // -- COMENTADO PARA NO MARCAR INVALIDO EN ROJO POR FALTA DE STOCK --
      // var saldo: number = this.GetSaldo(item);
      // item.esCantidadInvalida = (Number(item.cantidad) > saldo);
      
      item.esCantidadInvalida = false; // Se fuerza a falso para evitar bloqueos visuales
    }
  }

  DeleteDetfactu(index: number) {
    this.detfactus.splice(index, 1);
    this.CalcularSumas();
  }

  GetSaldo(det: DetalleFactura) {
    const detalle = det as any;
    const producto = detalle.articulo || detalle.idproduct;
    let saldoActual: number = 0;
    if (!producto || !producto.idproduct) { return 0; }
    
    switch (parseInt(this.data.getSucursalId())) {
      case 1: saldoActual = producto.saldo00001; break;
      case 2: saldoActual = producto.saldo00002; break;
      case 3: saldoActual = producto.saldo00003; break;
      case 4: saldoActual = producto.saldo00004; break;
      case 5: saldoActual = producto.saldo00005; break;
      case 6: saldoActual = producto.saldo00006; break;
      case 7: saldoActual = producto.saldo00007; break;
      case 8: saldoActual = producto.saldo00008; break;
      case 9: saldoActual = producto.saldo00009; break;
    }
    return saldoActual;
  }

  CalcularStock(saldo: number, Math: number) {
    if (!saldo || !Math) { return false; }
    return Math > saldo;
  }

  AddGuia(guia?: Guia) {
    let newguia: Guia = new Guia();
    newguia.serie = ''; newguia.numero = '';
    if (guia) { newguia = guia; }
    this.guias.push(newguia);
  }

  DeleteGuia() { this.guias.pop(); }
  UpdateGuia(index: number, field: string, value: string) { this.guias[index][field] = value; }

  removeGuia(index: number) {
    this.data.notify("¿Está seguro de eliminar esta guía?", "Atencion", this.data.alertType.warning, new ALertOption(), () => {
      this.data.Delete(this.data.api.guia, (this.guias[index].iddocr).toString()).subscribe(r => {
        if (r.status === 'success') {
          this.guias.splice(index, 1);
          this.data.notify("Guía eliminada correctamente", "Éxito", this.data.alertType.success);
        } else {
          this.data.notify("Error al eliminar la guía", "Error", this.data.alertType.error);
        }
      }, (error) => { this.data.notify("Error al eliminar la guía", "Error", this.data.alertType.error); })
    })
  }

  getTotal(): number { return this.detfactus.reduce((total, detalle) => total + parseFloat(detalle.impnetoct), 0); }

  CalcularSumas() {
    this.factura.valorvta = 0; this.factura.igvt = 0; this.factura.impinafec = 0;
    this.factura.impnogrv = 0; this.factura.totaldscto = 0; this.factura.totgratui = 0;
    this.factura.tot_icbp = 0; this.factura.total_anticipo = 0;

    this.detfactus.forEach(detfactu => {
      switch (detfactu.afectoigv) {
        case '1':
          this.factura.valorvta = parseFloat((this.factura.valorvta + (+detfactu.impneto)).toFixed(2));
          this.factura.igvt = parseFloat((this.factura.igvt + (+detfactu.igvi)).toFixed(2));
          break;
        case '9':
        case '16':
          this.factura.impinafec = parseFloat((this.factura.impinafec + (+detfactu.impneto)).toFixed(2));
          break;
        case '8':
          this.factura.impnogrv = parseFloat((this.factura.impnogrv + (+detfactu.impneto)).toFixed(2));
          break;
        default:
          this.factura.valorvta = parseFloat((this.factura.valorvta + (+detfactu.impneto)).toFixed(2));
          this.factura.igvt = parseFloat((this.factura.igvt + (+detfactu.igvi)).toFixed(2));
          break;
      }
      this.factura.totaldscto = parseFloat((this.factura.totaldscto + (+detfactu.totdscto)).toFixed(2));
      this.factura.totgratui = parseFloat((this.factura.totgratui + (+detfactu.valgratui)).toFixed(2));
      detfactu.impto_cbp == '1' ? this.factura.tot_icbp = +detfactu.icbp : detfactu.impto_cbp;
    });

    this.factura.total = parseFloat((this.detfactus.reduce((total, detalle) => total + parseFloat(detalle.impnetoct), 0)).toFixed(2));
    this.factura.totalfactu = (+(this.factura.total + this.factura.tot_icbp).toFixed(2));
    if (this.factura.tarjeta === '14' || this.factura.tarjeta === '15') {
      this.factura.tarjetachq = parseFloat((this.factura.total).toFixed(2));
      this.factura.efectivo = 0;
    } else {
      this.factura.efectivo = parseFloat((this.factura.total).toFixed(2));
      this.factura.tarjetachq = 0;
    }
    this.CalcularRetenciones();
  }

  CalcularTotalAnticipo() {
    let totalant: number = 0;
    this.detfactus.forEach(detfactu => {
      const anticipo: number = Number(detfactu.impneto);
      if (detfactu.anticipo) { totalant += parseFloat(anticipo.toFixed(2)); }
    });
    this.factura.total_anticipo = totalant;
  }

  GuardarNumero(idnumero: any, numero: Numero) {
    numero.ultimo = (+numero.ultimo + 1);
    this.data.Put(this.data.api.numero, idnumero, numero).subscribe(r => {
      if (r.status != "success") { console.log(r); }
    }), (e => console.log(e));
  }

  GuardarGuia(guia: Guia) { this.data.Post(this.data.api.guia, guia).subscribe(r => {}, e => console.log(e)); }
  ActualizarGuia(guia: Guia) { this.data.Put(this.data.api.guia, guia.iddocr.toString(), guia).subscribe(r => {}, e => console.log(e)); }
  GuardarCuota(cuota: Cuota) { this.data.Post(this.data.api.cuota, cuota).subscribe(r => {}), e => {}; }
  
  ActualizarCuota(cuota: Cuota) {
    cuota.idfactura = cuota.idfactura.idfactura;
    this.data.Put(this.data.api.cuota, cuota.id.toString(), cuota).subscribe(r => {}), e => {};
  }

  GuardarCuotas(idfactura: string) {
    if (this.cuotas.length > 0) {
      this.cuotas.forEach(elem => {
        if (elem.id && !this.isenabled) { this.ActualizarCuota(elem); } 
        else { elem.idfactura = idfactura; this.GuardarCuota(elem); }
      });
    }
  }

  GuardarGuias(idfactura: string) {
    if (this.guias.length > 0) {
      this.guias.forEach(elem => {
        if (elem.iddocr && !this.isenabled) { this.ActualizarGuia(elem); } 
        else { elem.idfactura = idfactura; this.GuardarGuia(elem); }
      });
    }
  }

  ActualizarCotizacion(idcotiza: string) {
    const payload = { estado: 'CJE' };
    this.data.Patch('cotizacion', idcotiza, payload).subscribe(r => {}), e => console.log(e);
  }

  PrepararData() {
    this.factura.apellidos = this.cliente.nombre;
    this.factura.ruc = this.cliente.documento;
    this.cliente.direccion = this.factura.direccion;
    this.factura.idcliente = this.cliente.idcliente;
    this.factura.idsucursal = parseInt(this.data.getSucursalId());
    this.factura.idvende = parseInt(this.data.getPersonalId());
    this.factura.tip_iden = this.cliente.tipodocide;

    // 🟢 FILTRO DE SEGURIDAD ABSOLUTO: Evita que se envíen series cruzadas al backend
    if (this.factura.documen === 'BOL') {
      if (this.factura.serie && !this.factura.serie.startsWith('B') && !this.factura.serie.startsWith('E')) {
        this.factura.serie = null as any; // Fuerza a recalcular la serie por defecto de boleta
      }
    } else if (this.factura.documen === 'FAC') {
      if (this.factura.serie && !this.factura.serie.startsWith('F') && !this.factura.serie.startsWith('E')) {
        this.factura.serie = null as any; // Fuerza a recalcular la serie por defecto de factura
      }
    }

    switch (this.factura.documen) {
      case 'BOL':
        this.serie_boleta = this.data.getSerieBoleta();
        this.factura.documen = 'BOL';
        this.factura.serie = this.factura.serie ? this.factura.serie : this.serie_boleta.serie;
        break;
      case 'FAC':
        this.serie_factura = this.data.getSerieFactura();
        this.factura.documen = 'FAC';
        this.factura.serie = this.factura.serie ? this.factura.serie : this.serie_factura.serie;
        break;
      case 'PED':
        this.data.getSeriePedido().subscribe((r) => { this.serie_pedido = r; });
        this.factura.documen = 'PED';
        this.factura.serie = this.factura.serie ? this.factura.serie : this.serie_pedido.serie;
        break;
    }
    if (this.factura.clasepago == 'CRE') {
      this.factura.tot_reten ? this.factura.saldo = this.factura.total - this.factura.tot_reten : this.factura.saldo = this.factura.total;
    }
    this.CalcularTotalAnticipo();
  }

  calcularEfectivo() {
    this.factura.efectivo = parseFloat(this.factura.total.toString()) - parseFloat(this.factura.tarjetachq.toString());
    this.restrictDecimals();
  }

  calcularOtroMetodo() {
    this.factura.tarjetachq = parseFloat(this.factura.total.toString()) - parseFloat(this.factura.efectivo.toString());
    this.restrictDecimals();
  }

  restrictDecimals() {
    this.factura.efectivo = (+(this.factura.efectivo.toFixed(2)));
    this.factura.tarjetachq = (+(this.factura.tarjetachq.toFixed(2)));
  }

  isExpanded(index: number): boolean { return this.expandedStates[index]; }

  toggleAccordion(index: number): void {
    this.expandedStates[index] = !this.expandedStates[index];
    this.toggleIcon(index);
  }

  toggleIcon(index: number): void {
    const icon = this.icons.toArray()[index].nativeElement;
    if (this.expandedStates[index]) { icon.classList.add('rotate-180'); } 
    else { icon.classList.remove('rotate-180'); }
  }

  async GuardarCliente() { return this.data.AsyncPost(this.data.api.cliente, this.cliente); }

  GuardarDetalle(detalle: any): Promise<any> {
    return new Promise((resolve, reject) => {
      if (!detalle.unidad) { detalle.unidad = detalle.articulo.unidad.unidad; }
      this.data.Post(this.data.api.detfactura, detalle).subscribe(r => resolve(r), e => reject(e));
    });
  }

  ActualizarDetalle(detalle: DetalleFactura, idfactura: string): Promise<any> {
    return new Promise((resolve, reject) => {
      if (!detalle.unidad) { detalle.unidad = detalle.articulo.unidad.unidad; }
      this.data.Put(this.data.api.detfactura, detalle.id_det, detalle).subscribe(r => resolve(r), e => reject(e));
    });
  }

  EliminarDetalle(detalle_id: string) {
    return new Promise((resolve, reject) => {
      this.data.Delete(this.data.api.detfactura, detalle_id).subscribe(r => resolve(r), e => reject(e));
    });
  }

  EnviarNubefact(faturaid) {
    this.data.GetFromId('data_factura', faturaid).subscribe((r) => {
      this.factura.respuesta = JSON.stringify(r);
      this.data.Put(this.data.api.factura, faturaid, this.factura).subscribe(r => {
        this.artloading.hide(); this.close();
      }), e => { console.log("Error al actualizar"); };
    }, (error) => {
      this.artloading.hide();
      this.data.notify("Error al enviar a nubefact", "Error", this.data.alertType.error, this.options, () => { this.close(); });
    });
  }

  sumarDias(dias: number, fecha: string): moment.Moment {
    const fechaMoment = moment(fecha, 'YYYY-MM-DD');
    return fechaMoment.add(dias, 'days');
  }

  CalcularDias() { this.factura.fvcto = this.sumarDias(+this.factura.diasletras, this.factura.fecha).format('YYYY-MM-DD'); }

  async GuardarDocumento() {
    this.artloading.show('Cargando datos');
    this.PrepararData();

    if ((this.factura.fecha && this.factura.apellidos && this.factura.ruc && this.detfactus.length > 0)) {
      try {
        const response = await this.data.AsyncPost(this.data.api.factura, this.factura);
        for (const detallefactura of this.detfactus) {
          detallefactura.idfactura = response.idfactura.toString();
          await this.GuardarDetalle(detallefactura);
        }
        if (this.factura.idcotiza && this.isenabled) { this.ActualizarCotizacion(this.factura.idcotiza); }
        if (this.factura.clasepago == 'CRE') { this.GuardarCuotas(response.idfactura); }
        if (this.guias.length > 0) { this.GuardarGuias(response.idfactura); }
        
        await new Promise(resolve => setTimeout(resolve, 500)).then(() => {
          this.data.notify("Guardado Exitoso", "Exito", this.alertType.success, this.options, () => { this.artloading.hide(); this.close(); });
        });
      } catch (error) {
        this.data.notify("Error al guardar los detalles.", "Error", this.alertType.error, this.options, () => this.artloading.hide());
      }
    } else {
      this.data.notify("Datos incompletos.", "Error", this.alertType.error, this.options, () => this.artloading.hide());
    }
  }

  async ActualizarDocumento() {
    this.artloading.show('Cargando datos');
    this.PrepararData();
    if (!(this.factura.fecha && this.factura.apellidos && this.factura.ruc && this.detfactus.length > 0)) {
      this.data.notify("Datos incompletos.", "Error", this.alertType.error, this.options, () => this.artloading.hide());
      return;
    }
    try {
      if (!this.usuario.aprobador) { this.factura.habilitado = false; }
      await this.data.AsyncPut(this.data.api.factura, this.factura.idfactura.toString(), this.factura);

      const actualesIds = this.detfactus.filter(d => d.id_det).map(d => d.id_det);
      const antiguosIds = this.detallesAnteriores.map(d => d.id_det);
      const detallesParaBorrar = this.detallesAnteriores.filter(d => !actualesIds.includes(d.id_det));
      const detallesParaActualizar = this.detfactus.filter(d => d.id_det && antiguosIds.includes(d.id_det));
      const detallesParaInsertar = this.detfactus.filter(d => !d.id_det);

      for (const det of detallesParaBorrar) { await this.EliminarDetalle(det.id_det.toString()); }
      for (const det of detallesParaActualizar) {
        det.idfactura = this.factura.idfactura.toString();
        await this.ActualizarDetalle(det, this.factura.idfactura.toString());
      }
      for (const det of detallesParaInsertar) {
        det.idfactura = this.factura.idfactura.toString();
        await this.GuardarDetalle(det);
      }

      if (this.factura.clasepago === 'CRE') { await this.GuardarCuotas(this.factura.idfactura.toString()); }
      if (this.guias.length > 0) { this.GuardarGuias(this.factura.idfactura.toString()); }

      await new Promise(res => setTimeout(res, 500));
      this.data.notify("Guardado Exitoso", "Exito", this.alertType.success, this.options, () => { this.artloading.hide(); this.close(); });
    } catch (error) {
      this.data.notify("Error al actualizar.", "Error", this.alertType.error, this.options, () => this.artloading.hide());
    }
  }

  Guardar() {
    console.log("Guardando");
    const { documen, serie } = this.factura;
    const { tipodocide } = this.cliente;

    const isFactura = documen === 'FAC';
    const isBoleta = documen === 'BOL';

    if (isBoleta) {
      if (serie && (serie.startsWith('F') || serie === 'E001')) {
        this.data.notify(
          `Error de consistencia: No puede emitir una BOLETA con esta serie [${serie}]. Por favor, corrija la serie.`, 
          "Alerta de Seguridad", 
          this.data.alertType.warning
        );
        return;
      }
    }

    if (isFactura) {
      if (serie && (serie.startsWith('B') || serie === 'EB01')) {
        this.data.notify(
          `Error de consistencia: No puede emitir una FACTURA con esta serie [${serie}]. Por favor, corrija la serie.`, 
          "Alerta de Seguridad", 
          this.data.alertType.warning
        );
        return;
      }

      if (tipodocide !== '6') {
        this.data.notify("Usar RUC para facturas.", "Atención", this.data.alertType.warning);
        return;
      }

      if (!this.cliente.documento || this.cliente.documento.length !== 11 || !/^\d+$/.test(this.cliente.documento)) {
        this.data.notify("El RUC debe tener exactamente 11 dígitos numéricos.", "Atención", this.data.alertType.warning); 
        return;
      }

      if (this.factura.direccion && this.factura.direccion.length > 100) {
        this.data.notify(`La dirección es muy larga (${this.factura.direccion.length} caracteres). Por favor, edítela en el recuadro a un máximo de 100.`, "Atención", this.data.alertType.warning);
        return;
      }

    }

    if (isBoleta && tipodocide == '6') {
      this.data.notify("Usar DNI para boletas.", "Atención", this.data.alertType.warning);
      return;
    }

    const flag_precio = this.detfactus.find(det => parseFloat(det.preuni) < parseFloat(det.preciomin));
    if (flag_precio) {
      this.data.notify("El precio no puede ser menor al precio minimo.", "Atencion", this.data.alertType.warning); return;
    }

    // -- BLOQUE COMENTADO PARA PERMITIR GUARDAR AUNQUE LA CANTIDAD SEA MAYOR AL STOCK --
    /*
    const flag_cantidad = this.detfactus.find(det => det.esCantidadInvalida);
    if (flag_cantidad && this.isenabled) {
      this.data.notify(`La cantidad del item ${flag_cantidad.articulo.nombre} no puede ser mayor al stock.`, "Atencion", this.data.alertType.warning); return;
    }
    */
    // ----------------------------------------------------------------------------------

    this.onSubmit();
    if (!this.validateFields()) {
      this.data.notify("Complete datos faltantes", "Atención", this.data.alertType.warning, this.options, () => { this.artloading.hide(); }); return;
    }

    if (this.cliente.idcliente) {
      this.isenabled ? this.GuardarDocumento() : this.ActualizarDocumento();
    } else {
      this.GuardarCliente().then(r => {
        this.cliente = r;
        this.isenabled ? this.GuardarDocumento() : this.ActualizarDocumento();
      }).catch(error => console.log(error));
    }
  }

  validateFields(): boolean { return this.factura.fecha && this.factura.apellidos != ''; }
  onSubmit(): void { this.submitted = true; }
  MostrarData() { this.PrepararData(); }

  seleccionarDireccion(dir: string) {
    const direccionActual = this.factura.direccion;
    if (direccionActual === dir) return;
    const existeDireccion = this.cliente.direcciones.some(d => d.direccion === direccionActual);

    if (direccionActual && !existeDireccion) {
      const nuevaDireccion: ClienteDireccion = { iddireccion: '0', direccion: direccionActual, idcliente: this.cliente.idcliente };
      this.cliente.direcciones.push(nuevaDireccion);
    }
    this.factura.direccion = dir;
  }

  onAnticipoChange(item: any): void {
    if (this.factura.tipo_ope === '4') {
      const signo = item.anticipo ? -1 : 1;
      item.impneto = Math.abs(item.impneto) * signo;
      item.igvi = Math.abs(item.igvi) * signo;
      item.impnetoct = Math.abs(item.impnetoct) * signo;
    }
  }

  selectAll(event: MouseEvent) {
    const input = event.target as HTMLInputElement;
    setTimeout(() => input.select(), 0);
  }

  searchCotizacion() {
    document.getElementById('frmfactura').style.overflow = 'hidden';
    document.body.style.overflow = 'hidden';
    const filtro: Filtro = { idsucursal: this.data.getSucursalId(), estado: 'EMI' };
    this.fmselectcot.cotizaciones = []; this.fmselectcot.filtro = filtro; this.fmselectcot.show();
    this.fmselectcot.onCotizacionSelected = (data) => {
      if (data && data.detalles && data.detalles.length > 0) { this.agregarCotizacion(data); }
    };
    document.getElementById('frmfactura').style.overflow = 'auto';
    document.body.style.overflow = '';
  }

  agregarCotizacion(data: any) {
    if (!data) return;
    const cot = { ...data };
    this.factura = {
      ...data,
      fecha: moment().format('YYYY-MM-DD'),
      tarjeta: data.tarjeta || '10',
      cotserie: data.serie,
      cotnumero: data.numero,
      documen: data.ruc.length === 11 ? 'FAC' : 'BOL',
      serie: this.serie_pedido.serie,
      idfactura: this.factura.idfactura || null,
    };
    delete this.factura.numero;

    this.detfactus = (cot.detalles || []).map((d: DetalleFactura) => {
      const det = { ...d }; delete det.id_det; delete det.idfactura; return det;
    });

    this.detfactus.forEach((_, idx) => this.CalcularDetfactu(idx));
    this.cliente = data.cliente ? { ...data.cliente } : null;
    this.CalcularSumas();
  }
  onFormaPagoChange() {
    if (this.factura.tarjeta === '14' || this.factura.tarjeta === '15') {
      this.factura.tarjetachq = this.factura.total;
      this.factura.efectivo = 0;
    } 
    else if (this.factura.tarjeta === '10') {
      this.factura.efectivo = this.factura.total;
      this.factura.tarjetachq = 0;
    }
    this.restrictDecimals();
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