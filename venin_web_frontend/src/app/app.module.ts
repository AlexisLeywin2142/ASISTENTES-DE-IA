import { BrowserModule } from '@angular/platform-browser';
import { LOCALE_ID, NgModule } from '@angular/core';
import { HttpClientModule } from '@angular/common/http';
import { AppRoutingModule } from './app-routing.module';
import { AppComponent } from './app.component';
import { QRCodeModule } from 'angularx-qrcode';
import localeEs from '@angular/common/locales/es';
//taost
import { NotifierModule, NotifierOptions } from 'angular-notifier';
//paginacion
import { NgbModule } from '@ng-bootstrap/ng-bootstrap';
import { NgxPaginationModule } from 'ngx-pagination';
//app autocomplete
import { NgSelectModule } from '@ng-select/ng-select';

// Forms module
import { FormsModule } from '@angular/forms';
import { AuthGuard } from './Security/auth.guard';
import { LoginComponent } from './Components/Usuario/login/login.component';
import { ReactiveFormsModule } from '@angular/forms';
import { HeaderComponent } from './Components/Default/header/header.component';
import { NavbarComponent } from './Components/Default/navbar/navbar.component';
import { SidebarComponent } from './Components/Default/sidebar/sidebar.component';
import { FooterComponent } from './Components/Default/footer/footer.component';
import { LoadingComponent } from './Components/objects/loading/loading.component';
import { NothingComponent } from './Components/objects/nothing/nothing.component';
import { AlertComponent } from './Components/objects/alert/alert/alert.component';
import { DeleteModalComponent } from './Components/objects/delete/delete-modal/delete-modal.component';
import { ModalComponent } from './Components/objects/modal/modal/modal.component';
import { InfoComponent } from './Components/objects/info/info/info.component';
import { MessageComponent } from './Components/objects/message/message/message.component';
import { SpanComponent } from './Components/objects/span/span/span.component';
import { UnidadMedidaComponent } from './Components/unidad/unidad-medida/unidad-medida.component';
import { TipoProductoComponent } from './Components/tipoproducto/tipo-producto/tipo-producto.component';
import { WaitingComponent } from './Components/objects/waiting/waiting/waiting.component';
import { IndexComponent } from './Components/index/index/index.component';
import { ArticuloComponent } from './Components/articulo/articulo/articulo.component';
import { ArticuloEditComponent } from './Components/articulo/articulo-edit/articulo-edit.component';
import { ClaseComponent } from './Components/clase/clase/clase.component';
import { SubClaseComponent } from './Components/subclase/sub-clase/sub-clase.component';
import { SubGrupoComponent } from './Components/subgrupo/sub-grupo/sub-grupo.component';
import { CatalogoProductoComponent } from './Components/catalogoproducto/catalogo-producto/catalogo-producto.component';
import { PreciosComponent } from './Components/precios/precios/precios.component';
import { ClienteIndexComponent } from './Components/cliente/cliente-index/cliente-index.component';
import { DialogAfectoIgvComponent } from './Components/afectoigv/dialog/dialog-afecto-igv/dialog-afecto-igv.component';
import { ClienteEditComponent } from './Components/cliente/cliente-edit/cliente-edit.component';
import { ClienteDialogComponent } from './Components/cliente/cliente-dialog/cliente-dialog.component';
import { ArticuloDialogComponent } from './Components/articulo/articulo-dialog/articulo-dialog.component';
import { PedidoIndexComponent } from './Components/pedido/pedido-index/pedido-index.component';
import { PedidoListComponent } from './Components/pedido/pedido-list/pedido-list.component';
import { PedidoDialogComponent } from './Components/pedido/pedido-dialog/pedido-dialog.component';
import { TableRowComponent } from './Modules/table/table-row/table-row.component';
import { PedidoIndexTableRowComponent } from './Components/pedido/pedido-index/elements/pedido-index-table-row/pedido-index-table-row.component';
import { PrintPedidoComponent } from './Components/print/print-pedido/print-pedido.component';
import { StringToNumberPipe } from './string-to-number.pipe';
import { ClienteRegisterComponent } from './Components/cliente/cliente-register/cliente-register.component';
import { ComprasComponent } from './Components/compras/compras.component';
import { ComprasProveedorComponent } from './Components/compras/compras-proveedor/compras-proveedor.component';
import { ComprasArticuloComponent } from './Components/compras/compras-detcompra/compras-detcompra.component';
import { AjusteComponent } from './Components/ajuste/ajuste.component';
import { DatePipe, registerLocaleData } from '@angular/common';
import { VentasDetalladoComponent } from './Components/informes/ventas-detallado/ventas-detallado.component';
import { VentaProductDetalladoComponent } from './Components/informes/venta-product-detallado/venta-product-detallado.component';
import { ComprasInformesComponent } from './Components/informes/compras-informes/compras-informes.component';
import { ComprasDetallesInformesComponent } from './Components/informes/compras-detalles-informes/compras-detalles-informes.component';
import { PrintVentasComponent } from './Components/print/print-ventas/print-ventas.component';
import { VentasComponent } from './Components/informes/ventas/ventas.component';
import { PrintVentasProductosComponent } from './Components/print/print-ventas-productos/print-ventas-productos.component';
import { PrintComprasComponent } from './Components/print/print-compras/print-compras.component';
import { PrintComprasProductosComponent } from './Components/print/print-compras-productos/print-compras-productos.component';
import { ComprasinfComponent } from './Components/informes/compras/comprasinf.component';
import { ConfiguracionComponent } from './Components/configuracion/configuracion.component';
import { PrintKardexComponent } from './Components/print/print-kardex/print-kardex.component';
import { KardexComponent } from './Components/informes/kardex/kardex.component';
import { FacturacionComponent } from './Components/facturacion/facturacion.component';
import { AddFacturaComponent } from './Components/facturacion/add-factura/add-factura.component';
import { EditFacturaComponent } from './Components/facturacion/edit-factura/edit-factura.component';
import { SearchFacturaComponent } from './Components/compras/search-factura/search-factura.component';
import { PrintFacturaComponent } from './Components/print/print-factura/print-factura.component';
import { PrintBoletaComponent } from './Components/print/print-boleta/print-boleta.component';
import { AddCompraComponent } from './Components/compras/add-compra/add-compra.component';
import { AnularFacturaComponent } from './Components/facturacion/anular-factura/anular-factura.component';
import { IngresoComponent } from './Components/ingreso/ingreso.component';
import { AddIngresoComponent } from './Components/ingreso/add-ingreso/add-ingreso.component';
import { PrintIngresoComponent } from './Components/print/print-ingreso/print-ingreso.component';
import { PrintEstadoCuentaComponent } from './Components/print/print-estado-cuenta/print-estado-cuenta.component';
import { PrintEstadosCuentasComponent } from './Components/print/print-estados-cuentas/print-estados-cuentas.component';
import { PrintCreditosACobrarComponent } from './Components/print/print-creditos-acobrar/print-creditos-acobrar.component';
import { EstadoCuentaComponent } from './Components/informes/estado-cuenta/estado-cuenta.component';
import { AddNotaCreditoComponent } from './Components/facturacion/add-nota-credito/add-nota-credito.component';
import { PrintNotaCreditoComponent } from './Components/print/print-nota-credito/print-nota-credito.component';
import { GuiaElectronicaComponent } from './Components/guia-electronica/guia-electronica.component';
import { AddGuiaComponent } from './Components/guia-electronica/add-guia/add-guia.component';
import { ConductorComponent } from './Components/conductor/conductor.component';
import { TransportistaComponent } from './Components/transportista/transportista.component';
import { VehiculoComponent } from './Components/vehiculo/vehiculo.component';
import { AddTransportistaComponent } from './Components/transportista/add-transportista/add-transportista.component';
import { AddVehiculoComponent } from './Components/vehiculo/add-vehiculo/add-vehiculo.component';
import { AddConductorComponent } from './Components/conductor/add-conductor/add-conductor.component';
import { PrintGuiaComponent } from './Components/print/print-guia/print-guia.component';
import { SelectSucursalComponent } from './Components/select-sucursal/select-sucursal.component';
import { AddAjusteComponent } from './Components/ajuste/add-ajuste/add-ajuste.component';
import { PrintFacturaA4Component } from './Components/print/print-factura-a4/print-factura-a4.component';
import { PrintNotaCreditoA4Component } from './Components/print/print-nota-credito-a4/print-nota-credito-a4.component';
import { PrintBoletaA4Component } from './Components/print/print-boleta-a4/print-boleta-a4.component';
import { EditEmpresaComponent } from './Components/edit-empresa/edit-empresa.component';
import { DashboardComponent } from './Components/dashboard/dashboard.component';
import { ListaPreciosComponent } from './Components/lista-precios/lista-precios.component';
import { ListaSaldosComponent } from './Components/lista-saldos/lista-saldos.component';
import { CotizacionComponent } from './Components/cotizacion/cotizacion.component';
import { AddCotizacionComponent } from './Components/cotizacion/add-cotizacion/add-cotizacion.component';
import { PrintPedidoA4Component } from './Components/print-pedido-a4/print-pedido-a4.component';
import { AprobacionesComponent } from './Components/aprobaciones/aprobaciones.component';
import { CaracteristicasComponent } from './Components/caracteristicas/caracteristicas.component';
import { EstrategiasComponent } from './Components/estrategias/estrategias.component';
import { BrowserAnimationsModule } from '@angular/platform-browser/animations';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { MatButtonModule } from '@angular/material/button';
import { MatCardModule } from '@angular/material/card';
import { FlexLayoutModule } from '@angular/flex-layout';
import { MatIconModule } from '@angular/material/icon';
import { MatTableModule } from '@angular/material/table';
import { MatPaginatorIntl, MatPaginatorModule } from '@angular/material/paginator';
import { AddEstrategiaComponent } from './Components/estrategias/add-estrategia/add-estrategia.component';
import { MatDialogModule } from '@angular/material/dialog';
import { AddCaracteristicaComponent } from './Components/caracteristicas/add-caracteristica/add-caracteristica.component';
import { NivelAprobacionComponent } from './Components/nivel-aprobacion/nivel-aprobacion.component';
import { AddNivelAprobacionComponent } from './Components/nivel-aprobacion/add-nivel-aprobacion/add-nivel-aprobacion.component';
import { AddAprobacionesComponent } from './Components/aprobaciones/add-aprobaciones/add-aprobaciones.component';
import { MatChip, MatChipsModule, MatExpansionModule, MatMenuModule, MatProgressSpinnerModule, MatSortModule, MatTabsModule } from '@angular/material';
import { SolicitudRequerimientoComponent } from './Components/solicitud-requerimiento/solicitud-requerimiento.component';
import { OrdenCompraComponent } from './Components/orden-compra/orden-compra.component';
import { AddOrdenCompraComponent } from './Components/orden-compra/add-orden-compra/add-orden-compra.component';
import { AddSolicitudRequerimientoComponent } from './Components/solicitud-requerimiento/add-solicitud-requerimiento/add-solicitud-requerimiento.component';
import { SelectSolicitudRequerimientoComponent } from './Components/orden-compra/select-solicitud-requerimiento/select-solicitud-requerimiento.component';
import { ReporteOrdenCompraComponent } from './Components/informes/ordencompra/reporte-orden-compra/reporte-orden-compra.component';
import { PersonalComponent } from './Components/personal/personal.component';
import { getSpanishPaginatorIntl } from './shared/mat-paginator-intl-es';
import { AddPersonalComponent } from './Components/personal/add-personal/add-personal.component';
import { ReporteGeneralOCComponent } from './Components/reporte-general-oc/reporte-general-oc.component';
import { AddDocumentoCompraComponent } from './Components/compras/add-documento-compra/add-documento-compra.component';
import { ProveedorComponent } from './Components/proveedor/proveedor.component';
import { AddProveedorComponent } from './Components/proveedor/add-proveedor/add-proveedor.component';
import { OrdenProduccionComponent } from './Components/orden-produccion/orden-produccion.component';
import { AddOrdenProduccionComponent } from './Components/orden-produccion/add-orden-produccion/add-orden-produccion.component';
import { PrintVentasDiariasComponent } from './Components/print-ventas-diarias/print-ventas-diarias.component';
import { LimitarDecimalesDirective } from './Directives/limitar-decimales/limitar-decimales.directive';
import { ReporteOrdenProduccionComponent } from './Components/reporte-orden-produccion/reporte-orden-produccion.component';
import { ReporteSolRequerimientoComponent } from './Components/reporte-sol-requerimiento/reporte-sol-requerimiento.component';
import { NotasCreditoComponent } from './Components/notas-credito/notas-credito.component';
import { SalidasComponent } from './Components/salidas/salidas.component';
import { AddSalidaComponent } from './Components/salidas/add-salida/add-salida.component';
import { ReporteVentasCajaComponent } from './Components/reporte-ventas-caja/reporte-ventas-caja.component';
import { PrintCotizacionA4Component } from './Components/print/print-cotizacion-a4/print-cotizacion-a4.component';
import { SelectCotizacionComponent } from './Components/facturacion/select-cotizacion/select-cotizacion.component';
import { HerramientasComponent } from './Components/herramientas/herramientas.component';
import { EscritorioComponent } from './Components/escritorio/escritorio.component';
import { UtilidadComponent } from './Components/informes/utilidad/utilidad.component';
import { AsistenteComponent } from './Components/asistente/asistente.component';

const customNotifierOptions: NotifierOptions = {
  position: {
    horizontal: {
      position: 'right',
      distance: 12
    },
    vertical: {
      position: 'top',
      distance: 12,
      gap: 10
    }
  },
  theme: 'material',
  behaviour: {
    autoHide: 5000,
    onClick: 'hide',
    onMouseover: 'pauseAutoHide',
    showDismissButton: true,
    stacking: 4
  },
  animations: {
    enabled: true,
    show: {
      preset: 'slide',
      speed: 300,
      easing: 'ease'
    },
    hide: {
      preset: 'fade',
      speed: 300,
      easing: 'ease',
      offset: 50
    },
    shift: {
      speed: 300,
      easing: 'ease'
    },
    overlap: 150
  }
};

registerLocaleData(localeEs, 'es-ES');

@NgModule({
  declarations: [
    AppComponent,
    LoginComponent,
    HeaderComponent,
    NavbarComponent,
    SidebarComponent,
    FooterComponent,
    LoadingComponent,
    NothingComponent,
    AlertComponent,
    DeleteModalComponent,
    ModalComponent,
    InfoComponent,
    MessageComponent,
    SpanComponent,
    TipoProductoComponent,
    WaitingComponent,
    IndexComponent,
    ArticuloComponent,
    ArticuloEditComponent,
    ClaseComponent,
    SubClaseComponent,
    SubGrupoComponent,
    CatalogoProductoComponent,
    PreciosComponent,
    UnidadMedidaComponent,
    ClienteIndexComponent,
    DialogAfectoIgvComponent,
    ClienteEditComponent,
    ClienteDialogComponent,
    ArticuloDialogComponent,
    PedidoIndexComponent,
    PedidoListComponent,
    PedidoDialogComponent,
    TableRowComponent,
    PedidoIndexTableRowComponent,
    PrintPedidoComponent,
    StringToNumberPipe,
    ClienteRegisterComponent,
    ComprasComponent,
    ComprasProveedorComponent,
    ComprasArticuloComponent,
    AjusteComponent,
    VentasDetalladoComponent,
    VentaProductDetalladoComponent,
    ComprasInformesComponent,
    ComprasDetallesInformesComponent,
    PrintVentasComponent,
    VentasComponent,
    PrintVentasProductosComponent,
    PrintComprasComponent,
    PrintComprasProductosComponent,
    ComprasinfComponent,
    ConfiguracionComponent,
    PrintKardexComponent,
    KardexComponent,
    FacturacionComponent,
    AddFacturaComponent,
    EditFacturaComponent,
    SearchFacturaComponent,
    PrintFacturaComponent,
    PrintBoletaComponent,
    AddCompraComponent,
    AnularFacturaComponent,
    IngresoComponent,
    AddIngresoComponent,
    PrintIngresoComponent,
    PrintEstadoCuentaComponent,
    PrintEstadosCuentasComponent,
    PrintCreditosACobrarComponent,
    EstadoCuentaComponent,
    AddNotaCreditoComponent,
    PrintNotaCreditoComponent,
    GuiaElectronicaComponent,
    AddGuiaComponent,
    ConductorComponent,
    TransportistaComponent,
    VehiculoComponent,
    AddTransportistaComponent,
    AddVehiculoComponent,
    AddConductorComponent,
    PrintGuiaComponent,
    SelectSucursalComponent,
    AddAjusteComponent,
    PrintFacturaA4Component,
    PrintNotaCreditoA4Component,
    PrintBoletaA4Component,
    EditEmpresaComponent,
    DashboardComponent,
    ListaPreciosComponent,
    ListaSaldosComponent,
    CotizacionComponent,
    AddCotizacionComponent,
    PrintPedidoA4Component,
    AprobacionesComponent,
    CaracteristicasComponent,
    EstrategiasComponent,
    AddEstrategiaComponent,
    AddCaracteristicaComponent,
    NivelAprobacionComponent,
    AddNivelAprobacionComponent,
    AddAprobacionesComponent,
    SolicitudRequerimientoComponent,
    OrdenCompraComponent,
    AddOrdenCompraComponent,
    AddSolicitudRequerimientoComponent,
    SelectSolicitudRequerimientoComponent,
    ReporteOrdenCompraComponent,
    PersonalComponent,
    AddPersonalComponent,
    ReporteGeneralOCComponent,
    AddDocumentoCompraComponent,
    ProveedorComponent,
    AddProveedorComponent,
    OrdenProduccionComponent,
    AddOrdenProduccionComponent,
    PrintVentasDiariasComponent,
    LimitarDecimalesDirective,
    ReporteOrdenProduccionComponent,
    ReporteSolRequerimientoComponent,
    NotasCreditoComponent,
    SalidasComponent,
    AddSalidaComponent,
    ReporteVentasCajaComponent,
    PrintCotizacionA4Component,
    SelectCotizacionComponent,
    HerramientasComponent,
    EscritorioComponent,
    UtilidadComponent,
    AsistenteComponent

  ],
  imports: [
    BrowserModule,
    AppRoutingModule,
    HttpClientModule,
    ReactiveFormsModule,
    FormsModule,
    NotifierModule.withConfig(customNotifierOptions),
    NgbModule,
    NgSelectModule,
    NgxPaginationModule,
    QRCodeModule,
    BrowserAnimationsModule,
    MatInputModule,
    MatSelectModule,
    MatButtonModule,
    MatCardModule,
    MatIconModule,
    FlexLayoutModule,
    MatTableModule,
    MatPaginatorModule,
    MatDialogModule,
    MatMenuModule,
    MatSortModule,
    MatProgressSpinnerModule,
    MatChipsModule,
    MatExpansionModule,
    MatTabsModule

  ],
  providers: [AuthGuard, DatePipe, { provide: LOCALE_ID, useValue: 'en-US' },{ provide: MatPaginatorIntl, useValue: getSpanishPaginatorIntl() }],
  entryComponents: [
    AddEstrategiaComponent,
    AddCaracteristicaComponent,
    AddCompraComponent,
    AddAprobacionesComponent,
    AddSolicitudRequerimientoComponent,
    AddOrdenCompraComponent,
    SelectSolicitudRequerimientoComponent,
    AddPersonalComponent,
    ReporteGeneralOCComponent,
    AddDocumentoCompraComponent,
    AddProveedorComponent,
    AddOrdenProduccionComponent,
    AddSalidaComponent
    
  ],
    
  bootstrap: [AppComponent]
})
export class AppModule { }
