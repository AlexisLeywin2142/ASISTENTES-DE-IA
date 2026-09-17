import { Component, ElementRef, OnInit, ViewChild } from '@angular/core';
import { InfoComponent } from '../objects/info/info/info.component';
import { LoadingComponent } from '../objects/loading/loading.component';
import { AlertComponent } from '../objects/alert/alert/alert.component';
import { Router } from '@angular/router';
import { AuthService } from 'src/app/Service/auth.service';
import { DataService } from 'src/app/Service/data.service';
import { Usuario } from 'src/app/Models/usuario/usuario';
import { ComprasProveedorComponent } from './compras-proveedor/compras-proveedor.component';
import { DetalleCompra } from 'src/app/Models/compra/detallecompra/detalle-compra';
import { Compra } from 'src/app/Models/compra/compra/compra';
import { Proveedor } from 'src/app/Models/proveedor/proveedor';
import { AlertType } from 'src/app/Models/alert/alert-type';
import { ALertOption } from 'src/app/Models/alert/alert-option';
import { ComprasArticuloComponent } from './compras-detcompra/compras-detcompra.component';
import { ArticuloDialogComponent } from '../articulo/articulo-dialog/articulo-dialog.component';
import { Articulo } from 'src/app/Models/articulo/articulo';
import { Precio } from 'src/app/Models/precio/precio';
import { Moneda } from 'src/app/Models/moneda/moneda';
import { Guia } from 'src/app/Models/guia/guia';
import { SearchFacturaComponent } from './search-factura/search-factura.component';
import { Title } from '@angular/platform-browser';
import { Filtro } from 'src/app/Models/filtro/filtro';
import { AddCompraComponent } from './add-compra/add-compra.component';
import * as moment from 'moment';
import { MatDialog, MatPaginator, MatSort } from '@angular/material';

@Component({
  selector: 'app-compras',
  templateUrl: './compras.component.html',
  styleUrls: ['./compras.component.css']
})
export class ComprasComponent implements OnInit {
  @ViewChild('btnshow', null) btnshowcompr: ElementRef;
  @ViewChild('btnclose', null) btnclose: ElementRef;
  @ViewChild('inptprove', null) inptprove: ElementRef;
  @ViewChild('listadetcompras', null) listadetcompras: ElementRef;
  @ViewChild('icon', null) icon: ElementRef;
  @ViewChild(ComprasProveedorComponent, null) public fmrcomprasproveedor: ComprasProveedorComponent;
  @ViewChild(ComprasArticuloComponent, null) public frmcomprasdetalles: ComprasArticuloComponent;
  @ViewChild(ArticuloDialogComponent, null) public fmarticulodialog: ArticuloDialogComponent;
  @ViewChild(SearchFacturaComponent, null) public frmsearchfactura: SearchFacturaComponent;
  @ViewChild(AddCompraComponent, null) public newcompra: AddCompraComponent;
  @ViewChild(AlertComponent, null) alert: AlertComponent;
  @ViewChild(LoadingComponent, null) loading: LoadingComponent;
  @ViewChild(InfoComponent, null) info: InfoComponent;
  @ViewChild('txtdireccion', null) txtdireccion: ElementRef;
  @ViewChild(MatPaginator, null) paginator: MatPaginator;
  @ViewChild(MatSort, null) sort: MatSort;
  displayedColumns: string[] = [
    'idcompra',
    'proveedor',
    'ruc',
    'documento',
    'serie',
    'numero',
    'fecemi',
    'fvcto',
    'clasepago',
    'estado',
    'moneda',
    'total',
    'acciones'
  ];


  expandedStates: boolean[] = [false];
  public usuario: Usuario = new Usuario();
  public compra: Compra = new Compra();
  public articulo: Articulo = new Articulo();
  public precio: Precio = new Precio();
  public proveedor: Proveedor = new Proveedor();
  public detcompras: DetalleCompra[] = [];
  public monedas: Moneda[] = [];

  public facturas: any[] = [];
  public tipo_filtro: number = 0;
  public guias: Guia[] = [];
  public compras: Compra[] = [];
  public filtro: Filtro = new Filtro();
  public testitem: DetalleCompra = new DetalleCompra();
  public detcompra: DetalleCompra = new DetalleCompra();
  public alertType: AlertType = new AlertType();
  public options: ALertOption = new ALertOption();
  public isadddetcompra: boolean = false;
  public isnota: boolean = false
  public index: number = 0;
  public numitem: number = 1;
  public pagarticulo: any;
  public fechaHoraActual = new Date();
  public search = { top: 10, clase: 0, subclase: 0, subgrupo: 0, nombre: '', codigo: '', opcion: 'nombre', scale: 'DESC', fechaprogd: this.data.DateNowCurrent(), fechaprogh: this.data.DateNowCurrent() }
  constructor(private title: Title, private data: DataService, private auth: AuthService, private dialog: MatDialog) {
    const firstDayOfMonth = new Date(this.fechaHoraActual.getFullYear(), this.fechaHoraActual.getMonth(), 1);
    this.filtro.fecini = moment(firstDayOfMonth).format('YYYY-MM-DD');
    this.filtro.fecfin = moment(this.fechaHoraActual).format('YYYY-MM-DD');
    this.filtro.tipofecha = 'fecemi'
    this.filtro.idsucursal = this.data.getSucursalId()
    this.mostrarFiltro()
  }

  ngOnInit() {
    this.title.setTitle('Compras | Sistema Venin');
    this.usuario = this.auth.getCurrentUser();
    //this.getFacturas();
  }

  getFacturas() {
    this.data.GetSimple(this.data.api.factura).subscribe(r => {
      console.log(r);

      this.compras = r;
    })
  }
  reiniciarFiltro() {
    this.filtro = {
      ...this.reiniciarObjetoFiltro(this.filtro), // Copia los campos tipofecha, fecini, fecfin
    };
  }

  // Función para reiniciar el objeto filtro manteniendo tipofecha, fecini, fecfin
  private reiniciarObjetoFiltro(obj: Filtro): Partial<Filtro> {
    const { tipofecha, fecini, fecfin, idsucursal } = obj;
    return { tipofecha, fecini, fecfin, idsucursal };
  }

  showfrmproveedor() {
    // this.newproveedor.show(()=>{
    //   this.proveedor=this.newproveedor.proveedor;
    // })
  }

  mostrarFiltro() {
    console.log(this.filtro);
    this.data.Post('filtrardoc/Compras', this.filtro).subscribe(r => {
      console.log(r);
      if (r.status === 'error') {
        this.compras = [];
        // this.data.notify(r.message,"Error",this.alertType.error);

      } else {
        this.compras = r.data;
      }


    }), (e => { this.data.notify(e.message, "Error", this.alertType.error); })

  }

  editCompra(idcompra) {
    const dialogRef = this.dialog.open(AddCompraComponent, {
      width: '95%',
      maxWidth: '1200px',
      disableClose: true,
      data: { id: idcompra }
    });

    dialogRef.afterClosed().subscribe(result => {
      console.log("Cerrado");
        this.mostrarFiltro()
    });
  }

  showfrmfactura() {
    const dialogRef = this.dialog.open(AddCompraComponent, {
      width: '95%',
      maxWidth: '1200px',
      disableClose: true
    });

    dialogRef.afterClosed().subscribe(result => {
      if (result) {
        console.log("Cerrado");

      }
    });
  }

  habilitar(compra: any) {
    this.data.wait('Habilitando documento');
    if (!compra.idcompra) {
      this.data.notifyClose();
      this.data.notify("Error en el documento", "Error", this.data.alertType.warning)
      return
    }
    const payload = { habilitado: true }

    this.data.Patch(this.data.api.compra, compra.idcompra.toString(), payload).subscribe(
      (r) => {
        this.data.notifyClose();
        this.data.notify("Actualizado", "Exito", this.data.alertType.success)
      },
      error => { this.data.notify("Error al actualizar", "Error", this.data.alertType.warning) }
    )
  }

  getDocColor(doc: string): string {
    const colors: any = {
      'FAC': 'primary',
      'BOL': 'accent',
      'CRE': 'warn',
      'DEB': 'warn'
    };
    return colors[doc] || '';
  }

  // Colores y texto para estados
  getEstadoColor(estado: string): string {
    switch (estado) {
      case 'EMI': return 'badge-emi';      // Azul suave/grisáceo
      case 'ANU': return 'badge-anulado';  // Rojo/Naranja suave
      default: return 'badge-default';
    }
  }

  getMonedaColor(moneda: string): string {
  switch (moneda) {
    case 'PEN': return 'badge-soles';    // Un azul intermedio
    case 'USD': return 'badge-dolares';  // Un verde azulado (teal)
    default: return 'badge-default';
  }
}

  getEstadoText(estado: string): string {
    const estados: any = {
      'PEN': 'Pendiente',
      'CAN': 'Cancelado',
      'ANU': 'Anulado'
    };
    return estados[estado] || estado;
  }
}
