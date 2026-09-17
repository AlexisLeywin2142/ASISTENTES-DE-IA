import { Component, Inject, OnInit, ViewChild } from '@angular/core';
import { FormArray, FormBuilder, FormGroup, Validators } from '@angular/forms';
import { MAT_DIALOG_DATA, MatDialogRef, MatTableDataSource } from '@angular/material';
import { ArticuloDialogComponent } from '../../articulo/articulo-dialog/articulo-dialog.component';
import { DataService } from 'src/app/Service/data.service';
import { AddSolicitudRequerimientoComponent } from '../../solicitud-requerimiento/add-solicitud-requerimiento/add-solicitud-requerimiento.component';
import { forkJoin, Observable } from 'rxjs';
import { switchMap } from 'rxjs/operators';
import { ALertOption } from 'src/app/Models/alert/alert-option';
import { Articulo } from 'src/app/Models/articulo/articulo';

@Component({
  selector: 'app-add-orden-produccion',
  templateUrl: './add-orden-produccion.component.html',
  styleUrls: ['./add-orden-produccion.component.css']
})
export class AddOrdenProduccionComponent implements OnInit {
  @ViewChild(ArticuloDialogComponent, null) newarticulo: ArticuloDialogComponent;
  ordenForm: FormGroup;
  displayedColumnsSalida: string[] = [
    'item', 'producto', 'unidad', 'cantidad', 'acciones'
  ];

  // Columnas para Ingreso
  displayedColumnsIngreso: string[] = [
    'item', 'producto', 'unidad', 'produccion', 'mermas', 'fecha','acciones'
  ];

  // DataSources que usan FormGroup[] (es decir, los controles del FormArray)
  dataSourceSalida: MatTableDataSource<FormGroup>;
  dataSourceIngreso: MatTableDataSource<FormGroup>;
  detallesAnterioresIngreso: any[] = []
  detallesAnterioresSalida: any[] = []
  idsucursal: number = parseInt(this.dataService.getSucursalId());
  detallesAnteriores: any[] = []; // Almacena los detalles originales antes de editar
  aprobaciones: any[] = [];
  loadingSolicitante: boolean = false;
  listaSolicitantes: any[] = [];
  monedas: any[] = [];
  isreadonly: boolean = false;
  constructor(private fb: FormBuilder, private dataService: DataService,
    public dialogRef: MatDialogRef<AddSolicitudRequerimientoComponent>,
    @Inject(MAT_DIALOG_DATA) public data: any) {
    this.ordenForm = this.fb.group({
      idorden: [{ value: '', disabled: true }],
      fecha: [this.hoyLocal()],
      estado: [''],
      operador: [null, Validators.required],
      operadornombre: [''],
      turno: [''],
      referencia: [''],
      idsucursal: this.idsucursal,
      detalles_ingresos: this.fb.array([]),
      detalles_salidas: this.fb.array([])

    });

    this.dataSourceSalida = new MatTableDataSource<FormGroup>(
      this.detallesSalidas.controls as FormGroup[]
    );
    this.dataSourceIngreso = new MatTableDataSource<FormGroup>(
      this.detallesIngresos.controls as FormGroup[]
    );

    // console.log("Data: ", this.ordenForm.get('idsucursal').value);
    
  }

  private hoyLocal(): string {
    const hoy = new Date();
    const yyyy = hoy.getFullYear();
    // Mes: +1 porque getMonth() va de 0 a 11, y luego rellenamos con cero a la izquierda
    const mm = ('0' + (hoy.getMonth() + 1)).slice(-2);
    // Día del mes: rellenar con cero a la izquierda
    const dd = ('0' + hoy.getDate()).slice(-2);
    return `${yyyy}-${mm}-${dd}`; // devuelve "YYYY-MM-DD"
  }



  get detallesSalidas(): FormArray {
    return this.ordenForm.get('detalles_salidas') as FormArray;
  }

  get detallesIngresos(): FormArray {
    return this.ordenForm.get('detalles_ingresos') as FormArray;
  }

  getFormGroupsIngresos(): FormGroup[] {
    return this.detallesIngresos.controls as FormGroup[];
  }

  getFormGroupsSalidas(): FormGroup[] {
    return this.detallesSalidas.controls as FormGroup[];
  }

  updateDataSourceIngresos(): void {
    this.dataSourceIngreso.data = this.getFormGroupsIngresos();
    //this.calcularTotal()
  }

  updateDataSourceSalidas(): void {
    this.dataSourceSalida.data = this.getFormGroupsSalidas();
    //this.calcularTotal()
  }

  ngOnInit() {
     if (this.data.id) {
      this.getOrden(this.data.id);
    }
  }

  private crearDetalleIngreso(det?: any): FormGroup {
    return this.fb.group({
      id_det: [det && det.id_det ? det.id_det : null],
      item: [det && det.item ? det.item : null],
      idproduct: [det && det.idproduct && det.idproduct.idproduct ? det.idproduct.idproduct : null],
      nombreproducto: [det && det.idproduct && det.idproduct.nombre ? det.idproduct.nombre : ''],
      unidad: [det && det.unidad ? det.unidad : ''],
      produccion: [det && det.produccion ? det.produccion : 0, [Validators.required, Validators.min(0)]],
      mermas: [det && det.mermas ? det.mermas : 0, [Validators.required, Validators.min(0)]],
      fecha: [det && det.fecha ? det.fecha : this.hoyLocal()]
    });
  }

  // Crea un FormGroup para cada detalle de salida
  private crearDetalleSalida(det?: any): FormGroup {
    return this.fb.group({
      id_det: [det && det.id_det ? det.id_det : null],
      item: [det && det.item ? det.item : null],
      idproduct: [det && det.idproduct && det.idproduct.idproduct ? det.idproduct.idproduct : null],
      nombreproducto: [det && det.idproduct && det.idproduct.nombre ? det.idproduct.nombre : ''],
      unidad: [det && det.unidad ? det.unidad : ''],
      cantidad: [det && det.cantidad ? det.cantidad : 0, [Validators.required, Validators.min(0)]]
    });
  }


  // 10) Ejemplo de eliminar fila de SALIDA (opcional)
  eliminarFilaSalida(index: number): void {
    this.detallesSalidas.removeAt(index);
    this.dataSourceSalida.data = this.detallesSalidas.controls as FormGroup[];
  }

  // 11) Ejemplo de eliminar fila de INGRESO (opcional)
  eliminarFilaIngreso(index: number): void {
    this.detallesIngresos.removeAt(index);
    this.dataSourceIngreso.data = this.detallesIngresos.controls as FormGroup[];
  }

  // 1) Obtener la orden por ID y poblar el formulario
  getOrden(id: any): void {
    this.dataService.GetFromId('ordenproduccion', id).subscribe(res => {
      console.log(res);
      
      // 1.1 Rellenar campos de cabecera
      this.ordenForm.patchValue({
        idorden: res.idorden,
        fecha: res.fecha,
        estado: res.estado,
        operador: res.operador.idpersonal,
        operadornombre: res.operador.nombre,
        turno: res.turno,
        referencia: res.referencia
      });

      // 1.2 Si vienen detalles_ingresos, parchearlos en el FormArray
      if (res.detalles_ingreso && res.detalles_ingreso.length > 0) {
        res.detalles_ingreso.forEach((det: any) => {
          const fg = this.crearDetalleIngreso(det);
          
          this.detallesIngresos.push(fg);
          this.detallesAnterioresIngreso.push(det);
          console.log("Lista detalles: ",this.detallesAnterioresIngreso);
          
          this.updateDataSourceIngresos()
        });
      }

      // 1.3 Si vienen detalles_salidas, parchearlos también
      if (res.detalles_salida && res.detalles_salida.length > 0) {
        res.detalles_salida.forEach((det: any) => {
          const fg = this.crearDetalleSalida(det);
          this.detallesSalidas.push(fg);
          this.detallesAnterioresSalida.push(det);
          console.log("Lista detalles: ",this.detallesAnterioresSalida);
          this.updateDataSourceSalidas()
        });
      }

    }, error => {
      console.error('Error al cargar orden:', error);
    });
  }

  /**
   * Abre el modal para seleccionar un artículo y luego agrega un nuevo detalle de SALIDA
   */
  addDetalleSalida(): void {
    // Inicializo el modal de selección de artículo
    this.newarticulo.articulo = new Articulo();
    this.newarticulo.origin = 'ventas'
    this.newarticulo.show();

    // Al seleccionar, llamo a agregarItemSeleccionadoSalida
    this.newarticulo.onArticuloSeleccionado = (data: { articulo: Articulo; precio: any }) => {
      this.agregarItemSeleccionadoSalida(data);
    };
  }

  /**
   * Recibe el objeto con artículo y precio, construye el FormGroup de DetalleSalida
   * y lo agrega al FormArray 'detalles_salidas'.
   */
  agregarItemSeleccionadoSalida(data: { articulo: Articulo; precio: any }): void {
    const articulo = data.articulo;
    const precio = data.precio;

    // Validar que vengan idproduct y unidad/cantidad desde el objeto precio
    if (articulo.idproduct !== undefined && precio.unidad && precio.cantidad !== undefined) {
      // Crear un FormGroup con la estructura de salida
      const detalle = this.crearDetalleSalida({
        id_det: null,
        item: this.detallesSalidas.length + 1,               // numerar en orden (o ajusta según tu lógica)
        idproduct: { idproduct: articulo.idproduct, nombre: articulo.nombre },
        unidad: precio.unidad.unidad,                        // asumo que precio.unidad.unidad es el texto
        cantidad: precio.cantidad
      });

      // Agregar al FormArray correspondiente
      this.detallesSalidas.push(detalle);
      // Actualizar el dataSource para que la tabla refresque
      this.dataSourceSalida.data = this.detallesSalidas.controls as FormGroup[];
    } else {
      console.log('Artículo o precio inválido para detalle de salida');
    }
  }

  /**
   * Abre el modal para seleccionar un artículo y luego agrega un nuevo detalle de INGRESO
   */
  addDetalleIngreso(): void {
    this.newarticulo.articulo = new Articulo();
    this.newarticulo.origin = ''
    this.newarticulo.show();

    this.newarticulo.onArticuloSeleccionado = (data: { articulo: Articulo; precio: any }) => {
      this.agregarItemSeleccionadoIngreso(data);
    };
  }

  /**
   * Recibe el objeto con artículo y precio, construye el FormGroup de DetalleIngreso
   * y lo agrega al FormArray 'detalles_ingresos'.
   */
  agregarItemSeleccionadoIngreso(data: { articulo: Articulo; precio: any }): void {
    const articulo = data.articulo;
    const precio = data.precio;

    // Validar que vengan idproduct y unidad/cantidad desde el objeto precio
    if (articulo.idproduct !== undefined && precio.unidad && precio.cantidad !== undefined) {
      // Crear un FormGroup con la estructura de ingreso
      const detalle = this.crearDetalleIngreso({
        id_det: null,
        item: this.detallesIngresos.length + 1,
        idproduct: { idproduct: articulo.idproduct, nombre: articulo.nombre },
        unidad: precio.unidad.unidad,
        produccion: precio.cantidad,   // asumo que precio.cantidad es la producción
        mermas: 0                      // inicio mermas en 0, puedes cambiar tras la selección
      });

      // Agregar al FormArray correspondiente
      this.detallesIngresos.push(detalle);
      // Actualizar el dataSource para que la tabla refresque
      this.dataSourceIngreso.data = this.detallesIngresos.controls as FormGroup[];
    } else {
      console.log('Artículo o precio inválido para detalle de ingreso');
    }
  }

  // 2) Método genérico “save”: decidir POST o PUT de cabecera y luego procesar detalles
  save(): void {
    this.ordenForm.markAllAsTouched();
    if (this.ordenForm.valid) {
      // Obtengo el valor del control idorden (está deshabilitado, pero get('idorden').value funciona)
      const idorden = this.ordenForm.get('idorden').value;
      console.log(this.ordenForm.value);

      if (idorden) {
        // Ya existe, editar
        this.editarOrden(idorden);
      } else {
        // Es nuevo, enviar
        this.enviarOrden();
      }
    } else {
      console.log('Formulario inválido', this.ordenForm.value);
      this.dataService.notify('Por favor, complete los campos requeridos.', 'Formulario inválido', this.dataService.alertType.warning);
    }
  }

  // 2.1) Enviar nueva orden (POST)
  private enviarOrden(): void {
    // Extraigo la cabecera (sin los FormArray) para enviar primero la orden
    // const ordenCabecera = {
    //   estado: this.ordenForm.get('estado').value,
    //   operador: this.ordenForm.get('operador').value,
    //   turno: this.ordenForm.get('turno').value,
    //   referencia: this.ordenForm.get('referencia').value,
    //   fecha: this.ordenForm.get('fecha')
    //   // fecha e idorden no se envían (los define el backend)
    // };
    const ordenCabecera = this.ordenForm.value

    this.dataService.Post('ordenproduccion', ordenCabecera).pipe(
      switchMap((response: any) => {
        // Angular 8: no usar optional chaining
        const nuevoIdOrden = response && response.idorden ? response.idorden : null;
        if (!nuevoIdOrden) {
          throw new Error('No se recibió idorden en respuesta');
        }

        const detallesIngresosControl = this.ordenForm.get('detalles_ingresos');
        const detallesIngresosActual = detallesIngresosControl
          ? detallesIngresosControl.value.map((det: any) => ({
            ...det,
            idorden: nuevoIdOrden
          }))
          : [];

        const detallesSalidasControl = this.ordenForm.get('detalles_salidas');
        const detallesSalidasActual = detallesSalidasControl
          ? detallesSalidasControl.value.map((det: any) => ({
            ...det,
            idorden: nuevoIdOrden
          }))
          : [];

        // Separar en nuevos (sin id_det) y existentes (con id_det)
        const nuevosIngresos = detallesIngresosActual.filter(det => !det.id_det);
        const existentesIngresos = detallesIngresosActual.filter(det => det.id_det);

        const nuevosSalidas = detallesSalidasActual.filter(det => !det.id_det);
        const existentesSalidas = detallesSalidasActual.filter(det => det.id_det);

        // Para creación de detalles: POST
        const postIngresos$ = nuevosIngresos.map(det => this.enviarDetalleIngreso(det));
        const putIngresos$ = existentesIngresos.map(det => this.actualizarDetalleIngreso(det));

        const postSalidas$ = nuevosSalidas.map(det => this.enviarDetalleSalida(det));
        const putSalidas$ = existentesSalidas.map(det => this.actualizarDetalleSalida(det));

        console.log("Envios",putIngresos$,putSalidas$,postIngresos$,postSalidas$);
        
        // Combino todas las llamadas en un forkJoin
        return forkJoin([
          ...postIngresos$,
          ...putIngresos$,
          ...postSalidas$,
          ...putSalidas$
        ]);
      })
    ).subscribe({
      next: () => {
        this.dataService.notify(
          'Orden creada con detalles', 'Éxito', this.dataService.alertType.success, new ALertOption(),
          () => { this.close() }
        );
      },
      error: err => {
        console.error('Error al guardar orden:', err);
        this.dataService.notify('Error al guardar orden', 'Error', this.dataService.alertType.error);
      }
    });
  }

  // 2.2) Editar orden existente (PUT) y sus detalles
  private editarOrden(idorden: any): void {
    // Preparo la cabecera (solo campos jugables)
    const ordenCabecera = this.ordenForm.value

    this.dataService.Put('ordenproduccion', idorden, ordenCabecera).pipe(
      switchMap((response: any) => {
        // Angular 8: sin optional chaining
        const idOrdenResp = (response && response.idorden) ? response.idorden : idorden;

        // Arreglos actuales con el idorden actualizado
        const detallesIngresosControl = this.ordenForm.get('detalles_ingresos');
        const detallesIngresosActual = detallesIngresosControl
          ? detallesIngresosControl.value.map((det: any) => ({
            ...det,
            idorden: idOrdenResp
          }))
          : [];

        const detallesSalidasControl = this.ordenForm.get('detalles_salidas');
        const detallesSalidasActual = detallesSalidasControl
          ? detallesSalidasControl.value.map((det: any) => ({
            ...det,
            idorden: idOrdenResp
          }))
          : [];

        // Separar nuevos y existentes
        const nuevosIngresos = detallesIngresosActual.filter(det => !det.id_det);
        const existentesIngresos = detallesIngresosActual.filter(det => det.id_det);

        const nuevosSalidas = detallesSalidasActual.filter(det => !det.id_det);
        const existentesSalidas = detallesSalidasActual.filter(det => det.id_det);

        // Detectar eliminados
        const eliminadosIngresos = this.detallesAnterioresIngreso.filter(detAnterior =>
          !detallesIngresosActual.some(detAct => detAct.id_det === detAnterior.id_det)
        );

        const eliminadosSalidas = this.detallesAnterioresSalida.filter(detAnterior =>
          !detallesSalidasActual.some(detAct => detAct.id_det === detAnterior.id_det)
        );

        // Preparar llamadas
        const postIngresos$ = nuevosIngresos.map(det => this.enviarDetalleIngreso(det));
        const putIngresos$ = existentesIngresos.map(det => this.actualizarDetalleIngreso(det));
        const deleteIngresos$ = eliminadosIngresos.map(det => this.eliminarDetalleIngreso(det.id_det));

        const postSalidas$ = nuevosSalidas.map(det => this.enviarDetalleSalida(det));
        const putSalidas$ = existentesSalidas.map(det => this.actualizarDetalleSalida(det));
        const deleteSalidas$ = eliminadosSalidas.map(det => this.eliminarDetalleSalida(det.id_det));

        return forkJoin([
          ...postIngresos$,
          ...putIngresos$,
          ...deleteIngresos$,
          ...postSalidas$,
          ...putSalidas$,
          ...deleteSalidas$
        ]);
      })
    ).subscribe({
      next: () => {
        this.dataService.notify('Orden actualizada con detalles', 'Éxito', this.dataService.alertType.success, new ALertOption(),
          () => { this.close() }
        );
      },
      error: err => {
        console.error('Error al editar orden:', err);
        this.dataService.notify('Error al editar orden', 'Error', this.dataService.alertType.error);
      }
    });
  }

  // 3) CRUD de DETALLES DE INGRESO
  private enviarDetalleIngreso(det: any): Observable<any> {
    return this.dataService.Post('detordenprodin', det);
  }

  private actualizarDetalleIngreso(det: any): Observable<any> {
    return this.dataService.Put('detordenprodin', det.id_det, det);
  }

  private eliminarDetalleIngreso(id_det: number): Observable<any> {
    return this.dataService.Delete('detordenprodin', id_det.toString());
  }

  // 4) CRUD de DETALLES DE SALIDA
  private enviarDetalleSalida(det: any): Observable<any> {
    return this.dataService.Post('detordenprodout', det);
  }

  private actualizarDetalleSalida(det: any): Observable<any> {
    return this.dataService.Put('detordenprodout', det.id_det, det);
  }

  private eliminarDetalleSalida(id_det: number): Observable<any> {
    return this.dataService.Delete('detordenprodout', id_det.toString());
  }

  close() {
    this.dialogRef.close();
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

  onSelectOperador(operador: any) {

    if (operador) {
      this.ordenForm.patchValue({
        operador: operador.idpersonal,
        operadornombre: operador.nombre,
      });
    }

  }

}
