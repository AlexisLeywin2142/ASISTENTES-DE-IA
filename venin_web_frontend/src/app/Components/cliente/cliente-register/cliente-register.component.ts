import { Component, ElementRef, OnInit, ViewChild } from '@angular/core';
import { Cliente } from 'src/app/Models/cliente/cliente';
import { DataService } from 'src/app/Service/data.service';
import { LoadingComponent } from '../../objects/loading/loading.component';
import { InfoComponent } from '../../objects/info/info/info.component';
import { Factura } from 'src/app/Models/factura/factura';
import { AlertComponent } from '../../objects/alert/alert/alert.component';
import { DetalleFactura } from 'src/app/Models/factura/detallefactura/detalle-factura';
import { Router } from '@angular/router';
import { AuthService } from 'src/app/Service/auth.service';
import { Personal } from 'src/app/Models/personal/personal';
import { AlertType } from 'src/app/Models/alert/alert-type';
import { Numero } from 'src/app/Models/numero/numero';
import { ALertOption } from 'src/app/Models/alert/alert-option';
import { ClienteDireccion } from 'src/app/Models/cliente/clientedireccion/cliente-direccion';
import { PrintBoletaComponent } from '../../print/print-boleta/print-boleta.component';
import { PrintFacturaComponent } from '../../print/print-factura/print-factura.component';
import { PrintPedidoComponent } from '../../print/print-pedido/print-pedido.component';


@Component({
  selector: 'app-cliente-register',
  templateUrl: './cliente-register.component.html',
  styleUrls: ['./cliente-register.component.css']
})
export class ClienteRegisterComponent implements OnInit {
  @ViewChild('btnshow', null) btnshow: ElementRef;
  @ViewChild('btnclose', null) btnclose: ElementRef;
  @ViewChild('txtdocumento', null) txtfirt: ElementRef;
  @ViewChild(AlertComponent, null) alert: AlertComponent;
  @ViewChild(LoadingComponent, null) loading: LoadingComponent;
  @ViewChild(InfoComponent, null) info: InfoComponent;

  @ViewChild(PrintBoletaComponent, null) print_boleta: PrintBoletaComponent;
  @ViewChild(PrintFacturaComponent, null) print_factura: PrintFacturaComponent;
  @ViewChild(PrintPedidoComponent, null) print_pedido: PrintPedidoComponent;
  public isShow: boolean = false;
  public pagina: number = 0;
  public clientes: Cliente[] = [];
  public detfactus: DetalleFactura[] = [];
  public formapagos: any[] = [];
  public tipodocumentos: any[] = [];
  public cliente: Cliente = new Cliente();
  public factura: Factura = new Factura();
  public isEdit: boolean = false;
  public isfactura: boolean = false;
  public isdocvalid: boolean = false;
  public funcion: Function = null;
  public pagcli: any;
  public total: number = 0;
  public options: ALertOption = new ALertOption();
  public adddescripcion: boolean = false;
  public search = '';
  public tipodocumento = '0'
  public modal = "modal-lg";
  public pagclidlg: any;
  public showdelete: boolean = false;
  public zindex: number = 10000;
  public usuario = null;
  public isdisabled: boolean = true;
  public pagocontarjeta: boolean = false;
  public vuelto: number = 0;
  public personal: Personal = new Personal();
  public alertType: AlertType = new AlertType;
  public serie_boleta: Numero = new Numero;
  public serie_factura: Numero = new Numero;
  public serie_pedido: Numero = new Numero;
  submitted = false;
  seleccionandoDireccion = false;
  constructor(private data: DataService, private route: Router, private auth: AuthService) { }


  ngOnInit() {
    this.usuario = this.auth.getCurrentUser();
  }



  public show(affterfunction: Function = null) {
    this.funcion = affterfunction;
    this.isShow = true;
    this.showTab(1);
    this.showdelete = false;
    this.factura.efectivo = this.factura.total
    this.factura.recibido = this.factura.efectivo
    this.factura.tarjeta = '10'
    this.factura.tipo_ope = '1';
    this.factura.tcambio = '1';
    this.factura.vuelto = 0
    this.cliente.direccion = '-';

    setTimeout(() => {
      this.btnshow.nativeElement.click();
      this.info.hide();
      this.getFormaPagos();
      this.GetTiposDoc();
      console.log("mostrando series");
      console.log(this.serie_boleta);
      console.log(this.serie_factura);
      console.log(this.serie_pedido);
      console.log("Mostrando personal");
      console.log(this.personal);
      console.log("Mostrando cliente");
      console.log(this.cliente);
      console.log("Mostrando factura");
      console.log(this.factura);
    }, 10);
  }


  showTab(i) {

    this.pagina = i;
    if (this.pagina == 1) { this.modal = 'modal-lg'; }
    else { this.modal = ''; }
  }



  validateFields(): boolean {
    return this.cliente.documento && this.cliente.tipodocide && this.factura.direccion !== null;
  }

  onSubmit(): void {
    this.submitted = true;
    if (this.validateFields()) {
      console.log('Form Submitted!', this.factura);
    }
  }

  setDefault() {
    if (this.cliente.tipodocide == '-') {
      this.factura.direccion = '-';
      this.cliente.direccion = '-';
      this.cliente.documento = '10000000';
      this.cliente.nombre = 'CLIENTE CONTADO';

      this.data.GetFromValue(this.data.api.cliente, 'documento', this.cliente.documento).subscribe(
        (r) => {
          this.factura.idcliente = r[0].idcliente;
          this.cliente = r[0];
        }, e => {
          console.log(e);

        })
    }
  }

  getFormaPagos() {
    this.data.GetSimple(this.data.api.mediopago).subscribe(r => this.formapagos = r)
  }

  GetTiposDoc() {
    this.data.GetSimple(this.data.api.tipodocumento).subscribe(r => {
      try {
        this.tipodocumentos = r;
      } catch (ex) { console.log(ex); }
    });
  }

  search_keypress(e) {

  }
  async GetCliente() {
    console.log("buscando cliente");
    await this.data.AsyncGetFromValue(this.data.api.cliente, 'documento', this.cliente.documento).then(async r => {
      console.log(r);

      if (r.length < 1) {
        console.log("buscando en sunat");

        await this.data.Consulta('ruc', this.cliente.documento).then(r => {
          console.log(r);
          if (r.result != 0) {
            if (r.message.razon_social == null) {
              this.data.notify("Usuario no encontrado, ingrese uno manualmente.", "Error", this.alertType.error);
              console.log(r.message);
              this.cliente.tipodocide = "-"
            } else {
              this.cliente.nombre = r.message.razon_social
              this.factura.direccion = r.message.domicilio_fiscal
              this.cliente.direccion = r.message.domicilio_fiscal
              if (this.tipodocumento == '1') {
                this.cliente.tipodocide = "6"
              } else {
                this.cliente.tipodocide = "1"
              }
              //this.cliente.tipodocide = this.tipodocumento
            }
          } else {
            console.log(r.message);
            this.cliente = new Cliente();
          }

        }), e => { console.log(e) };
      } else {
        console.log(r);
        this.cliente = r[0];
        this.factura.direccion = this.cliente.direccion;
        console.log("Tipo documento del cliente");
        console.log(this.cliente.tipodocide);
      }
    }, e => {
      console.log(e);
      this.cliente.tipodocide = "-"
    })
  }

  close() {
    this.btnclose.nativeElement.click();
    setTimeout(() => { this.isShow = false; }, 500);
    setTimeout(() => { if (this.funcion != null) { this.funcion(); } }, 10);
  }

  ValidarTipoDoc() {
    this.cliente.documento = null;
    this.cliente.nombre = null;
    this.tipodocumento != "1" ? this.isfactura = false : this.isfactura = true;
    if (this.tipodocumento === "2") {
      this.factura.tarjeta = "10";  // Forma de pago: efectivo
      this.factura.efectivo = this.factura.total || 0;  // Asignar total al efectivo
      this.factura.tarjetachq = 0;
      this.pagocontarjeta = false // Resetear tarjeta/cheque
    }
  }

  esPedido(): boolean {
    return this.tipodocumento === "2";
  }

  ValidarDocumento() {
    var ExpReg = '^[0-9]{11}$';
    let error = "RUC debe contener 11 digitos."

    if (this.tipodocumento == "1") {
      if (this.cliente.documento.match(ExpReg) != null) {
        console.log("exito");
        this.isdocvalid = true;
      } else {
        this.alert.show(error, 0, 5000)
        this.isdocvalid = false;
        console.log(error);
      }
    } else {
      if (this.cliente.documento != undefined) {
        this.isdocvalid = true;
      } else { this.isdocvalid = false; }
    }
  }

  isDocValid() {
    return this.isdocvalid
  }

  addMetodoPago() {
    this.pagocontarjeta = true;
    this.factura.tarjetachq = this.factura.efectivo;
    this.factura.efectivo = 0;
  }

  closeMetodoPago() {
    this.pagocontarjeta = false;
    if (this.factura.tarjetachq != 0) {
      this.factura.efectivo = this.factura.tarjetachq
    }
  }

  CalcularVuelto() {
    document.getElementById("inp_vuelto").setAttribute("style", "border: 1px solid red;");
    if (this.pagocontarjeta == false && this.factura.recibido > this.factura.efectivo && this.factura.efectivo != 0) {
      this.factura.vuelto = (+(this.factura.recibido - this.factura.efectivo).toFixed(2));
      document.getElementById("inp_vuelto").setAttribute("style", "");
    }
  }

  calcularEfectivo() {
    this.factura.efectivo = parseFloat(this.factura.total.toString()) - parseFloat(this.factura.tarjetachq.toString())
    this.restrictDecimals()
  }

  calcularOtroMetodo() {
    if (this.pagocontarjeta) {
      this.factura.tarjetachq = parseFloat(this.factura.total.toString()) - parseFloat(this.factura.efectivo.toString())
    }
    this.restrictDecimals()

  }
  restrictDecimals() {
    this.factura.efectivo = (+(this.factura.efectivo.toFixed(2)))
    this.factura.tarjetachq = (+(this.factura.tarjetachq.toFixed(2)))
  }


  isCliente() {
    if (this.pagocontarjeta == false) {
      let res = this.cliente.nombre != undefined && this.cliente.tipodocide != undefined && this.cliente.direccion
        && this.factura.total != 0 && this.factura.efectivo != 0 && this.factura.recibido != 0 && this.factura.vuelto != undefined
      return res

    } else {
      return this.cliente.nombre != undefined && this.cliente.tipodocide != undefined && this.cliente.direccion != undefined
        && this.factura.total != 0 && this.factura.tarjeta != undefined && this.factura.tarjetachq != 0 && this.factura.voucher != undefined
    }

  }



  async prepara_data() {
    await this.getPersonal().then(r => {

      this.factura.idcliente = this.cliente.idcliente;
      this.factura.apellidos = this.cliente.nombre;
      this.factura.direccion = this.cliente.direccion;
      this.factura.ruc = this.cliente.documento;
      this.factura.tip_iden = this.cliente.tipodocide;
      this.factura.estado = 'CAN';
      this.factura.clasepago = 'CON'
      console.log("preparando factura");
      console.log(this.factura);
      console.log(this.factura.ruc);
    });


  }

  async getPersonal() {
    await this.data.AsyncGetFromValue(this.data.api.personal, 'idusuario', this.usuario.id).then(r => {
      console.log(r);
      this.personal = r[0];
      console.log("nuevo personal");
      console.log(this.personal);

    });
  }

  async GuardarDetFactu() {
    this.detfactus.forEach(async detfactura => {
      await this.data.AsyncPost(this.data.api.detfactura, detfactura).then(async (r) => {
        if (r.length > 0) {
          console.log("detalles guardados");


        }
      }).catch(async (e) => { console.log(e); this.info.show(e, 0); });

    });

  }

  async show_ticket(idfactura: any) {
    switch (this.tipodocumento) {
      case '0':
        //this.route.navigateByUrl('/printer/boleta/' + idfactura);
        try {
          this.print_boleta.facturaId = idfactura;
          await this.print_boleta.getEmpresa(); // Espera a que termine
          await this.print_boleta.getFactura(); // Espera a que termine
          setTimeout(() => {
            this.print_boleta.generarTicket(); // Ahora sí ejecuta
          }, 1000);
        } catch (error) {
          console.error("Error en el flujo:", error);
        }

        break;
      case '1':
        // this.route.navigateByUrl('/printer/factura/' + idfactura);
        try {
          this.print_factura.facturaId = idfactura;
          await this.print_factura.getEmpresa(); // Espera a que termine
          setTimeout(() => {
            this.print_factura.generarTicket(); // Ahora sí ejecuta
          }, 500);
        } catch (error) {
          console.error("Error en el flujo:", error);
        }
        break;
      case '2':
        // this.route.navigateByUrl('/printer/pedido/' + idfactura);
        try {
          this.print_pedido.facturaId = idfactura;
          await this.print_pedido.getFactura(); // Espera a que termine
          setTimeout(() => {
            this.print_pedido.generarTicket(); // Ahora sí ejecuta
          }, 500);
        } catch (error) {
          console.error("Error en el flujo:", error);
        }
        break;
      default:
        break;
    }
    this.loading.hide();

  }


  async GuardarNumero(idnumero: any, numero: Numero) {
    numero.ultimo = (+numero.ultimo + 1)
    await this.data.AsyncPut(this.data.api.numero, idnumero, numero).then(r => {
      if (r.status != "success") {
        console.log("Ejecutando GuardarNumero");
        console.log(r);
      }
    }).catch(e => console.log(e))
  }

  async GuardarFactura() {
    this.factura.totalfactu = this.factura.total
    this.factura.idsucursal = parseInt(this.data.getSucursalId());
    this.factura.idvende = parseInt(this.data.getPersonalId())
    try {
      switch (this.tipodocumento) {
        case '0':
          const serieboleta = await this.data.AGetSerieBoleta() as Numero
          this.factura.documen = 'BOL'
          this.factura.serie = serieboleta.serie
          //this.factura.numero = (+serieboleta.ultimo + 1)
          // await this.GuardarNumero(serieboleta.idnumero, serieboleta)
          break;
        case '1':
          const seriefactura = await this.data.AGetSerieFactura() as Numero
          this.factura.documen = 'FAC'
          this.factura.serie = seriefactura.serie
          //this.factura.numero = (+seriefactura.ultimo + 1)
          // await this.GuardarNumero(seriefactura.idnumero, seriefactura)
          break;
        case '2':
          const seriepedido = await this.data.AGetSeriePedido() as Numero
          this.factura.documen = 'PED'
          this.factura.serie = seriepedido.serie
          //this.factura.numero = (+seriepedido.ultimo + 1)
          // await this.GuardarNumero(seriepedido.idnumero, seriepedido)
          break;
        default:
          break;
      }
    } catch (error) {
      console.error('Error al obtener serie:', error);
      this.data.notify('No se pudo obtener la serie del documento', 'Error', this.alertType.error, new ALertOption(), () => { this.close() });
    }

    if (this.detfactus.length < 1) {
      this.data.notify("No hay productos en la lista.", 'Error', 0);
    } else {
      let idfactu: any = ''
      await this.data.AsyncPost(this.data.api.factura, this.factura).then(async (r) => {
        if (r.idfactura != null && r.idfactura != undefined) {
          if (r.idfactura != undefined) {
            idfactu = r.idfactura
            /* registrar detalle */
            let item: number = 1;
            for (let det of this.detfactus) {
              det.idfactura = r.idfactura;
              console.log(det.idfactura);
              console.log(det);

              // det.item = item+"";
              await this.data.AsyncPost(this.data.api.detfactura, det).then(x => {
                // this.close();
                // this.show_ticket(r.idfactura);

                // console.log(x);
              }).catch(e => { console.log(e); this.info.show(e, 0) });
              // item++;
            }

          } else {
            this.data.notify("error", 'Error de registro', 0);
          }
        } else {
          console.log(r);
        }
      }).catch(e => { console.log(e); this.info.show(e, 0) }).finally(async () => {

        if (this.factura.documen !== 'PED') {
          const exito = await this.EnviarNubefact(idfactu);
          if (!exito) {
            // this.data.notify('No se pudo enviar a Nubefact', 'Error', this.alertType.error,new ALertOption(),()=>{this.close()});
            this.close()
            return;
          }

          this.close();
          await this.show_ticket(idfactu);
        } else {
          this.close();
          await this.show_ticket(idfactu);
        }

        // Estas funciones se ejecutan inmediatamente

      })
    }

  }

  // EnviarNubefact(faturaid) {

  //   this.data.GetFromId('data_factura', faturaid).subscribe((r) => {
  //     console.log("Enviando a nubefact");
  //     console.log(r);
  //     this.factura.respuesta = JSON.stringify(r);
  //     this.data.Put(this.data.api.factura, faturaid, this.factura).subscribe(r => {
  //       console.log("exito");
  //       this.close();
  //     }), e => {
  //       console.log("Error al actualizar");
  //     }
  //   },
  //     (error) => {
  //       console.log(error);

  //       this.data.notify("Error al enviar a nubefact", "Error", this.data.alertType.error, this.options, () => {
  //         this.close()
  //       })
  //     })
  // }

  EnviarNubefact(facturaid): Promise<boolean> {
    return this.data.GetFromId('data_factura', facturaid).toPromise().then((r) => {
      console.log("Enviando a nubefact");
      console.log(r);
      this.factura.respuesta = JSON.stringify(r);
      return this.data.Put(this.data.api.factura, facturaid, this.factura).toPromise().then(() => {
        console.log("exito");
        return true; // ✅ éxito
      });
    }).catch(error => {
      console.log("Error al enviar a Nubefact:", error);
      return false; // ❌ fallo
    });
  }

  async Save() {
    this.loading.show('Guardando datos');
    const flag_cantidad = this.detfactus.find(det =>
      det.esCantidadInvalida
    );
    if (flag_cantidad) {
      this.data.notify(`La cantidad del item ${flag_cantidad.articulo.nombre} no puede ser mayor al stock.`, "Atencion", this.data.alertType.warning)
      this.loading.hide();
      return flag_cantidad;
    }
    await this.prepara_data().then(async () => {
      let idcliente = this.cliente.idcliente

      if (idcliente != null && idcliente != undefined && idcliente != '') {
        console.log("guardando factura");
        this.GuardarFactura()
      } else {
        this.cliente.direccion = this.factura.direccion;
        await this.data.AsyncPost(this.data.api.cliente, this.cliente).then(async (r) => {
          try {
            console.log(r);
            this.cliente = r;
            this.factura.idcliente = r.idcliente
          } catch (error) { }
        }).then(r => {
          if (this.cliente.idcliente) {
            this.GuardarFactura()
          } else {
            console.log("error con el cliente");

          }
        }).catch(e => { console.log(e) })
      }
    });
  }

  actualizarDireccion(nuevaDireccion: string) {
    console.log("Cambiando direccion");

    this.factura.direccion = nuevaDireccion;
    this.cliente.direccion = nuevaDireccion;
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

    //console.log("Cliente y Factura resultantes: ", this.cliente, this.factura);

  }


}