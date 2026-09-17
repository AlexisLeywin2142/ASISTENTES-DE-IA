import { Component, ElementRef, OnInit, ViewChild } from '@angular/core';
import { Title } from '@angular/platform-browser';
import { ActivatedRoute, Router } from '@angular/router';
import html2canvas from 'html2canvas';
import jsPDF from 'jspdf';
import * as moment from 'moment';
import { Factura } from 'src/app/Models/factura/factura';
import { Filtro } from 'src/app/Models/filtro/filtro';
import { DetCajaIngreso } from 'src/app/Models/ingreso/detcajaing/det-caja-ingreso';
import { Ingreso } from 'src/app/Models/ingreso/ingreso';
import { Usuario } from 'src/app/Models/usuario/usuario';
import { AuthService } from 'src/app/Service/auth.service';
import { DataService } from 'src/app/Service/data.service';

@Component({
  selector: 'app-print-estados-cuentas',
  templateUrl: './print-estados-cuentas.component.html',
  styleUrls: ['./print-estados-cuentas.component.css']
})
export class PrintEstadosCuentasComponent implements OnInit {
  @ViewChild('backButton', null) backButton: ElementRef;
  public IdIngreso: any;
  public usuario: Usuario = new Usuario();
  public filtro: Filtro = new Filtro()
  public ingreso: Ingreso = new Ingreso()
  public listaEstadoCuentas:any;
  public total:number = 0;
  public lista_detalles: DetCajaIngreso[] = []
  public fechaHoraActual: Date = new Date()
  public empresa: any;
  public pagventas:any = 0;
  //backButton:boolean = true;
  @ViewChild('pagina', null) public pagina: ElementRef;
  constructor(private title: Title, private data: DataService,  private auth: AuthService, private route: ActivatedRoute, private router: Router, private activatedRoute: ActivatedRoute) { }

  ngOnInit() {
    this.IdIngreso = this.route.snapshot.paramMap.get('ingresoId');
    this.getEmpresa()
    this.GetEstadoCuenta()
  }
  public isbutton: Boolean = true;
  click: boolean = false;



  getEmpresa() {
    this.data.GetSimple(this.data.api.empresa).subscribe(r => {
      console.log("Empresa:", r);
      this.empresa = r[0];
    }), (error) => {
      console.log(error);

    };
  }

  // async print() {
  //   const doc = new jsPDF({ orientation: 'p', unit: 'px', format: [820, this.pagina.nativeElement.offsetHeight + 80] });
  //   doc.setDisplayMode('');
  //   let html = this.pagina.nativeElement;
  //   await doc.html(this.pagina.nativeElement, { margin: 0, x: 0, y: 0 });
  //   var blobPDF = new Blob([], { type: 'application/pdf' });
  //   var blobUrl = URL.createObjectURL(blobPDF);  //<--- THE ERROR APPEARS HERE
  //   console.log(blobUrl);
  //   window.open(blobUrl);  // will open a new tab
  //   doc.autoPrint({ variant: 'non-conform' });
  //   doc.save("informe_liquidacion.pdf");
  // }

  async print() {
    const backButton = document.getElementById('backButton');
    if (backButton) {
      backButton.classList.add('d-none');
    }else{
      console.log("no encontrado");
      
    }
  
    // Remover el iframe anterior si existe
    const existingIframe = document.querySelector('iframe');
    if (existingIframe) {
      document.body.removeChild(existingIframe);
    }
  
    const element = this.pagina.nativeElement;
  
    // Calcular el `scale` dinámicamente según el ancho de la pantalla
    const screenWidth = window.innerWidth;
    const scale = screenWidth > 768 ? 2 : 1;  // Escala mayor para pantallas grandes
  
    const canvas = await html2canvas(element, { scale: scale, useCORS: true });
    const imgData = canvas.toDataURL('image/png');
  
    // Definir las dimensiones del formato A4 en mm
    const pageWidth = 210; // Ancho de A4 en mm
    const pageHeight = 297; // Alto de A4 en mm
    const imgWidth = pageWidth;
    const imgHeight = (canvas.height * pageWidth) / canvas.width;
  
    const doc = new jsPDF({
      orientation: 'p',
      unit: 'mm',
      format: 'a4'
    });
  
    let position = 0;
    let heightLeft = imgHeight;
  
    // Añadir la primera página
    doc.addImage(imgData, 'PNG', 0, position, imgWidth, imgHeight);
    heightLeft -= pageHeight;
  
    // Añadir páginas adicionales si el contenido es más grande que una página
    while (heightLeft > 0) {
      position = heightLeft - imgHeight;
      doc.addPage();
      doc.addImage(imgData, 'PNG', 0, position, imgWidth, imgHeight);
      heightLeft -= pageHeight;
    }
  
    doc.autoPrint({ variant: 'non-conform' });
  
    const blob = doc.output('blob');
    const url = URL.createObjectURL(blob);
  
    const iframe = document.createElement('iframe');
    iframe.style.display = 'none';
    iframe.src = url;
    document.body.appendChild(iframe);
  
    iframe.onload = () => {
      if (iframe.contentWindow) {
        iframe.contentWindow.print();
        
      }
    };
    
    if (backButton) {
      backButton.classList.remove('d-none');
    }
    
  }

  mouseenter() {
    if (!this.click) {
      this.isbutton = true;
    } else {
      this.isbutton = false;
    }
  }

  back() {
    window.history.back();
  }

  GetEstadoCuenta() {
    this.data.Post('estadocuenta', this.filtro).subscribe(r => {
      console.log(r);
      this.listaEstadoCuentas = r;
    }, (e) => {
      console.log(e.error);
    })
  }

  GetDiasVencidos(fvcto){
    const fechaActual = moment(this.fechaHoraActual, 'YYYY-MM-DD');
      const fechaVencimiento = moment(fvcto);

      // Calcular la diferencia en días
      return fechaActual.diff(fechaVencimiento, 'days');
  }

  GetTotal(listafacturas:Factura[]){
    let sumatotal = 0;
    if (listafacturas) {
      listafacturas.forEach(element => {
        if (element.documen == 'NCR') {
          sumatotal-=(+element.saldo)
        }else{
          sumatotal+=(+element.saldo)}
      });
    }
    return sumatotal
  }

}
