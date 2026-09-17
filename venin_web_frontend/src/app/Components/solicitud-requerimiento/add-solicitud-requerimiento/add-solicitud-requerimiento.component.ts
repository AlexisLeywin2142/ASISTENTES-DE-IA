import { Component, Inject, OnInit, ViewChild, ViewEncapsulation } from '@angular/core';
import { FormGroup, FormBuilder, Validators, FormArray } from '@angular/forms';
import { MatDialogRef, MAT_DIALOG_DATA, MatTableDataSource } from '@angular/material';
import { DataService } from 'src/app/Service/data.service';
import { ArticuloDialogComponent } from '../../articulo/articulo-dialog/articulo-dialog.component';
import { Articulo } from 'src/app/Models/articulo/articulo';
import { ALertOption } from 'src/app/Models/alert/alert-option';
import { forkJoin, Observable } from 'rxjs';
import { switchMap } from 'rxjs/operators';

@Component({
  selector: 'app-add-solicitud-requerimiento',
  templateUrl: './add-solicitud-requerimiento.component.html',
  styleUrls: ['./add-solicitud-requerimiento.component.css']
})
export class AddSolicitudRequerimientoComponent implements OnInit {
  @ViewChild(ArticuloDialogComponent, null) newarticulo: ArticuloDialogComponent;
  solicitudForm: FormGroup;
  displayedColumns: string[] = [
    'item', 'producto', 'cantidad', 'unidad', 'valorunit', 'texto', 'impneto', 'acciones'
  ];
  AprobacionesColumns: string[] = ['documento', 'aprobador', 'estado', 'fecha_aprobacion'];
  idsucursal: number = parseInt(this.dataService.getSucursalId());
  dataSource: MatTableDataSource<FormGroup>;
  detallesAnteriores: any[] = []; // Almacena los detalles originales antes de editar
  aprobaciones: any[] = [];
  loadingSolicitante: boolean = false;
  listaSolicitantes: any[] = [];
  monedas: any[] = [];
  isreadonly: boolean = false;
  guardando:boolean = false;
  constructor(private fb: FormBuilder, private dataService: DataService,
    public dialogRef: MatDialogRef<AddSolicitudRequerimientoComponent>,
    @Inject(MAT_DIALOG_DATA) public data: any
  ) {
    this.solicitudForm = this.fb.group({
      idsolicitud: [null],
      numero: ['', [Validators.maxLength(10)]],
      fecha: [new Date().toISOString().substring(0, 10), Validators.required],
      idpersonal: [null, Validators.required],
      solicitante: [null, [Validators.required, Validators.maxLength(150)]],
      solicitante_tipodoc: ['1'],
      documen: ['SRE'],
      proveedor_direccion: ['', [Validators.maxLength(150)]],
      contacto: [''],
      doc_solicitante: ['', Validators.required],
      area_solicitante: ['', [Validators.maxLength(50)]],
      idproveedor: [null],
      nom_proveedor: [''],
      proveedor_tipodoc: ['1'],
      proveedor_ruc: [''],
      motivo: ['', Validators.maxLength(500)],
      estado_liberacion: [{ value: 'pendiente', disabled: true }],
      serie: ['0001', [Validators.maxLength(4)]],
      moneda: ['', [Validators.maxLength(3)]],
      tcambio: ['', [Validators.min(0)]],
      referencia: ['', [Validators.maxLength(100)]],
      total: ['', [Validators.min(0)]],
      idsucursal: [this.idsucursal],
      detalles: this.fb.array([])
    });
    this.dataSource = new MatTableDataSource(this.getFormGroups());
    this.isreadonly = data && data.isreadonly || false;

  }

  ngOnInit() {
    this.getMonedas()
    if (this.data) {
      this.getSolicitud();
    }
  }

  getSolicitud() {
    this.guardando = true;
    this.dataService.GetFromId("solicitud_compra", this.data.id).subscribe((res) => {
      console.log("Solicitud", res);
      this.solicitudForm.patchValue({
        idsolicitud: res.idsolicitud,
        numero: res.numero,
        fecha: res.fecha,
        idpersonal: res.idpersonal.idpersonal,
        solicitante: res.solicitante,
        solicitante_tipodoc: res.solicitante_tipodoc,
        doc_solicitante: res.doc_solicitante,
        area_solicitante: res.area_solicitante,
        idproveedor: res.idproveedor ? res.idproveedor.idproveedor : null,
        nom_proveedor: res.proveedor,
        proveedor_tipodoc: res.proveedor_tipodoc,
        proveedor_ruc: res.proveedor_ruc,
        motivo: res.motivo,
        estado_liberacion: res.estado_liberacion,
        serie: res.serie,
        moneda: res.moneda,
        tcambio: res.tcambio,
        referencia: res.referencia,
        total: res.total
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
            impneto: parseFloat(detalle.valorunit) * parseFloat(detalle.cantidad)
          });
          this.detalles.push(detalleForm);
          this.detallesAnteriores.push(detalle);
        });
        this.updateDataSource();
      }
      if (this.solicitudForm.get('estado_liberacion').value === 'rechazado') {
        this.isreadonly = true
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

  createDetalle(): FormGroup {
    return this.fb.group({
      id_det: [null],
      item: [null],
      idproduct: ['', Validators.required],
      nombreproducto: [''],
      cantidad: [null, [Validators.min(1), Validators.maxLength(12)]],
      unidad: [''],
      valorunit: [null, Validators.min(0)],
      texto: [''],
      grupo_art: [''],
      impneto: [null, Validators.min(0)]
    });
  }


  get detalles(): FormArray {
    return this.solicitudForm.get('detalles') as FormArray;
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
    const precio = data.precio
    if (articulo.idproduct != undefined && precio.preventa != undefined) {
      let detalle = this.createDetalle();
      detalle.patchValue({
        idproduct: articulo.idproduct,
        nombreproducto: articulo.nombre,
        unidad: precio.unidad.unidad,
        cantidad: precio.cantidad,
        valorunit: precio.preventa,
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

    // Redondeamos a dos decimales y lo devolvemos a número
    total = parseFloat(total.toFixed(3));

    this.solicitudForm.patchValue({ total });
  }


  onInputChangeCantidad(event: any, index: number) {
    const cantidad = event.target.value;
    const valorunit = this.detalles.at(index).get('valorunit').value;
    const impneto = (valorunit * cantidad).toFixed(3);
    this.detalles.at(index).patchValue({ impneto });
    this.calcularTotal();
  }

  onInputChangeValorUnit(event: any, index: number) {
    const valorunit = event.target.value;
    const cantidad = this.detalles.at(index).get('cantidad').value;
    const impneto = (valorunit * cantidad).toFixed(3);
    this.detalles.at(index).patchValue({ impneto });
    this.calcularTotal();
  }

  onMonedaChange(event: any) {
    const moneda = event;
    const fecha = this.solicitudForm.get('fecha').value;
    if (moneda === 'PEN') {
      this.solicitudForm.patchValue({ tcambio: 1 });
    } else {

      this.dataService.GetTipoCambio(fecha).then((res) => {
        console.log("Tipo de cambio", res);

        this.solicitudForm.patchValue({ tcambio: res.venta });
      }
      ).catch((error) => {
        console.error("Error al obtener el tipo de cambio", error);
      }
      );
    }



  }

  close() {
    this.dialogRef.close();
  }

  save(): void {
    this.solicitudForm.markAllAsTouched();
    if (this.solicitudForm.valid && this.detalles.length > 0) {
      console.log('Formulario válido', this.solicitudForm.value);
      if (this.solicitudForm.get('idsolicitud').value) {
        this.editarSolicitud();
      } else {
        this.enviarSolicitud();
      }
    } else {
      console.log('Formulario inválido', this.solicitudForm.value);
    }
  }

  enviarSolicitud() {
    this.guardando = true;
    this.dataService.Post("solicitud_compra", this.solicitudForm.value).pipe(
      switchMap((response: any) => {
        const idsolicitud = response && response.idsolicitud ? response.idsolicitud : null; 

        if (!idsolicitud) {
          throw new Error('No se recibió el idsolicitud');
        }

        const detallesControl = this.solicitudForm.get('detalles');
        const detalles = detallesControl ? detallesControl.value.map((detalle: any) => ({
          ...detalle,
          idsolicitud
        })) : [];

        const detallesNuevos = detalles.filter(det => !det.id_det);
        const detallesExistentes = detalles.filter(det => det.id_det);



        const postRequests = detallesNuevos.map(det => this.enviarSolicitudDetalle(det)); // POST
        const putRequests = detallesExistentes.map(det => this.actualizarSolicitudDetalle(det)); // PUT

        return forkJoin([...postRequests, ...putRequests]);
      })
    ).subscribe({
      next: () => {
        this.guardando = false;
        this.detallesAnteriores = []; // Limpiar detalles anteriores
        this.dataService.notify('Solicitud guardada con detalles', "Éxito", this.dataService.alertType.success, new ALertOption(), () => { this.close(); });
      },
      error: (err) => {
        this.guardando = false;
        console.error('Error en la solicitud:', err);
        this.dataService.notify('Error al enviar la solicitud', "Error", this.dataService.alertType.error, new ALertOption(), () => { this.close(); });
      }
    });
  }


  editarSolicitud() {
    this.guardando = true
    let idsolicitud = this.solicitudForm.get('idsolicitud').value;
    if (!idsolicitud) {
      this.dataService.notify('No se puede editar la solicitud', "Error", this.dataService.alertType.error);
      return;
    }
    this.dataService.Put("solicitud_compra", idsolicitud, this.solicitudForm.value).pipe(
      switchMap((response: any) => {
        const idsolicitud = response && response.idsolicitud ? response.idsolicitud : null; // Sin `?.`

        if (!idsolicitud) {
          throw new Error('No se recibió el idsolicitud');
        }

        const detallesControl = this.solicitudForm.get('detalles');
        const detalles = detallesControl ? detallesControl.value.map((detalle: any) => ({
          ...detalle,
          idsolicitud
        })) : [];

        const detallesNuevos = detalles.filter(det => !det.id_det);
        const detallesExistentes = detalles.filter(det => det.id_det);
        const detallesEliminados = this.detallesAnteriores.filter(detAnterior =>
          !detalles.some(detActual => detActual.id_det === detAnterior.id_det)
        );

        const postRequests = detallesNuevos.map(det => this.enviarSolicitudDetalle(det)); // POST
        const putRequests = detallesExistentes.map(det => this.actualizarSolicitudDetalle(det)); // PUT
        const deleteRequests = detallesEliminados.map(det => this.eliminarSolicitudDetalle(det.id_det)); // DELETE


        return forkJoin([...postRequests, ...putRequests, ...deleteRequests]);
      })
    ).subscribe({
      next: () => {
        this.guardando = false;
        this.detallesAnteriores = []; 
        this.dataService.notify('Solicitud guardada con detalles', "Éxito", this.dataService.alertType.success, new ALertOption(), () => { this.close(); });
      },
      error: (err) => {
        this.guardando = false;
        console.error('Error en la solicitud:', err);
        this.dataService.notify('Error al actualizar la solicitud', "Error", this.dataService.alertType.error, new ALertOption(), () => { this.close(); });
      }
    });
  }


  enviarSolicitudDetalle(det: any): Observable<any> {
    return this.dataService.Post("solicitud_compra_det", det);
  }

  actualizarSolicitudDetalle(det: any): Observable<any> {
    return this.dataService.Put("solicitud_compra_det", det.id_det, det);
  }

  eliminarSolicitudDetalle(id_det: number): Observable<any> {
    return this.dataService.Delete("solicitud_compra_det", id_det.toString());
  }

  GetAprobaciones() {
    this.dataService.GetFromValue("aprobaciones_documento", "solicitud_req", this.solicitudForm.get('idsolicitud').value).subscribe(r => {
      console.log("Aprobaciones: ", r);

      this.aprobaciones = r;
    })

  }



  buscarSolicitante() {
    const documento_solicitante = this.solicitudForm.get('doc_solicitante').value;
    if (documento_solicitante === '') {
      this.dataService.notify('Ingrese el documento del solicitante', "Error", this.dataService.alertType.error);
      return;
    } else {
      this.dataService.GetFromValue("personal", "documento", documento_solicitante).subscribe((res) => {
        console.log("Personal", res);
        if (res.length > 0) {
          this.solicitudForm.patchValue({
            idpersonal: res[0].idpersonal,
            solicitante: res[0].nombre,
            solicitante_tipodoc: res[0].tipodocumento,
            doc_solicitante: res[0].documento
          })
        } else {
          this.dataService.notify('No se encontró el solicitante', "Error", this.dataService.alertType.error);
        }
      }, (error) => {
        this.dataService.notify(error.error.detail, "Error", this.dataService.alertType.error);
      })

    }
  }

  onSearch(event: { term: string, items: any[] }) {
    const term = event.term;
    this.loadingSolicitante = true;
    if (term.length < 1) {
      this.listaSolicitantes = [];
      this.loadingSolicitante = false;
      return;
    }

    // Llamada al servicio para hacer la búsqueda en la API
    this.dataService.GetFromValue("personal", "like", term).subscribe(
      (data) => {
        console.log(data);

        this.listaSolicitantes = data;
        this.loadingSolicitante = false;
      },
      (error) => {
        console.error(error);
        this.loadingSolicitante = false;
      }
    );
  }

  onSelectSolicitante(solicitante: any) {

    if (solicitante) {
      this.solicitudForm.patchValue({
        idpersonal: solicitante.idpersonal,
        solicitante: solicitante.nombre,
        solicitante_tipodoc: solicitante.tipodocumento,
        doc_solicitante: solicitante.documento
      });
    }

  }
}
