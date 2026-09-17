import { Component, Inject, OnInit } from '@angular/core';
import { MatDialogRef, MAT_DIALOG_DATA } from '@angular/material';
import { DataService } from 'src/app/Service/data.service';

@Component({
  selector: 'app-select-solicitud-requerimiento',
  templateUrl: './select-solicitud-requerimiento.component.html',
  styleUrls: ['./select-solicitud-requerimiento.component.css']
})
export class SelectSolicitudRequerimientoComponent implements OnInit {

  displayedColumns: string[] = ['numero', 'proveedor', 'fecha', 'acciones'];
  solicitudesAprobadas: any[] = [];
  constructor(
    private dataService: DataService,
    public dialogRef: MatDialogRef<SelectSolicitudRequerimientoComponent>,
    @Inject(MAT_DIALOG_DATA) public data: any) { }

  ngOnInit() {
    this.getSolicitudesAprobadas();
  }


  close() {
    this.dialogRef.close();
  }

  seleccionarSolicitud(solicitud: any): void {
    this.dialogRef.close(solicitud); // Envia el objeto seleccionado al otro diálogo
  }

  getSolicitudesAprobadas() {
    this.dataService.GetFromId("solicitudes_aprobadas",this.dataService.getSucursalId()).subscribe((data: any) => {
      this.solicitudesAprobadas = data;
      console.log("Solicitudes aprobadas:", this.solicitudesAprobadas);
    });
  }
}
