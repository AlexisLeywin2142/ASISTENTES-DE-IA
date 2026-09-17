import { Component, EventEmitter, Input, OnInit, Output } from '@angular/core';
import { DetalleFactura } from 'src/app/Models/factura/detallefactura/detalle-factura';
import { Usuario } from 'src/app/Models/usuario/usuario';
import { AuthService } from 'src/app/Service/auth.service';

@Component({
  selector: 'app-pedido-index-table-row',
  templateUrl: './pedido-index-table-row.component.html',
  styleUrls: ['./pedido-index-table-row.component.css']
})
export class PedidoIndexTableRowComponent implements OnInit {

  public usuario: Usuario = new Usuario();
  constructor(private auth: AuthService) { }
  @Input() nombre?: string;
  @Input() detalle?: DetalleFactura = new DetalleFactura();
  ishover?: Boolean = false;
  @Output() precio_change = new EventEmitter<number>();
  @Output() cantidad_change = new EventEmitter<number>();
  @Output() delete = new EventEmitter<number>();
  ngOnInit() {

    this.usuario = this.auth.getCurrentUser();

  }

  precio_changed() {
    if (this.detalle != null) {
      if (this.detalle.preuni != undefined) {
        if (this.detalle.preuni.trim() != "") {
          this.precio_change.emit(parseFloat(this.detalle.preuni));
        }
      }
    }
  }
  cantidad_changed() {
    if (this.detalle != null) {
      if (this.detalle.cantidad != undefined) {
        if (this.detalle.cantidad.trim() != "") {
          this.cantidad_change.emit(parseFloat(this.detalle.cantidad));
        }
      }
    }
  }

  esPrecioInvalido(): boolean {
    if (!this.detalle
        || this.detalle.preuni === undefined
        || this.detalle.preciomin === undefined) {
      return false;
    }

    const precio = parseFloat(this.detalle.preuni);
    const precioMin = parseFloat(this.detalle.preciomin);
    return precio < precioMin;
  }

  deleted() {
    this.delete.emit();
  }
  mouseenter() {
    this.ishover = true;
  }
  mouseleave() {
    this.ishover = false;
  }

}
