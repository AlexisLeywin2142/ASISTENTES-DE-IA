import { Component, ElementRef, OnInit, ViewChild } from '@angular/core';
import { Factura } from 'src/app/Models/factura/factura';
import { Filtro } from 'src/app/Models/filtro/filtro';
import { DataService } from 'src/app/Service/data.service';
import { NotifyService } from 'src/app/Service/notify.service';
import { InfoComponent } from '../../objects/info/info/info.component';
import { LoadingComponent } from '../../objects/loading/loading.component';
import { AlertComponent } from '../../objects/alert/alert/alert.component';
import { Cotizacion } from 'src/app/Models/cotizacion/cotizacion';

@Component({
  selector: 'app-select-cotizacion',
  templateUrl: './select-cotizacion.component.html',
  styleUrls: ['./select-cotizacion.component.css']
})
export class SelectCotizacionComponent implements OnInit {

  public isShow: boolean = false;
  public funcion: Function = null;
  @ViewChild('btnshow', null) btnshow: ElementRef;
  @ViewChild('btnclose', null) btnclose: ElementRef;
  @ViewChild('cotloading', null) cotloading: LoadingComponent;
  @ViewChild('artinfo', null) artinfo: InfoComponent;
  @ViewChild(AlertComponent, null) alert: AlertComponent;
  @ViewChild(InfoComponent, null) info: InfoComponent;
  public onCotizacionSelected: Function;
  public pagina: number = 0;
  public search = { fecha: '', documen: '', serie: '', numero: '' };
  public filtro: Filtro = new Filtro();
  public cotizaciones: Cotizacion[] = [];
  public pagart: any;
  public usuario = null;
  public idsucursal: number = 0;
  public showdelete: boolean = false;
  public modal = "modal-lg";
  private _isClosing = false;
  constructor(private data: DataService, private notify: NotifyService) {

  }

  ngOnInit() {
  }

  public show(affterfunction: Function = null) {
    this.funcion = affterfunction;
    this.isShow = true;
    this.showdelete = false;
    this.cotizaciones = []
    console.log(parseInt(this.data.getSucursalId()));
    setTimeout(() => {
      this.btnshow.nativeElement.click();
      this.usuario = this.data.getCurrentUser();
      // this.idsucursal = parseInt(this.data.getSucursalId())

      this.GetData();
    }, 10);
  }

  GetData() {
    if (!this.filtro) {
      this.data.GetFromValue(this.data.api.cotizacion, 'estado', 'EMI').subscribe(r => {
        r.length > 0 ? this.cotizaciones = r : this.cotizaciones = []
      })
    } else {

      this.data.Post('search_cotizacion', this.filtro).subscribe(r => {
        console.log(r)
        r.length > 0  ? this.cotizaciones = r : this.cotizaciones = []
      })
    }
  }

  showTab(i) {

    this.pagina = i;
    if (this.pagina == 1) { this.modal = 'modal-lg'; }
    else { this.modal = ''; }
  }

  SearchData() {
    if (!this.filtro) {
      this.data.GetFromValue(this.data.api.cotizacion, 'like', this.search.fecha).subscribe(r => {
        r.length > 0 ? this.cotizaciones = r : this.cotizaciones = []
        console.log(this.cotizaciones);
      })
    } else {
      // this.filtro.documen = this.search.documen;
      this.filtro.serie = this.search.serie;
      (this.filtro.numero as string) =  this.search.numero;
      console.log(this.filtro);

      this.data.Post('search_cotizacion', this.filtro).subscribe(r => {
        console.log(r)
        r.length > 0 ? this.cotizaciones = r : this.cotizaciones = []
        console.log(this.cotizaciones);
      })
    }

  }
  close() {
    // Si ya estamos en medio de un cierre, no hacemos nada
    if (this._isClosing) return;

    this._isClosing = true;

    // Disparamos el click de cerrar
    this.btnclose.nativeElement.click();

    // Tiempo de espera para desactivar la vista
    setTimeout(() => {
      this.isShow = false;
    }, 1000);

    // Llamada a la función callback
    setTimeout(() => {
      if (this.funcion) {
        this.funcion();
      }
    }, 10);

    // Una vez que asumes que todo el proceso de cierre ya acabó,
    // reseteas el flag para poder cerrar de nuevo en el futuro
    setTimeout(() => {
      this._isClosing = false;
    }, 1000 + 10);
  }

  SelectItem(cotizacion: Cotizacion) {
    // const cotizacion:Cotizacion = this.cotizaciones[i];


    if (this.onCotizacionSelected) {
      this.onCotizacionSelected(cotizacion);
      this.close()
    }

  }
}
