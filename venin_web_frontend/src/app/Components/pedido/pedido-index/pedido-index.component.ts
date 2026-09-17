import { Component, ElementRef, OnInit, ViewChild } from '@angular/core';
import { Router } from '@angular/router';
//import { isInteger } from '@ng-bootstrap/ng-bootstrap/util/util';
import { Articulo } from 'src/app/Models/articulo/articulo';
import { Cliente } from 'src/app/Models/cliente/cliente';
import { DetalleFactura } from 'src/app/Models/factura/detallefactura/detalle-factura';
import { Factura } from 'src/app/Models/factura/factura';
import { Precio } from 'src/app/Models/precio/precio';
import { Usuario } from 'src/app/Models/usuario/usuario';
import { AuthService } from 'src/app/Service/auth.service';
import { DataService } from 'src/app/Service/data.service';
import { ArticuloDialogComponent } from '../../articulo/articulo-dialog/articulo-dialog.component';
import { ClienteDialogComponent } from '../../cliente/cliente-dialog/cliente-dialog.component';
import { AlertComponent } from '../../objects/alert/alert/alert.component';
import { InfoComponent } from '../../objects/info/info/info.component';
import { LoadingComponent } from '../../objects/loading/loading.component';
import { PedidoDialogComponent } from '../pedido-dialog/pedido-dialog.component';
import { ClienteRegisterComponent } from '../../cliente/cliente-register/cliente-register.component';
import { Personal } from 'src/app/Models/personal/personal';
import { Title } from '@angular/platform-browser';
import { Filtro } from 'src/app/Models/filtro/filtro';

@Component({
    selector: 'app-pedido-index',
    templateUrl: './pedido-index.component.html',
    styleUrls: ['./pedido-index.component.css']
})
export class PedidoIndexComponent implements OnInit {
    @ViewChild('btnshow', null) btnshow: ElementRef;
    @ViewChild('btnclose', null) btnclose: ElementRef;
    @ViewChild(ClienteDialogComponent, null) public fmclientedialog: ClienteDialogComponent;
    @ViewChild(ArticuloDialogComponent, null) public fmarticulodialog: ArticuloDialogComponent;
    @ViewChild(PedidoDialogComponent, null) public fmpedidodialog: PedidoDialogComponent;
    @ViewChild(ClienteRegisterComponent, null) public fmregcliente: ClienteRegisterComponent;
    @ViewChild(AlertComponent, null) alert: AlertComponent;
    @ViewChild(LoadingComponent, null) loading: LoadingComponent;
    @ViewChild(InfoComponent, null) info: InfoComponent;
    @ViewChild('txtdireccion', null) txtdireccion: ElementRef;
    public isShow: boolean = false;
    public pagina: number = 0;
    public pgpedido: any;
    public total: number = 0;
    public codbar: Filtro = new Filtro();
    public clientes: Cliente[] = [];
    public cliente: Cliente = new Cliente();
    public personal: Personal = new Personal();
    public isedit: Boolean = false;
    public articulo: Articulo = new Articulo();
    public precio: Precio = new Precio();
    public factura: Factura = new Factura();
    public detfactu: DetalleFactura = new DetalleFactura();
    public detfactus: DetalleFactura[] = [];
    public usuario: Usuario = new Usuario();
    constructor(private title: Title, private data: DataService, private auth: AuthService, private route: Router) { }

    ngOnInit() {
        this.title.setTitle('Ventas | Sistema Venin');
        this.factura.valorvta = 0;
        this.factura.total = 0;
        this.factura.igvt = 0;
        this.factura.igv = 18.00;
        this.reset_cliente();
        this.usuario = this.auth.getCurrentUser();
        this.isedit = false;
        this.codbar.idzona = '1';


        // setInterval(()=>{console.log(this.detfactus)},1000)
    }
    cerrar_sistema() {
        this.auth.logoutUser();
    }
    reset_cliente() {
        this.cliente.idcliente = "1";
        this.cliente.apellidos = "CLIENTE CONTADO";
        this.cliente.direccion = "S/N";
        this.cliente.ruc = "10000001";
        this.cliente.tipodocide = '';
        this.cliente.tipodocide = "1";
        this.valida_tiporuc();
    }

    async show_pedido_dialog() {
        this.fmpedidodialog.pedido = undefined;
        this.fmpedidodialog.show(async () => {
            if (this.fmpedidodialog.pedido != undefined) {
                this.factura = this.fmpedidodialog.pedido;
                this.cliente = this.factura.cliente;
                await this.data.selectP(this.data.api.detallefacturatemp, 'sel-factura', this.factura.idfactura).then(r => {
                    if (r[0].id != '') {
                        this.detfactus = r;
                    } else {
                        this.detfactus = [];
                    }
                }).catch(e => { console.log(e) });
                this.isedit = true;
            } else { this.isedit = false; }
        });
    }

    reset() {
        this.reset_cliente();
        this.detfactus = [];
        this.factura = new Factura();
        this.articulo = new Articulo();
        // this.enable_direccion = false;
        this.factura.valorvta = 0;
        this.factura.total = 0;
        this.factura.igvt = 0;
        this.factura.igv = 18.00;
        // this.isedit = false;
    }



    prepara_data() {
        console.log("personal");
        console.log(this.personal);

        this.factura.idcliente = this.cliente.idcliente;
        this.factura.apellidos = this.cliente.apellidos;
        this.factura.direccion = this.cliente.direccion;
        this.factura.ruc = this.cliente.ruc;
        this.factura.tip_iden = this.cliente.tipodocide;
        this.factura.moneda = this.precio ? this.precio.moneda.codigo : "PEN";
    }
    enable_direccion: boolean = false;
    cambiar_direccion() {
        if (this.enable_direccion) {
            this.enable_direccion = false;
        } else {
            this.enable_direccion = true;
            setTimeout(() => {
                this.txtdireccion.nativeElement.focus();
            }, 50);
        }
    }

    enable_nombre: boolean = false;
    cambiar_nombre() {
        if (this.enable_nombre) {
            this.enable_nombre = false;
        } else {
            this.enable_nombre = true;
            setTimeout(() => {
                //this.txtnombre.nativeElement.focus();
            }, 50);
        }
    }

    change_document() {
        if (this.cliente.tipodocide != undefined) {


        }
    }

    ShowRegistroCliente() {
        const flag_precio = this.detfactus.find(det =>
            parseFloat(det.preuni) < parseFloat(det.preciomin)
        );
        if (flag_precio) {
            this.data.notify("El precio no puede ser menor al precio minimo.", "Atencion", this.data.alertType.warning)
            return flag_precio;
        }

        const flag_cantidad = this.detfactus.find(det =>
            det.esCantidadInvalida
        );
        if (flag_cantidad) {
            this.data.notify(`La cantidad del item ${flag_cantidad.articulo.nombre} no puede ser mayor al stock.`, "Atencion", this.data.alertType.warning)
            this.loading.hide();
            return flag_cantidad;
        }

        this.fmregcliente.cliente = new Cliente();
        this.fmregcliente.factura = new Factura();
        //this.fmregcliente.personal = new Personal();
        this.fmregcliente.pagocontarjeta = false;
        this.prepara_data();

        this.fmregcliente.personal = this.personal as Personal;
        this.fmregcliente.factura = this.factura as Factura;
        this.fmregcliente.detfactus = this.detfactus;
        this.fmregcliente.show(() => {
            if (this.fmregcliente.cliente && this.fmregcliente.cliente.idcliente) {
                this.reset()
            }
        });
    }

    ShowDialogCliente() {
        this.fmclientedialog.cliente = new Cliente();
        this.fmclientedialog.show(() => {
            this.cliente = this.fmclientedialog.cliente;
            if (this.cliente == undefined) {
                this.reset_cliente();
            } else {

            }
            this.valida_tiporuc();
        });

    }

    valida_tiporuc() {
        this.factura.documen = "PED";
    }

    ShowDialogArticulo() {
        this.fmarticulodialog.articulo = null;
        this.fmarticulodialog.precio = null;
        this.fmarticulodialog.detfactus = this.detfactus;
        //this.fmarticulodialog.articulos = []
        this.fmarticulodialog.origin = 'ventas'
        this.fmarticulodialog.show()
        this.fmarticulodialog.onArticuloSeleccionado = (data) => {
            this.agregarItemSeleccionado(data);
        };

    }

    agregarItemSeleccionado(data: { articulo: Articulo, precio: Precio }) {
        this.articulo = data.articulo;
        this.precio = data.precio
        if (this.articulo != null && this.precio != null) {
            let det: DetalleFactura = new DetalleFactura();
            this.factura.moneda = this.precio.moneda.simbolo;
            det.n = this.detfactus.length;
            det.articulo = this.articulo;
            det.idproduct = this.articulo.idproduct;
            det.precio = this.precio;
            det.idprecio = this.precio.idprecio;
            det.cmoneda = this.precio.moneda.codigo;
            det.unidad = this.precio.unidad.unidad;
            det.afectoigv = this.articulo.afectoigv;
            det.cantidad = (data.precio as any).cantidad + "";
            det.preuni = this.precio.preventa + "";
            det.preunict = this.precio.preventa + "";
            det.idunidad = this.precio.unidad.idunidad
            det.preciomin = this.precio.preciomin
            det = this.calcula_detalle(det);
            this.detfactus.push(det);
            this.calcula_total();
            console.log("detalle añadido", det);
            console.log("lista detalles", this.detfactus);


        }
    }

    async deleteitem(i) {
        let det: DetalleFactura = this.detfactus[i];
        if (det != undefined) {
            if (det.id === undefined) {
                this.detfactus.splice(i, 1);
            }
            else {
                await this.data.deleteP(this.data.api.detallefacturatemp, det.id).then(async r => {
                    if (r.result == 1) {
                        /*modificamos la factura */
                        this.detfactus.splice(i, 1);
                        this.valida_tiporuc();
                        this.prepara_data();
                        this.calcula_total();
                        await this.data.updateP(this.data.api.facturatemp, '', this.factura).then(r => { console.log(r); }).catch(e => { console.log(e) });
                        console.log('fin');
                    } else { console.log(r); }
                }).catch(e => { console.log(e) });
            }
        }
        this.calcula_total();
    }
    calcula_total() {
        this.factura.total = 0;
        let gravado: number = 0.00;
        let exonerado: number = 0.00;
        let inafecto: number = 0.00;
        let igvt: number = 0.00;

        for (let det of this.detfactus) {
            if (parseInt(det.afectoigv) > 0 && parseInt(det.afectoigv) < 8) {

                gravado += parseFloat(det.impneto);
            }
            else if (parseInt(det.afectoigv) == 8) {
                exonerado += parseFloat(det.impneto);
            }
            else if (parseInt(det.afectoigv) > 8 && parseInt(det.afectoigv) < 17) {
                inafecto += parseFloat(det.impneto);
            } else {
                console.log('valor inafecto invalido');
            }

            igvt += parseFloat(det.igvi);
        }

        this.factura.valorvta = +gravado.toFixed(2);
        this.factura.impnogrv = +exonerado.toFixed(2);
        this.factura.impinafec = +inafecto.toFixed(2);
        this.factura.igvt = +igvt.toFixed(2);
        this.factura.total = +(gravado + exonerado + inafecto + igvt).toFixed(2)
    }

    /*calcula el detalle de acuerdo al tipo afecto igv */
    calcula_detalle(det: DetalleFactura): DetalleFactura {
        let tasa_igv = 1;
        det.igv = "0.00";
        det.descuento = "0.00";
        if (parseInt(det.afectoigv) == 1) {
            tasa_igv = 1.18;
            det.igv = "18.00";
        }
        tasa_igv = 1.18;
        det.igv = "18.00";
        det.valorunit = (parseFloat(det.preuni) / tasa_igv).toFixed(6);

        det.impneto = (parseFloat(det.valorunit) * parseFloat(det.cantidad)).toFixed(2);
        det.impnetoct = (parseFloat(det.cantidad) * parseFloat(det.preuni)).toFixed(2);
        det.igvi = (parseFloat(det.impnetoct) - parseFloat(det.impneto)).toFixed(2);
        //nueva validacion de cantidad vs stock
        var saldo: number = this.GetSaldo(det);
        console.log("Cantidad: ", Number(det.cantidad));
        console.log("Cumple la condicion?: ", (Number(det.cantidad) > saldo));

        det.esCantidadInvalida = (Number(det.cantidad) > saldo);

        return det;
    }

    CalculaStock(det: DetalleFactura): number {
        let saldo = (det.articulo.atributo == '1' ? det.articulo.saldo00002 : det.articulo.saldo00001);
        let a = ((parseFloat(saldo) * parseFloat(det.precio.idproduct.unidad.equivale)) / parseFloat(det.precio.unidad.equivale)) - parseFloat(det.cantidad);
        return a;
    }
    CalculaStockBase(det: DetalleFactura): number {
        let saldo = (det.articulo.atributo == '1' ? det.articulo.saldo00002 : det.articulo.saldo00001);
        let a = (parseFloat(saldo) * parseFloat(det.precio.idproduct.unidad.equivale)) / parseFloat(det.precio.unidad.equivale);
        return a;
    }
    IsStock(det: DetalleFactura): boolean {
        let stock = this.CalculaStock(det);
        console.log(parseFloat(stock + ""));
        console.log((parseFloat(stock + "") / parseFloat(det.precio.unidad.equivale)));
        if (stock > 0) {
            if (parseFloat(stock + "") >= (parseFloat(stock + "") / parseFloat(det.precio.unidad.equivale))) {
                return true;
            } else { return false; }
        } else { return false; }

    }
    precio_change_cantidad(i) {
        let det: DetalleFactura = this.detfactus[i];

        this.calcula_detalle(det);
        // const item: DetalleFactura = this.detfactus[i];
        this.calcula_total();
    }

    precio_change_precio(i) {
        let det: DetalleFactura = this.detfactus[i];
        this.calcula_detalle(det);
        this.calcula_total();
    }

    show_ticket(idfactura: any) {
        this.route.navigateByUrl('/printer/pedido/' + idfactura);
    }
    async guardar() {
        this.valida_tiporuc();
        this.prepara_data();
        if (!this.isedit) {
            let idfactura = undefined;
            let message: string = "";
            /* registrar factura */
            await this.data.insertP(this.data.api.facturatemp, this.factura).then(x => {
                if (x.result) { idfactura = x.message.id } else { }
            }).catch(e => {
                message = "Error no se pudo registrar factura.";
                idfactura = undefined;
            });

            if (idfactura != undefined) {
                /* registrar detalle */
                let item: number = 1;
                for (let det of this.detfactus) {
                    det.idfactura = idfactura;
                    det.item = item + "";
                    await this.data.insertP(this.data.api.detallefacturatemp, det).then(x => { console.log(x); }).catch(e => { console.log(e); })
                    item++;
                }
                this.reset();
                this.data.notify("nuevo pedido enviado A CAJA correctamente.", 'COD. PEDIDO : ' + idfactura, 1);
                this.show_ticket(idfactura);
            } else {
                this.data.notify(message, 'Error de registro', 0);
            }
        } else {
            /*modificamos la factura */
            await this.data.updateP(this.data.api.facturatemp, '', this.factura).then(r => { }).catch(e => { console.log(e) });

            /*modificamos o insertamos los detalles */
            let item: number = 1;
            for (let det of this.detfactus) {
                if (det.id === undefined) {
                    det.item = item + "";
                    //det.idfactura = this.factura.idfactura+'';
                    await this.data.insertP(this.data.api.detallefacturatemp, det).then(x => { }).catch(e => { console.log(e); });
                    item++;
                } else {
                    await this.data.updateP(this.data.api.detallefacturatemp, '', det).then(x => { }).catch(e => { console.log(e); });
                }
            }

            this.reset();
            this.data.notify("pedido fue guardado correctamente", 'Proceso exitoso', 1);
        }

    }

    SearchByCodbar() {
        setTimeout(() => {
            this.data.Post('filtrardoc/Precios', this.codbar).subscribe(
                (res) => {
                    console.log("Filtro por Codigobarras", res);

                    const r = res.data[0]
                    console.log(r);

                    let det: DetalleFactura = new DetalleFactura();
                    this.factura.moneda = r.moneda.simbolo;
                    det.n = this.detfactus.length;
                    det.articulo = r.idproduct;
                    det.idproduct = r.idproduct.idproduct;
                    det.precio = r;
                    det.idprecio = r.idprecio;
                    det.cmoneda = r.moneda.codigo;
                    det.unidad = r.unidad.unidad;
                    det.afectoigv = r.idproduct.afectoigv;
                    det.cantidad = 1 + "";
                    det.preuni = r.preventa + "";
                    det.preunict = r.preventa + "";
                    const precio = this.detfactus.find(precio => precio.precio.idprecio == det.idprecio);
                    det = this.calcula_detalle(det);
                    this.detfactus.push(det);
                    this.calcula_total();
                    console.log(det);
                    console.log(this.detfactus);
                    // if (!precio) {
                    //     det = this.calcula_detalle(det);
                    //     this.detfactus.push(det);
                    //     this.calcula_total();
                    //     console.log(det);
                    //     console.log(this.detfactus);
                    // }else{
                    //     this.data.notify("El precio con la unidad : [" + det.unidad +"], ya está agregada a la lista de compras. ","Precio ya existe",0);
                    // }

                },
                (error) => {
                    console.log(error)
                    this.data.notify("No se encontró el producto con el código de barras proporcionado.", "Atencion", 0);
                }
            )
        }, 200);
    }

    reimprimir() {
        this.show_ticket(this.factura.idfactura);
    }

    GetSaldo(det: DetalleFactura) {
        const detalle = det as any
        const producto = detalle.articulo || detalle.idproduct

        console.log("Info producto de detalle:", producto);
        let saldoActual: number = 0
        if (!producto.idproduct) {
            return
        }
        switch (parseInt(this.data.getSucursalId())) {
            case 1:
                saldoActual = producto.saldo00001;
                break;
            case 2:
                saldoActual = producto.saldo00002;
                break;
            case 3:
                saldoActual = producto.saldo00003;
                break;
            case 4:
                saldoActual = producto.saldo00004;
                break;
            case 5:
                saldoActual = producto.saldo00005;
                break;
            case 6:
                saldoActual = producto.saldo00006;
                break;
            case 7:
                saldoActual = producto.saldo00007;
                break;
            case 8:
                saldoActual = producto.saldo00008;
                break;
            case 9:
                saldoActual = producto.saldo00009;
                break;
            default:
                console.warn(`Sucursal con id  no válida`);
                break;
        }

        console.log("Saldo de detalle:", saldoActual);
        return saldoActual;


    }
}
