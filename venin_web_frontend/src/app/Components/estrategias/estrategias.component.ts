import { Component, OnInit } from '@angular/core';
import { MatDialog } from '@angular/material';
import { DataService } from 'src/app/Service/data.service';
import { AddEstrategiaComponent } from './add-estrategia/add-estrategia.component';

@Component({
  selector: 'app-estrategias',
  templateUrl: './estrategias.component.html',
  styleUrls: ['./estrategias.component.css']
})
export class EstrategiasComponent implements OnInit {

  estrategias = [];
  totalEstrategias = 0;
  filtro = { nombre: '', top: 10, scale: 'DESC' };
  displayedColumns: string[] = ['nombre', 'descripcion', 'acciones'];

  constructor(private data: DataService, public dialog: MatDialog) { }

  ngOnInit(): void {
    this.GetEstrategias();
  }

  GetEstrategias() {
    this.data.searchEstrategias(this.filtro).subscribe(data => {
      console.log("Obtenido:", data.data);
      if (data.message != "success") {
        this.estrategias = [];
        console.log(data.message);

      } else {
        this.estrategias = data.data;
        this.totalEstrategias = data.data.length;
      }

    }, (error) => {
      this.estrategias = [];
      console.log(error.error.message);
    });
  }

  OrdenarItems() {
    this.GetEstrategias();
  }

  SearchEstrategia() {
    this.GetEstrategias();
  }

  changePage(event: any) {
    this.filtro.top = event.pageSize;
    this.GetEstrategias();
  }

  openAddDialog() {
    const dialogRef = this.dialog.open(AddEstrategiaComponent, {
      width: '90vw', // Se adapta a la pantalla
      maxWidth: '600px', // No se hace demasiado grande en pantallas grandes
      disableClose: true // Evita que se cierre haciendo clic fuera
    });

    dialogRef.afterClosed().subscribe(result => {
      if (result) {
        this.GetEstrategias();
      }
    });
  }

  openEditDialog(estrategia: any) {
    const dialogRef = this.dialog.open(AddEstrategiaComponent, {
      width: '90vw', // Se adapta a la pantalla
      maxWidth: '600px', // No se hace demasiado grande en pantallas grandes
      disableClose: true, // Evita que se cierre haciendo clic fuera
      data: estrategia
    });

    dialogRef.afterClosed().subscribe(result => {
      if (result) {
        this.GetEstrategias();
      }
    });
  }

  // deleteEstrategia(estrategia: any) {
  //   if (confirm('¿Estás seguro de eliminar esta estrategia?')) {
  //     this.data.deleteEstrategia(estrategia.id).subscribe(() => {
  //       this.GetEstrategias();
  //     });
  //   }
  // }

}
