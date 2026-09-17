import { Component, ElementRef, OnInit, ViewChild } from '@angular/core';
import { Factura } from 'src/app/Models/factura/factura';
import { DataService } from 'src/app/Service/data.service';
import { AlertComponent } from '../../objects/alert/alert/alert.component';
import { InfoComponent } from '../../objects/info/info/info.component';
import { LoadingComponent } from '../../objects/loading/loading.component';

@Component({
  selector: 'app-pedido-dialog',
  templateUrl: './pedido-dialog.component.html',
  styleUrls: ['./pedido-dialog.component.css']
})
export class PedidoDialogComponent implements OnInit {
  @ViewChild('btnshow', null) btnshow: ElementRef;
  @ViewChild('btnclose', null) btnclose: ElementRef;
  @ViewChild(AlertComponent, null) alert: AlertComponent;
  @ViewChild(LoadingComponent, null) loading: LoadingComponent;
  @ViewChild(InfoComponent, null) info: InfoComponent;
  public isShow: boolean = false;
  public pagina: number = 0;
  public pedidos: Factura[] = [];
  public pedido: Factura = new Factura();
  public isEdit: boolean = false;
  public funcion: Function = null;
  public pagpddg: any;
  public search = '';
  public modal="";
  public showdelete:boolean = false;
  public zindex:number = 10000;
  public usuario = null;
  public cantidad:number = 0;
  public isclosed:Boolean=false;
  constructor(private data: DataService) { }

  ngOnInit() {
  }
  public show(affterfunction: Function = null) {
    this.isclosed =false;
      this.funcion = affterfunction;
      this.isShow = true;
      this.showTab(1);
      this.showdelete=false;
      setTimeout(() => {
          this.btnshow.nativeElement.click();
          this.info.hide();
          this.GetData();
      }, 10);
  }
  async GetData() {
    await this.data.selectP(this.data.api.facturatemp,'sel-fill').then(r=>{
      if(r[0].idfactura != '' ){
        this.pedidos = r;
      } else{this.pedidos =[];}
      
    }).catch(e=>{console.log(e)});
    
}
showTab(i) {
    this.pagina = i;
    if(this.pagina == 1){this.modal ='modal-lg';}
    else{this.modal='';}
  }


  select(i:any){
    this.pedido = this.pedidos[i];
    this.isclosed=true;
    this.btnclose.nativeElement.click();
    
  }
  close() {
    if(!this.isclosed){
      this.btnclose.nativeElement.click();
    }
    setTimeout(() => { this.isShow=false; }, 1000);
    setTimeout(() => {if (this.funcion != null) { this.funcion(); } }, 10);
}
}

