import { Component, OnInit, ViewChild } from '@angular/core';
import { AddOrdenCompraComponent } from './add-orden-compra/add-orden-compra.component';
import { MatTableDataSource, MatPaginator, MatSort, MatDialog } from '@angular/material';
import { Title } from '@angular/platform-browser';
import { Cliente } from 'src/app/Models/cliente/cliente';
import { Filtro } from 'src/app/Models/filtro/filtro';
import { DataService } from 'src/app/Service/data.service';
import { ReporteOrdenCompraComponent } from '../informes/ordencompra/reporte-orden-compra/reporte-orden-compra.component';

@Component({
  selector: 'app-orden-compra',
  templateUrl: './orden-compra.component.html',
  styleUrls: ['./orden-compra.component.css']
})
export class OrdenCompraComponent implements OnInit {
  @ViewChild(ReporteOrdenCompraComponent, null) print_orden: ReporteOrdenCompraComponent;
  public suc: any;
  public tipo_filtro: number = 0;
  public filtro: Filtro = new Filtro();

  public clientes: Cliente[] = []
  displayedColumns: string[] = [
    'idsolicitud', 'serie', 'numero', 'solicitante', 'proveedor','proveedor_ruc', 'fecha', 
    'estado', 'cond_pago', 'moneda', 'tcambio', 'total', 'referencia','acciones'
  ];

  dataSource: MatTableDataSource<any>;
  ordenes: any[] = [];

  @ViewChild(MatPaginator, { static: false }) paginator!: MatPaginator;
  @ViewChild(MatSort, { static: false }) sort!: MatSort;

  constructor(private data: DataService, private titleService: Title, public dialog: MatDialog) {
    this.titleService.setTitle("Orden de Compra | Sistema Venin");
    
    this.filtro.idsucursal = this.data.getSucursalId()
    this.dataSource = new MatTableDataSource(this.ordenes);
  }

  ngOnInit() {
    this.GetSucursal();
    this.mostrarFiltro();
    this.getClientes();
  }

  GetSucursal() {
    this.data.getSucursalObj().subscribe(
      (res) => {
        this.suc = res;
      }, (error) => { }
    )
  }

  GetSolicitudes() {
    this.data.GetSimple("orden_compra").subscribe(
      (res) => {
        this.ordenes = res;
        this.dataSource = new MatTableDataSource(this.ordenes);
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
    this.data.Post("filtrardoc/OrdenCompra", this.filtro).subscribe(
      (res) => {
        console.log(res);
        
        if (res.status === 'error') {
          this.ordenes = [];
          console.log(res.message);
        } else {
          this.ordenes = res.data;

        }
        this.dataSource = new MatTableDataSource(this.ordenes);
        this.dataSource.paginator = this.paginator;
        this.dataSource.sort = this.sort;

      }, (error) => { }
    )

  }

  getClientes() {
    this.data.GetSimple(this.data.api.cliente).subscribe(r => { this.clientes = r; })
  }

  nuevaOrdenCompraForm() {
    const dialogRef = this.dialog.open(AddOrdenCompraComponent, {
      width: '90vw',
      maxWidth: '1200px',
      disableClose: true
    });

    dialogRef.afterClosed().subscribe(result => {
      this.mostrarFiltro();
    });
  }

  editOrdenCompraForm(idorden: any) {
    const dialogRef = this.dialog.open(AddOrdenCompraComponent, {
      width: '90vw',
      maxWidth: '1200px',
      disableClose: true,
      data: { id: idorden }
    });

    dialogRef.afterClosed().subscribe(result => {
      this.mostrarFiltro();
    });
  }



  print(element: any) {
    console.log(element);
    
    this.print_orden.idordencompra = element.idordencompra;
    this.print_orden.getOrdenCompra();
  }

}
