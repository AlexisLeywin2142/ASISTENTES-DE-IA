import { Component, OnInit } from '@angular/core';
import { DataService } from 'src/app/Service/data.service';
import { MatDialog } from '@angular/material';
import { AddCaracteristicaComponent } from './add-caracteristica/add-caracteristica.component';

@Component({
  selector: 'app-caracteristicas',
  templateUrl: './caracteristicas.component.html',
  styleUrls: ['./caracteristicas.component.css']
})
export class CaracteristicasComponent implements OnInit {

  caracteristicas = [];
  totalCaracteristicas = 0;
  filtro = { nombre: '', top: 10, scale: 'DESC' };
  displayedColumns: string[] = ['nombre', 'campo', 'Tipo Dato', 'acciones'];

  constructor(private data: DataService, public dialog: MatDialog) { }

  ngOnInit(): void {
    this.GetCaracteristicas();
  }

  GetCaracteristicas() {
    this.data.searchCaracteristicas(this.filtro).subscribe(data => {
      console.log("Obtenido:", data.data);
      if (data.message != "success") {
        this.caracteristicas = [];
        console.log(data.message);

      } else {
        this.caracteristicas = data.data;
        this.totalCaracteristicas = data.data.length;
      }

    }, (error) => {
      this.caracteristicas = [];
      console.log(error.error.message);
    });
  }

  OrdenarItems() {
    this.GetCaracteristicas();
  }

  SearchCaracteristica() {
    this.GetCaracteristicas();
  }

  changePage(event: any) {
    this.filtro.top = event.pageSize;
    this.GetCaracteristicas();
  }

  openAddDialog() {
    const dialogRef = this.dialog.open(AddCaracteristicaComponent, {
      width: '400px',
    });

    dialogRef.afterClosed().subscribe(result => {
      if (result) {
        this.GetCaracteristicas();
      }
    });
  }

  openEditDialog(caracteristica: any) {
    console.log("Recibiendo", caracteristica);
    const dialogRef = this.dialog.open(AddCaracteristicaComponent, {
      width: '600px',
      data: caracteristica


    });

    dialogRef.afterClosed().subscribe(result => {
      if (result) {
        this.GetCaracteristicas();
      }
    });
  }

  // deleteCaracteristica(caracteristica: any) {
  //   if (confirm('¿Estás seguro de eliminar esta caracteristica?')) {
  //     this.data.deleteCaracteristica(caracteristica.id).subscribe(() => {
  //       this.GetCaracteristicas();
  //     });
  //   }
  // }

}
