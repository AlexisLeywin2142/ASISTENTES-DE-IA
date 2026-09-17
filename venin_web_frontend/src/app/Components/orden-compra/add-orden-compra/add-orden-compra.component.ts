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
  detallesAnteriores: any[] = []; // Almacena los detalles originales antes de editar
  dataSource: MatTableDataSource<FormGroup>;
  aprobaciones: any[] = [];
  loadingOrdenCompra: boolean = false;
  listaProveedores: any[] = [];
  monedas: any[] = [];
  tiposDocIdentidad: any[] = [];
  condicionesPago: string[] = ['Contado', 'Crédito'];
  isreadonly: boolean = false;
  guardando: boolean = false;

  private resizingColumn: HTMLElement | null = null;
  private startX: number = 0;
  private startWidth: number = 0;

  constructor(private fb: FormBuilder, private dataService: DataService, public dialog: MatDialog,
    public dialogRef: MatDialogRef<AddOrdenCompraComponent>,
    @Inject(MAT_DIALOG_DATA) public data: any
  ) {
    this.ordenCompraForm = this.fb.group({
      idordencompra: [null],
      numero: ['', [Validators.maxLength(10)]],
      idpersonal: [null, Validators.required],
      solicitante: [null, [Validators.required, Validators.maxLength(150)]],
      solicitante_tipodoc: ['1'],
      documen: ['ODC'],
      doc_solicitante: ['', Validators.required],
      area_solicitante: ['', [Validators.maxLength(50)]],
      idproveedor: [null, Validators.required],
      proveedor: ['', [Validators.required, Validators.maxLength(150)]],
      proveedor_tipodoc: ['1'],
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
      detalles: this.fb.array([]) // Aquí podrías agregar un FormArray para manejar los detalles
    });
    this.dataSource = new MatTableDataSource(this.getFormGroups());
    this.isreadonly = data && data.isreadonly || false;
    this.guardando = false;
    this.tiposDocIdentidad = dataService.getTipoDocIdentidad();
  }

  ngOnInit() {
    this.getMonedas();
    if (this.data) {
      this.getOrdenCompra();
      //this.GetAprobaciones();
    }

  }

  getDetails() {
    this.dataService.GetFromValue('orden_compra_det', 'orden', this.data.idordencompra).subscribe(
      (res) => {
        console.log("Detalles", res);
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
        //console.log(error.error);
        this.dataService.notify(error.error.detail, "Error", this.dataService.alertType.error);
      })
  }

  getOrdenCompra() {
  this.guardando = true
    this.dataService.GetFromId("orden_compra", this.data.id).subscribe((res) => {
      console.log("Orden de Compra", res);
      this.ordenCompraForm.patchValue({
        idordencompra: res.idordencompra,
        numero: res.numero,
        fecha: res.fecha,
        idpersonal: res.idpersonal.idpersonal,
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

    }, (error) => {this.guardando = false; }, () => { this.GetAprobaciones(); })
  }

  getMonedas() {
    this.dataService.GetSimple(this.dataService.api.moneda).subscribe(
      (res) => {
        console.log("Monedas", res);
        this.monedas = res;
      }, (error) => {
        console.log(error.error);

      }
    )
  }

  getCondicionesPago() {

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
    // document.getElementById('frmfactura').style.overflow = 'auto';
    // document.body.style.overflow = '';
    const articulo = data.articulo;
    const precio = data.precio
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
      console.log("Detalle", detalle.value);

      this.detalles.push(detalle);
      this.updateDataSource();

    } else {
      console.log("articlo no sleccionado");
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
    this.ordenCompraForm.patchValue({ total });
    let _valvta = (Math.round((total / 1.18) * 100) / 100);

    let _igv = this.ordenCompraForm.get('igv').value;
    let _igvi = Math.round((_valvta * _igv / 100) * 100) / 100;

    const valvta = _valvta.toFixed(3)
    const igvi = _igvi.toFixed(3)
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
        console.log("Tipo de cambio", res);

        this.ordenCompraForm.patchValue({ tcambio: res.venta });
      }
      ).catch((error) => {
        console.error("Error al obtener el tipo de cambio", error);
      }
      );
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
      console.log('Formulario válido', this.ordenCompraForm.value);
      if (this.ordenCompraForm.get('idordencompra').value) {
        this.editarOrden();
      } else {
        this.enviarOrden();
      }
    } else {
      console.log('Formulario inválido', this.ordenCompraForm.value);
      if (!this.ordenCompraForm.get("idpersonal").value) {
        this.dataService.notify("Seleccione una solicitud de requerimiento", "Atencion", this.dataService.alertType.info)
        return
      }
      this.dataService.notify("Faltan datos", "Atencion", this.dataService.alertType.info)
    }
  }


  enviarOrden() {
    this.guardando = true;
    this.dataService.Post("orden_compra", this.ordenCompraForm.value).pipe(
      switchMap((response: any) => {
        const idordencompra = response && response.idordencompra ? response.idordencompra : null; // Sin `?.`

        if (!idordencompra) {
          throw new Error('No se recibió el idordencompra');
        }

        const detallesControl = this.ordenCompraForm.get('detalles');
        const detalles = detallesControl ? detallesControl.value.map((detalle: any) => ({
          ...detalle,
          idorden: idordencompra // Se añade el ID recibido
        })) : [];

        const detallesNuevos = detalles.filter(det => !det.id_det);
        const detallesExistentes = detalles.filter(det => det.id_det);


        const postRequests = detallesNuevos.map(det => this.enviarOrdenCompraDetalle(det)); // POST
        const putRequests = detallesExistentes.map(det => this.actualizarOrdenCompraDetalle(det)); // PUT

        // Ejecutar en paralelo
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
    console.log("Editando orden", this.ordenCompraForm.value);

    this.dataService.Put("orden_compra", idordencompra, this.ordenCompraForm.value).pipe(
      switchMap((response: any) => {
        const idordencompra = response && response.idordencompra ? response.idordencompra : null; // Sin `?.`

        if (!idordencompra) {
          throw new Error('No se recibió el idordencompra');
        }

        const detallesControl = this.ordenCompraForm.get('detalles');
        const detalles = detallesControl ? detallesControl.value.map((detalle: any) => ({
          ...detalle,
          idorden: idordencompra // Se añade el ID recibido
        })) : [];

        const detallesNuevos = detalles.filter(det => !det.id_det);
        const detallesExistentes = detalles.filter(det => det.id_det);
        const detallesEliminados = this.detallesAnteriores.filter(detAnterior =>
          !detalles.some(detActual => detActual.id_det === detAnterior.id_det)
        );


        const postRequests = detallesNuevos.map(det => this.enviarOrdenCompraDetalle(det)); // POST
        const putRequests = detallesExistentes.map(det => this.actualizarOrdenCompraDetalle(det)); // PUT
        const deleteRequests = detallesEliminados.map(det => this.eliminarOrdenCompraDetalle(det.id_det)); // DELETE

        // Ejecutar en paralelo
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
      console.log("Aprobaciones: ", r);

      this.aprobaciones = r;
    })
  }

  verListaSolicitudes() {
    const dialogRef = this.dialog.open(SelectSolicitudRequerimientoComponent, {
      width: '90vw',
      maxWidth: '1000px',
    });

    dialogRef.afterClosed().subscribe((solicitudSeleccionada) => {
      if (solicitudSeleccionada) {
        this.ordenCompraForm.patchValue({
          referencia: solicitudSeleccionada.referencia,
          total: solicitudSeleccionada.total,
          fecha: solicitudSeleccionada.fecha,
          idsucursal: this.idsucursal,
          fecha_entrega: solicitudSeleccionada.fecha_entrega,
          org_compras: solicitudSeleccionada.org_compras,
          grupo_compras: solicitudSeleccionada.grupo_compras,
          sociedad: solicitudSeleccionada.sociedad,
          cond_pago: solicitudSeleccionada.cond_pago,
          moneda: solicitudSeleccionada.moneda,
          tcambio: solicitudSeleccionada.tcambio,
          motivo: solicitudSeleccionada.motivo,
          solicitante: solicitudSeleccionada.solicitante,
          doc_solicitante: solicitudSeleccionada.doc_solicitante,
          solicitante_tipodoc: solicitudSeleccionada.solicitante_tipodoc,
          idpersonal: solicitudSeleccionada.idpersonal.idpersonal,
          idproveedor: solicitudSeleccionada.idproveedor ? solicitudSeleccionada.idproveedor.idproveedor : null,
          proveedor: solicitudSeleccionada.proveedor,
          proveedor_tipodoc: solicitudSeleccionada.proveedor_tipodoc,
          proveedor_ruc: solicitudSeleccionada.proveedor_ruc,
          proveedor_direccion: solicitudSeleccionada.proveedor_direccion,
          proveedor_telefono: solicitudSeleccionada.proveedor_telefono,
          proveedor_email: solicitudSeleccionada.proveedor_email,
          contacto: solicitudSeleccionada.contacto,
          area_solicitante: solicitudSeleccionada.area_solicitante,
          //proveedor: solicitudSeleccionada.proveedor,//demas valores...
        });
        solicitudSeleccionada.detalles.forEach(det => {
          let detalle = this.createDetalle();
          detalle.patchValue({
            idproduct: det.idproduct.idproduct,
            nombreproducto: det.idproduct.nombre,
            cantidad: det.cantidad,
            valorunit: det.valorunit,
            unidad: det.idproduct.unidad.unidad,
            texto: det.texto,
            impneto: det.impneto
          });
          console.log("Detalle", detalle.value);

          this.detalles.push(detalle);
        });
      }
    });
  }

  onSearch(event: { term: string, items: any[] }) {
    const term = event.term;
    this.loadingOrdenCompra = true;
    if (term.length < 1) {
      this.listaProveedores = [];
      this.loadingOrdenCompra = false;
      return;
    }

    // Llamada al servicio para hacer la búsqueda en la API
    this.dataService.GetFromValue("proveedor", "like", term).subscribe(
      (data) => {
        console.log(data);

        this.listaProveedores = data;
        this.loadingOrdenCompra = false;
      },
      (error) => {
        console.error(error);
        this.loadingOrdenCompra = false;
      }
    );
  }

  onSelectOrden(proveedor: any) {

    if (proveedor) {
      this.ordenCompraForm.patchValue({
        idproveedor: proveedor.idprovee,
        proveedor: proveedor.razonsocial,
        proveedor_tipodoc: proveedor.tip_iden,
        proveedor_ruc: proveedor.ruc,
        proveedor_direccion: proveedor.direccion,
        contacto: proveedor.contacto,
        proveedor_telefono: proveedor.telefono,
        proveedor_email: proveedor.email,

      });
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
