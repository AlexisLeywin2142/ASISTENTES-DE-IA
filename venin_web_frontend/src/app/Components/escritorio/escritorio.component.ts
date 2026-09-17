import { Component, OnInit, ViewChild } from '@angular/core';
import { MatDialog } from '@angular/material';
import { AuthService } from 'src/app/Service/auth.service';
import { DataService } from 'src/app/Service/data.service';
import { ComprasComponent } from '../compras/compras.component';
import { Factura } from 'src/app/Models/factura/factura';
import { OrdenProduccionComponent } from '../orden-produccion/orden-produccion.component';
import { KardexComponent } from '../informes/kardex/kardex.component';
import { Router } from '@angular/router';
import { VentasComponent } from '../informes/ventas/ventas.component';

interface ManagedWindow {
  [key: string]: Window | null;
}

@Component({
  selector: 'app-escritorio',
  templateUrl: './escritorio.component.html',
  styleUrls: ['./escritorio.component.css']
})
export class EscritorioComponent implements OnInit {

  private windowManager: ManagedWindow = {};

  @ViewChild(KardexComponent, null) modalkardex: KardexComponent;
  @ViewChild(OrdenProduccionComponent, null) ordenProduccion: OrdenProduccionComponent;
  @ViewChild(Factura, null) factura: Factura;
  @ViewChild(ComprasComponent, null) compras: ComprasComponent;
  @ViewChild(VentasComponent, null) modalventas: VentasComponent;

  constructor(private router: Router, private auth: AuthService, private data: DataService, public dialog: MatDialog) { }

  ngOnInit() {
    
  }

  openLink(path: string) {
    this.router.navigate(['/' + path]); 
  }

  // Limpiar referencias de ventanas cerradas
  trackClosedWindows() {
    setInterval(() => {
      for (const key in this.windowManager) {
        if (this.windowManager.hasOwnProperty(key)) {
          const win = this.windowManager[key];
          if (win && win.closed) {
            this.windowManager[key] = null;
          }
        }
      }
    }, 5000);
  }

  showmodal_kardex() {
    this.modalkardex.show(() => {
    })
  }

  showmodal_infventas(){
    this.modalventas.show(() =>{
    })
  }
  
}