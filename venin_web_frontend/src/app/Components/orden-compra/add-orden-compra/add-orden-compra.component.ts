import { Component, Inject, OnInit, ViewChild } from '@angular/core';
import { FormGroup, FormBuilder, Validators, FormArray } from '@angular/forms';
import { MatTableDataSource, MatDialogRef, MAT_DIALOG_DATA, MatDialog } from '@angular/material';
import { Articulo } from 'src/app/Models/articulo/articulo';
import { DataService } from 'src/app/Service/data.service';
import { ArticuloDialogComponent } from '../../articulo/articulo-dialog/articulo-dialog.component';
import { forkJoin, Observable } from 'rxjs';
import { switchMap } from 'rxjs/operators';
import { ALertOption } from 'src/app/Models/alert/alert-option';
import { SelectSolicitudRequerimientoComponent } from '../select-solicitud-requerimiento/select-solicitud-requerimiento.component';
import * as moment from 'moment';
import { AuthService } from 'src/app/Service/auth.service';

@Component({
  selector: 'app-add-orden-compra',
  templateUrl: './add-orden-compra.component.html',
  styleUrls: ['./add-orden-compra.component.css']
})
export class AddOrdenCompraComponent implements OnInit {
  @ViewChild(ArticuloDialogComponent, null) newarticulo: ArticuloDialogComponent;
  ordenCompraForm: FormGroup;
  displayedColumns: string[] = [
    'item', 'producto', 'cantidad', 'unidad', 'valorunit', 'texto', 'impneto', 'acciones'
  ];
  AprobacionesColumns: string[] = ['documento', 'aprobador', 'estado', 'fecha_aprobacion'];
  
  idsucursal: number = parseInt(this.dataService.getSucursalId());
  detallesAnteriores: any[] = [];
  dataSource: MatTableDataSource<FormGroup>;
  aprobaciones: any[] = [];
  loadingOrdenCompra: boolean = false;
  listaProveedores: any[] = [];
  monedas: any[] = [];
  tiposDocIdentidad: any[] = [];
  tipodocs: any[] = []; 
  condicionesPago: string[] = ['Contado', 'Crédito'];
  isreadonly: boolean = false;
  guardando: boolean = false;

  // Variables necesarias que faltaban
  funcion: Function;
  isShow: boolean = false;
  isenabled: boolean = true;
  fechaHoraActual: Date = new Date();
  usuario: any;

  constructor(private fb: FormBuilder, private dataService: DataService, public dialog: MatDialog,
    public dialogRef: MatDialogRef<AddOrdenCompraComponent>,
    @Inject(MAT_DIALOG_DATA) public data: any,
    private auth: AuthService // Se inyecta AuthService
  ) {
    const idPersonalActual = this.dataService.getPersonalId(); 
    this.ordenCompraForm = this.fb.group({
      idordencompra: [null],
      numero: ['', [Validators.maxLength(10)]],
      idpersonal: [idPersonalActual, Validators.required],
      solicitante: ['', [Validators.maxLength(150)]], // Se llena dinámicamente en show()
      solicitante_tipodoc: ['1'],
      documen: ['ODC'],
      doc_solicitante: [''],
      area_solicitante: ['', [Validators.maxLength(50)]],
      idproveedor: [null], 
      proveedor: ['', [Validators.required, Validators.maxLength(150)]],
      proveedor_tipodoc: ['6'],
      proveedor_ruc: ['', Validators.required],
      sociedad: ['', [Validators.maxLength(20)]],
      cond_pago: ['', [Validators.maxLength(20), Validators.required]],
      fecha_entrega: [null],
      proveedor_direccion: ['', [Validators.maxLength(150)]],
      contacto: [''],
      proveedor_telefono: ['', [Validators.maxLength(20)]],
      proveedor_email: ['', [Validators.maxLength(100)]],
      dias_entrega: [0],
      lugar_entrega: [''],
      serie: ['0001', [Validators.maxLength(4)]],
      fecha: [new Date().toISOString().substring(0, 10), Validators.required],
      moneda: ['PEN', [Validators.maxLength(3)]],
      tcambio: ['1', [Validators.min(0)]],
      idsucursal: [this.idsucursal],
      estado_liberacion: ['pendiente', [Validators.maxLength(9)]],
      referencia: ['', [Validators.maxLength(100)]],
      valvta: ['', [Validators.min(0)]],
      igv: [18, [Validators.min(0)]],
      igvi: ['', [Validators.min(0)]],
      total: ['', [Validators.min(0)]],
      detalles: this.fb.array([])
    });
    this.dataSource = new MatTableDataSource(this.getFormGroups());
    this.isreadonly = data && data.isreadonly || false;
    this.isenabled = !this.isreadonly;
    this.guardando = false;
    this.tiposDocIdentidad = dataService.getTipoDocIdentidad();
  }

  ngOnInit() {
    this.getMonedas();
    this.getTipodoc();
    if (this.data) {
      this.getOrdenCompra();
    }
  }

  public show(affterfunction: Function = null) {
    this.funcion = affterfunction;
    this.isShow = true;
    this.isenabled = !this.isreadonly;

    if (this.isenabled) {
      const idPersonalActual = this.dataService.getPersonalId();

      this.ordenCompraForm.patchValue({
        idpersonal: idPersonalActual,
        documen: 'ODC',
        cond_pago: 'Contado',
        moneda: 'PEN',
        tcambio: '1',
        fecha: moment(this.fechaHoraActual).format('YYYY-MM-DD'),
        estado_liberacion: 'pendiente'
      });
      
      if (idPersonalActual) {
        this.dataService.GetFromId('personal', idPersonalActual.toString()).subscribe(
          (personalData: any) => {
            if (personalData) {
              this.ordenCompraForm.patchValue({
                solicitante: personalData.nombre,
                doc_solicitante: personalData.documento,
                solicitante_tipodoc: personalData.tipodocumento ? personalData.tipodocumento.toString() : '1'
              });
            }
          },
          (error) => {
            console.error("Error al obtener datos del personal:", error);
          }
        );
      }
    }

    this.ordenCompraForm.patchValue({
      igv: 18
    });

    this.detallesAnteriores = [];

    setTimeout(async () => {
      this.guardando = true;
      this.usuario = this.auth.getCurrentUser();

      if (!this.isenabled) {
        this.getOrdenCompra();
      } else {
        this.getTipodoc(); 
      }

      this.getMonedas();
      this.guardando = false;
    }, 10);
  }

  getTipodoc() {
    this.dataService.GetSimple(this.dataService.api.tipodocumento).subscribe(r => {
      this.tipodocs = r;
    });
  }

  async GetCliente() {
    const rucProveedor = this.ordenCompraForm.get('proveedor_ruc').value;
    if (!rucProveedor) {
        this.dataService.notify("Ingrese un RUC/DNI para buscar", "Atención", this.dataService.alertType.info);
        return;
    }

    await this.dataService.AsyncGetFromValue(this.dataService.api.proveedor, 'ruc', rucProveedor).then(async r => {
      if (r.length < 1) {
        await this.dataService.Consulta('ruc', rucProveedor).then(res => {
          if (res.result != 0 && res.message.razon_social != null) {
            this.ordenCompraForm.patchValue({
              proveedor: res.message.razon_social,
              proveedor_direccion: res.message.domicilio_fiscal,
              proveedor_tipodoc: rucProveedor.length > 8 ? '6' : '1'
            });
          } else {
            this.dataService.notify("Proveedor no encontrado en SUNAT", "Error", this.dataService.alertType.warning, new ALertOption());
          }
        }).catch(e => { this.dataService.notify("No se pudo conectar a SUNAT", "Error", this.dataService.alertType.warning, new ALertOption()) });
      } else {
        const dataProv = r[0];
        this.ordenCompraForm.patchValue({
          idproveedor: dataProv.idprovee,
          proveedor: dataProv.razonsocial,
          proveedor_ruc: dataProv.ruc,
          proveedor_tipodoc: dataProv.tip_iden ? dataProv.tip_iden.toString() : '6',
          proveedor_direccion: dataProv.direccion,
          proveedor_telefono: dataProv.telefono,
          proveedor_email: dataProv.email,
          contacto: dataProv.contacto
        });
      }
    }, e => {
      this.dataService.notify("Error de búsqueda", "Error", this.dataService.alertType.error);
      console.log(e);
    });
  }

  getDetails() {
    this.dataService.GetFromValue('orden_compra_det', 'orden', this.data.idordencompra).subscribe(
      (res) => {
        if (res) {
          res.forEach((detalle: any) => {
            let detalleForm = this.createDetalle();
            detalleForm.patchValue({
              id_det: detalle.id_det,
              item: detalle.item,
              idproduct: detalle.idproduct.idproduct,
              nombreproducto: detalle.idproduct.nombre,
              cantidad: detalle.cantidad,
              unidad: detalle.unidad,
              valorunit: detalle.valorunit,
              texto: detalle.texto,
              grupo_art: detalle.grupo_art,
              impneto: parseFloat(detalle.valorunit) * parseFloat(detalle.cantidad)
            });
            this.detalles.push(detalleForm);
            this.detallesAnteriores.push(detalle);
          });
          this.updateDataSource();
        }
      }, (error) => {
        this.dataService.notify(error.error.detail, "Error", this.dataService.alertType.error);
      })
  }

  getOrdenCompra() {
    this.guardando = true
    this.dataService.GetFromId("orden_compra", this.data.id).subscribe((res) => {
      this.ordenCompraForm.patchValue({
        idordencompra: res.idordencompra,
        numero: res.numero,
        fecha: res.fecha,
        idpersonal: res.idpersonal ? res.idpersonal.idpersonal : null,
        solicitante: res.solicitante,
        solicitante_tipodoc: res.solicitante_tipodoc,
        doc_solicitante: res.doc_solicitante,
        area_solicitante: res.area_solicitante,
        contacto: res.contacto,
        idproveedor: res.idproveedor ? res.idproveedor.idprovee : null,
        proveedor: res.proveedor,
        proveedor_tipodoc: res.proveedor_tipodoc,
        proveedor_ruc: res.proveedor_ruc,
        proveedor_direccion: res.proveedor_direccion,
        proveedor_telefono: res.proveedor_telefono,
        proveedor_email: res.proveedor_email,
        sociedad: res.sociedad,
        cond_pago: res.cond_pago,
        estado_liberacion: res.estado_liberacion,
        serie: res.serie,
        moneda: res.moneda,
        tcambio: res.tcambio,
        referencia: res.referencia,
        valvta: res.valvta,
        igv: res.igv ? res.igv : 18,
        igvi: res.igvi,
        total: res.total,
        fecha_entrega: res.fecha_entrega,
        lugar_entrega: res.lugar_entrega,
        dias_entrega: res.dias_entrega
      });

      if (res.detalles.length > 0) {
        res.detalles.forEach((detalle: any) => {
          let detalleForm = this.createDetalle();
          detalleForm.patchValue({
            id_det: detalle.id_det,
            item: detalle.item,
            idproduct: detalle.idproduct.idproduct,
            nombreproducto: detalle.idproduct.nombre,
            cantidad: detalle.cantidad,
            unidad: detalle.unidad,
            valorunit: detalle.valorunit,
            texto: detalle.texto,
            grupo_art: detalle.grupo_art,
            impneto: (parseFloat(detalle.valorunit) * parseFloat(detalle.cantidad)).toFixed(3)
          });
          this.detalles.push(detalleForm);
          this.detallesAnteriores.push(detalle);
        });
        this.updateDataSource();
      }
      this.guardando = false;
    }, (error) => { this.guardando = false; }, () => { this.GetAprobaciones(); })
  }

  getMonedas() {
    this.dataService.GetSimple(this.dataService.api.moneda).subscribe(
      (res) => { this.monedas = res; },
      (error) => { console.log(error.error); }
    )
  }

  createDetalle(): FormGroup {
    return this.fb.group({
      id_det: [null],
      item: [null],
      idproduct: ['', Validators.required],
      nombreproducto: [''],
      cantidad: [null, Validators.min(1)],
      unidad: [''],
      valorunit: [null, Validators.min(0)],
      texto: [''],
      grupo_art: [''],
      impneto: [null, Validators.min(0)]
    });
  }

  get detalles(): FormArray {
    return this.ordenCompraForm.get('detalles') as FormArray;
  }

  addDetalle(): void {
    this.newarticulo.articulo = new Articulo()
    this.newarticulo.show();
    this.newarticulo.onArticuloSeleccionado = (data) => {
      this.agregarItemSeleccionado(data);
    };
  }

  agregarItemSeleccionado(data: { articulo: Articulo, precio: any }) {
    const articulo = data.articulo;
    const precio = data.precio;
    if (articulo.idproduct != undefined && precio.preventa != undefined) {
      let detalle = this.createDetalle();
      detalle.patchValue({
        idproduct: articulo.idproduct,
        nombreproducto: articulo.nombre,
        cantidad: precio.cantidad,
        valorunit: precio.preventa,
        unidad: precio.unidad.unidad,
        impneto: parseFloat(precio.preventa) * precio.cantidad
      });
      this.detalles.push(detalle);
      this.updateDataSource();
    }
  }

  removeDetalle(index: number): void {
    this.detalles.removeAt(index);
    this.updateDataSource();
  }

  getFormGroups(): FormGroup[] {
    return this.detalles.controls as FormGroup[];
  }

  updateDataSource(): void {
    this.dataSource.data = this.getFormGroups();
    this.calcularTotal()
  }

  calcularTotal() {
    let total = 0;
    this.detalles.controls.forEach((detalle: FormGroup) => {
      const impneto = detalle.get('impneto').value;
      if (impneto) {
        total += parseFloat(impneto);
      }
    });

    total = parseFloat(total.toFixed(3));
    this.ordenCompraForm.patchValue({ total });

    let _valvta = (Math.round((total / 1.18) * 100) / 100);
    let _igv = this.ordenCompraForm.get('igv').value;
    let _igvi = Math.round((_valvta * _igv / 100) * 100) / 100;

    const valvta = _valvta.toFixed(3);
    const igvi = _igvi.toFixed(3);
    
    this.ordenCompraForm.patchValue({ valvta: valvta });
    this.ordenCompraForm.patchValue({ igvi: igvi });
  }

  onMonedaChange(event: any) {
    const moneda = event;
    const fecha = this.ordenCompraForm.get('fecha').value;
    if (moneda === 'PEN') {
      this.ordenCompraForm.patchValue({ tcambio: 1 });
    } else {
      this.dataService.GetTipoCambio(fecha).then((res) => {
        this.ordenCompraForm.patchValue({ tcambio: res.venta }); 
      }).catch((error) => {
        console.error("Error al obtener el tipo de cambio", error);
      });
    }
  }

  onInputChangeCantidad(event: any, index: number) {
    const cantidad = parseFloat(event.target.value) || 0;
    const valorunit = parseFloat(this.detalles.at(index).get('valorunit').value) || 0;
    const impneto = parseFloat((valorunit * cantidad).toFixed(3));
    this.detalles.at(index).patchValue({ impneto });
    this.calcularTotal();
  }

  onInputChangeValorUnit(event: any, index: number) {
    const valorunit = parseFloat(event.target.value) || 0;
    const cantidad = parseFloat(this.detalles.at(index).get('cantidad').value) || 0;
    const impneto = parseFloat((valorunit * cantidad).toFixed(3));
    this.detalles.at(index).patchValue({ impneto });
    this.calcularTotal();
  }

  close() {
    this.dialogRef.close();
  }

  save(): void {
    this.ordenCompraForm.markAllAsTouched();
    if (this.ordenCompraForm.valid && this.detalles.length > 0) {
      if (this.ordenCompraForm.get('idordencompra').value) {
        this.editarOrden();
      } else {
        this.enviarOrden();
      }
    } else {
      this.dataService.notify("Complete los datos requeridos", "Atencion", this.dataService.alertType.info)
    }
  }

  enviarOrden() {
    this.guardando = true;
    this.dataService.Post("orden_compra", this.ordenCompraForm.value).pipe(
      switchMap((response: any) => {
        const idordencompra = response && response.idordencompra ? response.idordencompra : null;

        if (!idordencompra) {
          throw new Error('No se recibió el idordencompra');
        }

        const detallesControl = this.ordenCompraForm.get('detalles');
        const detalles = detallesControl ? detallesControl.value.map((detalle: any) => ({
          ...detalle,
          idorden: idordencompra
        })) : [];

        const detallesNuevos = detalles.filter(det => !det.id_det);
        const detallesExistentes = detalles.filter(det => det.id_det);

        const postRequests = detallesNuevos.map(det => this.enviarOrdenCompraDetalle(det));
        const putRequests = detallesExistentes.map(det => this.actualizarOrdenCompraDetalle(det));

        return forkJoin([...postRequests, ...putRequests]);
      })
    ).subscribe({
      next: () => {
        this.guardando = false;
        this.dataService.notify('Orden guardada con exito', "Éxito", this.dataService.alertType.success, new ALertOption(), () => { this.close(); });
      },
      error: (err) => {
        this.guardando = false;
        console.error('Error en la orden:', err);
        this.dataService.notify('Error al enviar la orden', "Error", this.dataService.alertType.error, new ALertOption(), () => { this.close(); });
      }
    });
  }

  editarOrden() {
    this.guardando = true;
    let idordencompra = this.ordenCompraForm.get('idordencompra').value;
    if (!idordencompra) {
      this.dataService.notify('No se puede editar la orden', "Error", this.dataService.alertType.error);
      return;
    }

    this.dataService.Put("orden_compra", idordencompra, this.ordenCompraForm.value).pipe(
      switchMap((response: any) => {
        const idordencompra = response && response.idordencompra ? response.idordencompra : null;

        if (!idordencompra) {
          throw new Error('No se recibió el idordencompra');
        }

        const detallesControl = this.ordenCompraForm.get('detalles');
        const detalles = detallesControl ? detallesControl.value.map((detalle: any) => ({
          ...detalle,
          idorden: idordencompra
        })) : [];

        const detallesNuevos = detalles.filter(det => !det.id_det);
        const detallesExistentes = detalles.filter(det => det.id_det);
        const detallesEliminados = this.detallesAnteriores.filter(detAnterior =>
          !detalles.some(detActual => detActual.id_det === detAnterior.id_det)
        );

        const postRequests = detallesNuevos.map(det => this.enviarOrdenCompraDetalle(det));
        const putRequests = detallesExistentes.map(det => this.actualizarOrdenCompraDetalle(det));
        const deleteRequests = detallesEliminados.map(det => this.eliminarOrdenCompraDetalle(det.id_det));

        return forkJoin([...postRequests, ...putRequests, ...deleteRequests]);
      })
    ).subscribe({
      next: () => {
        this.guardando = false;
        this.dataService.notify('Orden guardada con detalles', "Éxito", this.dataService.alertType.success, new ALertOption(), () => { this.close(); });
      },
      error: (err) => {
        this.guardando = false;
        console.error('Error en la orden:', err);
        this.dataService.notify('Error al enviar la orden', "Error", this.dataService.alertType.error, new ALertOption(), () => { this.close(); });
      }
    });
  }

  enviarOrdenCompraDetalle(det: any): Observable<any> {
    return this.dataService.Post("orden_compra_det", det);
  }

  actualizarOrdenCompraDetalle(det: any): Observable<any> {
    return this.dataService.Put("orden_compra_det", det.id_det, det);
  }

  eliminarOrdenCompraDetalle(id_det: number): Observable<any> {
    return this.dataService.Delete("orden_compra_det", id_det.toString());
  }

  GetAprobaciones() {
    this.dataService.GetFromValue("aprobaciones_documento", "orden_compra", this.ordenCompraForm.get('idordencompra').value).subscribe(r => {
      this.aprobaciones = r;
    })
  }
}