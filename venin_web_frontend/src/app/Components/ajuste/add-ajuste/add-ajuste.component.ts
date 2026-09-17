import { Component, ElementRef, OnInit, QueryList, ViewChild, ViewChildren } from '@angular/core';
import { Ajuste } from 'src/app/Models/ajuste/ajuste';
import { Detajuste } from 'src/app/Models/ajuste/detajuste/detajuste';
import { ALertOption } from 'src/app/Models/alert/alert-option';
import { AlertType } from 'src/app/Models/alert/alert-type';
import { Articulo } from 'src/app/Models/articulo/articulo';
import { Filtro } from 'src/app/Models/filtro/filtro';
import { Moneda } from 'src/app/Models/moneda/moneda';
import { Motivo } from 'src/app/Models/motivo/motivo';
import { TipoOperacion } from 'src/app/Models/tipooperacion/tipo-operacion';
import { Usuario } from 'src/app/Models/usuario/usuario';
import { AlertComponent } from '../../objects/alert/alert/alert.component';
import { DatePipe } from '@angular/common';
import { AuthService } from 'src/app/Service/auth.service';
import { DataService } from 'src/app/Service/data.service';
import { ComprasArticuloComponent } from '../../compras/compras-detcompra/compras-detcompra.component';
import { InfoComponent } from '../../objects/info/info/info.component';
import { LoadingComponent } from '../../objects/loading/loading.component';
import { forkJoin, of } from 'rxjs';
import { switchMap, catchError } from 'rxjs/operators';

@Component({
  selector: 'app-add-ajuste',
  templateUrl: './add-ajuste.component.html',
  styleUrls: ['./add-ajuste.component.css']
})
export class AddAjusteComponent implements OnInit {

  public funcion: Function;
  public isShow: boolean = false;
  public usuario: Usuario = new Usuario();
  public ajuste: Ajuste = new Ajuste();
  public tipos_opera: TipoOperacion[] = [];
  public detajustes: Detajuste[] = [];
  public detajustesAnteriores: Detajuste[] = [];
  public motivos: Motivo[] = [];
  public detajuste: Detajuste = new Detajuste();
  public articulo: Articulo = new Articulo();
  public monedas: Moneda[] = [];
  public alertType: AlertType = new AlertType();
  public options: ALertOption = new ALertOption();
  public isadddetajuste: boolean = false;
  public index: number = 0;
  public numitem: number = 0;
  public pagarticulo: any;
  public isedit: Boolean = false;
  public filtroguia: Filtro = new Filtro()

  private resizingColumn: HTMLElement | null = null;
  private startX: number = 0;
  private startWidth: number = 0;

  @ViewChild('btnshowFactura', null) btnshowFactura: ElementRef;
  @ViewChild('btnclose', null) btnclose: ElementRef;
  @ViewChild('artloading', null) artloading: LoadingComponent;
  @ViewChild('artinfo', null) artinfo: InfoComponent;
  @ViewChild(AlertComponent, null) alert: AlertComponent;
  @ViewChildren('icon0, icon1, icon2, icon3') icons: QueryList<ElementRef>;
  @ViewChild('btnshow', null) btnshowcompr: ElementRef;
  @ViewChild('listadetajuste', null) listadetajuste: ElementRef;
  @ViewChild(ComprasArticuloComponent, null) public frmcomprasdetalles: ComprasArticuloComponent;
  @ViewChild(LoadingComponent, null) loading: LoadingComponent;
  @ViewChild(InfoComponent, null) info: InfoComponent;
  @ViewChild('txtdireccion', null) txtdireccion: ElementRef;



  constructor(private data: DataService, private datepipe: DatePipe, private auth: AuthService) {
    this.usuario = this.auth.getCurrentUser();
  }

  ngOnInit() {

  }

  public show(affterfunction: Function = null) {

    this.funcion = affterfunction;
    this.isShow = true;
    this.detajustes = [];
    this.detajustesAnteriores = [];
    this.isedit ? null : this.ajuste.estado = "EMI";
    this.isedit ? null : this.ajuste.moneda = "PEN";
    if (!this.usuario.aprobador && !this.isedit) {
      this.ajuste.tipo_ope = "17"
      this.ajuste.motivo = "6"
    }
    console.log("Ajuste Actual", this.ajuste);

    setTimeout(async () => {
      this.btnshowFactura.nativeElement.click();
      this.artloading.show('Cargando datos');
      console.log(this.ajuste.fecha);
      //this.Enable()
      this.CalcularSumaTotal();
      this.GetTiposOperaciones();
      this.GetMotivos();
      this.getMonedas();
      if (this.isedit) {
        this.GetDetalles()
        this.ajuste.idsucursal = this.ajuste.idsucursal.idsucursal;
      }
      //this.PrepararData();
      this.artloading.hide();
    }, 10);
  }


  getMonedas() {
    this.data.GetSimple(this.data.api.moneda).subscribe(r => {
      console.log(r);
      this.monedas = r;
      if (!this.ajuste.tcambio) {
        this.getTipocambio();
      }
    })
  }

  getTipocambio() {
    if (this.ajuste.moneda == 'PEN') {
      this.ajuste.tcambio = 1;
    } else {
      this.data.GetTipoCambio(this.ajuste.fecha).then(r => {
        console.log(r);
        this.ajuste.tcambio = r.venta;
      })
    }
  }

  GetTiposOperaciones() {
    this.data.GetSimple(this.data.api.tip_opetbl12).subscribe(r => {
      this.tipos_opera = r;
    }), (e => { console.log(e.eror.text) });
  }

  GetMotivos() {
    this.data.GetSimple(this.data.api.motivo).subscribe(r => {
      this.motivos = r;
    }), (e => { console.log(e.eror.text) });
  }


  GetDetalles() {
    let filtro = new Filtro()
    filtro.idajuste = this.ajuste.idajuste;
    // this.detajustes = []
    // this.detajustesAnteriores = []
    this.data.Post('filtrardoc/Detajuste', filtro).subscribe(
      (r) => {
        console.log(r);
        this.detajustes = []
        this.detajustesAnteriores = []

        r.data.forEach(det => {
          let newdetalle: Detajuste = new Detajuste()
          newdetalle.idajuste = this.ajuste.idajuste
          newdetalle.id_det = det.id_det
          newdetalle.item = this.detajustes.length + 1;
          newdetalle.cantidad = det.cantidad;
          newdetalle.total = det.total;
          newdetalle.texto = det.texto;
          newdetalle.articulo = det.idproduct;
          newdetalle.idproduct = det.idproduct.idproduct;
          newdetalle.valunit = det.valunit || 0;
          this.detajustes.push(newdetalle);
          this.detajustesAnteriores.push(newdetalle);
        });
        this.CalcularSumaTotal();
      },
      (error) => {
        console.log(error);
      }
    )
  }

  ShowNewDetcompra() {
    this.frmcomprasdetalles.articulo = null;

    // PASAMOS LOS ARTÍCULOS QUE YA ESTÁN EN LA TABLA
    this.frmcomprasdetalles.articulosSeleccionados = this.detajustes.map(det => det.idproduct);

    this.frmcomprasdetalles.onArticuloSeleccionado = (articuloSeleccionado: Articulo) => {
      if (articuloSeleccionado != null) {
        // ... (código existente igual que antes)
        const yaExiste = this.detajustes.some(det => det.idproduct === articuloSeleccionado.idproduct);
        if (yaExiste) return;

        let newdetalle: Detajuste = new Detajuste();
        newdetalle.item = this.detajustes.length + 1;
        newdetalle.articulo = articuloSeleccionado;
        newdetalle.idproduct = articuloSeleccionado.idproduct;
        newdetalle.valunit = articuloSeleccionado.ultcosto || articuloSeleccionado.costopro || 0;
        
        this.detajustes.push(newdetalle);
        this.CalcularSumaTotal();
      }
    };
    this.frmcomprasdetalles.show();
  }

  ShowNewdetajuste() {
    this.frmcomprasdetalles.articulo = null;

    this.frmcomprasdetalles.articulosSeleccionados = this.detajustes.map(det => det.idproduct);
    
    this.frmcomprasdetalles.onArticuloSeleccionado = (articuloSeleccionado: Articulo) => {
      this.articulo = articuloSeleccionado;

      if (this.articulo != null) {
        this.detajuste.articulo = this.articulo;
        this.detajuste.idproduct = this.articulo.idproduct;
        this.detajuste.valunit = this.articulo.ultcosto;
      }
    };

    this.frmcomprasdetalles.show();
  }

  UpdateDetCompra(index: number, field: string, value: string) {
    this.detajustes[index][field] = value;
    if (field === 'cantidad' || field === 'texto' || field === 'valunit') {
      this.PrepararAjuste(index);
      const item: Detajuste = this.detajustes[index];
      var saldo: number = this.GetSaldo(item);
      const cantidad = Number(item.cantidad);
      
      console.log("Cantidad: ", cantidad);
      console.log("Saldo disponible: ", saldo);
      
      // Si la cantidad es negativa (salida), validar que el valor absoluto no supere el saldo
      if (cantidad < 0) {
        console.log("Es una salida. Validando...");
        console.log("Valor absoluto de la cantidad: ", Math.abs(cantidad));
        console.log("¿Supera el saldo?: ", Math.abs(cantidad) > saldo);
        item.esCantidadInvalida = (Math.abs(cantidad) > saldo);
      } else {
        // Si es positivo (ingreso), validar normalmente si es necesario
        // o simplemente marcar como válido
        item.esCantidadInvalida = false;
      }
    }
    this.CalcularSumaTotal();
  }

  CalcularTotal(item: Detajuste) {
    if (item.valunit != undefined && item.cantidad != undefined) {
      item.total = parseFloat((item.valunit * item.cantidad).toFixed(2));
    }
  }

  CalcularSumaTotal() {
    let sumatotal = 0;
    this.detajustes.forEach(detalle => {
      sumatotal += (+detalle.total);
    });
    this.ajuste.total = parseFloat(sumatotal.toFixed(3));
  }

  PrepararAjuste(index: number) {
    const item = this.detajustes[index];
    this.CalcularTotal(item);
    this.ajuste.idsucursal = this.data.getSucursalId();
    // this.ajuste.estado = 'EMI';
    // const parsedDate = moment(this.ajuste.fecha, 'DD-MM-YYYY');
    // this.ajuste.fecha = parsedDate.format('YYYY-MM-DD');
  }

  guardarAjuste() {
    this.artloading.show("Guardando")
    const ajustePayload = this.ajuste;

    this.data.Post(this.data.api.ajuste, ajustePayload).pipe(
      switchMap((res: any) => {
        if (!res || !res.idajuste) {
          throw new Error('No se recibió idajuste');
        }
        const idajuste = res.idajuste;
        // Preparo cada detalle para enviarlo
        const calls = this.detajustes.map(det => {
          det.idajuste = idajuste;
          return this.data.Post(this.data.api.detajuste, det);
        });
        // ForkJoin para enviar todos los detalles en paralelo
        return calls.length ? forkJoin(calls) : of([]);
      }),
      catchError(err => {
        console.error('Error al guardar ajuste:', err);
        this.data.notify(
          'Error al guardar el ajuste',
          'Error',
          this.alertType.error
        );
        // Pasar un array vacío para que el subscribe se ejecute
        return of([]);
      })
    ).subscribe({
      next: _ => {
        this.artloading.hide()
        this.data.notify(
          'Ajuste registrado con éxito',
          'Éxito',
          this.alertType.success,
          this.options,
          () => this.close()
        );
      },
      error: _ => {
        // Ya manejado en catchError, pero por si acaso
        this.artloading.hide()
      }
    });
  }

  actualizarAjuste() {
    const idajuste = this.ajuste.idajuste;
    if (!idajuste) {
      this.data.notify(
        'No se puede editar el ajuste (falta idajuste)',
        'Error',
        this.alertType.error
      );
      return;
    }

    // Mostrar loading
    this.artloading.show("Guardando");
    if (!this.usuario.aprobador) {
      this.ajuste.habilitado = false
    }
    // Hamacamos la petición de actualización de cabecera
    this.data.Put(this.data.api.ajuste, idajuste, this.ajuste).pipe(
      switchMap((res: any) => {
        if (!res || res.message === 'error') {
          throw new Error('Error en la respuesta del servidor');
        }

        // DETALLES: nuevos vs existentes vs eliminados
        const actuales = this.detajustes;
        const anteriores = this.detajustesAnteriores; // Debes mantener esta lista antes de editar

        const nuevos = actuales.filter(d => !d.id_det);
        const existentes = actuales.filter(d => d.id_det);
        const eliminados = anteriores.filter(a => !actuales.some(c => c.id_det === a.id_det));

        // Construyo los llamados
        const callsNew = nuevos.map(det => {
          det.idajuste = idajuste;
          return this.data.Post(this.data.api.detajuste, det);
        });
        const callsUpdate = existentes.map(det =>
          this.data.Put(this.data.api.detajuste, det.id_det, det)
        );
        const callsDelete = eliminados.map(det =>
          this.data.Delete(this.data.api.detajuste, det.id_det)
        );

        const allCalls = [...callsNew, ...callsUpdate, ...callsDelete];
        return allCalls.length ? forkJoin(allCalls) : of([]);
      }),
      catchError(err => {
        console.error('Error al actualizar ajuste:', err);
        this.data.notify(
          'Error al actualizar el ajuste',
          'Error',
          this.alertType.error
        );
        return of([]);
      })
    ).subscribe({
      next: _ => {
        this.artloading.hide();
        this.data.notify(
          'Ajuste actualizado con éxito',
          'Éxito',
          this.alertType.success,
          this.options,
          () => this.close()
        );
      },
      error: _ => {
        this.artloading.hide();
      }
    });
  }

  Guardar() {
    if (this.ajuste.motivo && this.ajuste.referencia && this.ajuste.tipo_ope && this.ajuste.fecha && this.detajustes.length > 0) {
      if (!this.usuario.aprobador) {
        const flag_cantidad = this.detajustes.find(det =>
          det.esCantidadInvalida
        );
        if (flag_cantidad && !this.isedit) {
          this.data.notify(`La cantidad del item ${flag_cantidad.articulo.nombre} no puede ser mayor al stock.`, "Atencion", this.data.alertType.warning)
          return flag_cantidad;
        }
      }

      this.guardarAjuste()
    } else {
      this.data.notify("Faltan datos", "Atencion", this.data.alertType.info)
    }
  }

  Actualizar() {
    if (this.ajuste.motivo && this.ajuste.referencia && this.ajuste.tipo_ope && this.ajuste.fecha) {
      this.actualizarAjuste()
      // if (this.ajuste.total>0) {

      // }else{
      //   this.data.notify("El total no puede ser menor o igual a 0","Atencion",this.data.alertType.info)
      // }

    } else {
      this.data.notify("Faltan datos", "Atencion", this.data.alertType.info)
    }
  }

  async DeleteDetCompra(indice: number) {
    console.log(indice);
    this.detajustes.splice(indice, 1);
    this.CalcularSumaTotal();
  }

  close() {
    this.detajustes = [];
    this.btnclose.nativeElement.click();
    setTimeout(() => {
      this.isShow = false;
      this.isedit = true;
    }, 500);
    setTimeout(() => { if (this.funcion != null) { this.funcion(); } }, 10);
  }

  // AddCostos(): void {
  //   if (!this.detajustes || this.detajustes.length === 0) return;

  //   this.detajustes.forEach((det: any) => {
  //     // Validación defensiva: debe existir artículo y ultcosto
  //     if (det.articulo && det.articulo.ultcosto != null && det.articulo.ultcosto !== '') {
  //       const ultCostoNum = parseFloat(String(det.articulo.ultcosto));

  //       // asegurarse de que ultcosto sea número válido
  //       if (!isNaN(ultCostoNum)) {
  //         // obtener el valunit actual (puede venir como string o number)
  //         const hasValunit = det.valunit !== undefined && det.valunit !== null && String(det.valunit).trim() !== '';
  //         const currentValunit = hasValunit ? parseFloat(String(det.valunit)) : NaN;

  //         // Solo actualizar si el valunit actual es numérico y exactamente 0
  //         if (!isNaN(currentValunit) && currentValunit === 0) {
  //           det.valunit = ultCostoNum;
  //         }
  //         // Si currentValunit es NaN (valunit null/undefined/''), no hacemos nada
  //       }
  //     }

  //     // Recalcular total del detalle siempre (por si se actualizó valunit)
  //     this.CalcularTotal(det);
  //   });

  //   // Recalcular total del ajuste
  //   this.CalcularSumaTotal();
  // }

  AddCostos(): void {
    // Validación básica
    if (!this.ajuste || !this.ajuste.idajuste) {
      this.data.notify('Falta idajuste para solicitar costos', 'Atención', this.alertType.warning);
      return;
    }

    const payload = { 
      idajuste: this.ajuste.idajuste,
      fecha: this.ajuste.fecha  
    };

    // Mostrar loading (si usas artloading)
    if (this.artloading && this.artloading.show) this.artloading.show('Obteniendo costos...');

    this.data.Post('getcostosfromajuste', payload).subscribe(
      (res: any) => {
        if (this.artloading && this.artloading.hide) this.artloading.hide();

        const detalles = (res && res.detalles) ? res.detalles : [];

        if (!detalles.length) {
          this.data.notify('No se encontraron detalles sin valor unitario', 'Info', this.alertType.info);
          return;
        }

        // Aplicar valunit recibido a cada detalle local por id_det
        detalles.forEach((srvDet: any) => {
          const idDet = srvDet.id_det;
          const valunitStr = srvDet.valunit;

          if (idDet == null) return; // sin id no podemos mapear

          // Buscar en la lista local
          const local = this.detajustes.find(function (d) { return d.id_det == idDet; });

          if (!local) {
            // Opcional: notificar o ignorar si no se encuentra local
            console.warn('Detalle no encontrado localmente para id_det=', idDet);
            return;
          }

          // Solo aplicar si valunit recibido es numérico válido
          if (valunitStr != null && String(valunitStr).trim() !== '') {
            const newValunit = parseFloat(String(valunitStr));
            if (!isNaN(newValunit)) {
              local.valunit = newValunit;
            }
          }

          // Recalcular total del detalle en front (usa tu función existente)
          this.CalcularTotal(local);
        });

        // Recalcular suma total del ajuste
        this.CalcularSumaTotal();

        this.data.notify('Costos aplicados desde servidor', 'Éxito', this.alertType.success);
      },
      (err) => {
        if (this.artloading && this.artloading.hide) this.artloading.hide();
        console.error('Error al obtener valunit desde servidor:', err);
        this.data.notify('Error al obtener costos desde servidor', 'Error', this.alertType.error);
      }
    );
  }

  GetSaldo(det: Detajuste) {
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
