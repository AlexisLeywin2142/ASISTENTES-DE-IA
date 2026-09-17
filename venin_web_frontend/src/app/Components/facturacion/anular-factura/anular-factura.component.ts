import { Component, ElementRef, OnInit, ViewChild } from '@angular/core';
import { AlertComponent } from '../../objects/alert/alert/alert.component';
import { DatePipe } from '@angular/common';
import { ALertOption } from 'src/app/Models/alert/alert-option';
import { Factura } from 'src/app/Models/factura/factura';
import { Filtro } from 'src/app/Models/filtro/filtro';
import { AuthService } from 'src/app/Service/auth.service';
import { DataService } from 'src/app/Service/data.service';
import { InfoComponent } from '../../objects/info/info/info.component';
import { LoadingComponent } from '../../objects/loading/loading.component';
import { BajaDocumento } from 'src/app/Models/bajadocumento/baja-documento';
import * as moment from 'moment';

@Component({
  selector: 'app-anular-factura',
  templateUrl: './anular-factura.component.html',
  styleUrls: ['./anular-factura.component.css']
})
export class AnularFacturaComponent implements OnInit {
  @ViewChild('btnanularfactu', null) btnshow: ElementRef;
  @ViewChild('btnclose', null) btnclose: ElementRef;
  @ViewChild('artloading', null) artloading: LoadingComponent;
  @ViewChild('artinfo', null) artinfo: InfoComponent;
  @ViewChild(AlertComponent, null) alert: AlertComponent;
  public funcion: Function;
  public isShow: boolean = false;
  public zindex: number = 10000;
  public factura: Factura = new Factura()
  public alertoption: ALertOption = new ALertOption()
  public filtro: Filtro = new Filtro()
  public motivoanulacion: string = ''
  constructor(private data: DataService, private datepipe: DatePipe, private auth: AuthService) { }

  ngOnInit() {
  }

  public show(affterfunction: Function = null) {

    this.funcion = affterfunction;
    this.isShow = true;
    setTimeout(async () => {
      this.btnshow.nativeElement.click();
      this.artloading.show('Cargando datos');
      this.alertoption.showCancelButton = true
      //this.PrepararData();
      this.artloading.hide();
    }, 10);
  }

  close() {

    this.btnclose.nativeElement.click();
    setTimeout(() => { this.isShow = false; }, 700);
    setTimeout(() => { if (this.funcion != null) { this.funcion(); } }, 10);
  }

  buscarDocumento() {

    this.data.Post('filtrardoc/Factura', this.filtro).subscribe((r) => {
      console.log(r)
      this.factura = r.data[0]
    }, (error) => console.log(error)
    )
  }

  anularFactura() {
    this.factura.estado = "ANU"
    const payload = {
      estado: "ANU",
      idsucursal: this.data.getSucursalId()
    }
    this.artloading.show("Anulando Factura");
    this.data.Put(this.data.api.factura, this.factura.idfactura.toString(), payload).subscribe(r => {
      console.log(r.message);
      console.log(r.data);
      try {

        this.guardarBaja(r.data.idfactura).subscribe(
          (res) => {
            if (this.factura.documen == "PED") {
              this.artloading.hide()
              this.close()
              return
            }
            this.anularNubefact(r.data.idfactura).then(() => {
              this.artloading.hide()
              this.close()
            })
          },
          (error) => { }
        )

      } catch (error) {
        this.artloading.hide();
        console.error("Error al guardar en nubefact", error)
        this.close()
      }

    }, (error) => { console.log(error) })
  }

  async anularNubefact(idfactura) {
    await this.data.AsyncGetFromId('anula_factura', idfactura).then(r => {
      console.log(r);
      let res = JSON.stringify(r);

    }).catch(error => {
      console.log(error);
    })
  }

  guardarBaja(idfactura) {
    let bajadoc = new BajaDocumento()
    bajadoc.fechagen = moment(new Date()).format('YYYY-MM-DD');
    bajadoc.fechacom = this.factura.fecha
    bajadoc.descrip = this.factura.motivonota
    bajadoc.idfactura = idfactura
    bajadoc.numerodoc = this.factura.numero.toString()
    bajadoc.serie = this.factura.serie
    if (this.factura.documen === 'BOL') {
      bajadoc.tipodoc = '2';
    } else if (this.factura.documen === 'NCR') {
      bajadoc.tipodoc = '3';
    } else if (this.factura.documen === 'PED') {
      bajadoc.tipodoc = '4';
    } else {
      bajadoc.tipodoc = '1';
    }
    bajadoc.texto = this.motivoanulacion
    return this.data.Post(this.data.api.bajadocumento, bajadoc)
  }

  ActualizarBaja(idfactura) {
    let bajadoc = new BajaDocumento()
    bajadoc.fechagen = moment(new Date()).format('YYYY-MM-DD');
    bajadoc.fechacom = this.factura.fecha
    bajadoc.descrip = this.factura.motivonota
    bajadoc.idfactura = idfactura
    bajadoc.numerodoc = this.factura.numero.toString()
    bajadoc.serie = this.factura.serie
    bajadoc.tipodoc = this.factura.tip_iden
    bajadoc.texto = this.motivoanulacion
    return this.data.Post(this.data.api.bajadocumento, bajadoc)
  }

  guardar() {
    if (!this.motivoanulacion) {
      this.data.notify("Ingrese un motivo", "Error", this.data.alertType.error)
    } else {
      this.data.notify("Desea anular este documento?", "Atencion", this.data.alertType.warning, this.alertoption, () => {
        if (this.factura.estado == 'ANU') {
          this.data.notify("Este documento ya fue anulado", "Atencion", this.data.alertType.info)
        } else {
          this.anularFactura();
        }
      }, null)
    }
  }

}
