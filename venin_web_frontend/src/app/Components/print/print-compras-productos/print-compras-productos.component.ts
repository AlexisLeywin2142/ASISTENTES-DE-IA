import { Component, ElementRef, OnInit, ViewChild } from '@angular/core';
import { Title } from '@angular/platform-browser';
import { ActivatedRoute, Router } from '@angular/router';
import jsPDF from 'jspdf';
import { DetalleCompra } from 'src/app/Models/compra/detallecompra/detalle-compra';
import { PrintDetail } from 'src/app/Models/print/print-detail';
import { PrintHeader } from 'src/app/Models/print/print-header';
import { RangoFechas } from 'src/app/Models/rangofechas/rango-fechas';
import { AuthService } from 'src/app/Service/auth.service';
import { DataService } from 'src/app/Service/data.service';

@Component({
  selector: 'app-print-compras-productos',
  templateUrl: './print-compras-productos.component.html',
  styleUrls: ['./print-compras-productos.component.css']
})
export class PrintComprasProductosComponent implements OnInit {

  constructor(private title: Title, private data: DataService,  private auth: AuthService, private route: ActivatedRoute, private router:Router,private activatedRoute: ActivatedRoute) { }
  facturaId: string = '0';
  public cabecera: PrintHeader = new PrintHeader();
  public detalle: PrintDetail[] = [];
  public detcompras: any[] = [];
  public sumacantidad:number = 0;
  public sumapreuni:number = 0;
  public sumatotal:number = 0;
  public pagventas:any = 0;
  public rangofechas: RangoFechas= new RangoFechas();
  public today = new Date();
  public empresa: any;
  @ViewChild('pagina', null) public pagina: ElementRef;
  async ngOnInit() {
    this.title.setTitle('Informe de ventas de productos detallada.');
    
    this.rangofechas=this.data.getFechas();
    console.log(this.rangofechas);
    await this.GetData().then(()=>{
      this.GetTotalCompras()
      this.getEmpresa()});
  }

  printer() {
    const doc = new jsPDF();
    console.log(this.pagina.nativeElement);
    doc.text("Hello world!", 10, 10);
    doc.save("a4.pdf");
  }

  getEmpresa() {
    this.data.GetSimple(this.data.api.empresa).subscribe(r => {
      console.log("Empresa:", r);
      this.empresa = r[0];
    }), (error) => {
      console.log(error);

    };
  }

  async GetData(){
    await this.data.PrintP(this.data.api.detcompra,this.rangofechas).then(r => {
      console.log(r);
      if (r.length<1) {
        console.error("Error");
      }else{
        this.detcompras = r;
      }
    }).catch(e => { console.log(e) });
  }

  GetTotalCompras(){
    this.detcompras.forEach(detalle => {
      this.sumacantidad+= +detalle.cantidad
      this.sumapreuni+= +detalle.precio
      this.sumatotal+= +detalle.subtotal1
    });
    
  }

  public isbutton: Boolean = true;
  click:boolean = false;
  async print() {
      const doc = new jsPDF({ orientation: 'l', unit: 'px', format: [820, this.pagina.nativeElement.offsetHeight + 80] });
      doc.setDisplayMode('');
      let html = this.pagina.nativeElement;
      await doc.html(this.pagina.nativeElement, { margin: 0, x: 0, y: 0 });
      var blobPDF =  new Blob([  ], { type : 'application/pdf'});
      var blobUrl = URL.createObjectURL(blobPDF);  //<--- THE ERROR APPEARS HERE
      console.log(blobUrl);
      window.open(blobUrl);  // will open a new tab
      doc.autoPrint({variant: 'non-conform'});
      doc.save("Informe_ventas_productos_detallado.pdf");
  }
  mouseenter() {
    if(!this.click){
      this.isbutton = true;
    } else{
      this.isbutton = false;
    }
  }

  back(){
    this.router.navigateByUrl("/");
  }

}
