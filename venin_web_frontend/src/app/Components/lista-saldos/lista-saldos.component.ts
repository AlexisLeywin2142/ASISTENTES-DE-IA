import { Component, ElementRef, OnInit, ViewChild } from '@angular/core';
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
import { jsPDF } from 'jspdf';
import 'jspdf-autotable';

@Component({
  selector: 'app-lista-saldos',
  templateUrl: './lista-saldos.component.html',
  styleUrls: ['./lista-saldos.component.css']
})
export class ListaSaldosComponent implements OnInit {

  @ViewChild('btnclose', null) btnclose: ElementRef;
  @ViewChild('btnshow', null) btnshow: ElementRef;
  @ViewChild(AlertComponent, null) alert: AlertComponent;
  @ViewChild(LoadingComponent, null) loading: LoadingComponent;
  @ViewChild(NothingComponent, null) public nothing: NothingComponent;
  @ViewChild(InfoComponent, null) info: InfoComponent;
  @ViewChild(VentasComponent, null) impventas: VentasComponent;
  public usuario: Usuario = new Usuario();
  public rangofechas: RangoFechas = new RangoFechas();
  public tipoinforme = 0;
  
    public idsucursal: number = 1;
  public funcion: Function = null;
  public isShow: boolean = false;
  public pagina: number = 0;
  public modal = "modal-lg";
  public zindex: number = 10000;
  public listaarticulos: any[] = [];
  public alertType: AlertType = new AlertType();
  public sumatotal: number = 0;
  public empresa: any;
  public pagventas: any = 0;
  public today = new Date();
  public fechaHoraActual: Date = new Date()
  constructor(private data: DataService, private datePipe: DatePipe, private route: Router, private auth: AuthService) { }

  ngOnInit() {
  }

  public show(affterfunction: Function = null) {
    this.funcion = affterfunction;
    this.isShow = true;
    this.idsucursal = parseInt(this.data.getSucursalId())
    //this.getEmpresa()
    setTimeout(() => {
      this.btnshow.nativeElement.click();
      this.info.hide();
    }, 10);
  }

  close() {
    this.btnclose.nativeElement.click();
  }

  getEmpresa() {
    this.data.GetSimple(this.data.api.empresa).subscribe(r => {
      console.log("Empresa:", r);
      this.empresa = r[0];
    }), (error) => {
      console.log(error);

    };
  }

  GetListSaldos(callback: () => void) {
    this.data.GetSimple(this.data.api.articulos).subscribe(
      (data) => {
        this.listaarticulos = data;
        console.log("Lista de saldos obtenida", this.listaarticulos);

        setTimeout(() => {
          callback(); // Se ejecuta después de un pequeño delay
        }, 300); // Pequeño tiempo de espera para renderizar los datos
      },
      (error) => {
        console.error("Error obteniendo saldos", error);
      }
    );
  }

  formatFecha(fecha: Date | string, format: string): string {
    // Formatear la fecha a 'dd-MM-yyyy'
    return this.datePipe.transform(fecha, format) || '';
  }


  ImprimirSaldos() {
    this.getEmpresa();
    this.GetListSaldos(() => {
      this.printerListaSaldos(); // Se ejecuta solo después de obtener la lista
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
      } // Añade tu imagen  // Añade tu imagen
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


}
