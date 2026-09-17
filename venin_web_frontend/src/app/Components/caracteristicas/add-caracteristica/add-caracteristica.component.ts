import { Component, Inject, OnInit } from '@angular/core';
import { FormGroup, FormBuilder, Validators } from '@angular/forms';
import { MatDialogRef, MAT_DIALOG_DATA } from '@angular/material';
import { DataService } from 'src/app/Service/data.service';
import { AddEstrategiaComponent } from '../../estrategias/add-estrategia/add-estrategia.component';
import { ALertOption } from 'src/app/Models/alert/alert-option';

@Component({
  selector: 'app-add-caracteristica',
  templateUrl: './add-caracteristica.component.html',
  styleUrls: ['./add-caracteristica.component.css']
})
export class AddCaracteristicaComponent implements OnInit {

  caracteristicaForm: FormGroup;

  constructor(private fb: FormBuilder, private dataService: DataService,
    public dialogRef: MatDialogRef<AddCaracteristicaComponent>,
    @Inject(MAT_DIALOG_DATA) public data: any
  ) {
    this.caracteristicaForm = this.fb.group({
      idcaracteristica: [null],
      nombre: ['', Validators.required],
      tipo_dato: ['', Validators.required],
      campo: ['', Validators.required]
    });

    if (data) {
      this.caracteristicaForm.patchValue({
        idcaracteristica: data.idcaracteristica, // Asegúrate de incluir el ID si existe
        nombre: data.nombre,
        tipo_dato: data.tipo_dato,
        campo: data.campo
      });
    }
  }

  ngOnInit(): void { }

  close() {
    this.dialogRef.close();
  }

  enviarCaracteristica() {
    if (this.caracteristicaForm.invalid) {
      this.dataService.notify('Por favor, llene todos los campos', "Atencion", this.dataService.alertType.info);
      return;
    }

    const nuevaCaracteristica = this.caracteristicaForm.value;

    const id = nuevaCaracteristica.idcaracteristica; // Asegúrate de tener este campo en el formulario si existe


    console.log("Tiene id?", id);


    if (id) {
      // Si hay ID, significa que es una edición (PUT)
      this.dataService.Put("caracteristicas", id, nuevaCaracteristica).subscribe(
        response => {
          console.log('Característica guardada:', response);
          this.dataService.notify('Característica guardada', "Exito", this.dataService.alertType.success, new ALertOption(), () => { this.close() });
        },
        error => {
          console.error('Error al guardar característica', error);
          this.dataService.notify('Hubo un error al guardar la caracteristica: ' + error, "Error", this.dataService.alertType.error);
        }
      );
    } else {
      // Si NO hay ID, significa que es una nueva estrategia (POST)
      this.dataService.Post("caracteristicas", nuevaCaracteristica).subscribe(
        response => {
          console.log('Característica guardada:', response);
          this.dataService.notify('Característica guardada', "Exito", this.dataService.alertType.success, new ALertOption(), () => { this.close() });
        },
        error => {
          console.error('Error al guardar característica', error);
          this.dataService.notify('Hubo un error al guardar la caracteristica: ' + error, "Error", this.dataService.alertType.error);
        }
      );
    }
  }

}
