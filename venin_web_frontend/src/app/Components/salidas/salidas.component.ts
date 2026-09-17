import { Component, OnInit } from '@angular/core';
import { Title } from '@angular/platform-browser';
import { Router } from '@angular/router';
import * as moment from 'moment';
import { AlertType } from 'src/app/Models/alert/alert-type';
import { Cliente } from 'src/app/Models/cliente/cliente';
import { Filtro } from 'src/app/Models/filtro/filtro';
import { Ingreso } from 'src/app/Models/ingreso/ingreso';
import { Usuario } from 'src/app/Models/usuario/usuario';
import { AuthService } from 'src/app/Service/auth.service';
import { DataService } from 'src/app/Service/data.service';
import { AddSalidaComponent } from './add-salida/add-salida.component';
import { MatDialog } from '@angular/material';

@Component({
  selector: 'app-salidas',
  templateUrl: './salidas.component.html',
  styleUrls: ['./salidas.component.css']
})
export class SalidasComponent implements OnInit {

  public usuario: Usuario = new Usuario();
  public salidas: any[] = [];
  public pagarticulo: any = 0;
  public tipo_filtro: number = 0;
  public filtro: Filtro = new Filtro();
  public clientes: Cliente[] = []
  public cliente: Cliente = new Cliente();
  public fechaHoraActual = new Date();
  public medios_pago: any[] = [];
  public search = { top: 10, clase: 0, subclase: 0, subgrupo: 0, nombre: '', codigo: '', opcion: 'nombre', scale: 'DESC', fechaprogd: this.data.DateNowCurrent(), fechaprogh: this.data.DateNowCurrent() }
  public alertType: AlertType = new AlertType();

  constructor(private title: Title, private data: DataService, private auth: AuthService, private route: Router, private dialog: MatDialog) {
    const firstDayOfMonth = new Date(this.fechaHoraActual.getFullYear(), this.fechaHoraActual.getMonth(), 1);
    this.filtro.fecini = moment(firstDayOfMonth).format('YYYY-MM-DD');
    this.filtro.fecfin = moment(this.fechaHoraActual).format('YYYY-MM-DD');
    this.filtro.idsucursal = this.data.getSucursalId()
    this.mostrarFiltro()
  }

  ngOnInit() {
    this.title.setTitle('Caja Salidas | Sistema Venin');
    this.usuario = this.auth.getCurrentUser();
    this.getClientes()
    //this.getFacturas();
  }

  getClientes() {
    this.data.GetSimple(this.data.api.cliente).subscribe(r => this.clientes = r)
  }



  reiniciarFiltro() {
    this.filtro = {
      ...this.reiniciarObjetoFiltro(this.filtro), // Copia los campos tipofecha, fecini, fecfin
    };
  }

  private reiniciarObjetoFiltro(obj: Filtro): Partial<Filtro> {
    const { tipofecha, fecini, fecfin } = obj;
    return { tipofecha, fecini, fecfin };
  }

  showfrmingreso() {
    const dialogRef = this.dialog.open(AddSalidaComponent, {
      width: '65%',
      height: '50%',
      maxWidth: '1200px',
      disableClose: true
    });

    dialogRef.afterClosed().subscribe(result => {
      console.log("Cerrado");
      this.mostrarFiltro()
    });
  }

  showeditingreso(item: any) {
    console.log(item);
    
    const dialogRef = this.dialog.open(AddSalidaComponent, {
      width: '65%',
      height: '50%',
      maxWidth: '1200px',
      disableClose: true,
      data: { isedit: true, salida: item }
    });

    dialogRef.afterClosed().subscribe(result => {
      console.log("Cerrado");
      this.mostrarFiltro()
    });
  }

  mostrarFiltro() {
    console.log(this.filtro);
    this.data.Post('filtrardoc/Salida', this.filtro).subscribe(r => {
      console.log(r);
      if (r.status === 'error') {
        this.salidas = [];
        console.log(r.message);

        //this.data.notify(r.message, "Error", this.alertType.error);

      } else {
        this.salidas = r.data;
      }


    }), (e => { this.data.notify(e.message, "Error", this.alertType.error); })

  }

  print(idingreso: any) {
    this.route.navigateByUrl('/printer/ingreso/' + idingreso);
  }

}
