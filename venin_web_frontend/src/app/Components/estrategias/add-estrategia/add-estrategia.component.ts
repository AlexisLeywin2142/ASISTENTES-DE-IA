import { Component, Inject, OnInit } from '@angular/core';
import { FormGroup, FormBuilder, Validators, FormArray } from '@angular/forms';
import { MatDialogRef, MAT_DIALOG_DATA } from '@angular/material/dialog';
import { EstrategiaLiberacion } from 'src/app/Models/estrategia_liberacion/estrategia-liberacion';
import { DataService } from 'src/app/Service/data.service';

@Component({
  selector: 'app-add-estrategia',
  templateUrl: './add-estrategia.component.html',
  styleUrls: ['./add-estrategia.component.css']
})
export class AddEstrategiaComponent {

  estrategia: EstrategiaLiberacion = new EstrategiaLiberacion();
  estrategiaForm: FormGroup;
  caracteristicasDisponibles: any[] = [];
  tiposDocumento: any[] = [];
  aprobadoresDisponibles = [];
  operadores = ['<', '<=', '>', '>=', '=', '!='];

  constructor(
    private fb: FormBuilder,
    private dataService: DataService,
    public dialogRef: MatDialogRef<AddEstrategiaComponent>,
    @Inject(MAT_DIALOG_DATA) public data: any
  ) {
    // Inicializar el formulario
    this.estrategiaForm = this.fb.group({
      idestrategia: [null],
      nombre: ['', Validators.required],
      tipo_doc: ['', Validators.required],
      prioridad: ['', Validators.required],
      descripcion: [''],
      caracteristicas: this.fb.array([]),
      niveles: this.fb.array([])
    });

    if (data) {
      console.log("Recibiendo", data);

      // Establece los valores básicos
      this.estrategiaForm.patchValue({
        idestrategia: data.idestrategia, // Asegúrate de incluir el ID si existe
        nombre: data.nombre,
        descripcion: data.descripcion,
        prioridad: data.prioridad,
        tipo_doc: data.tipo_doc
      });

      // Maneja Características y Valores
      if (data.caracteristicas) {
        const caracteristicasFormArray = this.estrategiaForm.get('caracteristicas') as FormArray;
        caracteristicasFormArray.clear(); // Limpia el FormArray antes de llenarlo

        data.caracteristicas.forEach(caracteristica => {
          caracteristicasFormArray.push(this.fb.group({
            idcaracteristica: caracteristica.idcaracteristica,
            valores: this.fb.array(
              caracteristica.valores.map(valor => this.fb.group({
                operador: valor.operador,
                valor: valor.valor
              }))
            )
          }));
        });
      }

      // Maneja Niveles
      if (data.niveles) {
        const nivelesFormArray = this.estrategiaForm.get('niveles') as FormArray;
        nivelesFormArray.clear();

        data.niveles.forEach(nivel => {
          nivelesFormArray.push(this.fb.group({
            idaprobador: nivel.idaprobador,
            orden: nivel.orden
          }));
        });
      }
    }
  }

  save() {
    this.dialogRef.close(this.estrategia);
  }

  close() {
    this.dialogRef.close();
  }

  ngOnInit() {
    this.cargarCaracteristicasDisponibles();
    this.cargarAprobadoresDisponibles();
    this.cargarTiposDocumento()
  }

  get caracteristicas(): FormArray {
    return this.estrategiaForm.get('caracteristicas') as FormArray;
  }

  get niveles() {
    return this.estrategiaForm.get('niveles') as FormArray;
  }

  cargarCaracteristicasDisponibles() {
    this.dataService.GetSimple(this.dataService.api.caracteristica).subscribe(caracteristicas => {
      console.log('Caracteristicas obtenidas:', caracteristicas);

      this.caracteristicasDisponibles = caracteristicas;
    });
  }

  cargarAprobadoresDisponibles() {
    this.dataService.GetSimple(this.dataService.api.aprobadores).subscribe(aprobadores => {
      console.log('Aprobadores obtenidos:', aprobadores);

      this.aprobadoresDisponibles = aprobadores;
    });
  }

  cargarTiposDocumento() {
    this.dataService.GetSimple("modelos").subscribe((data) => {
      console.log('Tipos de documento obtenidos:', data);
      
      this.tiposDocumento = data;
    }, error => {
      console.error('Error al cargar los tipos de documento', error);
    });
  }

  agregarCaracteristica() {
    const nuevaCaracteristica = this.fb.group({
      idcaracteristica: ['', Validators.required],
      valores: this.fb.array([])
    });
    this.caracteristicas.push(nuevaCaracteristica);
  }

  cargarValoresCaracteristica(index: number, idCaracteristica: number) {
    this.dataService.GetFromValue(this.dataService.api.valor_caracteristicas, "idcaracteristica", idCaracteristica.toString()).subscribe(valores => {
      console.log('Valores obtenidos:', valores);
      const valoresArray = this.fb.array(valores.map(valor => this.fb.group(valor)));

      // 🔹 Se debe hacer un cast explícito a FormGroup para usar setControl()
      const caracteristicaFormGroup = this.caracteristicas.at(index) as FormGroup;

      caracteristicaFormGroup.setControl('valores', valoresArray);
    });
  }



  agregarValor(index: number) {
    const valoresArray = this.caracteristicas.at(index).get('valores') as FormArray;
    valoresArray.push(this.fb.group({
      operador: ['', Validators.required],
      valor: ['', Validators.required]
    }));
  }

  getValores(caracteristicaIndex: number): FormArray {
    return this.caracteristicas.at(caracteristicaIndex).get('valores') as FormArray;
  }


  eliminarValor(caracteristicaIndex: number, valorIndex: number) {
    const valoresArray = this.caracteristicas.at(caracteristicaIndex).get('valores') as FormArray;
    valoresArray.removeAt(valorIndex);
  }

  eliminarCaracteristica(index: number) {
    this.caracteristicas.removeAt(index);
  }

  // 🚀 Funciones para Niveles de Aprobación
  agregarNivel() {
    const orden = this.niveles.length + 1;
    this.niveles.push(this.fb.group({
      idaprobador: ['', Validators.required],
      orden: [orden, Validators.required]
    }));
  }

  eliminarNivel(i: number) {
    this.niveles.removeAt(i);
  }

  enviarFormulario() {
    this.estrategiaForm.markAllAsTouched();
    if (this.estrategiaForm.invalid) {
      this.dataService.notify('Por favor, llene todos los campos', "Atencion", this.dataService.alertType.info); 
      return;
    }

    const estrategiaData = this.estrategiaForm.value;
    const id = estrategiaData.idestrategia; // Asegúrate de tener este campo en el formulario si existe

    console.log("Enviando estrategia:", estrategiaData);
    console.log("Tiene id?", id);


    if (id) {
      // Si hay ID, significa que es una edición (PUT)
      this.dataService.Put("estrategias", id, estrategiaData).subscribe(response => {
        console.log('Estrategia actualizada', response);
        this.dialogRef.close(response); // Cerrar diálogo si la estrategia se guarda con éxito
      }, error => {
        console.error('Error al actualizar estrategia:', error);
      });
    } else {
      // Si NO hay ID, significa que es una nueva estrategia (POST)
      this.dataService.Post("estrategias", estrategiaData).subscribe(response => {
        console.log('Estrategia guardada', response);
        this.dialogRef.close(response); // Cerrar diálogo si la estrategia se guarda con éxito
      }, error => {
        console.error('Error al guardar estrategia:', error);
      });
    }
  }

  cerrarDialogo(): void {
    this.dialogRef.close();
  }


}
