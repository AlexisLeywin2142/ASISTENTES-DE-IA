import { Component, ElementRef, OnInit, QueryList, ViewChild, ViewChildren } from '@angular/core';
import { AlertComponent } from '../../objects/alert/alert/alert.component';
import { InfoComponent } from '../../objects/info/info/info.component';
import { LoadingComponent } from '../../objects/loading/loading.component';
import { DatePipe } from '@angular/common';
import * as moment from 'moment';
import { AuthService } from 'src/app/Service/auth.service';
import { DataService } from 'src/app/Service/data.service';
import { Cliente } from 'src/app/Models/cliente/cliente';
import { Usuario } from 'src/app/Models/usuario/usuario';
import { GuiaElectronica } from 'src/app/Models/guia-electronica/guia-electronica';
import { FormArray, FormBuilder, FormGroup, Validators } from '@angular/forms';
import { ArticuloDialogComponent } from '../../articulo/articulo-dialog/articulo-dialog.component';
import { Articulo } from 'src/app/Models/articulo/articulo';
import { ClienteEditComponent } from '../../cliente/cliente-edit/cliente-edit.component';
import { ClienteDialogComponent } from '../../cliente/cliente-dialog/cliente-dialog.component';
import { DetalleGuiaElec } from 'src/app/Models/guia-electronica/detalle-guia-elec';
import { forkJoin, of } from 'rxjs';
import { Transportista } from 'src/app/Models/transportista/transportista';
import { ALertOption } from 'src/app/Models/alert/alert-option';
import { Filtro } from 'src/app/Models/filtro/filtro';
import { Numero } from 'src/app/Models/numero/numero';
import { switchMap, tap } from 'rxjs/operators';
import { AddTransportistaComponent } from '../../transportista/add-transportista/add-transportista.component';
import { AddConductorComponent } from '../../conductor/add-conductor/add-conductor.component';
import { Factura } from 'src/app/Models/factura/factura';
import { SearchFacturaComponent } from '../../compras/search-factura/search-factura.component';

@Component({
  selector: 'app-add-guia',
  templateUrl: './add-guia.component.html',
  styleUrls: ['./add-guia.component.css']
})
export class AddGuiaComponent implements OnInit {
  @ViewChild(ArticuloDialogComponent, null) formArticulo: ArticuloDialogComponent;
  @ViewChild(ClienteEditComponent, null) fmclienteedit: ClienteEditComponent;
  @ViewChild(ClienteDialogComponent, null) newcliente: ClienteDialogComponent;
  @ViewChild(AddTransportistaComponent, null) newtransport: AddTransportistaComponent;
  @ViewChild(AddConductorComponent, null) newcond: AddConductorComponent;
  @ViewChild(SearchFacturaComponent, null) public frmsearchfactura: SearchFacturaComponent;
  @ViewChild('btnclose', null) btnclose: ElementRef;
  @ViewChild('artloading', null) artloading: LoadingComponent;
  @ViewChild('artinfo', null) artinfo: InfoComponent;
  @ViewChild(AlertComponent, null) alert: AlertComponent;
  @ViewChild('frmguia', null) frmguia: ElementRef;
  @ViewChildren('icon0, icon1, icon2, icon3') icons: QueryList<ElementRef>;
  public funcion: Function;
  public isShow: boolean = false;
  public isedit: boolean = false;
  public guia: GuiaElectronica = new GuiaElectronica();
  public cliente: Cliente = new Cliente()
  public fechaHoraActual: Date;
  public tipos_opera: any[] = [];
  public motivos: any[] = [];
  public tipodocumentos: any[] = [];
  public sucursales: any[] = [];
  public ubigeos: any[] = [];
  public transportistas: Transportista[] = [];
  public conductores: any[] = [];
  public isSaving: boolean = false;
  idsucursalDestinoAnterior: any = null;
  documento_relacionado: any[] = [];
  submitted = false;
  ultimo: any = 0;
  columns = [];
  columnDefs = [
    { field: 'name', headerName: 'Nombre', resizable: true },
    { field: 'age', headerName: 'Edad', resizable: true },
    { field: 'email', headerName: 'Email', resizable: true },
  ];

  public filtro: Filtro = new Filtro();
  public miFormulario: FormGroup;
  public misItems: FormArray;
  detallesAnteriores: any[] = []
  expandedStates: boolean[] = [false, false, false];
  public usuario: Usuario = new Usuario();
  public alertoption: ALertOption = new ALertOption()
  public serie_guia: Numero = new Numero()
  direccionsucursal: string = ''

  // Variables para el redimensionamiento
  private resizingColumn: HTMLElement | null = null;
  private startX: number = 0;
  private startWidth: number = 0;

  constructor(private data: DataService, private datepipe: DatePipe, private auth: AuthService, private fb: FormBuilder) {
    this.fechaHoraActual = new Date();
    this.usuario = this.auth.getCurrentUser();

    this.data.getSucursalObj().subscribe(
      (res) => {
        this.direccionsucursal = res.direccion || ''
      }
    ), (err) => { this.direccionsucursal = '' }

  }

  ngOnInit() {
  }



  public show(affterfunction: Function = null) {

    this.funcion = affterfunction;
    this.isShow = true;
    this.detallesAnteriores = []

    this.documento_relacionado = []
    console.log("Detalles :", this.detallesAnteriores);

    this.inicializarFormulario()
    this.GetDatos()

    setTimeout(async () => {
      this.frmguia.nativeElement.click();
      this.artloading.show('Cargando datos');
      console.log(this.guia.fecha);
      this.artloading.hide();
      console.log("mostrando series");
    }, 10);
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

  GetTiposOperaciones() {
    this.data.GetSimple(this.data.api.tip_opetbl12).subscribe(r => {
      this.tipos_opera = r;
      console.log("Tipos de operacion:", this.tipos_opera);

    }, (e => { console.log(e) }));
  }

  GetSucursales() {
    this.data.GetSimple(this.data.api.sucursal).subscribe(r => {
      const idSucursalActual = this.data.getSucursalId()// Asegúrate de tener este valor


      this.sucursales = r.filter(sucursal => sucursal.idsucursal != idSucursalActual);
      console.log(this.sucursales);

    }, (e => { console.log(e) }));
  }

  GetGuiaMotivos() {
    this.data.GetSimple(this.data.api.guiamot).subscribe(r => {
      this.motivos = r;
    }, (e => { console.log(e) }));
  }

  GetTipoDocIden() {
    this.data.GetSimple(this.data.api.tipodocumento).subscribe(r => {
      this.tipodocumentos = r;
    }, (e => { console.log(e) }));
  }

  OnUbigeoSearch(event: { term: string, items: any[] }) {
    const term = event.term;

    if (term.length < 2) {
      this.ubigeos = [];
      return;
    }
    const obj = { descrip_ubigeo: event.term };
    this.data.Post('search_ubigeo', obj).subscribe(r => {
      console.log(r);

      this.ubigeos = r.data;
      this.ubigeos = this.ubigeos.map(item => ({
        ...item,
        nombreCompleto: `${item.descrip_ubigeo} - ${item.descrip_prov} - ${item.descrip_dep}`
      }));
    }, (e => {
      console.log(e);
      this.ubigeos = [];
    }));
  }

  GetTransportistas() {
    this.data.GetSimple(this.data.api.transportista).subscribe(r => {
      this.transportistas = r;
    }, (e => { console.log(e) }));
  }

  GetConductores() {
    this.data.GetSimple(this.data.api.conductor).subscribe(r => {
      this.conductores = r;
    }, (e => { console.log(e) }));
  }

  GetDetallesGuia(idguia) {
    let guiafiltro: Filtro = new Filtro()
    guiafiltro.idguiar = idguia;

    this.data.Post('filtrardoc/Detguia', guiafiltro).subscribe(
      (data) => {
        console.log(data);

        if (data.status == "success") {
          console.log("limpiando datos");

          this.misItems.clear();
          this.detallesAnteriores = [];
          console.log("documentos ateriores", this.detallesAnteriores);

          data.data.forEach(det => {
            const item = this.fb.group({
              id_det: [det.id_det],
              precio: [0],
              cantidad: [det.cantidad, Validators.required],
              total: [0],
              idproduct: [det.idproduct.idproduct],
              codigo: [det.idproduct.codigo],
              descuen: [0],
              facturado: [0],
              texto: [det.texto],
              igv: [0],
              pesototal: [0],
              pesouni: [det.idproduct.pesouni || 0],
              unidad: [det.unidad],
              nombre: [det.idproduct.nombre],
              item: [det.item],
              idguiar: [0],
              idfactura: [0],
              esCantidadInvalida: [false]
            });
            this.misItems.push(item);
            this.detallesAnteriores.push(det)
          });
        }
      },
      (error) => {
        console.log(error.error);
      }
    )
  }

  BuscarCliente() {
    const cliente = this.miFormulario.get('idcliente').value;
    this.data.GetFromValue(this.data.api.cliente, 'documento', cliente.documento).subscribe(
      (data) => {
        console.log(data);
        if (data.length < 1) {
          this.data.Consulta('ruc', cliente.documento).then(r => {
            console.log(r);
            if (r.result != 0) {
              if (r.message.razon_social == null) {
                this.data.notify("Usuario no encontrado, ingrese uno manualmente.", "Error", this.data.alertType.error);
                console.log(r.message);

              } else {
                this.miFormulario.get('idcliente').patchValue({
                  nombre: r.message.razon_social,
                  direccion: r.message.domicilio_fiscal,
                  tipodocide: r.message.domicilio_fiscal ? '6' : '1',
                });

              }
            } else {
              this.data.notify("Usuario no encontrado, ingrese uno manualmente.", "Error", this.data.alertType.error);
            }
          })
        } else {
          let rescliente = data[0];
          this.miFormulario.get('idcliente').patchValue({
            idcliente: rescliente.idcliente,
            nombre: rescliente.nombre,
            documento: rescliente.documento,
            direccion: rescliente.direccion,
            tipodocide: rescliente.tipodocide
          });

        }
      },
      (error) => {
        this.data.notify("Ingrese un documento valido", "Atencion", this.data.alertType.info);
        console.log(error.error);
      })
  }

  BuscarSunat(documento, campo: string) {

  }

  BuscarTransportista() {
    const transpor = this.miFormulario.get('idtrans').value;
    this.data.GetFromValue(this.data.api.transportista, 'ruc', transpor.ruc).subscribe(
      (data) => {
        console.log(data);
        if (data.length < 1) {
          this.data.Consulta('ruc', transpor.ruc).then(r => {
            console.log(r);
            if (r.result != 0) {
              if (r.message.razon_social == null) {
                this.data.notify("Usuario no encontrado, ingrese uno manualmente.", "Error", this.data.alertType.error);
                console.log(r.message);

              } else {
                this.miFormulario.get('idtrans').patchValue({
                  direccion: r.message.domicilio_fiscal,
                  tipo_doc: r.message.domicilio_fiscal ? '6' : '1',
                  razonsocial: r.message.razon_social,
                });

              }
            } else {
              this.data.notify("Usuario no encontrado, ingrese uno manualmente.", "Error", this.data.alertType.error);
            }
          })
        } else {
          let restrans = data[0];
          this.miFormulario.get('idtrans').patchValue({
            idtrans: restrans.idtrans,
            ruc: restrans.ruc,
            razonsocial: restrans.razonsocial,
          });

        }
      },
      (error) => {
        this.data.notify("Ingrese un documento valido", "Atencion", this.data.alertType.info);
        console.log(error.error);
      })
  }


  BuscarConductor() {
    const docconductor = this.miFormulario.get('conduct_nr').value
    this.data.GetFromValue(this.data.api.conductor, 'dni', docconductor).subscribe(
      (data) => {
        console.log(data);
        if (data.length < 1) {
          this.data.ConsultaDNI(docconductor).then(r => {
            console.log(r);
            if (r.success) {
              this.miFormulario.get('conduct_td').setValue('1')
              this.miFormulario.get('cond_nombre').setValue(r.nombres)
              this.miFormulario.get('cond_apellido').setValue(r.apellidoPaterno + ' ' + r.apellidoMaterno)
            }
          }).catch(error => console.log(error))
        } else {
          let rescond = data[0];
          this.miFormulario.get('conduct_td').setValue(rescond.tipo_doc)
          this.miFormulario.get('conduct_nr').setValue(rescond.dni)
          this.miFormulario.get('cond_nombre').setValue(rescond.nombre)
          this.miFormulario.get('cond_apellido').setValue(rescond.apellidos)
          this.miFormulario.get('licencia').setValue(rescond.licencia)
          this.miFormulario.get('tra_pla').setValue(rescond.idvehiculo.placa)

        }
      },
      (error) => {
        this.data.notify("Ingrese un documento valido", "Atencion", this.data.alertType.info);
        console.log(error.error);
      })
  }


  GuardarCliente(cliente: Cliente) {
    return this.data.Post(this.data.api.cliente, cliente)
  }

  GuardarTransporte(transportista: Transportista) {
    return this.data.Post(this.data.api.transportista, transportista)
  }


  GetDatos() {
    this.GetTiposOperaciones()
    this.GetGuiaMotivos()
    this.GetTipoDocIden()
    this.GetTransportistas()
    this.GetConductores()
    this.GetSucursales()



    if (this.isedit) {

      this.ParseData()
      this.GetDetallesGuia(this.guia.idguiar)
      this.miFormulario.get('idsucursal_destino').disable();

    }
  }

  inicializarFormulario() {
    this.misItems = this.fb.array([]);
    this.miFormulario = this.fb.group({
      serie: [this.data.getserie_guia(), Validators.required],
      numero: [{ value: '', disabled: true }],
      fecha: [moment(this.fechaHoraActual).format('YYYY-MM-DD'), Validators.required],
      idvende: [parseInt(this.data.getPersonalId())],
      idsucursal: [parseInt(this.data.getSucursalId())],
      idsucursal_destino: [null],
      idtrans: this.fb.group({
        idtransporte: [''],
        razonsocial: [''],
        ruc: [''],
        direccion: [''],
        ciudad: [''],
        provincia: [''],
        codpostal: [''],
        region: [''],
        telefono: [''],
        fax: [''],
        nacion: [''],
        nota: [''],
        tipo_doc: ['1']
      }),
      dirpartida: [''],
      motivo: ['', Validators.required],
      fectras: [moment(this.fechaHoraActual).format('YYYY-MM-DD'), Validators.required],
      fecha_de_entrega_al_transportista: [moment(this.fechaHoraActual).format('YYYY-MM-DD')],
      estado: ['EMI'],
      serfac: [''],
      sernum: [''],
      igv: [''],
      tcambio: [''],
      dirptopar: [this.direccionsucursal],
      dscto2: [''],
      tipodoc: [''],
      documen: [''],
      material: [''],
      costomin: [''],
      moneda: [''],
      pago: [''],
      tra_confve: [''],
      otromotivo: [''],
      tra_pla: [''],
      tra_cer: [''],
      tra_lic: [''],
      zona_field: [''],
      dpto_field: [''],
      provin_field: [''],
      chofer: [''],
      dirllegada: [''],
      choferdni: [''],
      apellidos: [''],
      tipo_ope: [''],
      idsucur2: [''],
      docum: ['GRE'],
      idguiar: [''],
      idcliente: this.fb.group({
        idcliente: [null],
        nombre: ['', Validators.required],
        apellidos: [''],
        nombrecompleto: [''],
        ruc: [''],
        dni: [''],
        documento: ['', Validators.required],
        tipodocumento: [''],
        tipodocide: ['', Validators.required],
        direccion: ['', Validators.required],
        email: [''],
        telefono: [''],
      }),
      zona_p: [''],
      provin_p: [''],
      dpto_p: [''],
      razsoc_d: [''],
      ruc_d: [''],
      razsoc_c: [''],
      ruc_c: [''],
      pedidosap: [''],
      dni_d: [''],
      unidad: [''],
      cond_nombre: [''],
      cond_apellido: [''],
      licencia: [''],
      cod_est_pto_par: [''],
      cod_est_pto_lle: [''],
      enlace_qr: [''],
      enlace_xml: [''],
      enlace_cdr: [''],
      enlace_pdf: [''],
      observa: [''],
      ptopt_ubig: ['', Validators.required],
      ptollg_ubig: ['', Validators.required],
      ubigeopart: [''],
      ubigeolleg: [''],
      respuesta: [''],
      text: [''],
      pesobruto: [''],
      num_bulto: [''],
      tipo_trans: [''],
      conduct_nr: [''],
      conduct_td: [''],
      destinatario_denom: [''],
      destinatario_tipo: [''],
      destinatario_numero: [''],
      items: this.misItems,
    });

    //Habilita el campo "sucursal" de acuerdo al valor de "motivo"
    this.miFormulario.get('motivo').valueChanges.subscribe(valor => {
      const control = this.miFormulario.get('idsucursal_destino');

      if (this.isedit) {
        // Modo edición: campo siempre deshabilitado
        control.disable();
        control.setValue(valor === '04' ? this.idsucursalDestinoAnterior : null);
      } else {
        // Nuevo documento
        if (valor === '04') {
          control.enable();
        } else {
          this.idsucursalDestinoAnterior = control.value;
          control.disable();
          control.setValue(null);
        }
      }
    });

    //Habilita el campo "nota de salida" de acuerdo al valor de "docum"
    this.miFormulario.get('docum').valueChanges.subscribe((tipoDocumento) => {
      const serieOriginal = this.isedit ? this.guia.serie : this.data.getserie_guia(); // Guardar el valor original de la serie
      const esNotaSalida = tipoDocumento === 'NDS';
      this.actualizarValidacionesTransporte(tipoDocumento);

      // Actualizar el campo "serie" y "motivo" según el tipo de documento
      if (esNotaSalida) {
        this.miFormulario.get('motivo').setValue('04'); // Asignar motivo "04" para Nota de Salida

        const idSucursal = this.data.getSucursalId();
        switch (idSucursal) {
          case '1':
            this.miFormulario.get('serie').setValue('ZZ01');
            break;
          case '2':
            this.miFormulario.get('serie').setValue('ZZ02');
            break;
          case '3':
            this.miFormulario.get('serie').setValue('ZZ03');
            break;
          case '4':
            this.miFormulario.get('serie').setValue('ZZ05');
            break;
          case '5':
            this.miFormulario.get('serie').setValue('ZZ08');
            break;
          case '6':
            this.miFormulario.get('serie').setValue('ZZ09');
            break;
          case '7':
            this.miFormulario.get('serie').setValue('ZZ10');
            break;
          case '8':
            this.miFormulario.get('serie').setValue('ZZ20');
            break;
          case '9':
            this.miFormulario.get('serie').setValue('ZZ30');
            break;
          default:
            this.miFormulario.get('serie').setValue('ZZ02');
            break;
        }
      } else {
        // Restaurar el valor original (Guía de remisión)
        this.miFormulario.get('serie').setValue(serieOriginal);
      }
    });
    this.miFormulario.get('tipo_trans').valueChanges.subscribe((tipoTransporte) => {
      const controlFechaEntrega = this.miFormulario.get('fecha_de_entrega_al_transportista');

      if (tipoTransporte === '01') {
        controlFechaEntrega.setValidators([Validators.required]);
        controlFechaEntrega.enable();
      } else {
        controlFechaEntrega.clearValidators();
        controlFechaEntrega.setValue(null);
        controlFechaEntrega.disable(); 
      }
      
      controlFechaEntrega.updateValueAndValidity({ emitEvent: false });
    });
    this.setCodigoUbigeoPartida()
    this.setCodigoUbigeoLlegada()
    this.SetConductor()
    this.SetTransportista()

  }

  actualizarValidacionesTransporte(tipoDocumento: string) {
    const esNotaSalida = tipoDocumento === 'NDS';
    const camposTransporte = ['ptopt_ubig', 'ptollg_ubig'];

    camposTransporte.forEach((campo) => {
      const control = this.miFormulario.get(campo);

      if (esNotaSalida) {
        // Si es Nota de Salida → Eliminar validadores requeridos

        control.clearValidators();
        control.reset(''); // Limpiar el valor
      } else {
        // Si es Guía de Remisión → Reactivar validadores
        control.setValidators(Validators.required);
      }

      // Actualizar el estado de validación sin marcar como "touched"
      control.updateValueAndValidity({ onlySelf: true, emitEvent: false });
    });
  }

  ParseData() {
    this.miFormulario.patchValue({
      serie: this.guia.serie,
      numero: this.guia.numero,
      fecha: this.guia.fecha,
      idvende: this.guia.idvende,
      idsucursal: this.guia.idsucursal.idsucursal,
      idsucursal_destino: this.guia.idsucursal_destino ? this.guia.idsucursal_destino.idsucursal : null,
      idtrans: this.guia.idtrans || new Transportista(),
      dirpartida: this.guia.dirpartida,
      motivo: this.guia.motivo,
      fectras: this.guia.fectras,
      fecha_de_entrega_al_transportista: this.guia.fecha_de_entrega_al_transportista,
      estado: this.guia.estado,
      serfac: this.guia.serfac,
      sernum: this.guia.sernum,
      igv: this.guia.igv,
      tcambio: this.guia.tcambio,
      dirptopar: this.guia.dirptopar,
      dscto2: this.guia.dscto2,
      tipodoc: this.guia.tipodoc,
      documen: this.guia.documen,
      material: this.guia.material,
      costomin: this.guia.costomin,
      moneda: this.guia.moneda,
      pago: this.guia.pago,
      tra_confve: this.guia.tra_confve,
      otromotivo: this.guia.otromotivo,
      tra_pla: this.guia.tra_pla,
      tra_cer: this.guia.tra_cer,
      tra_lic: this.guia.tra_lic,
      zona_field: this.guia.zona_field,
      dpto_field: this.guia.dpto_field,
      provin_field: this.guia.provin_field,
      chofer: this.guia.chofer,
      dirllegada: this.guia.dirllegada,
      choferdni: this.guia.choferdni,
      apellidos: this.guia.apellidos,
      tipo_ope: this.guia.tipo_ope,
      idsucur2: this.guia.idsucur2,
      docum: this.guia.docum,
      idguiar: this.guia.idguiar,
      idcliente: this.guia.idcliente,
      zona_p: this.guia.zona_p,
      provin_p: this.guia.provin_p,
      dpto_p: this.guia.dpto_p,
      razsoc_d: this.guia.razsoc_d,
      ruc_d: this.guia.ruc_d,
      razsoc_c: this.guia.razsoc_c,
      ruc_c: this.guia.ruc_c,
      pedidosap: this.guia.pedidosap,
      dni_d: this.guia.dni_d,
      unidad: this.guia.unidad,
      cond_nombre: this.guia.cond_nombre,
      cond_apellido: this.guia.cond_apellido,
      licencia: this.guia.licencia,
      cod_est_pto_par: this.guia.cod_est_pto_par,
      cod_est_pto_lle: this.guia.cod_est_pto_lle,
      enlace_qr: this.guia.enlace_qr,
      enlace_xml: this.guia.enlace_xml,
      enlace_cdr: this.guia.enlace_cdr,
      enlace_pdf: this.guia.enlace_pdf,
      observa: this.guia.observa,
      ptopt_ubig: this.guia.ptopt_ubig,
      ptollg_ubig: this.guia.ptollg_ubig,
      ubigeopart: this.guia.ubigeopart,
      ubigeolleg: this.guia.ubigeolleg,
      respuesta: this.guia.respuesta,
      text: this.guia.text,
      pesobruto: this.guia.pesobruto,
      num_bulto: this.guia.num_bulto,
      tipo_trans: this.guia.tipo_trans,
      conduct_nr: this.guia.conduct_nr,
      conduct_td: this.guia.conduct_td,
      destinatario_denom: this.guia.destinatario_denom,
      destinatario_tipo: this.guia.destinatario_tipo,
      destinatario_numero: this.guia.destinatario_numero,
    })
    if (this.guia.idcliente) {
      this.miFormulario.get('idcliente').patchValue({
        idcliente: this.guia.idcliente.idcliente || null,
        nombre: this.guia.idcliente.nombre || '',
        documento: this.guia.idcliente.documento || this.guia.idcliente.ruc || this.guia.idcliente.dni || '',
        direccion: this.guia.idcliente.direccion || '-',
        tipodocide: this.guia.idcliente.tipodocide || this.guia.idcliente.tipodocumento || '1' 
      });
    }
    this.idsucursalDestinoAnterior = this.guia.idsucursal_destino ? this.guia.idsucursal_destino.idsucursal : null
    this.miFormulario.get('idsucursal_destino').setValue(this.idsucursalDestinoAnterior);
    if (this.guia.docsrelaci && this.guia.docsrelaci.length > 0) {
      this.documento_relacionado = this.guia.docsrelaci
      // this.guia.docsrelaci.forEach(doc => {
      //   const docrelaci = {
      //     serie: doc.serie || '',
      //     numero: doc.numero || '',
      //     tipo: tipo || '',
      //   }
      //   this.documento_relacionado.push(docrelaci);
      // });
    }
    console.log("Guia obtenida", this.miFormulario.value);

  }

  setCodigoUbigeoPartida() {
    const ubigeopart = this.miFormulario.get('ubigeopart');
    if (ubigeopart) {
      ubigeopart.valueChanges.subscribe((id_ubi) => {
        const ubigeo_selec = this.ubigeos.find(p => p.id_ubi === id_ubi);
        if (ubigeo_selec) {
          const ptopt_ubig = this.miFormulario.get('ptopt_ubig');
          if (ptopt_ubig) {
            ptopt_ubig.setValue(ubigeo_selec.id_ubi);
          }
        }
      });
    }
  }

  setCodigoUbigeoLlegada() {
    const ubigeopart = this.miFormulario.get('ubigeolleg');
    if (ubigeopart) {
      ubigeopart.valueChanges.subscribe((id_ubi) => {
        const ubigeo_selec = this.ubigeos.find(p => p.id_ubi === id_ubi);
        if (ubigeo_selec) {
          const ptollg_ubig = this.miFormulario.get('ptollg_ubig');
          if (ptollg_ubig) {
            ptollg_ubig.setValue(ubigeo_selec.id_ubi);
          }
        }
      });
    }
  }

  SetTransportista() {
    const transportista = this.miFormulario.get('idtrans').get('razonsocial');
    if (transportista) {
      transportista.valueChanges.subscribe((razonsocial) => {
        const objtransporte = this.transportistas.find(t => t.razonsocial === razonsocial);
        console.log("Transportista encontrado", objtransporte);
        if (objtransporte) {
          this.miFormulario.get('idtrans').patchValue(objtransporte, { emitEvent: false })
        }
      });
    }

  }

  SetConductor() {
    const nombreconductor = this.miFormulario.get('cond_nombre');
    if (nombreconductor) {
      nombreconductor.valueChanges.subscribe((cond_nombre) => {
        const objconductor = this.conductores.find(p => p.nombre === cond_nombre);
        console.log("Conductor encontrado", objconductor);

        if (objconductor) {
          this.miFormulario.get('conduct_td').setValue(objconductor.tipo_doc)
          this.miFormulario.get('conduct_nr').setValue(objconductor.dni)
          this.miFormulario.get('cond_apellido').setValue(objconductor.apellidos)
          this.miFormulario.get('licencia').setValue(objconductor.licencia)
          this.miFormulario.get('tra_pla').setValue(objconductor.idvehiculo.placa)
        }
      });
    }
  }

  Addcliente() {

    // document.getElementById('frmfactura').style.overflow = 'auto';
    // document.body.style.overflow = 'auto';

    this.fmclienteedit.cliente = new Cliente();
    this.fmclienteedit.iseditable = false;
    this.fmclienteedit.clientedirecciones = [];
    this.fmclienteedit.show(() => {
      // document.getElementById('frmfactura').style.overflow = 'auto';
      // document.body.style.overflow = 'auto';
      this.miFormulario.get('idcliente').patchValue({
        idcliente: this.fmclienteedit.cliente.idcliente,
        nombre: this.fmclienteedit.cliente.nombre,
        documento: this.fmclienteedit.cliente.documento,
        direccion: this.fmclienteedit.cliente.direccion,
        tipodocide: this.fmclienteedit.cliente.tipodocide
      });
      console.log("Nuevo cliente obtenido", this.miFormulario.get('idcliente').value);

    });
  }

  showaddcliente() {

    // document.getElementById('frmfactura').style.overflow = 'auto';
    // document.body.style.overflow = 'auto';
    this.newcliente.cliente = new Cliente()
    this.newcliente.show(() => {
      // document.getElementById('frmfactura').style.overflow = 'auto';
      // document.body.style.overflow = '';
      console.log("exito");
      this.miFormulario.get('idcliente').patchValue({
        idcliente: this.newcliente.cliente.idcliente,
        nombre: this.newcliente.cliente.nombre,
        documento: this.newcliente.cliente.documento,
        direccion: this.newcliente.cliente.direccion,
        tipodocide: this.newcliente.cliente.tipodocide
      });
      console.log("Nuevo cliente obtenido", this.miFormulario.get('idcliente').value);

    })
  }

  showaddtransportista() {

    // document.getElementById('frmfactura').style.overflow = 'auto';
    // document.body.style.overflow = 'auto';
    this.newtransport.transporte = new Transportista()
    this.newtransport.show(() => {
      // document.getElementById('frmfactura').style.overflow = 'auto';
      // document.body.style.overflow = '';
      console.log("exito");
      this.GetTransportistas()
      this.miFormulario.get('idtrans').patchValue(this.newtransport.transporte);
      console.log("Nuevo cliente obtenido", this.miFormulario.get('idcliente').value);

    })
  }

  showaddconductor() {

    // document.getElementById('frmfactura').style.overflow = 'auto';
    // document.body.style.overflow = 'auto';
    this.newcond.conductor = new Cliente()
    this.newcond.show(() => {
      // document.getElementById('frmfactura').style.overflow = 'auto';
      // document.body.style.overflow = '';
      console.log("exito", this.newcond.conductor);

      this.GetConductores()
      this.miFormulario.get('conduct_td').setValue(this.newcond.conductor.tipo_doc)
      this.miFormulario.get('conduct_nr').setValue(this.newcond.conductor.dni)
      this.miFormulario.get('cond_nombre').setValue(this.newcond.conductor.nombre)
      this.miFormulario.get('cond_apellido').setValue(this.newcond.conductor.apellidos)
      this.miFormulario.get('licencia').setValue(this.newcond.conductor.licencia)
      this.miFormulario.get('tra_pla').setValue(this.newcond.conductor.idvehiculo.placa)
      console.log("Nuevo cliente obtenido", this.miFormulario.get('idcliente').value);

    })
  }


  AddDetGuia() {
    document.getElementById('frmguia').style.overflow = 'hidden';
    document.body.style.overflow = 'hidden';
    this.formArticulo.articulo = new Articulo()

    this.formArticulo.show();
    this.formArticulo.onArticuloSeleccionado = (data) => {
      this.agregarItemSeleccionado(data);
    };
    document.getElementById('frmguia').style.overflow = 'auto';
    document.body.style.overflow = '';

  }

  agregarItemSeleccionado(data: { articulo: Articulo, precio: any }) {
    const articulo = data.articulo;
    const precio = data.precio
    if (articulo.idproduct != undefined && precio.preventa != undefined) {

      const item = this.fb.group({
        id_det: [''],
        precio: [0],
        cantidad: [precio.cantidad],
        total: [0],
        idproduct: [articulo.idproduct],
        codigo: [articulo.codigo],
        descuen: [0],
        facturado: [0],
        texto: [''],
        igv: [0],
        pesototal: [0],
        pesouni: [articulo.pesouni || 0],
        unidad: [articulo.unidad.unidad],
        nombre: [articulo.nombre],
        item: [this.misItems.length + 1],
        idguiar: [0],
        idfactura: [0],
        esCantidadInvalida: [false]
      });
      console.log("mostrando item: ", item);

      this.misItems.push(item);
      //this.CalcularSumas();
      item.valueChanges.subscribe(() => {
        this.calcularPesoTotal();
        this.verificarStockEnGrupo(item, articulo);
      });
      this.calcularPesoTotal();
    } else {
      console.log("articlo no sleccionado");
    }
  }

  ConcatUbigeo(item: any): string {
    return `${item.descrip_ubigeo} - ${item.descrip_prov} - ${item.descrip_dep}`
  }

  get items(): FormArray {
    return this.misItems as FormArray;
  }


  GuardarGuia(guia: GuiaElectronica) {
    //this.artloading.show("Guardando Datos")
    this.data.Post(this.data.api.guiarem, guia).subscribe(res => {
      console.log(res);
      const idguia = res.idguiar
      const detallesObservables = this.misItems.controls.map((item: FormGroup) => {
        const det_guia = { ...item.value } as DetalleGuiaElec;
        // Retornar el observable de guardar detalle
        return this.GuardarDetalleGuia(det_guia, idguia);
      });
      const docsRelaciObservables = this.documento_relacionado.map((item: any) => {
        // Retornar el observable de guardar detalle
        return this.GuardarDocrelaci(item, idguia);
      });

      const todosObservables = [...detallesObservables, ...docsRelaciObservables];
      forkJoin(todosObservables).subscribe(
        (resDetalles) => {
          this.isSaving = false;
          console.log('Todos los detalles guardados correctamente', resDetalles);
          //this.GuardarNubefact(idguia);
          this.data.notify("Guardado correctamente", "Exito", this.data.alertType.success, this.alertoption, () => { this.artloading.hide(); this.close() });

        },
        (error) => {
          this.isSaving = false;
          console.log('Error al guardar los detalles', error);
          this.artloading.hide()
          this.data.notify("Error al enviar los datos, verifique los campos del formulario", "Error", this.data.alertType.warning)
        }
      );
    }, (error) => {
      this.isSaving = false;
      this.artloading.hide()
      this.data.notify("Error al guardar:" + error.error, "Error", this.data.alertType.warning)
    })
  }

  GuardarDetalleGuia(detalleguia: DetalleGuiaElec, idguia: number) {
    detalleguia.idguiar = idguia
    return this.data.Post(this.data.api.detguia, detalleguia)
  }

  ActualizarDetalleGuia(detalleguia: DetalleGuiaElec, idguia: string) {
    detalleguia.idguiar = idguia
    console.log("Actualizando Detalle de Guia", detalleguia);

    return this.data.Put(this.data.api.detguia, detalleguia.id_det.toString(), detalleguia)
  }

  GuardarDocrelaci(docrelaci: any, idguia: number) {
    docrelaci.idguiar = idguia
    return this.data.Post('docguiarelaci', docrelaci)
  }

  GuardarNubefact(guiaid: string) {
    this.data.GetFromId('data_guia', guiaid).subscribe(r => {
      console.log("enviado a nubefact");
      this.artloading.hide()
      this.close()
    }, (error) => {
      console.log(error);
      this.artloading.hide()
      this.data.notify("Error", "Error al enviar a nubefact", this.data.alertType.error, this.alertoption, () => { this.close() })
    })
  };


  PreparaData() {
    const formValue = this.miFormulario.value;

    if (formValue.tipo_trans !== '01') {
      formValue.fecha_de_entrega_al_transportista = null;
    } else if (formValue.fecha_de_entrega_al_transportista === "") {
      formValue.fecha_de_entrega_al_transportista = null;
    }

    // Verificar si el cliente tiene un id asignado
    const clienteGuardado$ = formValue.idcliente.idcliente

      ? of(formValue.idcliente) // Si ya tiene id, simplemente continuar con el flujo
      : this.GuardarCliente(formValue.idcliente as Cliente);

    // Verificar si el transportista tiene un id asignado
    const transportistaGuardado$ = formValue.idtrans.idtransporte != "" || formValue.docum == "NDS"
      ? of(formValue.idtrans) // Si ya tiene id, simplemente continuar con el flujo
      : this.GuardarTransporte(formValue.idtrans as Transportista);

    // Comenzar el flujo combinando las operaciones de guardar cliente y transportista
    return clienteGuardado$.pipe(
      switchMap((clienteGuardado: any) => {
        // Actualizar el id del cliente en el formulario
        formValue.idcliente.idcliente = clienteGuardado.idcliente;

        return transportistaGuardado$.pipe(
          switchMap((transportistaGuardado: any) => {
            // Actualizar el id del transportista en el formulario
            formValue.idtrans.idtransporte = transportistaGuardado.idtransporte;

            // Obtener el último número de serie
            return this.data.getSerieGuia(formValue.docum, formValue.serie);
          }),
          tap((ultimonumero: Numero) => {
            // Crear la guía electrónica con los datos actualizados
            this.serie_guia = ultimonumero;
            this.guia = {
              ...formValue,
              idcliente: formValue.idcliente.idcliente,
              idtrans: formValue.idtrans.idtransporte,
              // numero: this.isedit ? this.guia.numero : +ultimonumero.ultimo + 1
            } as GuiaElectronica;

            console.log("Preparando Guia", this.guia);
            console.log(this.misItems.value);
          })
        );
      })
    );
  }

  getValidationClass(controlName: string): string {
    const control = this.miFormulario.get(controlName);
    if (control && control.touched) {
      return control.valid ? 'is-valid' : 'is-invalid';
    }
    return '';
  }

  MostrarData() {
    if (this.miFormulario.valid) {
      this.PreparaData().subscribe(() => {
        if (this.miFormulario.valid && this.misItems.length > 0) {
          console.log("Documento valido");
          console.log(this.guia);
          console.log(this.misItems.value);
        } else {
          this.data.notify("Faltan datos", "Atencion", this.data.alertType.info);
          this.miFormulario.markAllAsTouched();
        }
      });
    } else {
      this.data.notify("Faltan datos", "Atencion", this.data.alertType.info);
      this.miFormulario.markAllAsTouched();
    }

  }

  validarStockAntesDeEnviar(): FormGroup | null {
    // 1. Busca el primer FormGroup con esCantidadInvalida = true
    const invalidGroup = (this.misItems.controls as FormGroup[])
      .find(grp => grp.get('esCantidadInvalida')!.value === true);

    // 2. Si existe y el formulario NO está en modo edición, notificamos
    if (invalidGroup && !this.isedit) {
      const nombre = invalidGroup.get('nombre')!.value;
      this.data.notify(
        `La cantidad del item ${nombre} no puede ser mayor al stock.`,
        'Atención',
        this.data.alertType.warning
      );
      this.artloading.hide();
      return invalidGroup;
    }

    // 3. Si no hay error o estamos en edición, devolvemos null
    return null;
  }

  GuardarNumero(idnumero: any, numero: Numero) {
    numero.ultimo = (+numero.ultimo + 1)
    this.data.Put(this.data.api.numero, idnumero, numero).subscribe(r => {
      console.log("Respuesta de update al numero", r);

      if (r.status != "success") {
        console.log(r);
      }
    }), (e => console.log(e))
  }

  Guardar() {
    this.isSaving = true;
    this.artloading.show("Guardando Datos")
    console.log(this.miFormulario.value);
    if (this.miFormulario.invalid) {
      this.isSaving = false;
      this.artloading.hide()
      this.data.notify(this.obtenerMensajeErrores(), "Atención", this.data.alertType.info);
      this.miFormulario.markAllAsTouched();
      return
    }

    if (this.miFormulario.get('motivo').value == '04' && !(this.miFormulario.get('idsucursal_destino').value)) {
      this.isSaving = false;
      this.artloading.hide()
      this.data.notify("Si el motivo es transferencia entre almacenes, seleccionar sucursal destino.", "Atencion", this.data.alertType.warning)
      return
    }

    if (this.miFormulario.get('docum').value == 'NDS' && this.miFormulario.get('motivo').value != '04') {
      this.isSaving = false;
      this.artloading.hide()
      this.data.notify("Si el documento es Nota de Salida, solo se pueden realizar traslados entre almacenes.", "Atencion", this.data.alertType.warning)
      return
    }

    if (this.miFormulario.get('docum').value == 'GRE' && this.miFormulario.get('motivo').value == '01' && this.documento_relacionado.length <= 0) {
      this.isSaving = false;
      this.artloading.hide()
      this.data.notify("Si el motivo de la guia es ventas, se necesita un documento relacionado.", "Atencion", this.data.alertType.warning)
      return
    }
    const errorItem = this.validarStockAntesDeEnviar();
    if (errorItem) {
      this.isSaving = false;
      // Hay un ítem inválido y ya notificó, cortamos aquí
      return;
    }

    if (this.isedit) {
      console.log("Actualizando");

      this.PreparaData().subscribe(() => {
        console.log(this.miFormulario.valid);
        if (this.miFormulario.valid && this.misItems.length > 0) {

          console.log("Documento valido");
          this.ActualizarGuia(this.guia);
          this.artloading.hide()
          //this.GuardarNumero(this.serie_guia.idnumero, this.serie_guia);
        } else {
          this.isSaving = false;
          this.artloading.hide()
          this.data.notify(this.obtenerMensajeErrores(), "Atención", this.data.alertType.info);          
          this.miFormulario.markAllAsTouched();
        }
      });
    } else {
      console.log("Guardando");
      this.PreparaData().subscribe(() => {
        if (this.miFormulario.valid && this.misItems.length > 0) {
          console.log("Documento valido");
          console.log("Documento", this.guia);
          this.GuardarGuia(this.guia);
          // this.GuardarNumero(this.serie_guia.idnumero, this.serie_guia);
          this.artloading.hide()
        } else {
          this.isSaving = false;
          this.artloading.hide()
          this.data.notify(this.obtenerMensajeErrores(), "Atención", this.data.alertType.info);          
          this.miFormulario.markAllAsTouched();
        }
      }, error => {
        this.isSaving = false;
        this.artloading.hide()
        this.data.notify("Error al preparar los datos: " + error.error, "Error", this.data.alertType.error, this.alertoption)
      });
    }
  }
  ActualizarGuia(guia: GuiaElectronica) {
    this.artloading.show("Actualizando Datos")
    const idguia = this.guia.idguiar
    console.log(idguia);

    this.data.Put(this.data.api.guiarem, idguia.toString(), guia).pipe(
      switchMap((res: any) => {
        if (!res || res.message === 'error') {
          throw new Error('Error en la respuesta del servidor');
        }

        // Paso 1: comparar detalles actuales vs anteriores
        const actuales = this.misItems.controls.map(c => ({ ...c.value })) as DetalleGuiaElec[];
        const anteriores = this.detallesAnteriores;

        const nuevos = actuales.filter(d => !d.id_det);
        const existentes = actuales.filter(d => d.id_det);
        const eliminados = anteriores.filter(a => !actuales.some(c => c.id_det === a.id_det));

        // Paso 2: preparar las llamadas
        const callsNew = nuevos.map((det: DetalleGuiaElec) => {
          det.idguiar = idguia;
          return this.GuardarDetalleGuia(det, idguia);
        });

        const callsUpdate = existentes.map((det: DetalleGuiaElec) =>
          this.ActualizarDetalleGuia(det, idguia.toString())
        );

        const callsDelete = eliminados.map(det =>
          this.data.Delete(this.data.api.detguia, det.id_det)
        );

        const allCalls = [...callsNew, ...callsUpdate, ...callsDelete];

        return allCalls.length ? forkJoin(allCalls) : of([]);
      })
    ).subscribe({
      next: (resDetalles) => {
        this.isSaving = false;
        console.log('Detalles procesados correctamente', resDetalles);
        this.data.notify("Guardado correctamente", "Éxito", this.data.alertType.success, this.alertoption, () => {
          this.artloading.hide();
          this.close();
        });
      },
      error: (error) => {
        this.isSaving = false;
        console.error('Error al guardar', error);
        this.artloading.hide();
        this.data.notify("Error al guardar los datos: " + error.message, "Error", this.data.alertType.warning);
      }
    });
  }


  close() {

    this.btnclose.nativeElement.click();
    setTimeout(() => {
      this.isShow = false;
    }, 500);
    setTimeout(() => { if (this.funcion != null) { this.funcion(); } }, 10);
  }

  showfacturasmdl() {
    //this.filtro.estado = 'EMI'
    //this.filtro.moneda = this.ingreso.moneda
    const csFiltro = this.filtro
    csFiltro.idsucursal = this.data.getSucursalId()
    this.frmsearchfactura.filtro = csFiltro
    document.getElementById('frmguia').style.overflow = 'hidden';
    document.body.style.overflow = 'hidden';

    this.frmsearchfactura.factura = new Factura()
    this.frmsearchfactura.facturas = []
    console.log(this.frmsearchfactura.facturas);

    this.frmsearchfactura.show(() => {
      document.getElementById('frmguia').style.overflow = 'auto';
      document.body.style.overflow = '';
      if (this.frmsearchfactura.factura.idfactura) {
        const doc = this.frmsearchfactura.factura as any
        console.log("Doc obtenido:", doc);
        let tipodoc = '01'
        if (doc.documen == "BOL") {
          tipodoc = '03'
        }
        this.miFormulario.patchValue({
          fecha: doc.fecha ? moment(doc.fecha).format('YYYY-MM-DD') : moment(this.fechaHoraActual).format('YYYY-MM-DD'),
          idvende: doc.idvende ? doc.idvende.idpersonal.toString() : parseInt(this.data.getPersonalId()),
          igv: doc.igv || '',
          tcambio: doc.tcambio || '',
          moneda: doc.moneda || '',
          tipo_ope: doc.tipo_ope || '',
        });
        const docrelaci = {
          serie: doc.serie || '',
          numero: doc.numero || '',
          tipo: tipodoc || '',
        }
        this.documento_relacionado.push(docrelaci);

        // Luego haces patchValue **solo** al `idcliente` porque es un FormGroup anidado:
        if (doc.idcliente) {
          this.miFormulario.get('idcliente').patchValue({
            idcliente: doc.idcliente.idcliente || null,
            nombre: doc.idcliente.nombre || '',
            apellidos: doc.apellidos || '',
            nombrecompleto: doc.idcliente.nombre || '',
            ruc: doc.idcliente.ruc || '',
            dni: doc.idcliente.documento || '',
            documento: doc.idcliente.documento || '',
            tipodocumento: doc.tip_iden || '',
            tipodocide: doc.idcliente.tipodocide || '',
            direccion: doc.idcliente.direccion || '',
            email: doc.idcliente.email || '',
            telefono: doc.idcliente.telefono || '',
          });
        }

        this.data.GetFromValue(this.data.api.detfactura, 'idfactura', doc.idfactura).subscribe(
          (data) => {
            console.log(data);
            data.forEach(element => {
              const articulo = element.idproduct;
              const item = this.fb.group({
                id_det: [''],
                precio: [0],
                cantidad: [element.cantidad],
                total: [0],
                idproduct: [articulo.idproduct],
                codigo: [articulo.codigo],
                descuen: [0],
                facturado: [0],
                texto: [''],
                igv: [0],
                pesototal: [],
                pesouni: [articulo.pesouni || 0],
                unidad: [element.unidad],
                nombre: [articulo.nombre],
                item: [this.misItems.length + 1],
                idguiar: [0],
                idfactura: [0],
                esCantidadInvalida: [false]
              });
              this.misItems.push(item);
              item.valueChanges.subscribe(() => this.calcularPesoTotal());
              this.calcularPesoTotal();
            });
          },
          (error) => {
            console.log(error.error);
            this.data.notify("Error al cargar los detalles de la factura", "Atencion", this.data.alertType.info);

          }
        )

      }
    })

  }

  calcularPesoTotal(): void {
    let total = 0;
    const items = this.miFormulario.get('items') as FormArray;
    console.log("Items obtenidos: ", items);

    items.controls.forEach(control => {
      const cantidad = +control.get('cantidad').value || 0;
      const pesoUnitario = +control.get('pesouni').value || 0;
      total += cantidad * pesoUnitario;
    });


    this.miFormulario.get('pesobruto').setValue(total.toFixed(2)); // por ejemplo: 12.50 kg
  }

  verificarStockEnGrupo(item: FormGroup, articulo: any) {
    // Obtiene la cantidad del FormGroup
    const controlCantidad = item.get('cantidad');
    const cantidad = controlCantidad
      ? Number(controlCantidad.value)
      : 0;

    console.log(
      'Verificando stock para el producto:',
      articulo.idproduct,
      '(', articulo.nombre, ') con cantidad:', cantidad
    );

    // Utiliza el objeto articulo para obtener el saldo
    const saldo = this.GetSaldo(articulo);
    console.log("Saldo obtenido: ", saldo);

    // Actualiza el flag en el FormGroup
    item.patchValue(
      { esCantidadInvalida: cantidad > saldo },
      { emitEvent: false }
    );
  }

  GetSaldo(producto: any) {

    console.log("Info producto de item:", producto);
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

  eliminarItem(index: number): void {
    this.misItems.removeAt(index);
    this.calcularPesoTotal()
  }

  deletedocrelaci(index: number) {
    if (!this.isedit) {
      this.documento_relacionado.splice(index);
    } else {
      const doc_rela = this.documento_relacionado[index]
      if (doc_rela.id) {
        this.data.notify("Desea eliminar este documento de la lista?", "Atencion", this.data.alertType.question, new ALertOption(true), () => {
          this.borrarDocRelaci(doc_rela.id).subscribe(
            (r) => {
              this.documento_relacionado.splice(index);
              this.data.notify("Eliminado exitosamente", "Exito", this.data.alertType.success)
            },
            (e) => { this.data.notify("Error al eliminar", "Error", this.data.alertType.error) }
          )
        })
      } else {
        this.documento_relacionado.splice(index);
      }
    }
  }

  borrarDocRelaci(doc_id: string) {
    return this.data.Delete('docguiarelaci', doc_id)
  }
  obtenerMensajeErrores(): string {
    const nombresAmigables: any = {
      serie: 'Serie',
      fecha: 'Fecha',
      motivo: 'Motivo',
      fectras: 'Fecha traslado',
      fecha_de_entrega_al_transportista: 'Entrega Transp.',
      ptopt_ubig: 'Ubigeo de Partida',
      ptollg_ubig: 'Ubigeo de Llegada',
      idcliente: 'Cliente Proveedor (Datos incompletos)',
      idtrans: 'Transportista (Datos incompletos)'
    };

    let invalidos = [];
    const controls = this.miFormulario.controls;
    
    for (const name in controls) {
      if (controls[name].invalid) {
        // Agrega el nombre amigable o el nombre del control por defecto
        invalidos.push(nombresAmigables[name] || name);
      }
    }

    if (invalidos.length > 0) {
      return "Faltan datos en los siguientes campos: " + invalidos.join(', ');
    }
    return "Faltan datos requeridos en el formulario.";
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
