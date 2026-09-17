import { Component, ElementRef, OnInit, ViewChild } from '@angular/core';
import { Title } from '@angular/platform-browser';
import { ActivatedRoute, Router } from '@angular/router';
import jsPDF from 'jspdf';
import { Filtro } from 'src/app/Models/filtro/filtro';
import { DetCajaIngreso } from 'src/app/Models/ingreso/detcajaing/det-caja-ingreso';
import { Ingreso } from 'src/app/Models/ingreso/ingreso';
import { Usuario } from 'src/app/Models/usuario/usuario';
import { AuthService } from 'src/app/Service/auth.service';
import { DataService } from 'src/app/Service/data.service';

@Component({
  selector: 'app-print-ingreso',
  templateUrl: './print-ingreso.component.html',
  styleUrls: ['./print-ingreso.component.css']
})
export class PrintIngresoComponent implements OnInit {
  public IdIngreso: any;
  public usuario: Usuario = new Usuario();
  public filtro: Filtro = new Filtro()
  public ingreso: Ingreso = new Ingreso()
  public lista_detalles: DetCajaIngreso[] = []
  @ViewChild('pagina', null) public pagina: ElementRef;
  constructor(private title: Title, private data: DataService,  private auth: AuthService, private route: ActivatedRoute, private router: Router, private activatedRoute: ActivatedRoute) { }

  ngOnInit() {
    this.IdIngreso = this.route.snapshot.paramMap.get('ingresoId');
    this.getIngreso()
  }
  public isbutton: Boolean = true;
  click: boolean = false;
  async print() {
    const doc = new jsPDF({ orientation: 'p', unit: 'px', format: [820, this.pagina.nativeElement.offsetHeight + 80] });
    doc.setDisplayMode('');
    let html = this.pagina.nativeElement;
    await doc.html(this.pagina.nativeElement, { margin: 0, x: 0, y: 0 });
    var blobPDF = new Blob([], { type: 'application/pdf' });
    var blobUrl = URL.createObjectURL(blobPDF);  //<--- THE ERROR APPEARS HERE
    console.log(blobUrl);
    window.open(blobUrl);  // will open a new tab
    doc.autoPrint({ variant: 'non-conform' });
    doc.save("informe_liquidacion.pdf");
  }

  mouseenter() {
    if (!this.click) {
      this.isbutton = true;
    } else {
      this.isbutton = false;
    }
  }

  back() {
    this.router.navigateByUrl("/ingresos");
  }

  getIngreso() {
    this.data.GetFromValue(this.data.api.ingreso, 'idingreso', this.IdIngreso).subscribe(r => {
      if (r.length > 0) {
        this.ingreso = r[0]
        this.GetDetalles()
        console.log('Ingreso obtenido', this.ingreso);
      } else {
        console.log("datos no encontrados");
      }
    }, (e) => {
      console.log(e.error);
    })
  }

  GetDetalles() {
    this.data.GetFromValue(this.data.api.detcajaing, 'idingreso', this.ingreso.idingreso.toString()).subscribe((r) => {
      this.lista_detalles = r;
      console.log(this.lista_detalles);

    }, (error) => { })
  }
}
