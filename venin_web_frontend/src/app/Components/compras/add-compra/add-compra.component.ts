import { Component, ElementRef, Inject, OnInit, ViewChild } from '@angular/core';
import { ALertOption } from 'src/app/Models/alert/alert-option';
import { AlertType } from 'src/app/Models/alert/alert-type';
import { Articulo } from 'src/app/Models/articulo/articulo';
import { Compra } from 'src/app/Models/compra/compra/compra';
import { DetalleCompra } from 'src/app/Models/compra/detallecompra/detalle-compra';
import { Moneda } from 'src/app/Models/moneda/moneda';
import { Precio } from 'src/app/Models/precio/precio';
import { Proveedor } from 'src/app/Models/proveedor/proveedor';
import { Usuario } from 'src/app/Models/usuario/usuario';
import { AuthService } from 'src/app/Service/auth.service';
import { DataService } from 'src/app/Service/data.service';
import { ArticuloDialogComponent } from '../../articulo/articulo-dialog/articulo-dialog.component';
import { InfoComponent } from '../../objects/info/info/info.component';
import { LoadingComponent } from '../../objects/loading/loading.component';
import { ComprasArticuloComponent } from '../compras-detcompra/compras-detcompra.component';
import { ComprasProveedorComponent } from '../compras-proveedor/compras-proveedor.component';
import { SearchFacturaComponent } from '../search-factura/search-factura.component';
import { AlertComponent } from '../../objects/alert/alert/alert.component';
import { Numero } from 'src/app/Models/numero/numero';
import { TipoDocumento } from 'src/app/Models/tipodocumento/tipo-documento';
import { FormGroup, FormBuilder, Validators, FormArray, FormControl } from '@angular/forms';
import { MatDialogRef, MAT_DIALOG_DATA, MatTableDataSource, MatDialog } from '@angular/material';
import { forkJoin, Observable, of, throwError } from 'rxjs';
import { catchError, switchMap, tap } from 'rxjs/operators';
import { AddDocumentoCompraComponent } from '../add-documento-compra/add-documento-compra.component';

@Component({
  selector: 'app-add-compra',
  templateUrl: './add-compra.component.html',
  styleUrls: ['./add-compra.component.css']
})
export class AddCompraComponent implements OnInit {

  @ViewChild('btnclose', null) btnclose: ElementRef;
  @ViewChild('inptprove', null) inptprove: ElementRef;
  @ViewChild('listadetcompras', null) listadetcompras: ElementRef;
  @ViewChild('icon', null) icon: ElementRef;
  @ViewChild(ComprasProveedorComponent, null) public fmrcomprasproveedor: ComprasProveedorComponent;
  @ViewChild(ComprasArticuloComponent, null) public frmcomprasdetalles: ComprasArticuloComponent;
  @ViewChild(ArticuloDialogComponent, null) public fmarticulodialog: ArticuloDialogComponent;
  @ViewChild(SearchFacturaComponent, null) public frmsearchfactura: SearchFacturaComponent;
  @ViewChild(AlertComponent, null) alert: AlertComponent;
  @ViewChild(LoadingComponent, null) loading: LoadingComponent;
  @ViewChild(InfoComponent, null) info: InfoComponent;
  @ViewChild('txtdireccion', null) txtdireccion: ElementRef;
  @ViewChild('frmcompra', null) btnshownewcompra: ElementRef;
  expandedStates: boolean[] = [false];
  public usuario: Usuario = new Usuario();
  public compra: Compra = new Compra();
  public articulo: Articulo = new Articulo();
  public precio: Precio = new Precio();
  public proveedor: Proveedor = new Proveedor();
  //public detcompras: DetalleCompra[] = [];
  public monedas: Moneda[] = [];
  public tipodocs: any[] = [];
  //public guias:Guia[]=[];
  public guardando: boolean;
  public testitem: DetalleCompra = new DetalleCompra();
  public detcompra: DetalleCompra = new DetalleCompra();
  public funcion: Function;
  public isShow: boolean = false;
  public serie_boleta: Numero = new Numero();
  public serie_factura: Numero = new Numero();
  public alertType: AlertType = new AlertType();
  public options: ALertOption = new ALertOption();
  public isadddetcompra: boolean = false;
  public isnota: boolean = false
  public index: number = 0;
  public numitem: number = 1;
  public pagarticulo: any;
  public fechaHoraActual: Date;
  public tipodocumentos: TipoDocumento[] = [];
  public isedit: boolean = false;
  public sumatotalesotros: number = 0;
  compraForm: FormGroup;
  proveedorForm: FormGroup;
  submitted = false;

  // Mock data - replace with your actual data
  detcompras = [];
  detcompradocs = [];
  guiasColumns = ['tipoguia', 'fecha', 'serie', 'numero'];
  displayedColumns: string[] = [
    'acciones', 'item', 'codigo', 'articulo', 'marca', 'unidad', 'cantidad',
    'flete', 'otros', 'precio', 'subtotal1', 'igv', 'igv_unit', 'precioreal', 'subtotal2'
  ];
  displayedDocColumns: string[] = [
    'proveedor', 'tipodoc', 'documento', 'fecemi', 'moneda',
    'valvta', 'igv', 'igvi', 'total', 'totalsoles', 'tcambio', 'tipocosto', 'acciones'
  ];
  detallesDataSource = new MatTableDataSource<any>([]);
  documentosDataSource = new MatTableDataSource<any>([]);
  guiasDataSource = new MatTableDataSource<any>();
  detallesAnteriores: any[] = [];
  detallesDocAnteriores: any[] = [];

  // Variables para el redimensionamiento
  private resizingColumn: HTMLElement | null = null;
  private startX: number = 0;
  private startWidth: number = 0;
  constructor(
    private dataService: DataService,
    private auth: AuthService,
    private fb: FormBuilder,
    public dialog: MatDialog,
    public dialogRef: MatDialogRef<AddCompraComponent>,
    @Inject(MAT_DIALOG_DATA) public data: any) {
    // this.getMonedas();
    // this.getTipodoc();
    // this.fechaHoraActual = new Date();
    // this.usuario = this.auth.getCurrentUser();
  }



  ngOnInit() {
    this.usuario = this.auth.getCurrentUser();
    this.getMonedas();
    this.getTipodoc();
    this.initForm();
    this.dataService.GetSimple(this.dataService.api.tipodocumento).subscribe(r => {
      this.tipodocs = r;

      if (this.data && this.data.id) {
        this.getCompra();
      }
    });
  }



  initForm(): void {
    this.compraForm = this.fb.group({
      idsucursal: [this.dataService.getSucursalId()],
      idprovee: [null],
      idcompra: [null],
      estado: ['EMI'],
      tipo_ope: ['1'],
      fectra: [null, Validators.required],
      fecemi: [new Date().toISOString().substring(0, 10), Validators.required],
      diasletras: [''],
      fvcto: [null],
      pago: ['CON'],
      feccan: [null],
      referencia: [''],
      documento: ['FAC'],
      serie: ['', Validators.required],
      numero: ['', Validators.required],
      ncrdoc: [''],
      ncrser: [''],
      ncrnum: [''],
      ncrfecha: [null],
      moneda: ['PEN'],
      tcambio: [1],
      nogravado: [''],
      valorcom: [''],
      igv: [],
      total: [''],
      tasapercepcion: [''],
      percepcion: [''],
      totalper: [''],
      detalles: this.fb.array([]),
      detallesDoc: this.fb.array([]),
      guias: this.fb.array([])
    });

    this.proveedorForm = this.fb.group({
      idprovee: [null],
      ruc: [''],
      tipodoc: ['', Validators.required],
      razonsocial: ['', Validators.required],
      direccion: [''],
      telefono: [''],
      email: [''],
      contacto: ['']
    });
  }

  get guiasFormArray(): FormArray {
    return this.compraForm.get('guias') as FormArray;
  }


  getCompra() {

    this.dataService.GetFromId(this.dataService.api.compra, this.data.id).subscribe(
      (res) => {
        //console.log("proveedor ", res.idprovee.idprovee);
        //console.log("Detalles obtenidos: ", res.detalles);

        this.compraForm.patchValue({
          ...res,
          idprovee: null,
        });
        
        if (res.idprovee) {
            this.proveedorForm.patchValue(res.idprovee);
            
            // Usamos el nombre real de la variable que vimos en la consola: tip_iden
            const valorOriginal = res.idprovee.tip_iden; 

            setTimeout(() => {
                if (valorOriginal !== undefined && valorOriginal !== null) {
                    const valorString = valorOriginal.toString();
                    
                    this.proveedorForm.get('tipodoc').setValue(valorString);
                    
                    this.proveedorForm.get('tipodoc').updateValueAndValidity();
                    console.log("7. Select actualizado con el valor:", valorString);
                }
            }, 200);
        }
        this.validisnota();
        const detallesFormArray = this.compraForm.get('detalles') as FormArray;
        detallesFormArray.clear();

        // Añade cada ítem del detalle al FormArray
        res.detalles.forEach((detalle: any) => {
          //console.log("Detalle: ", detalle.idproduct);
          const articulo = detalle.idproduct
          const det = this.createDetalle({
            ...detalle,
            idproduct: articulo.idproduct,
            articulo: {
              ...articulo,
              unidad: { unidad: articulo.unidad }
            }
          })
          detallesFormArray.push(det);
          this.detallesAnteriores.push(detalle);
          this.updateDetallesDataSource()
        });
        //console.log(this.detalles.value);

        const detallesDocFormArray = this.compraForm.get('detallesDoc') as FormArray;
        detallesDocFormArray.clear();
        // this.sumatotalesotros = 0;

        // Añade cada ítem del Doc detalle al FormArray
        res.detallesDoc.forEach((detalleDoc: any) => {
          //console.log("Detalle: ", detalleDoc.idproduct);
          const det = this.createDocDetalle(detalleDoc)
          detallesDocFormArray.push(det);
          this.detallesDocAnteriores.push(detalleDoc);
          this.updateDetallesDocDataSource()

        });
        const guiasFormArray = this.compraForm.get('guias') as FormArray;
        guiasFormArray.clear();
        res.guias.forEach((guia: any) => {
          //console.log("Detalle: ", detalleDoc.idproduct);
          const det = this.createGuiaFormGroup(guia)
          guiasFormArray.push(det);
          // this.detallesDocAnteriores.push(guia);
          this.updateGuiaDataSource()
        });

        
      },
      (error) => { }
    )
  }

  get detalles(): FormArray {
    return this.compraForm.get('detalles') as FormArray;
  }

  get detallesDoc(): FormArray {
    return this.compraForm.get('detallesDoc') as FormArray;
  }

  close() {
    this.dialogRef.close();
  }


  removeDetalle(index: number): void {
    this.detalles.removeAt(index);
    this.updateDetallesDataSource();
    // this.updateSumaTotalesOtros();
  }

  removeDetalleDoc(index: number): void {
    this.detallesDoc.removeAt(index);
    this.updateDetallesDocDataSource();
  }

  getFormDetGroups(): FormGroup[] {
    return this.detalles.controls as FormGroup[];
  }

  getFormDetDocsGroups(): FormGroup[] {
    return this.detallesDoc.controls as FormGroup[];
  }

  updateDetallesDataSource(): void {
    this.detallesDataSource.data = this.getFormDetGroups();
  }

  updateDetallesDocDataSource(): void {
    this.documentosDataSource.data = this.getFormDetDocsGroups();
  }

  getTipoDocumento() {

    this.dataService.GetSimple(this.dataService.api.tipodocumento).subscribe(r => {
      try {
        this.tipodocumentos = r;
      } catch (ex) { console.log(ex); }
    });
  }

  getTipocambio() {
    this.dataService.GetTipoCambio(this.compra.fecemi).then(r => {
      this.compraForm.patchValue({ tcambio: r.venta })
    })
  }

  async GetCliente() {
    //console.log("buscando cliente");
    const rucProveedor = this.proveedorForm.get('ruc').value
    await this.dataService.AsyncGetFromValue(this.dataService.api.proveedor, 'ruc', rucProveedor).then(async r => {
      //console.log(r);

      if (r.length < 1) {
        //console.log("buscando en sunat");
        await this.dataService.Consulta('ruc', rucProveedor).then(r => {
          //console.log(r);
          if (r.result != 0 && r.message.razon_social != null) {
            this.proveedorForm.patchValue({
              razonsocial: r.message.razon_social,
              direccion: r.message.domicilio_fiscal,
              tipodoc: rucProveedor.length > 8 ? '6' : '1'
            })


          } else {
            this.dataService.notify("Usuario no encontrado", "Error", this.alertType.warning, this.options);

          }
        }).catch(e => { this.dataService.notify("Usuario no encontrado", "Error", this.alertType.warning, this.options) });
      } else {
        //console.log(r);
        this.proveedorForm.patchValue(r[0]);
        const idprovee = this.proveedorForm.get('idprovee').value
        this.compraForm.patchValue({ idprovee: idprovee })

      }
    }, e => {
      this.dataService.notify("Usuario no encontrado", "Error", this.alertType.error); console.log(e);
    })
  }

  getMonedas() {
    this.dataService.GetSimple(this.dataService.api.moneda).subscribe(r => {
      //console.log(r);
      this.monedas = r;
    })
  }


  getTipodoc() {
    this.dataService.GetSimple(this.dataService.api.tipodocumento).subscribe(r => {
      //console.log(r);
      this.tipodocs = r;
    })
  }

  createDetalle(data: any = {}): FormGroup {
    return this.fb.group({
      id_det: [data.id_det || null],
      item: [data.item || ''],
      idproduct: [data.idproduct || ''],
      codigo: [(data.articulo && data.articulo.codigo) || ''],
      nombre: [(data.articulo && data.articulo.nombre) || ''],
      marca: [(data.articulo && data.articulo.marca) || ''],
      unidad: [
        (data.articulo && data.articulo.unidad && data.articulo.unidad.unidad) || ''
      ],
      cantidad: [data.cantidad || 0],
      flete: [data.flete || 0],
      precio: [data.precio || 0],
      subtotal1: [data.subtotal1 || 0],
      igv: [data.igv || 18],
      igv_unit: [data.igv_unit || 0],
      precioreal: [data.precioreal || 0],
      subtotal2: [data.subtotal2 || 0],
      // nuevo campo donde se añadirá el prorrateo
      otros: [data.otros || 0]
    });
  }

  createDocDetalle(data: any = {}): FormGroup {
    // función local para redondear a 3 decimales
    const redondear = (valor: any) =>
      valor != null && !isNaN(valor) ? +parseFloat(valor).toFixed(3) : 0;

    return this.fb.group({
      idcompra: [data.idcompra || null],
      id_det: [data.id_det || null],
      proveedor: [data.proveedor || null],
      nomproveedor: [data.nomproveedor || ''],
      tipodoc: [data.tipodoc || ''],
      documento: [data.documento || ''],
      fecemi: [data.fecemi || ''],
      moneda: [data.moneda || 'PEN'],
      valvta: [redondear(data.valvta)],
      igv: [redondear(data.igv)],
      igvi: [redondear(data.igvi)],
      total: [redondear(data.total)],
      totalsoles: [redondear(data.totalsoles)],
      tcambio: [redondear(data.tcambio || 1.000)],
      tipocosto: [data.tipocosto || ''],
    });
  }


  guardarProveedor(): Observable<any> {
    const proveedor = this.proveedorForm.value
    if (!proveedor.idprovee) {
      return this.dataService.Post(this.dataService.api.proveedor, proveedor).pipe(
        tap((r: any) => {
          if (!r || !r.idprovee) {
            throw new Error("No se pudo registrar el proveedor");
          }
          this.proveedorForm.patchValue({ idprovee: r.idprovee });
        }),
        catchError((e) => {
          this.dataService.notify("Error al guardar proveedor", "Error", this.alertType.error);
          return throwError(() => e);
        })
      );
    } else {
      // Si ya existe el proveedor, devolvemos un observable que solo emite null
      return of(null);
    }
  }

  actualizarProveedor(): Observable<any> {
    const proveedor = this.proveedorForm.value

    return this.dataService.Put(this.dataService.api.proveedor, proveedor.idprovee, proveedor).pipe(

      catchError(e => {
        //console.log(e);
        this.dataService.notify("Ingrese un proveedor válido", "Error", this.alertType.error);

        return throwError(e);
      })
    );
  }

  validisnota() {
    const doc = this.compraForm.get('documento').value
    if (doc === 'NCR')
      this.isnota = true;
    else
      this.isnota = false
  }

  DeleteDetCompra(index: number) {
    this.detcompras.splice(index, 1);
  }


  guardarCompra() {
    this.guardando = true
    const compraPayload = this.compraForm.value;

    this.guardarProveedor().pipe(
      switchMap(() => {
        compraPayload.idprovee = this.proveedorForm.get('idprovee').value;
        return this.dataService.Post(this.dataService.api.compra, compraPayload);
      }),
      switchMap((data: any) => {
        //console.log(data);

        const res = data;
        if (!res || !res.idcompra) {
          throw new Error("No se recibió idcompra");
        }

        const idcompra = res.idcompra;

        const detalles = this.compraForm.get('detalles') ? this.compraForm.get('detalles').value : [];
        const detallesdoc = this.compraForm.get('detallesDoc') ? this.compraForm.get('detallesDoc').value : [];

        const postDetalles = detalles.map(function (detalle) {
          detalle.idcompra = idcompra;
          return this.guardarDetalleCompra(detalle);
        }, this);

        const postDetallesDoc = detallesdoc.map(function (detalleDoc) {
          detalleDoc.idcompra = idcompra;
          return this.guardarDocDetalleCompra(detalleDoc);
        }, this);

        const guias = this.compraForm.get('guias') ? this.compraForm.get('guias').value : [];

        const postGuias = guias.map((guia) => {
          guia.idcompra = idcompra;
          return this.guardarGuia(guia); // Este método lo debes implementar
        });

        return forkJoin(postDetalles.concat(postDetallesDoc, postGuias));
      })
    ).subscribe({
      next: () => {
        this.guardando = false
        this.dataService.notify("Compra registrada con éxito", "Éxito", this.alertType.success, new ALertOption(), () => this.close());
      },
      error: (err) => {
        this.guardando = false
        console.error("Error al guardar compra:", err);
        this.dataService.notify("Error al guardar la compra", "Error", this.alertType.error);
      }
    });
  }



  actualizarCompra() {
    this.guardando = true
    const idcompra = this.compraForm.get('idcompra') ? this.compraForm.get('idcompra').value : null;

    if (!idcompra) {
      this.dataService.notify('No se puede editar la compra', "Error", this.alertType.error);
      return;
    }

    this.actualizarProveedor().pipe(
      switchMap(() => {
        const compraPayload = this.compraForm.value;
        compraPayload.idprovee = this.proveedorForm.get('idprovee').value;
        if (!this.usuario.aprobador) {
          compraPayload.habilitado = false
        }
        return this.dataService.Put(this.dataService.api.compra, idcompra, compraPayload);
      }),
      switchMap((data: any) => {
        const res = data.data;
        if (!res || !res.idcompra) {
          throw new Error("No se recibió el idcompra");
        }

        const detalles = this.compraForm.get('detalles') ? this.compraForm.get('detalles').value : [];
        const detallesdoc = this.compraForm.get('detallesDoc') ? this.compraForm.get('detallesDoc').value : [];

        // Procesar detalles normales
        const detallesMap = detalles.map(function (d) {
          d.idcompra = res.idcompra;
          return d;
        });

        const nuevos = detallesMap.filter(function (d) { return !d.id_det; });
        const existentes = detallesMap.filter(function (d) { return d.id_det; });
        const eliminados = this.detallesAnteriores.filter(function (dAnterior) {
          return !detallesMap.some(function (dActual) {
            return dActual.id_det === dAnterior.id_det;
          });
        });

        // Procesar detalles del documento
        const detallesDocMap = detallesdoc.map(function (d) {
          d.idcompra = res.idcompra;
          return d;
        });
        //console.log("Documentosdetalle del documento: ", detallesDocMap);

        const nuevosDoc = detallesDocMap.filter(function (d) { return !d.id_det; });
        const existentesDoc = detallesDocMap.filter(function (d) { return d.id_det; });
        const eliminadosDoc = this.detallesDocAnteriores.filter(function (dAnterior) {
          return !detallesDocMap.some(function (dActual) {
            return dActual.id_det === dAnterior.id_det;
          });
        });

        const guias = this.compraForm.get('guias') ? this.compraForm.get('guias').value : [];

        const guiasMap = guias.map((g) => {
          g.idcompra = res.idcompra;
          return g;
        });

        const nuevosGuias = guiasMap.filter((g) => !g.idgc);
        const existentesGuias = guiasMap.filter((g) => g.idgc);


        const post = nuevos.map(function (d) { return this.guardarDetalleCompra(d); }, this);
        const put = existentes.map(function (d) { return this.actualizarDetalleCompra(d); }, this);
        const del = eliminados.map(function (d) { return this.eliminarDetalleCompra(d.id_det); }, this);

        const postDoc = nuevosDoc.map(function (d) { return this.guardarDocDetalleCompra(d); }, this);
        const putDoc = existentesDoc.map(function (d) { return this.actualizarDocDetalleCompra(d); }, this);
        const delDoc = eliminadosDoc.map(function (d) { return this.eliminarDocDetalleCompra(d.id_det); }, this);

        const postGuias = nuevosGuias.map((g) => this.guardarGuia(g));
        const putGuias = existentesGuias.map((g) => this.actualizarGuia(g));

        return forkJoin(post.concat(put, del, postDoc, putDoc, delDoc, postGuias, putGuias));
      })
    ).subscribe({
      next: () => {
        this.guardando = false
        this.dataService.notify("Compra actualizada con éxito", "Éxito", this.alertType.success, new ALertOption(), () => this.close());
      },
      error: (err) => {
        this.guardando = false
        console.error("Error al actualizar compra:", err);
        this.dataService.notify("Error al actualizar compra", "Error", this.alertType.error);
      }
    });
  }



  async actualizarDetalles(detalles) {
    return this.dataService.AsyncBulkPut(this.dataService.api.detcompra, detalles)
  }

  createGuiaFormGroup(data: any = {}): FormGroup {
    return this.fb.group({
      idgc: [data.idgc || null],
      tipoguia: [data.tipoguia || '', Validators.required],
      fecha: [data.fecha || '', Validators.required],
      serie: [data.serie || '', [Validators.required, Validators.maxLength(4)]],
      numero: [data.numero || '', [Validators.required, Validators.maxLength(8)]],
      idcompra: [data.idcompra || null]
    });
  }

  addGuia(): void {
    const guiaGroup = this.createGuiaFormGroup();
    this.guiasFormArray.push(guiaGroup);
    this.updateGuiaDataSource();
  }

  deleteGuia(): void {
    const lastIndex = this.guiasFormArray.length - 1;
    if (lastIndex >= 0) {
      this.guiasFormArray.removeAt(lastIndex);
      this.updateGuiaDataSource();
    }
  }

  private updateGuiaDataSource(): void {
    this.guiasDataSource.data = this.guiasFormArray.controls;
  }

  trackByIndex(index: number) {
    return index;
  }


  ShowNewDetcompra() {
    this.frmcomprasdetalles.articulo = null;

    this.frmcomprasdetalles.articulosSeleccionados = this.detalles.controls.map(ctrl => ctrl.get('idproduct').value);

    this.frmcomprasdetalles.onArticuloSeleccionado = (articuloSeleccionado: Articulo) => {
      if (articuloSeleccionado != null) {

        const yaExiste = this.detalles.controls.some(
          ctrl => ctrl.get('idproduct').value === articuloSeleccionado.idproduct
        );

        if (yaExiste) {
          this.dataService.notify("El producto ya se encuentra en la lista", "Atención", this.alertType.warning);
          return; 
        }

        let detalle = this.createDetalle({
          articulo: articuloSeleccionado,
          item: this.detalles.length + 1, 
          idproduct: articuloSeleccionado.idproduct,
          precio: parseFloat((articuloSeleccionado.ultcosto / (1 + 18 / 100)).toFixed(2)),
          precioreal: articuloSeleccionado.ultcosto
        });

        this.detalles.push(detalle);
        this.updateDetallesDataSource();
        
        this.calcular(this.detalles.length - 1); 
      }
    };

    this.frmcomprasdetalles.show();
  }


  guardarDetalleCompra(det): Observable<any> {
    return this.dataService.Post(this.dataService.api.detcompra, det)
  }

  actualizarDetalleCompra(det): Observable<any> {
    return this.dataService.Put(this.dataService.api.detcompra, det.id_det, det)
  }

  eliminarDetalleCompra(id_det: number): Observable<any> {
    return this.dataService.Delete(this.dataService.api.detcompra, id_det.toString())
  }

  guardarDocDetalleCompra(doc: any): Observable<any> {
    return this.dataService.Post(this.dataService.api.detcompraDoc, doc);
  }

  actualizarDocDetalleCompra(doc: any): Observable<any> {
    return this.dataService.Put(this.dataService.api.detcompraDoc, doc.id_det, doc);
  }

  eliminarDocDetalleCompra(id: number): Observable<any> {
    return this.dataService.Delete(this.dataService.api.detcompraDoc, id.toString());
  }

  guardarGuia(guia: any): Observable<any> {
    return this.dataService.Post(this.dataService.api.guiacompra, guia);
  }

  actualizarGuia(guia: any): Observable<any> {
    return this.dataService.Put(this.dataService.api.guiacompra, guia.idgc, guia);
  }






  ShowSearchFactura() {
    this.frmsearchfactura.factura = null;

    this.frmsearchfactura.show(() => {
      this.detcompras = [];

      this.compra.fecemi = this.frmsearchfactura.factura.fecha;
      this.compra.serie = this.frmsearchfactura.factura.serie;
      this.compra.numero = (this.frmsearchfactura.factura.numero).toString();

      this.frmsearchfactura.detfactus.forEach(detalle => {

        let newdetcompra: DetalleCompra = new DetalleCompra();
        newdetcompra.item = +detalle.item;
        newdetcompra.articulo = detalle.idproduct;
        //newdetcompra.articulo.unidad.unidad=detalle.unidad;
        newdetcompra.cantidad = +detalle.cantidad;
        newdetcompra.precio = +detalle.valorunit;
        newdetcompra.subtotal1 = +detalle.impneto;
        newdetcompra.igv_unit = +detalle.igvi;
        newdetcompra.precioreal = +detalle.preuni;
        newdetcompra.subtotal2 = +detalle.impnetoct;
        //console.log(newdetcompra);
        this.detcompras.push(newdetcompra)


        this.detcompras.push()
      });


    })
  }
  // IsEdit

  getCompras() {
    this.dataService.GetFromId(this.dataService.api.compra, this.compra.idcompra).subscribe(r => {
      //console.log('Obteniendo compra', r)
      this.compra = r;
      this.detcompras = r.detalles_compra
      this.proveedor = r.idprovee

    })
  }

  guardar() {
    // this.guardando = true
    this.guardando = true;
    if (this.compraForm.invalid || this.proveedorForm.invalid) {
      this.compraForm.markAllAsTouched();
      this.proveedorForm.markAllAsTouched();
      this.guardando = false
      this.dataService.notify("Complete todos los campos", "Error", this.alertType.error);
      return;

    }

    if (this.data) {
      this.actualizarCompra()

    } else {
      this.guardarCompra()

    }


  }

  validateFields(): boolean {
    return this.proveedor.ruc && this.compra.fectra && this.compra.serie && this.compra.numero !== null;
  }

  onSubmit(): void {
    this.submitted = true;
    if (this.validateFields()) {
      //console.log('Form Submitted!', this.compra);
    }
  }

  formatNumber(any) { return any }

  eliminarDocumento(index: number) {
    this.detallesDoc.removeAt(index);
    this.updateDetallesDocDataSource();
    // this.updateSumaTotalesOtros();

  }

  calcular(index: number): void {
    const detalle = this.detalles.at(index);

    // Usar parseFloat para asegurarse de convertir correctamente strings con decimales
    const cantidad = parseFloat(detalle.get('cantidad').value) || 0;
    const precio = parseFloat(detalle.get('precio').value) || 0;
    const igv = parseFloat(detalle.get('igv').value) || 0;

    // Calcular subtotal sin IGV
    const subtotal1 = cantidad * precio;

    // IGV por línea
    const igv_unit = (subtotal1 * igv) / 100;

    // Precio real con IGV
    const precioreal = precio * (1 + igv / 100);

    // Subtotal con IGV
    const subtotal2 = subtotal1 + igv_unit;

    // Asignar valores redondeados (2 decimales)
    detalle.patchValue({
      subtotal1: +subtotal1.toFixed(2),
      igv_unit: +igv_unit.toFixed(2),
      precioreal: +precioreal.toFixed(2),
      subtotal2: +subtotal2.toFixed(2)
    });

    this.recalcularTotales(); // Método para actualizar totales generales
  }

  actualizarDesdePrecioReal(index: number): void {
    const detalle = this.detalles.at(index);

    const precioreal = +detalle.get('precioreal').value || 0;
    const igv = +detalle.get('igv').value || 0;
    const cantidad = +detalle.get('cantidad').value || 0;

    // Evita redondear aquí
    const precio = precioreal / (1 + igv / 100);
    const subtotal1 = cantidad * precio;
    const igv_unit = subtotal1 * igv / 100;
    const subtotal2 = subtotal1 + igv_unit;

    detalle.patchValue({
      precio: +precio.toFixed(4),
      subtotal1: +subtotal1.toFixed(2),
      igv_unit: +igv_unit.toFixed(2),
      subtotal2: +subtotal2.toFixed(2)
    }, { emitEvent: false });

    this.recalcularTotales();
  }

  recalcularTotales(): void {
    let total = 0;
    let valorcom = 0;
    let igv = 0;

    this.detalles.controls.forEach(ctrl => {
      total += +ctrl.get('subtotal2').value || 0;
      valorcom += +ctrl.get('subtotal1').value || 0;
      igv += +ctrl.get('igv_unit').value || 0;
    });

    // Redondear los valores sumados
    total = +total.toFixed(2);
    valorcom = +valorcom.toFixed(2);
    igv = +igv.toFixed(2);

    const tasapercepcion = +this.compraForm.get('tasapercepcion').value || 0;
    const percepcion = +(total * tasapercepcion / 100).toFixed(2);
    const totalper = +(total + percepcion).toFixed(2);

    this.compraForm.patchValue({
      valorcom: valorcom,
      igv: igv,
      total: total,
      percepcion: percepcion,
      totalper: totalper
    });
  }

  agregarDocumento() {
    const dialogRef = this.dialog.open(AddDocumentoCompraComponent, {
      width: '90vw',
      maxWidth: '1000px',
      disableClose: true
    });

    dialogRef.afterClosed().subscribe((docSeleccionado) => {
      if (docSeleccionado) {
        //console.log("Documento seleccionado:", docSeleccionado);
        const idcompra = this.compraForm.get('idcompra').value
        //console.log(idcompra);

        const nuevoDoc = this.createDocDetalle({
          ...docSeleccionado,
          idcompra: idcompra,
        });
        //console.log("Nuevo doc: ", nuevoDoc.value);
        this.detallesDoc.push(nuevoDoc);
        this.detallesDocAnteriores.push(nuevoDoc.value);
        this.updateDetallesDocDataSource();

        // this.updateSumaTotalesOtros();

      } else {
        console.log("No se recibio ningún documento");

      }
    })
  }

  // ============================================================================
  // VERSIÓN MEJORADA: Prorrateo proporcional por cantidad
  // ============================================================================

  updateSumaTotalesOtros() {
    const docsFA: FormArray = this.compraForm.get('detallesDoc') as FormArray;
    let suma = 0;

    if (docsFA && docsFA.length) {
      for (let i = 0; i < docsFA.length; i++) {
        const g = docsFA.at(i) as FormGroup;
        const valRaw = g.get('total') && g.get('total').value ? g.get('total').value : 0;
        const val = Number(valRaw) || 0;
        suma += val;
      }
    }

    // Redondeo a 2 decimales con toFixed
    this.sumatotalesotros = Number(suma.toFixed(2));
    console.log("Suma total de otros documentos: ", this.sumatotalesotros);

    // Prorratear proporcionalmente según cantidad
    this.proratearOtrosPorCantidad();
  }

  /**
   * Proratee el campo 'otros' proporcionalmente según la cantidad de cada detalle
   * Lógica: otros_i = (cantidad_i / suma_cantidades) × total_otros_docs
   */
  proratearOtrosPorCantidad() {
    const detallesFA: FormArray = this.compraForm.get('detalles') as FormArray;

    if (!detallesFA || detallesFA.length === 0) {
      console.warn('No hay detalles para prorratear');
      return;
    }

    const totalOtros = Number(this.sumatotalesotros) || 0;
    const numDetalles = detallesFA.length;

    // Si no hay nada que prorratear, poner 0 en todos
    if (totalOtros === 0) {
      this.resetearCampoOtros(detallesFA);
      return;
    }

    // PASO 1: Calcular suma total de cantidades
    let sumaCantidades = 0;
    const cantidades: number[] = [];

    for (let i = 0; i < numDetalles; i++) {
      const g = detallesFA.at(i) as FormGroup;
      const cantidadRaw = g.get('cantidad') && g.get('cantidad').value ? g.get('cantidad').value : 0;
      const cantidad = Number(cantidadRaw) || 0;
      cantidades.push(cantidad);
      sumaCantidades += cantidad;
    }

    console.log('Cantidades por detalle:', cantidades);
    console.log('Suma total de cantidades:', sumaCantidades);

    // Si la suma de cantidades es 0, distribuir equitativamente como fallback
    if (sumaCantidades === 0) {
      console.warn('⚠️ Suma de cantidades = 0. Distribuyendo equitativamente.');
      this.proratearOtrosEquitativamente(detallesFA, totalOtros);
      return;
    }

    // PASO 2: Calcular y asignar prorrateo proporcional
    let acumulado = 0;
    const otrosCalculados: number[] = [];

    for (let i = 0; i < numDetalles; i++) {
      const cantidad = cantidades[i];

      // Calcular proporción
      const proporcion = cantidad / sumaCantidades;

      // Calcular otros prorrateado
      let otrosDetalle: number;

      if (i === numDetalles - 1) {
        // Última línea: absorbe diferencia de redondeo
        otrosDetalle = Number((totalOtros - acumulado).toFixed(6));
      } else {
        otrosDetalle = Number((totalOtros * proporcion).toFixed(6));
      }

      otrosCalculados.push(otrosDetalle);
      acumulado += otrosDetalle;

      // Asignar al FormGroup
      const g = detallesFA.at(i) as FormGroup;
      if (g.get('otros')) {
        g.get('otros').setValue(otrosDetalle);
      }

      // Recalcular totales si existe el método
      if (this.calcular) {
        this.calcular(i);
      }

      // Log detallado (opcional, comentar en producción)
      console.log(
        `Detalle ${i + 1}: Cantidad=${cantidad.toFixed(2)} | ` +
        `Proporción=${(proporcion * 100).toFixed(2)}% | ` +
        `Otros=${otrosDetalle.toFixed(6)}`
      );
    }

    // Verificación de la suma (debe coincidir con totalOtros)
    const sumaVerificacion = otrosCalculados.reduce((acc, val) => acc + val, 0);
    const diferencia = Math.abs(totalOtros - sumaVerificacion);

    if (diferencia > 0.01) {
      console.warn(`⚠️ Diferencia en prorrateo: ${diferencia.toFixed(6)}`);
    } else {
      console.log(`✅ Prorrateo verificado. Total: ${sumaVerificacion.toFixed(2)}`);
    }

    // Actualizar vista
    if (this.updateDetallesDataSource) {
      this.updateDetallesDataSource();
    }
  }

  /**
   * Resetea el campo 'otros' a 0 en todos los detalles
   */
  private resetearCampoOtros(detallesFA: FormArray) {
    console.log('Reseteando campo "otros" a 0');

    for (let i = 0; i < detallesFA.length; i++) {
      const g = detallesFA.at(i) as FormGroup;
      if (g.get('otros')) {
        g.get('otros').setValue(0);
      }
      if (this.calcular) {
        this.calcular(i);
      }
    }

    if (this.updateDetallesDataSource) {
      this.updateDetallesDataSource();
    }
  }

  /**
   * Fallback: Distribuye equitativamente si no hay cantidades
   */
  private proratearOtrosEquitativamente(detallesFA: FormArray, total: number) {
    const n = detallesFA.length;
    const parte = Number((total / n).toFixed(6));
    let acumulado = 0;

    for (let i = 0; i < n; i++) {
      const g = detallesFA.at(i) as FormGroup;
      const asign = (i === n - 1) ? Number((total - acumulado).toFixed(6)) : parte;

      if (g.get('otros')) {
        g.get('otros').setValue(asign);
      }

      acumulado += asign;

      if (this.calcular) {
        this.calcular(i);
      }
    }

    if (this.updateDetallesDataSource) {
      this.updateDetallesDataSource();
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
