import { Component, ElementRef, OnInit, QueryList, ViewChild, ViewChildren } from '@angular/core';
import { forkJoin, Observable, of, throwError } from 'rxjs';
import { concatMap, catchError } from 'rxjs/operators';
import * as moment from 'moment';
import { ALertOption } from 'src/app/Models/alert/alert-option';
import { Moneda } from 'src/app/Models/moneda/moneda';
import { TipoDocumento } from 'src/app/Models/tipodocumento/tipo-documento';
import { Usuario } from 'src/app/Models/usuario/usuario';
import { AlertComponent } from '../../objects/alert/alert/alert.component';
import { LoadingComponent } from '../../objects/loading/loading.component';
import { InfoComponent } from '../../objects/info/info/info.component';
import { DatePipe } from '@angular/common';
import { AuthService } from 'src/app/Service/auth.service';
import { DataService } from 'src/app/Service/data.service';
import { Ingreso } from 'src/app/Models/ingreso/ingreso';
import { Cliente } from 'src/app/Models/cliente/cliente';
import { DetCajaIngreso } from 'src/app/Models/ingreso/detcajaing/det-caja-ingreso';
import { Filtro } from 'src/app/Models/filtro/filtro';
import { SearchFacturaComponent } from '../../compras/search-factura/search-factura.component';
import { ClienteDialogComponent } from '../../cliente/cliente-dialog/cliente-dialog.component';
import { ClienteEditComponent } from '../../cliente/cliente-edit/cliente-edit.component';
import { Factura } from 'src/app/Models/factura/factura';

@Component({
  selector: 'app-add-ingreso',
  templateUrl: './add-ingreso.component.html',
  styleUrls: ['./add-ingreso.component.css']
})
export class AddIngresoComponent implements OnInit {
  @ViewChild('newingreso', null) btnshow: ElementRef;
  @ViewChild('btnclose', null) btnclose: ElementRef;
  @ViewChild('loading', null) loading: LoadingComponent;
  @ViewChild('artinfo', null) artinfo: InfoComponent;
  @ViewChild(AlertComponent, null) alert: AlertComponent;
  @ViewChild(SearchFacturaComponent, null) public frmsearchfactura: SearchFacturaComponent;
  @ViewChild(ClienteDialogComponent, null) newcliente: ClienteDialogComponent;
  @ViewChild(ClienteEditComponent, null) public fmclienteedit: ClienteEditComponent;
  @ViewChildren('icon0, icon1, icon2, icon3') icons: QueryList<ElementRef>;
  public funcion: Function;
  public isShow: boolean = false;
  public isedit: boolean = false;
  public fechaHoraActual: Date;
  public formapagos: any[] = [];
  public bancos: any[] = [];
  public medios_pago = [];
  public monedas: Moneda[] = [];
  public list_detIng: DetCajaIngreso[] = [];
  detallesOriginales: DetCajaIngreso[] = [];
  public ingreso: Ingreso = new Ingreso();
  public cliente: Cliente = new Cliente();
  public filtro: Filtro = new Filtro();
  public options: ALertOption = new ALertOption();
  expandedStates: boolean[] = [false, false, false];
  public usuario: Usuario = new Usuario();
  public tipodocumentos: TipoDocumento[] = [];

  private resizingColumn: HTMLElement | null = null;
  private startX: number = 0;
  private startWidth: number = 0;

  constructor(private data: DataService, private datepipe: DatePipe, private auth: AuthService) {
    this.fechaHoraActual = new Date();
    this.usuario = this.auth.getCurrentUser();

  }

  ngOnInit() {
  }


  public show(affterfunction: Function = null) {

    this.funcion = affterfunction;
    this.isShow = true;
    this.ingreso.estado = "EMI"
    this.ingreso.idsucursal = parseInt(this.data.getSucursalId());
    this.ingreso.tcambio = 1
    this.ingreso.moneda = 'PEN'
    this.ingreso.fecha = moment(new Date()).format('YYYY-MM-DD')
    this.ingreso.hora = moment(new Date()).format('HH:mm')
    this.detallesOriginales = []
    setTimeout(async () => {
      this.btnshow.nativeElement.click();
      this.loading.show('Cargando datos');
      //this.PrepararData();
      this.GetMonedas()
      this.getTipoDocumento()
      this.getTipoOpe()
      this.getBancos()
      this.getFormasPago()
      if (this.isedit) {
        this.GetDetalles()
      }
      this.loading.hide();
      console.log("mostrando series");
    }, 10);
  }

  GetMonedas() {
    this.data.GetSimple(this.data.api.moneda).subscribe(r => {
      this.monedas = r;
    })

  }

  getFormasPago() {
    this.data.GetSimple(this.data.api.mediopago).subscribe(r => {
      this.formapagos = r;
    })
  }

  getBancos() {
    this.data.GetSimple(this.data.api.bancos).subscribe(r => this.bancos = r)
  }


  getTipoDocumento() {

    this.data.GetSimple(this.data.api.tipodocumento).subscribe(r => {
      try {
        this.tipodocumentos = r;
      } catch (ex) { console.log(ex); }
    });
  }

  getTipoOpe() {
    this.data.GetSimple(this.data.api.tipo_ope).subscribe(r => this.medios_pago = r)
  }

  GetDetalles() {
    this.data.GetFromValue(this.data.api.detcajaing, 'idingreso', this.ingreso.idingreso.toString()).subscribe((r) => {
      const detalles = r;
      this.list_detIng = detalles;
      this.detallesOriginales = detalles.map(det => ({ ...det })); // Clonar los detalles originales
      console.log(this.list_detIng);

    }, (error) => { })
  }

  close() {
    this.btnclose.nativeElement.click();
    setTimeout(() => { this.isShow = false; }, 500);
    setTimeout(() => { if (this.funcion != null) { this.funcion(); } }, 10);
  }

  AddDetCajaIng() {
    document.getElementById('newingreso').style.overflow = 'hidden';
    document.body.style.overflow = 'hidden';
    this.filtro.estado = 'EMI'
    this.filtro.idcliente = +this.cliente.idcliente
    this.filtro.moneda = this.ingreso.moneda
    this.filtro.idsucursal = this.data.getSucursalId()
    this.frmsearchfactura.filtro = this.filtro
    this.frmsearchfactura.factura = new Factura()
    this.frmsearchfactura.facturas = []
    console.log(this.frmsearchfactura.facturas);

    this.frmsearchfactura.show(() => {
      
      document.getElementById('newingreso').style.overflow = 'auto';
      document.body.style.overflow = '';
      if (this.frmsearchfactura.factura.idfactura) {
        let newdet = new DetCajaIngreso()
        newdet.idfactura = this.frmsearchfactura.factura
        newdet.saldo = newdet.idfactura.saldo
        newdet.apagar = newdet.saldo
        newdet.nue_saldo = 0;
        this.list_detIng.push(newdet)
        this.CalcularTotal()
      }
    })
  }

  Agregardetalle() {
    if (!this.cliente.idcliente) {
      this.data.notify("Agrege un cliente primero.", "Atencion", this.data.alertType.warning)
    } else {
      this.AddDetCajaIng()
    }
  }

  CalcularTotal() {
    if (this.list_detIng.length > 0) {
      this.ingreso.total = this.list_detIng.reduce((total, detalle) => total + (detalle.idfactura.documen == 'NCR' ? (-detalle.apagar) : (+detalle.apagar)), 0);
    } else {
      this.ingreso.total = 0
    }
  }

  GetCliente() {
    document.getElementById('newingreso').style.overflow = 'hidden';
    document.body.style.overflow = 'hidden';
    this.newcliente.cliente = new Cliente();
    this.newcliente.show(() => {
      document.getElementById('newingreso').style.overflow = 'auto';
      document.body.style.overflow = '';
      this.cliente = this.newcliente.cliente;
      console.log("cliente obtenido", this.cliente);

    })
  }
  Save() {
    if (!this.isedit) {
      console.log(this.ingreso);
      this.GuardarIngreso()


    } else {
      console.log("actualizando");
      this.ActualizarIngreso()

    }

  }

  GuardarCliente() {
    this.data.Post(this.data.api.cliente, this.cliente).subscribe((r) => {
      this.ingreso.idcliente = r.idcliente
    }, (error) => {
      console.error("Error al registrar cliente")
    })
  }

  AsignarCliente() {
    if (this.cliente.idcliente) {
      this.ingreso.idcliente = this.cliente.idcliente
    } else {
      this.GuardarCliente();
    }

  }

  // GuardarDetalleIng(detalle: DetCajaIngreso, idingreso: any = null) {
  //   detalle.idfactura = detalle.idfactura.idfactura;
  //   detalle.idingreso = idingreso;
  //   return this.data.Post(this.data.api.detcajaing, detalle);
  // }

  // ActualizarDetalleIng(detalle: DetCajaIngreso) {
  //   if (!detalle.idingreso) {
  //     detalle.idfactura = detalle.idfactura.idfactura;
  //     detalle.idingreso = this.ingreso.idingreso;
  //     return this.data.Post(this.data.api.detcajaing, detalle);
  //   } else {
  //     detalle.idfactura = detalle.idfactura.idfactura;
  //     detalle.idingreso = detalle.idingreso.idingreso
  //     return this.data.Put(this.data.api.detcajaing, detalle.iddet, detalle);
  //   }
  // }


  ActualizarFactura(detalle: DetCajaIngreso): Observable<any> {
    console.log("actualizando factura", detalle);
    
    let param = { saldo: detalle.nue_saldo, estado: 'EMI', idsucursal: this.ingreso.idsucursal };
    if (detalle.nue_saldo == 0) {
      param.estado = 'CAN'
    }
    return this.data.Put(this.data.api.factura, detalle.idfactura, param);
  }

  // GuardarIngreso() {
  //   this.AsignarCliente()
  //   this.data.Post(this.data.api.ingreso, this.ingreso).subscribe((r) => {
  //     if (r.idingreso) {
  //       const observables = this.list_detIng.map(element => this.GuardarDetalleIng(element, r.idingreso));

  //       forkJoin(observables).subscribe({
  //         next: () => {
  //           console.log("lista remanente",this.list_detIng);

  //           this.data.notify("Ingreso y detalles guardados exitosamente", "Éxito", this.data.alertType.success);
  //         },
  //         error: (error) => {
  //           this.data.notify("Error: " + error, "Error", this.data.alertType.error);
  //         }
  //       });
  //     }
  //   }, (error) => { this.data.notify("Error" + error, "Error", this.data.alertType.error) })
  // }


  CalcularTotalFacturas() {
    this.list_detIng.forEach(detfact => {
      if (detfact.idfactura.documen === 'FAC') {
        const notasRelacionadas = this.list_detIng.filter(detnota => detnota.idfactura.documen === 'NCR' && detnota.idfactura.cserie === detfact.idfactura.serie && detnota.idfactura.cnumero === detfact.idfactura.numero);
        const totalNotasCredito = notasRelacionadas.reduce((sum, nota) => sum + nota.apagar, 0);
        if (totalNotasCredito > 0) {
          detfact.nue_saldo = detfact.saldo - parseFloat((+totalNotasCredito).toFixed(2));
        } else {
          console.log("Ningun documento relacionado encontrado");

        }
      }
    });
  }

  GuardarIngreso() {
    this.AsignarCliente();
    this.CalcularTotalFacturas();
    console.log(this.list_detIng);

    this.data.Post(this.data.api.ingreso, this.ingreso).pipe(
      concatMap((r) => {
        if (r.idingreso) {

          if (!this.list_detIng || this.list_detIng.length === 0) {
            // No hay detalles, terminar el flujo aquí
            return of(null);
          }

          // Si hay detalles, continuar con el guardado
          const detalleObservables = this.list_detIng.map(element => this.GuardarDetalleIng(element, r.idingreso));
          return forkJoin(detalleObservables).pipe(
            concatMap(() => {
              const updateObservables = this.list_detIng.map(element => this.ActualizarFactura(element));
              return forkJoin(updateObservables).pipe(
                concatMap((responses) => {
                  responses.forEach(response => {
                    console.log("Factura actualizada:", response);
                  });
                  return of(null);
                }),
                catchError(error => {
                  this.data.notify("Error al actualizar facturas: " + error, "Error", this.data.alertType.error);
                  return throwError(error);
                })
              );
            }),
            catchError(error => {
              this.data.notify("Error al guardar detalles: " + error, "Error", this.data.alertType.error);
              return throwError(error);
            })
          );

        } else {
          return throwError('Error al guardar el ingreso');
        }
      }),
      catchError(error => {
        this.data.notify("Error: " + error, "Error", this.data.alertType.error);
        return throwError(error);
      })
    ).subscribe({
      next: () => {
        this.data.notify("Ingreso guardado exitosamente", "Éxito", this.data.alertType.success, this.options, () => { this.close() });
      },
      error: (error) => {
        console.error("Error en el proceso completo:", error);
      }
    });
  }


  ActualizarIngreso() {
    // this.ingreso.idsucursal = this.ingreso.idsucursal.idsucursal;
    this.AsignarCliente();

    this.data.Put(this.data.api.ingreso, this.ingreso.idingreso.toString(), this.ingreso).pipe(
      concatMap((r) => {
        if (r.status !== 'success') {
          return throwError('Error al guardar el ingreso');
        }

        // Si no hay detalles nuevos, terminar flujo
        if (!this.list_detIng || this.list_detIng.length === 0) {
          return of(null);
        }

        const detallesActuales = this.list_detIng;
        const detallesOriginales = this.detallesOriginales || [];

        const detallesAActualizar = detallesActuales.filter(det => det.iddet);
        const detallesNuevos = detallesActuales.filter(det => !det.iddet);

        const idsActuales = detallesAActualizar.map(det => det.iddet);
        const detallesAEliminar = detallesOriginales.filter(det => !idsActuales.includes(det.iddet));

        const updateObservables = detallesAActualizar.map(det => this.ActualizarDetalleIng(det));
        const createObservables = detallesNuevos.map(det => this.GuardarDetalleIng(det, this.ingreso.idingreso));
        const deleteObservables = detallesAEliminar.map(det => this.EliminarDetalleIng(parseInt(det.iddet)));

        return forkJoin([
          ...updateObservables,
          ...createObservables,
          ...deleteObservables
        ]).pipe(
          concatMap(() => {
            const actualizarFacturas = detallesActuales.map(det => this.ActualizarFactura(det));
            return forkJoin(actualizarFacturas).pipe(
              concatMap(responses => {
                responses.forEach(r => console.log("Factura actualizada:", r));
                return of(null);
              }),
              catchError(error => {
                this.data.notify("Error al actualizar facturas: " + error, "Error", this.data.alertType.error);
                return throwError(error);
              })
            );
          }),
          catchError(error => {
            this.data.notify("Error al guardar detalles: " + error, "Error", this.data.alertType.error);
            return throwError(error);
          })
        );
      }),
      catchError(error => {
        this.data.notify("Error: " + error, "Error", this.data.alertType.error);
        return throwError(error);
      })
    ).subscribe({
      next: () => {
        this.data.notify("Ingreso y detalles actualizados exitosamente", "Éxito", this.data.alertType.success, this.options, () => { this.close() });
      },
      error: (error) => {
        console.error("Error en el proceso completo:", error);
      }
    });
  }


  GuardarDetalleIng(detalle: DetCajaIngreso, idingreso: number) {
    detalle.idfactura = detalle.idfactura.idfactura;
    detalle.idingreso = idingreso;
    return this.data.Post(this.data.api.detcajaing, detalle);
  }

  ActualizarDetalleIng(detalle: DetCajaIngreso) {
    detalle.idfactura = detalle.idfactura.idfactura;
    detalle.idingreso = detalle.idingreso.idingreso;
    return this.data.Put(this.data.api.detcajaing, detalle.iddet, detalle);
  }

  EliminarDetalleIng(iddet: number) {
    return this.data.Delete(this.data.api.detcajaing, iddet.toString());
  }



  UpdateDetCajaIng(index: number, field: string, value: string) {
    this.list_detIng[index][field] = value;
    if (field === 'apagar') {
      this.CalcularDet(index);
      console.log("exec");

    }

  }
  CalcularDet(index: number) {
    const item = this.list_detIng[index];
    item.nue_saldo = +(item.saldo - item.apagar).toFixed(2)
  }

  DeleteDetCajaIng(index: number) {
    this.list_detIng.splice(index, 1);
    this.CalcularTotal();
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
