import { ChangeDetectorRef, Component, ElementRef, OnInit, ViewChild } from '@angular/core';
import { AlertComponent } from '../objects/alert/alert/alert.component';
import { DatePipe } from '@angular/common';
import { Router } from '@angular/router';
import { AlertType } from 'src/app/Models/alert/alert-type';
import { RangoFechas } from 'src/app/Models/rangofechas/rango-fechas';
import { Usuario } from 'src/app/Models/usuario/usuario';
import { AuthService } from 'src/app/Service/auth.service';
import { DataService } from 'src/app/Service/data.service';
import { VentasComponent } from '../informes/ventas/ventas.component';
import { InfoComponent } from '../objects/info/info/info.component';
import { LoadingComponent } from '../objects/loading/loading.component';
import { NothingComponent } from '../objects/nothing/nothing.component';
import { Clase } from 'src/app/Models/clase/clase';
import { SubClase } from 'src/app/Models/subclase/sub-clase';
import { SubGrupo } from 'src/app/Models/subgrupo/sub-grupo';
import { jsPDF } from 'jspdf';
import 'jspdf-autotable';
import { Observable, of } from 'rxjs';
import { tap, catchError } from 'rxjs/operators';

@Component({
  selector: 'app-lista-precios',
  templateUrl: './lista-precios.component.html',
  styleUrls: ['./lista-precios.component.css']
})
export class ListaPreciosComponent implements OnInit {

  @ViewChild('btnclose', null) btnclose: ElementRef;
  @ViewChild('btnshow', null) btnshow: ElementRef;
  @ViewChild(AlertComponent, null) alert: AlertComponent;
  @ViewChild(LoadingComponent, null) loading: LoadingComponent;
  @ViewChild(NothingComponent, null) public nothing: NothingComponent;
  @ViewChild(InfoComponent, null) info: InfoComponent;
  @ViewChild(VentasComponent, null) impventas: VentasComponent;
  public usuario: Usuario = new Usuario();
  public rangofechas: RangoFechas = new RangoFechas();
  public tipoinforme = '1';
  public idsucursal: number = 1;
  public funcion: Function = null;
  public isShow: boolean = false;
  public pagina: number = 0;
  public modal = "modal-lg";
  public clases: Clase[] = [];
  public subclases: SubClase[] = [];
  public subgrupos: SubGrupo[] = [];
  public zindex: number = 10000;
  public alertType: AlertType = new AlertType();
  public search = { top: 9999, opcion: 'nombre', scale: 'ASC', clase: undefined, subclase: undefined, subgrupo: undefined, idsucursal: this.data.getSucursalId() || 1 }
  public listaprecios: any[] = [];
  public listaarticulos: any[] = [];
  public sumatotal: number = 0;
  public empresa: any;
  public pagventas: any = 0;
  public today = new Date();
  public fechaHoraActual: Date = new Date()
  constructor(private data: DataService, private datePipe: DatePipe, private route: Router, private cdRef: ChangeDetectorRef) { }

  ngOnInit() {
  }

  public show(affterfunction: Function = null) {
    this.funcion = affterfunction;
    this.isShow = true;
    this.idsucursal = parseInt(this.data.getSucursalId())
    this.GetClase();
    setTimeout(() => {
      this.btnshow.nativeElement.click();
      this.info.hide();
    }, 10);
  }

  close() {
    this.btnclose.nativeElement.click();
  }

  GetClase() {
    this.data.GetSimple(this.data.api.clase).subscribe(r => {
      console.log(r);
      if (r.length < 1) {

        this.clases = [];
      } else {
        this.clases = r;
      }
    }, e => { console.log(e); }, () => { this.GetSubClase(); });
  }
  GetSubClase() {

    this.data.GetFromValue(this.data.api.subclase, 'idclase', this.search.clase.toString()).subscribe(r => {
      console.log(r);
      if (r.length < 1) {

        this.subclases = [];
      } else {
        this.subclases = r;
      }
    }, e => { console.log(e); }, () => { this.GetSubGrupo(); });
  }
  GetSubGrupo() {

    this.data.GetFromValue(this.data.api.subgrupo, 'idclase', this.search.subclase.toString()).subscribe(r => {
      console.log(r);
      if (r.length < 1) {
        this.subgrupos = [];
      } else {
        this.subgrupos = r;
      }
    }, e => { console.log(e); });
  }

  GetListaPrecios(): Observable<any> {
    this.loading.show('cargando datos');
    this.search.idsucursal = parseInt(this.data.getSucursalId());
    console.log("Datos enviados", this.search);

    return this.data.Post('listaprecios', this.search).pipe(
      tap(r => {
        this.loading.hide();
        this.listaprecios = r;
        console.log(this.listaprecios);
      }
      ), catchError(e => {
        this.loading.hide();
        console.log(e);
        return of(null);
      })
    );
  }

  GetListSaldos(): Observable<any> {
    this.loading.show('cargando datos');
    this.listaarticulos = [];
    this.search.idsucursal = parseInt(this.data.getSucursalId());
    console.log(this.search);

    return this.data.searchArticulos(this.search).pipe(
      tap(r => {
        this.loading.hide();
        if (r.message !== "success") {
          console.log(r);
          this.listaarticulos = [];
        } else {
          this.listaarticulos = r.data;
          console.log("Lista articulos", this.listaarticulos);
        }
      }),
      catchError(e => {
        this.loading.hide();
        console.log(e);
        return of(null); // Devuelve un observable para que no rompa
      })
    );
  }

  getEmpresa() {
    this.data.GetSimple(this.data.api.empresa).subscribe(r => {
      console.log("Empresa:", r);
      this.empresa = r[0];
    }), (error) => {
      console.log(error);

    };
  }

  formatFecha(fecha: Date | string, format: string): string {
    // Formatear la fecha a 'dd-MM-yyyy'
    return this.datePipe.transform(fecha, format) || '';
  }


  ImprimirPrecios() {
    this.getEmpresa();
    this.GetListaPrecios().subscribe(() => {
      this.cdRef.detectChanges();

      setTimeout(() => {
        this.printerListaPrecios(); // Llama a printer después de 2 segundos
      }, 0);
    });

  }

  printerListaPrecios() {
    const doc = new jsPDF();
    const titulo = { text: 'LISTA DE PRECIOS', x: 80, y: 20 };


    // Función para agregar encabezado en cada página
    const addHeader = () => {
      doc.setFontSize(14);
      doc.text(titulo.text, titulo.x, titulo.y);
      const textWidth = doc.getTextWidth(titulo.text);  // Obtener el ancho del texto
      const lineY = titulo.y + 1;  // Posición Y de la línea (1 unidad por debajo del texto)

      doc.setLineWidth(0.5);  // Establecer el grosor de la línea
      doc.line(titulo.x, lineY, titulo.x + textWidth, lineY);
      doc.setFontSize(11);
      //doc.text(`Del periodo ${this.formatFecha(this.rangofechas.fecini, 'dd-MM-yyyy')} al periodo ${this.formatFecha(this.rangofechas.fecfin, 'dd-MM-yyyy')}`, 10, 28);
      doc.text(`Generado el dia ${this.formatFecha(this.today, 'dd-MM-yyyy hh:mm')}`, 140, 28);
      if (this.empresa.logo) {
        doc.addImage(this.empresa.logo, 'PNG', 10, 8, 37.5, 7.5);
      } // Añade tu imagen
      doc.setFontSize(12);
    };

    // Columnas de la tabla

    const tableColumn = ['Codigo', 'Cod. Barras', 'Afecto IGV', 'Nombre', 'Marca', 'Modelo', 'Color', 'U/M', 'Moneda', 'Precio'];
    const tableRows: any[] = [];

    // Obtener filas de una tabla HTML (ejemplo)
    const rows = document.querySelectorAll('#precios tbody tr');
    rows.forEach(row => {
      const cols = row.querySelectorAll('td');
      const data: any[] = [];
      cols.forEach(col => data.push(col.innerText));
      tableRows.push(data);
    });

    // Usar autoTable para generar la tabla
    (doc as any).autoTable({
      head: [tableColumn],
      body: tableRows,
      startY: 35,
      margin: { horizontal: 10, vertical: 30 },
      theme: 'grid',
      columnStyles: {
        9: { halign: 'right' }
        // Alinear la columna "Cantidad" (índice 3) a la derecha
      },
      styles: {
        fontSize: 9,  // Controla el tamaño de fuente para todo el contenido de la tabla
        cellPadding: 2,  // Espaciado interno de las celdas
      },
      didDrawPage: (data: any) => {
        // Encabezado en cada página

        const pageNumber = data.pageNumber;  // Obtener el número de página
        //const pageCount = doc.getNumberOfPages();

        console.log(data.totalPages);

        addHeader();
        const pagetext = `Página ${pageNumber} `;
        doc.text(pagetext, 170, 15);  // Añade tu imagen
      },
      didDrawHeader: (data: any) => {
        doc.setFontSize(10);

        doc.text('Codigo', data.settings.margin.left, data.cursor.y);
        doc.text('Cod. Barras', data.settings.margin.left, data.cursor.y);
        doc.text('Afecto IGV', data.settings.margin.left, data.cursor.y);
        doc.text('Nombre', data.settings.margin.left, data.cursor.y);
        doc.text('Marca', data.settings.margin.left, data.cursor.y);
        doc.text('Modelo', data.settings.margin.left, data.cursor.y);
        doc.text('Color', data.settings.margin.left, data.cursor.y);
        doc.text('U/M', data.settings.margin.left, data.cursor.y);
        doc.text('Moneda', data.settings.margin.left, data.cursor.y);
        doc.text('Precio', data.settings.margin.left, data.cursor.y);
      }
    });

    // Guardar el archivo PDF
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
    //doc.save('informe.pdf');

  }

  Imprimir() {
    if (this.tipoinforme === '1') {
      this.ImprimirPrecios();
    } else {
      this.ImprimirSaldos();
    }
  }

  ImprimirSaldos() {
    this.getEmpresa(); // Si esto no afecta la tabla directamente, no necesitas esperarlo

    this.GetListSaldos().subscribe(() => {
      // Forzamos a Angular a terminar de detectar los cambios
      this.cdRef.detectChanges();

      // Usamos setTimeout(0) para esperar a que la tabla se renderice
      setTimeout(() => {
        this.printerListaSaldos(); // Aquí ya está todo renderizado
      }, 0);
    });
  }


  printerListaSaldos() {
    const doc = new jsPDF();
    const titulo = { text: 'LISTA DE SALDOS', x: 80, y: 20 };


    // Función para agregar encabezado en cada página
    const addHeader = () => {
      doc.setFontSize(14);
      doc.text(titulo.text, titulo.x, titulo.y);
      const textWidth = doc.getTextWidth(titulo.text);  // Obtener el ancho del texto
      const lineY = titulo.y + 1;  // Posición Y de la línea (1 unidad por debajo del texto)

      doc.setLineWidth(0.5);  // Establecer el grosor de la línea
      doc.line(titulo.x, lineY, titulo.x + textWidth, lineY);
      doc.setFontSize(11);
      //doc.text(`Del periodo ${this.formatFecha(this.rangofechas.fecini, 'dd-MM-yyyy')} al periodo ${this.formatFecha(this.rangofechas.fecfin, 'dd-MM-yyyy')}`, 10, 28);
      doc.text(`Generado el dia ${this.formatFecha(this.today, 'dd-MM-yyyy hh:mm')}`, 140, 28);
      if (this.empresa.logo) {
        doc.addImage(this.empresa.logo, 'PNG', 10, 8, 37.5, 7.5);
      } // Añade tu imagen
      doc.setFontSize(12);
    };

    // Columnas de la tabla

    const tableColumn = ['Codigo', 'Nombre', 'Unidad', 'Marca', 'Modelo', 'Color', 'Saldo', 'Tipo'];
    const tableRows: any[] = [];

    // Obtener filas de una tabla HTML (ejemplo)
    const rows = document.querySelectorAll('#saldos tbody tr');
    rows.forEach(row => {
      const cols = row.querySelectorAll('td');
      const data: any[] = [];
      cols.forEach(col => data.push(col.innerText));
      tableRows.push(data);
    });

    // Usar autoTable para generar la tabla
    (doc as any).autoTable({
      head: [tableColumn],
      body: tableRows,
      startY: 35,
      margin: { horizontal: 10, vertical: 30 },
      theme: 'grid',
      columnStyles: {
        7: { halign: 'right' },
        8: { halign: 'right' },
        9: { halign: 'right' }
        // Alinear la columna "Cantidad" (índice 3) a la derecha
      },
      styles: {
        fontSize: 9,  // Controla el tamaño de fuente para todo el contenido de la tabla
        cellPadding: 2,  // Espaciado interno de las celdas
      },
      didDrawPage: (data: any) => {
        // Encabezado en cada página

        const pageNumber = data.pageNumber;  // Obtener el número de página
        //const pageCount = doc.getNumberOfPages();

        console.log(data.totalPages);

        addHeader();
        const pagetext = `Página ${pageNumber} `;
        doc.text(pagetext, 170, 15);  // Añade tu imagen
      },
      didDrawHeader: (data: any) => {
        doc.setFontSize(10);

        doc.text('Codigo', data.settings.margin.left, data.cursor.y);
        doc.text('Nombre', data.settings.margin.left, data.cursor.y);
        doc.text('Unidad', data.settings.margin.left, data.cursor.y);
        doc.text('Marca', data.settings.margin.left, data.cursor.y);
        doc.text('Modelo', data.settings.margin.left, data.cursor.y);
        doc.text('Color', data.settings.margin.left, data.cursor.y);
        doc.text('Saldo', data.settings.margin.left, data.cursor.y);
        doc.text('Tipo', data.settings.margin.left, data.cursor.y);
      }
    });

    // Guardar el archivo PDF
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
    //doc.save('informe.pdf');

  }

  GenerarExcel() {
    this.loading.show("Generando Excel")
    if (this.tipoinforme === '1') {
      // this.data.notify("Generando Excel de lista de precios", "Generando", this.data.alertType.info);
      this.data.GenerateExcel('listaprecios/', this.search).subscribe(r => {
        console.log(r);
        this.loading.hide()
        if (r.download_url) {
          window.open(this.data.api.apiBaseUrl + 'api/download_excel' + r.download_url, '_blank');
          setTimeout(() => {
            this.data.DeleteExcel(r.download_url).subscribe(r => console.log(r));
          }, 30000);
        }
      }, (error) => {
        this.loading.hide()
        this.data.notify("Error al generar excel", "Error", this.data.alertType.error);
      });
    } else {
      // this.data.notify("Generando Excel de lista de saldos", "Generando", this.data.alertType.info);
      this.data.GenerateExcel('listasaldos/', this.search).subscribe(r => {
        console.log(r);
        this.loading.hide()
        if (r.download_url) {
          window.open(this.data.api.apiBaseUrl + 'api/download_excel' + r.download_url, '_blank');
          setTimeout(() => {
            this.data.DeleteExcel(r.download_url).subscribe(r => console.log(r));
          }, 30000);
        }
      }, (error) => {
        this.loading.hide()
        this.data.notify("Error al generar excel", "Error", this.data.alertType.error);
      });
    }

  }

}
