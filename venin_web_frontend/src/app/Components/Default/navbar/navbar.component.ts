import { Component, OnInit, OnDestroy, ViewChild } from '@angular/core';
import { Subscription } from 'rxjs';
import { Router } from '@angular/router';
import {AuthService} from '../../../Service/auth.service';
import { DataService } from 'src/app/Service/data.service';
import { Usuario } from 'src/app/Models/usuario/usuario';
import { SelectSucursalComponent } from '../../select-sucursal/select-sucursal.component';
import { EditEmpresaComponent } from '../../edit-empresa/edit-empresa.component';
import { ReporteGeneralOCComponent } from '../../reporte-general-oc/reporte-general-oc.component';
import { MatDialog } from '@angular/material';
import { KardexComponent } from '../../informes/kardex/kardex.component';
import { UnidadMedidaComponent } from '../../unidad/unidad-medida/unidad-medida.component';
import { VentasComponent } from '../../informes/ventas/ventas.component';
import { ComprasInformesComponent } from '../../informes/compras-informes/compras-informes.component';
import { ComprasinfComponent } from '../../informes/compras/comprasinf.component';
import { ListaSaldosComponent } from '../../lista-saldos/lista-saldos.component';
import { ListaPreciosComponent } from '../../lista-precios/lista-precios.component';
import { HerramientasComponent } from '../../herramientas/herramientas.component';
import { UtilidadComponent } from '../../informes/utilidad/utilidad.component';

@Component({
  selector: 'app-navbar',
  templateUrl: './navbar.component.html',
  styleUrls: ['./navbar.component.css']
})
export class NavbarComponent implements OnInit, OnDestroy {
  private userSub: Subscription;
  public nombre;
  public usuario :Usuario = new Usuario();
  public nivel:any;
  public islogin:boolean=false;
  public sucursal:string= "";
  @ViewChild(SelectSucursalComponent, null) modal_sucursal: SelectSucursalComponent;
  
  @ViewChild(KardexComponent, null) modalkardex: KardexComponent;
  @ViewChild(ReporteGeneralOCComponent, null) reporte_ordenescompra: ReporteGeneralOCComponent;
  @ViewChild(EditEmpresaComponent, null) modal_empresa: EditEmpresaComponent;
  @ViewChild(UnidadMedidaComponent, null) modal_unidades: UnidadMedidaComponent;
  @ViewChild(VentasComponent, null) modalventas: VentasComponent;
  @ViewChild(ComprasinfComponent, null) modalcompras: ComprasinfComponent;
  @ViewChild(HerramientasComponent, null) modalherramientaslog: HerramientasComponent;
  
  @ViewChild(ListaPreciosComponent, null) modal_listaprecios: ListaPreciosComponent;
  @ViewChild(ListaSaldosComponent, null) modal_listasaldos: ListaSaldosComponent;
  @ViewChild(UtilidadComponent, null) modalUtilidad: UtilidadComponent;
  constructor(private router: Router,private auth:AuthService, private data:DataService,public dialog: MatDialog ){ }

  ngOnInit() {
    this.userSub = this.auth.currentUser$.subscribe(user => {
      this.usuario = user ? user : new Usuario();
      if (user) {
        this.data.getSucursalObj().subscribe((obj) => {
          this.sucursal = obj.nombre;
        }, (error) => { console.log(error.error) });
      } else {
        this.sucursal = '';
      }
    });
  }

  ngOnDestroy() {
    if (this.userSub) { this.userSub.unsubscribe(); }
  }

  logout(){
    this.auth.logoutUser();
  }
  cerrar_sistema(){
    this.auth.logoutUser();
  }

  isLogin(){
    if(this.auth.getCurrentUser() != undefined){
      return true;
    } else{ return false;}
  }
  show_sucursal(){
    this.modal_sucursal.show(() =>{
    })
  }


  show_empresa(){
    this.modal_empresa.show(() =>{
      this.reloadPage();
    })
  }

  show_ordenescompras(){
    console.log("abriendo ordenes de compra");
    const dialogRef = this.dialog.open(ReporteGeneralOCComponent, {
      width: '90vw',
      maxWidth: '400px',
    });

    dialogRef.afterClosed().subscribe(result => {
      // this.mostrarFiltro();
    });
  }

  showmodal_kardex(){
    this.modalkardex.show(() =>{
    })
  }

  showmodal_unidades(){
    this.modal_unidades.show(() =>{
    })
  }

  /*
  openLink(url: string): void {
    this.data.open(url);
  }*/

  openLink(url: string, event?: MouseEvent): void {
    // Detectar Ctrl (Windows) o Cmd (Mac)
    if (event && (event.ctrlKey || event.metaKey)) {
      // Abrir en pestaña nueva manteniendo la ruta de Angular
      // Usamos /#/ porque tu proyecto parece usar HashStrategy
      window.open(window.location.origin + url, '_blank');
    } else {
      // Navegación normal
      this.router.navigateByUrl(url);
    }
  }

  showmodal_infventas(){
    this.modalventas.show(() =>{
    })
  }
  showmodal_utilidad(){
    this.modalUtilidad.show(() =>{
    })
  }

  // show_listasaldos(){
  //   // this.modal_listasaldos.show(() =>{
  //   // })
  //   this.modal_listasaldos.ImprimirSaldos();
  // }

  show_listaprecios(){
    this.modal_listaprecios.show(() =>{
    })

  }

  showmodal_infcompras(){
    this.modalcompras.show(() =>{
    })
  }

  reloadPage() {
    window.location.reload();
  }

  showmodal_herr_logistica(){
    this.modalherramientaslog.show(() =>{
    })
  }
}
