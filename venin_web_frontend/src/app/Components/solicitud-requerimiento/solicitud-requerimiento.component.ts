import { Component, OnInit, ViewChild } from '@angular/core';
import { MatTableDataSource, MatPaginator, MatSort, MatDialog } from '@angular/material';
import { Title } from '@angular/platform-browser';
import { Cliente } from 'src/app/Models/cliente/cliente';
import { Filtro } from 'src/app/Models/filtro/filtro';
import { DataService } from 'src/app/Service/data.service';
import { AddSolicitudRequerimientoComponent } from './add-solicitud-requerimiento/add-solicitud-requerimiento.component';
import { ReporteSolRequerimientoComponent } from '../reporte-sol-requerimiento/reporte-sol-requerimiento.component';

@Component({
  selector: 'app-solicitud-requerimiento',
  templateUrl: './solicitud-requerimiento.component.html',
  styleUrls: ['./solicitud-requerimiento.component.css']
})
export class SolicitudRequerimientoComponent implements OnInit {
  @ViewChild(ReporteSolRequerimientoComponent, { static: false }) reportesolreq: ReporteSolRequerimientoComponent;
  public suc: any;
  public tipo_filtro: number = 0;
  public filtro: Filtro = new Filtro();

  public clientes: Cliente[] = []
  displayedColumns: string[] = [
    'idsolicitud', 'serie', 'numero', 'solicitante', 'fecha', 'motivo',
    'estado', 'moneda', 'tcambio', 'referencia', 'total', 'acciones'
  ];

  dataSource: MatTableDataSource<any>;
  solicitudes: any[] = [];

  @ViewChild(MatPaginator, { static: false }) paginator!: MatPaginator;
  @ViewChild(MatSort, { static: false }) sort!: MatSort;

  constructor(private data: DataService, private titleService: Title, public dialog: MatDialog) {
    this.titleService.setTitle("Solicitud de Requerimiento | Sistema Venin");

    this.filtro.idsucursal = this.data.getSucursalId()

    this.dataSource = new MatTableDataSource(this.solicitudes);
  }

  ngOnInit() {
    this.GetSucursal();
    this.mostrarFiltro()
  }

  GetSucursal() {
    this.data.getSucursalObj().subscribe(
      (res) => {
        this.suc = res;
      }, (error) => { }
    )
  }

  GetSolicitudes() {
    this.data.GetSimple("solicitud_compra").subscribe(
      (res) => {
        this.solicitudes = res;
        this.dataSource = new MatTableDataSource(this.solicitudes);
        this.dataSource.paginator = this.paginator;
        this.dataSource.sort = this.sort;
      }, (error) => { }
    )
  }


  reiniciarFiltro() {
    this.filtro = {
      ...this.reiniciarObjetoFiltro(this.filtro), // Copia los campos tipofecha, fecini, fecfin
    };
  }

  // Función para reiniciar el objeto filtro manteniendo tipofecha, fecini, fecfin
  private reiniciarObjetoFiltro(obj: Filtro): Partial<Filtro> {
    const { tipofecha, fecini, fecfin } = obj;
    return { tipofecha, fecini, fecfin };
  }

  mostrarFiltro() {
    this.data.Post("filtrardoc/SolicitudRequerimiento", this.filtro).subscribe(
      (res) => {
        if (res.status === 'error') {
          this.solicitudes = [];
          console.log(res.message);
        } else {
          this.solicitudes = res.data;

        }
        this.dataSource = new MatTableDataSource(this.solicitudes);
        this.dataSource.paginator = this.paginator;
        this.dataSource.sort = this.sort;

      }, (error) => { }
    )

  }

  getClientes() {
    this.data.GetSimple(this.data.api.cliente).subscribe(r => { this.clientes = r; })
  }

  nuevaSolicitudForm() {
    const dialogRef = this.dialog.open(AddSolicitudRequerimientoComponent, {
      width: '90vw',
      maxWidth: '1000px',
      disableClose: true
    });

    dialogRef.afterClosed().subscribe(result => {
      if (result) {
        this.mostrarFiltro();
      }
    });
  }

  editSolicitudForm(idsolicitud: any) {
    const dialogRef = this.dialog.open(AddSolicitudRequerimientoComponent, {
      width: '90vw',
      maxWidth: '1000px',
      disableClose: true,
      data: { id: idsolicitud }
    });

    dialogRef.afterClosed().subscribe(result => {
      this.mostrarFiltro();
    });
  }

  printSolReqerimiento(element: any) {

    this.reportesolreq.idsolrequerimiento = element.idsolicitud;
    this.reportesolreq.getSolRequerim();
  }
}
