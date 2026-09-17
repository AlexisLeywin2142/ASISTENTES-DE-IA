import { Component, OnInit, ViewChild } from '@angular/core';
import { MatTableDataSource, MatPaginator, MatSort, MatDialog } from '@angular/material';
import { Title } from '@angular/platform-browser';
import { Cliente } from 'src/app/Models/cliente/cliente';
import { Filtro } from 'src/app/Models/filtro/filtro';
import { DataService } from 'src/app/Service/data.service';
import { AddOrdenProduccionComponent } from './add-orden-produccion/add-orden-produccion.component';
import { ReporteOrdenProduccionComponent } from '../reporte-orden-produccion/reporte-orden-produccion.component';

@Component({
  selector: 'app-orden-produccion',
  templateUrl: './orden-produccion.component.html',
  styleUrls: ['./orden-produccion.component.css']
})
export class OrdenProduccionComponent implements OnInit {

  public suc: any;
    public tipo_filtro: number = 0;
    public filtro: Filtro = new Filtro();
  
    public clientes: Cliente[] = []
    displayedColumns: string[] = ['idorden', 'fecha', 'estado', 'operador', 'turno', 'referencia', 'acciones'];
  
    dataSource: MatTableDataSource<any>;
    ordenes: any[] = [];
  
    
    @ViewChild(ReporteOrdenProduccionComponent, { static: false }) reporteordprod: ReporteOrdenProduccionComponent;
    @ViewChild(MatPaginator, { static: false }) paginator!: MatPaginator;
    @ViewChild(MatSort, { static: false }) sort!: MatSort;
  
    constructor(private data: DataService, private titleService: Title, public dialog: MatDialog) {
      this.titleService.setTitle("Orden de Produccion | Sistema Venin");
      this.filtro.idsucursal = this.data.getSucursalId()
  
      this.dataSource = new MatTableDataSource(this.ordenes);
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
      this.data.GetSimple("ordenproduccion").subscribe(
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
      this.data.Post("filtrardoc/OrdenProduccion", this.filtro).subscribe(
        (res) => {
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
  
    nuevaOrdenProdForm() {
      const dialogRef = this.dialog.open(AddOrdenProduccionComponent, {
        width: '90vw',
        maxWidth: '1200px',
        disableClose: true
      });
  
      dialogRef.afterClosed().subscribe(result => {
        if (result) {
          this.mostrarFiltro();
        }
      });
    }
  
    editOrdenProdForm(idorden: any) {
      const dialogRef = this.dialog.open(AddOrdenProduccionComponent, {
        width: '90vw',
        maxWidth: '1200px',
        disableClose: true,
        data: {id: idorden}
      });
  
      dialogRef.afterClosed().subscribe(result => {
        this.mostrarFiltro();
      });
    }

    printOrdenProdForm(element:any){
      
      this.reporteordprod.idordenprod = element.idorden;
      this.reporteordprod.getOrdenProd();
    }
}
