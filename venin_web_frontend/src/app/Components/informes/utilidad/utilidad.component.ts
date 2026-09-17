import { Component, ElementRef, OnInit, ViewChild } from '@angular/core';
import { DatePipe } from '@angular/common';
import { Router } from '@angular/router';
import { jsPDF } from 'jspdf';
import 'jspdf-autotable';
import * as XLSX from 'xlsx';
import * as moment from 'moment';

import { Usuario } from 'src/app/Models/usuario/usuario';
import { RangoFechas } from 'src/app/Models/rangofechas/rango-fechas';
import { AlertType } from 'src/app/Models/alert/alert-type';
import { AuthService } from 'src/app/Service/auth.service';
import { DataService } from 'src/app/Service/data.service';

import { AlertComponent } from '../../objects/alert/alert/alert.component';
import { LoadingComponent } from '../../objects/loading/loading.component';
import { InfoComponent } from '../../objects/info/info/info.component';

@Component({
    selector: 'app-utilidad',
    templateUrl: './utilidad.component.html',
    styleUrls: ['./utilidad.component.css'],
    providers: [DatePipe]
})
export class UtilidadComponent implements OnInit {

    @ViewChild('btnclose', { static: false }) btnclose: ElementRef;
    @ViewChild('btnshow', { static: false }) btnshow: ElementRef;
    @ViewChild(AlertComponent, { static: false }) alert: AlertComponent;
    @ViewChild(LoadingComponent, { static: false }) loading: LoadingComponent;
    @ViewChild(InfoComponent, { static: false }) info: InfoComponent;

    public usuario: Usuario = new Usuario();
    public rangofechas: RangoFechas = new RangoFechas();
    public funcion: Function = null;
    public isShow: boolean = false;
    
    public empresa: any;
    public today = new Date();
    public fechaHoraActual: Date = new Date();
    public alertType: AlertType = new AlertType();

    // Variables exclusivas para el reporte de Utilidad
    public reporteUtilidad: any[] = [];
    public totales = {
        cantidad: 0,
        venta: 0,
        costo: 0,
        margen: 0
    };

    constructor(
        private data: DataService, 
        private datePipe: DatePipe, 
        private route: Router, 
        private auth: AuthService
    ) { }

    ngOnInit() {
        this.usuario = this.auth.getCurrentUser();
        this.getEmpresa();
    }

    public show(affterfunction: Function = null) {
        this.funcion = affterfunction;
        this.isShow = true;
        this.setInitialDates();
        setTimeout(() => {
            if(this.btnshow) this.btnshow.nativeElement.click();
        }, 10);
    }

    setInitialDates() {
        const today = new Date();
        this.rangofechas.fecfin = this.formatearFechas(today);
        const firstDayOfMonth = new Date(today.getFullYear(), today.getMonth(), 1);
        this.rangofechas.fecini = this.formatearFechas(firstDayOfMonth);
    }

    formatearFechas(fecha) {
        const parsedDate = moment(fecha, 'DD-MM-YYYY');
        return parsedDate.isValid() ? parsedDate.format('YYYY-MM-DD') : moment(fecha).format('YYYY-MM-DD');
    }

    getEmpresa() {
        this.data.GetSimple(this.data.api.empresa).subscribe((r: any) => {
            this.empresa = r[0];
        }, (error) => {
            console.error("Error obteniendo empresa:", error);
        });
    }

    close() {
        this.btnclose.nativeElement.click();
        setTimeout(() => { this.isShow = false; }, 500);
    }

    async GetDatosReporte() {
        return new Promise((resolve, reject) => {
            const payload = {
                fecha_inicio: this.rangofechas.fecini,
                fecha_fin: this.rangofechas.fecfin
            };

            this.data.Post('reporte_utilidad', payload).subscribe((res: any) => {
                if (res.status === 'success') {
                    this.reporteUtilidad = res.data;
                    this.CalcularTotales();
                    resolve(true);
                } else {
                    reject("Error en el formato de respuesta");
                }
            }, error => {
                console.error(error);
                this.data.notify("Error al obtener los datos", "Error", this.alertType.error);
                reject(error);
            });
        });
    }

    CalcularTotales() {
        this.totales = { cantidad: 0, venta: 0, costo: 0, margen: 0 };
        this.reporteUtilidad.forEach(item => {
            this.totales.cantidad += parseFloat(item.cantidad_total || 0);
            this.totales.venta += parseFloat(item.total_venta || 0);
            this.totales.costo += parseFloat(item.total_costo || 0);
            this.totales.margen += parseFloat(item.margen_utilidad || 0);
        });
    }

    async imprimirReporte() {
        if (!this.rangofechas.fecini || !this.rangofechas.fecfin) {
            this.data.notify("Seleccione fecha de inicio y fin", "Error", this.alertType.error);
            return;
        }

        this.loading.show("Generando...");
        
        try {
            await this.GetDatosReporte();
            
            if (this.reporteUtilidad.length === 0) {
                this.data.notify("No hay datos para el rango seleccionado", "Atención", this.alertType.info);
                this.loading.hide();
                return;
            }

            this.printerVentasCostos();
        } catch (error) {
            console.error(error);
        } finally {
            this.loading.hide();
        }
    }

    printerVentasCostos() {
    const doc = new jsPDF('landscape');
    
    // Configuración de paleta de colores corporativa (Verde de tu UI)
    const colorPrimario: [number, number, number] = [28, 105, 63]; // #1C693F
    const colorGris: [number, number, number] = [100, 100, 100];
    const colorTotales: [number, number, number] = [230, 240, 235]; // Verde muy claro para el pie de tabla
    
    // Función para el encabezado de página
    const addHeader = (data: any) => {
      const pageWidth = doc.internal.pageSize.width;

      // 1. Logo o Nombre de la Empresa (Izquierda)
      if (this.empresa && this.empresa.logo) {
        try {
          doc.addImage(this.empresa.logo, 'PNG', 14, 10, 40, 12);
        } catch (e) {
          console.log('Error agregando logo', e);
        }
      } else if (this.empresa && this.empresa.razonsocial) {
        doc.setFontSize(12);
        doc.setFont('helvetica', 'bold');
        doc.setTextColor(0, 0, 0);
        doc.text(this.empresa.razonsocial, 14, 16);
      }

      // 2. Título Principal (Derecha)
      doc.setFontSize(18);
      doc.setFont('helvetica', 'bold');
      doc.setTextColor(colorPrimario[0], colorPrimario[1], colorPrimario[2]);
      doc.text('REPORTE DE MARGEN DE UTILIDAD', pageWidth - 14, 16, { align: 'right' });
      
      doc.setFontSize(9);
      doc.setFont('helvetica', 'normal');
      doc.setTextColor(colorGris[0], colorGris[1], colorGris[2]);
      const textoFechas = `Periodo: ${this.formatFecha(this.rangofechas.fecini, 'dd/MM/yyyy')} al ${this.formatFecha(this.rangofechas.fecfin, 'dd/MM/yyyy')}`;
      doc.text(textoFechas, pageWidth - 14, 22, { align: 'right' });
      
      doc.setDrawColor(colorPrimario[0], colorPrimario[1], colorPrimario[2]);
      doc.setLineWidth(0.8);
      doc.line(14, 26, pageWidth - 14, 26);
    };

    // Preparar columnas y filas
    const tableColumn = ['Código', 'Artículo', 'Unidad', 'Cantidad', 'P. Venta Prom', 'Total Venta', 'Costo Unitario', 'Total Costo', 'Margen Utilidad'];
    const tableRows = [];

    this.reporteUtilidad.forEach(item => {
      tableRows.push([
        item.codigo_art,
        item.nombre_art,
        item.unidad_medida,
        this.data.numberFormat(item.cantidad_total, 0),
        this.data.numberFormat(item.precio_venta_promedio, 4),
        this.data.numberFormat(item.total_venta, 2),
        this.data.numberFormat(item.costo_unitario, 2),
        this.data.numberFormat(item.total_costo, 2),
        this.data.numberFormat(item.margen_utilidad, 2)
      ]);
    });

    const tableFoot = [[
      { content: 'TOTALES GENERALES', colSpan: 3, styles: { halign: 'right' } },
      { content: this.data.numberFormat(this.totales.cantidad, 0), styles: { halign: 'center' } },
      '',
      { content: this.data.numberFormat(this.totales.venta, 2), styles: { halign: 'right' } },
      '',
      { content: this.data.numberFormat(this.totales.costo, 2), styles: { halign: 'right' } },
      { content: this.data.numberFormat(this.totales.margen, 2), styles: { halign: 'right', textColor: colorPrimario } }
    ]];

    // Dibujar Tabla
    (doc as any).autoTable({
      head: [tableColumn],
      body: tableRows,
      foot: tableFoot,
      startY: 32,
      margin: { top: 32, bottom: 15, left: 14, right: 14 },
      theme: 'striped', // Tema moderno con filas intercaladas
      headStyles: {
        fillColor: colorPrimario,
        textColor: [255, 255, 255],
        fontStyle: 'bold',
        halign: 'center',
        fontSize: 9
      },
      footStyles: {
        fillColor: colorTotales,
        textColor: [0, 0, 0],
        fontStyle: 'bold',
        fontSize: 9,
        lineWidth: 0.1,
        lineColor: colorPrimario
      },
      styles: {
        fontSize: 8,
        cellPadding: 2,
        textColor: [40, 40, 40],
        valign: 'middle'
      },
      alternateRowStyles: {
        fillColor: [248, 250, 252] // Gris sutil para contraste
      },
      columnStyles: {
        0: { halign: 'center', cellWidth: 25 },
        1: { halign: 'left', cellWidth: 'auto' },
        2: { halign: 'center', cellWidth: 20 },
        3: { halign: 'center', cellWidth: 20 },
        4: { halign: 'right', cellWidth: 28 },
        5: { halign: 'right', cellWidth: 28, fontStyle: 'bold' },
        6: { halign: 'right', cellWidth: 28 },
        7: { halign: 'right', cellWidth: 28, fontStyle: 'bold' },
        8: { halign: 'right', cellWidth: 28, fontStyle: 'bold', textColor: colorPrimario } // Resalta el margen
      },
      didDrawPage: (data: any) => {
        addHeader(data);
        
        const pageWidth = doc.internal.pageSize.width;
        const pageHeight = doc.internal.pageSize.height;
        doc.setFontSize(8);
        doc.setFont('helvetica', 'italic');
        doc.setTextColor(150, 150, 150);
        
        const fechaGen = `Generado el: ${this.formatFecha(this.fechaHoraActual, 'dd/MM/yyyy HH:mm')}`;
        doc.text(fechaGen, 14, pageHeight - 8);
        
        const pageText = `Página ${data.pageNumber}`; 
        doc.text(pageText, pageWidth - 14, pageHeight - 8, { align: 'right' });
      }
    });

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
  }
  
  async GenerarExcel() {
        if (!this.rangofechas.fecini || !this.rangofechas.fecfin) {
            this.data.notify("Seleccione fecha de inicio y fin", "Error", this.alertType.error);
            return;
        }

        this.loading.show("Generando Excel...");
        
        try {
            // 1. Obtenemos los datos del backend (misma función que usa el PDF)
            await this.GetDatosReporte();
            
            if (this.reporteUtilidad.length === 0) {
                this.data.notify("No hay datos para el rango seleccionado", "Atención", this.alertType.info);
                this.loading.hide();
                return;
            }

            // 2. Mapear los datos al formato de columnas exacto para el Excel
            const excelData = this.reporteUtilidad.map(item => ({
                'Código': item.codigo_art,
                'Artículo': item.nombre_art,
                'Unidad': item.unidad_medida,
                'Cantidad': Number(item.cantidad_total),
                'P. Venta Prom': Number(item.precio_venta_promedio),
                'Total Venta': Number(item.total_venta),
                'Costo Unitario': Number(item.costo_unitario),
                'Total Costo': Number(item.total_costo),
                'Margen Utilidad': Number(item.margen_utilidad)
            }));

            // 3. Agregar la fila de totales al final
            excelData.push({
                'Código': '',
                'Artículo': 'TOTALES GENERALES',
                'Unidad': '',
                'Cantidad': Number(this.totales.cantidad),
                'P. Venta Prom': null as any,
                'Total Venta': Number(this.totales.venta),
                'Costo Unitario': null as any,
                'Total Costo': Number(this.totales.costo),
                'Margen Utilidad': Number(this.totales.margen)
            });

            // 4. Crear la hoja de cálculo y el libro de trabajo
            const ws: XLSX.WorkSheet = XLSX.utils.json_to_sheet(excelData);
            const wb: XLSX.WorkBook = XLSX.utils.book_new();
            XLSX.utils.book_append_sheet(wb, ws, 'Ventas y Costos');

            // 5. Ajustar el ancho de las columnas para mejor lectura (Opcional)
            ws['!cols'] = [
                { wch: 15 }, // Código
                { wch: 45 }, // Artículo
                { wch: 15 }, // Unidad
                { wch: 12 }, // Cantidad
                { wch: 15 }, // P. Venta Prom
                { wch: 15 }, // Total Venta
                { wch: 15 }, // Costo Unitario
                { wch: 15 }, // Total Costo
                { wch: 18 }  // Margen Utilidad
            ];

            // 6. Forzar la descarga en el navegador
            const nombreArchivo = `Reporte_Utilidad_${this.formatFecha(this.rangofechas.fecini, 'yyyyMMdd')}_al_${this.formatFecha(this.rangofechas.fecfin, 'yyyyMMdd')}.xlsx`;
            XLSX.writeFile(wb, nombreArchivo);

        } catch (error) {
            console.error(error);
            this.data.notify("Error al generar el Excel", "Error", this.alertType.error);
        } finally {
            this.loading.hide();
        }
    }

    formatFecha(fecha: Date | string, format: string): string {
        return this.datePipe.transform(fecha, format) || '';
    }
}