import { NgModule } from '@angular/core';
import { Routes, RouterModule } from '@angular/router';
import { AuthGuard } from './Security/auth.guard';
import { LoginComponent } from './Components/Usuario/login/login.component';
import { IndexComponent } from './Components/index/index/index.component';
import { ArticuloComponent } from './Components/articulo/articulo/articulo.component';
import { AprobacionesComponent } from './Components/aprobaciones/aprobaciones.component';
import { CaracteristicasComponent } from './Components/caracteristicas/caracteristicas.component';
import { EstrategiasComponent } from './Components/estrategias/estrategias.component';
import { SolicitudRequerimientoComponent } from './Components/solicitud-requerimiento/solicitud-requerimiento.component';
import { OrdenCompraComponent } from './Components/orden-compra/orden-compra.component';
import { ReporteOrdenCompraComponent } from './Components/informes/ordencompra/reporte-orden-compra/reporte-orden-compra.component';
import { PersonalComponent } from './Components/personal/personal.component';
import { ComprasComponent } from './Components/compras/compras.component';
import { AjusteComponent } from './Components/ajuste/ajuste.component';
import { PedidoIndexComponent } from './Components/pedido/pedido-index/pedido-index.component';
import { FacturacionComponent } from './Components/facturacion/facturacion.component';
import { GuiaElectronicaComponent } from './Components/guia-electronica/guia-electronica.component';
import { IngresoComponent } from './Components/ingreso/ingreso.component';
import { ProveedorComponent } from './Components/proveedor/proveedor.component';
import { ClienteIndexComponent } from './Components/cliente/cliente-index/cliente-index.component';
import { OrdenProduccionComponent } from './Components/orden-produccion/orden-produccion.component';
import { TransportistaComponent } from './Components/transportista/transportista.component';
import { ConductorComponent } from './Components/conductor/conductor.component';
import { VehiculoComponent } from './Components/vehiculo/vehiculo.component';
import { NotasCreditoComponent } from './Components/notas-credito/notas-credito.component';
import { SalidasComponent } from './Components/salidas/salidas.component';
import { CotizacionComponent } from './Components/cotizacion/cotizacion.component';
import { DashboardComponent } from './Components/dashboard/dashboard.component';
import { EscritorioComponent } from './Components/escritorio/escritorio.component';
import { AsistenteComponent } from './Components/asistente/asistente.component';

const routes: Routes = [

  { path:'',component:EscritorioComponent,canActivate: [AuthGuard]  },
  { path:'escritorio',component:EscritorioComponent,canActivate: [AuthGuard]  },
  { path:'articulo',component:ArticuloComponent,canActivate: [AuthGuard]  },
  { path:'ajuste',component:AjusteComponent,canActivate: [AuthGuard]  },
  { path:'clientes',component:ClienteIndexComponent,canActivate: [AuthGuard]  },
  { path:'ventas',component:PedidoIndexComponent,canActivate: [AuthGuard]  },
  { path:'notascredito',component:NotasCreditoComponent,canActivate: [AuthGuard]  },
  { path:'transportistas',component:TransportistaComponent,canActivate: [AuthGuard]  },
  { path:'conductores',component:ConductorComponent,canActivate: [AuthGuard]  },
  { path:'vehiculos',component:VehiculoComponent,canActivate: [AuthGuard]  },
  
  { path:'facturacion',component:FacturacionComponent,canActivate: [AuthGuard]  },
  { path:'usuario/login',component:LoginComponent},
  { path:'usuario/index',component:IndexComponent ,canActivate: [AuthGuard]},
  { path:'aprobaciones',component:AprobacionesComponent,canActivate: [AuthGuard]},
  { path:'caracteristicas',component:CaracteristicasComponent,canActivate: [AuthGuard]},
  { path:'estrategias',component:EstrategiasComponent,canActivate: [AuthGuard]},
  { path:'sol_requerimiento',component:SolicitudRequerimientoComponent,canActivate: [AuthGuard]},
  { path:'ordencompra',component:OrdenCompraComponent,canActivate: [AuthGuard]},
  { path:'reporte_ordencompra',component:ReporteOrdenCompraComponent,canActivate: [AuthGuard]},
  { path:'personal',component:PersonalComponent,canActivate: [AuthGuard]},
  { path:'compras',component:ComprasComponent,canActivate: [AuthGuard]},
  { path:'proveedor',component:ProveedorComponent,canActivate: [AuthGuard]},
  { path:'guias',component:GuiaElectronicaComponent,canActivate: [AuthGuard]},
  { path:'ingresos',component:IngresoComponent,canActivate: [AuthGuard]},
  { path:'salidas',component:SalidasComponent,canActivate: [AuthGuard]},
  { path:'ordenprod',component:OrdenProduccionComponent,canActivate: [AuthGuard]},
  { path:'cotizaciones',component:CotizacionComponent,canActivate: [AuthGuard]},
  { path:'dashboard',component:DashboardComponent,canActivate: [AuthGuard]},
  { path:'asistente',component:AsistenteComponent,canActivate: [AuthGuard]},

];

@NgModule({
  imports: [RouterModule.forRoot(routes,{onSameUrlNavigation: 'reload'})],
  exports: [RouterModule]
})

export class AppRoutingModule { }
