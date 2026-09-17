import { Component, OnInit, ViewChild } from '@angular/core';
import { MatTableDataSource, MatPaginator, MatSort, MatDialog } from '@angular/material';
import { Title } from '@angular/platform-browser';
import { DataService } from 'src/app/Service/data.service';
import { AddAprobacionesComponent } from './add-aprobaciones/add-aprobaciones.component';
import { AddFacturaComponent } from '../facturacion/add-factura/add-factura.component';
import { Cliente } from 'src/app/Models/cliente/cliente';
import { Factura } from 'src/app/Models/factura/factura';
import { AddSolicitudRequerimientoComponent } from '../solicitud-requerimiento/add-solicitud-requerimiento/add-solicitud-requerimiento.component';
import { Router } from '@angular/router';
import { AddOrdenCompraComponent } from '../orden-compra/add-orden-compra/add-orden-compra.component';




@Component({
  selector: 'app-aprobaciones',
  templateUrl: './aprobaciones.component.html',
  styleUrls: ['./aprobaciones.component.css']
})
export class AprobacionesComponent implements OnInit {
  usuario: any
  aprobaciones = [];
  tiposDocumento: any[] = [];
  totalAprobaciones = 0;
  filtro = { top: 10, scale: 'DESC', tipo_doc: 'factura', estado: 'Pendiente' };
  aprobador = { idaprobador: null, nombre: '' }; // Cambiar por el usuario logueado

  @ViewChild(AddFacturaComponent, null) newfactura: AddFacturaComponent;

  displayedColumns: string[] = ['documento', 'estado', 'fecha_aprobacion', 'acciones'];

  constructor(private data: DataService,private titleService: Title, public dialog: MatDialog,private router: Router) { 
    this.usuario = this.data.getCurrentUser();
    this.titleService.setTitle("Aprobaciones | Sistema Venin");
    console.log("Usuario:", this.usuario);
    if (this.usuario.aprobador == null) {
      this.router.navigate(['/']);
    }
    this.aprobador.idaprobador = this.usuario.aprobador.idaprobador;
    this.aprobador.nombre = this.usuario.nombre;
  }

  ngOnInit(): void {
    this.GetAprobaciones();
    this.cargarTiposDocumento();
  }

  GetAprobaciones() {
    this.data.searchAprobaciones(this.aprobador.idaprobador.toString(), this.filtro).subscribe(data => {
      console.log("Obtenido:", data.data);
      if (data.message != "success") {
        this.aprobaciones = [];
        console.log(data.message);
      } else {
        this.aprobaciones = data.data;
        this.totalAprobaciones = data.data.length;
      }
    }, (error) => {
      this.aprobaciones = [];
      console.log(error.error.message);
    });
  }

  cargarTiposDocumento() {
    this.data.GetSimple("modelos").subscribe((data) => {
      
      console.log("Tipos documento: ",data);
      
      this.tiposDocumento = data;
    }, error => {
      console.error('Error al cargar los tipos de documento', error);
    });
  }

  OrdenarItems() {
    this.GetAprobaciones();
  }

  SearchAprobaciones() {
    this.GetAprobaciones();
  }

  changePage(event: any) {
    this.filtro.top = event.pageSize;
    this.GetAprobaciones();
  }

  openAddDialog() {
    const dialogRef = this.dialog.open(AddAprobacionesComponent, {
      width: '90vw',
      maxWidth: '600px',
      disableClose: true
    });

    dialogRef.afterClosed().subscribe(result => {
      if (result) {
        this.GetAprobaciones();
      }
    });
  }


  aprobar(idaprobacion: any) {
    const aprobacion = {
      estado: "Aprobado",
      aprobador_id: this.aprobador.idaprobador,
      aprobacion_id: idaprobacion
    };
    console.log(aprobacion);

    this.data.aprobar(aprobacion).subscribe(data => {
      console.log(data);
      this.GetAprobaciones();
    }
      , (error) => { console.log(error.error.message); }
    );

  }


  rechazar(idaprobacion: any) {
    const aprobacion = {
      estado: "Rechazado",
      aprobador_id: this.aprobador.idaprobador,
      aprobacion_id: idaprobacion
    };
    console.log(aprobacion);

    this.data.aprobar(aprobacion).subscribe(data => {
      console.log(data);
      this.GetAprobaciones();
    }
      , (error) => { console.log(error.error.message); }
    );

  }


  verDocumento(doc: any) {
    if (doc.content_type.model == "factura") {
      this.showViewfactura(doc.documento_info.id);
    }else if (doc.content_type.model == "solicitudrequerimiento") {
      this.editSolicitudForm(doc.documento_info.id);
    }else if (doc.content_type.model == "ordencompra") {
      this.editOrdenForm(doc.documento_info.id);
    }else{
      console.log("No se puede abrir el documento");
    }
  }

  

  showViewfactura(id) {
    this.data.GetFromValue(this.data.api.factura, "idfactura", id).subscribe((data) => {
      console.log("Obteniendo Factura", data);
      const res = data[0] as Factura
      this.newfactura.serie_boleta = this.data.getSerieBoleta();
      this.newfactura.serie_factura = this.data.getSerieFactura();
      this.newfactura.factura = new Factura()
      this.newfactura.cliente = new Cliente()
      this.newfactura.iseditable = false;
      this.newfactura.detfactus = []
      this.newfactura.factura = res
      this.newfactura.cliente = res.idcliente as Cliente
      this.newfactura.isenabled = false

      this.newfactura.show(() => {
        this.SearchAprobaciones();
        console.log("cerrado");
      })
    }, (error) => {
      console.log(error.error.message);
    }
    );
  }

  editSolicitudForm(id: any) {
      this.data.GetFromId("solicitud_compra", id).subscribe((data) => {
        console.log("Obteniendo Solicitud", data);
        const dialogRef = this.dialog.open(AddSolicitudRequerimientoComponent, {
          width: '90vw',
          maxWidth: '1000px',
          data: {id: id,isreadonly: true}
          
        });
    
        dialogRef.afterClosed().subscribe(result => {
          this.SearchAprobaciones();
        });
      }, (error) => {
        console.log(error.error.message);
      }
      );
      
    }

    editOrdenForm(id: any) {
      this.data.GetFromId("orden_compra", id).subscribe((data) => {
        console.log("Obteniendo Orden Compra", data);
        const dialogRef = this.dialog.open(AddOrdenCompraComponent, {
          width: '90vw',
          maxWidth: '1200px',
          data: {id: id,isreadonly: true}
          
        });
    
        dialogRef.afterClosed().subscribe(result => {
          this.SearchAprobaciones();
        });
      }, (error) => {
        console.log(error.error.message);
      }
      );
      
    }

}
