import { Component, ElementRef, OnInit, ViewChild } from '@angular/core';
import { Router } from '@angular/router';
import * as moment from 'moment';
import { AlertType } from 'src/app/Models/alert/alert-type';
import { Cliente } from 'src/app/Models/cliente/cliente';
import { RangoFechas } from 'src/app/Models/rangofechas/rango-fechas';
import { Usuario } from 'src/app/Models/usuario/usuario';
import { AuthService } from 'src/app/Service/auth.service';
import { DataService } from 'src/app/Service/data.service';
import { InfoComponent } from '../../objects/info/info/info.component';
import { LoadingComponent } from '../../objects/loading/loading.component';
import { NothingComponent } from '../../objects/nothing/nothing.component';
import { VentasComponent } from '../ventas/ventas.component';
import { AlertComponent } from '../../objects/alert/alert/alert.component';
import { Articulo } from 'src/app/Models/articulo/articulo';
import jsPDF from 'jspdf';
import 'jspdf-autotable';
import { Filtro } from 'src/app/Models/filtro/filtro';

@Component({
  selector: 'app-kardex',
  templateUrl: './kardex.component.html',
  styleUrls: ['./kardex.component.css']
})
export class KardexComponent implements OnInit {

  @ViewChild('btnclose', null) btnclose: ElementRef;
  @ViewChild('btnshow', null) btnshow: ElementRef;
  @ViewChild(AlertComponent, null) alert: AlertComponent;
  @ViewChild(LoadingComponent, null) loading: LoadingComponent;
  @ViewChild(NothingComponent, null) public nothing: NothingComponent;
  @ViewChild(InfoComponent, null) info: InfoComponent;
  @ViewChild(VentasComponent, null) impventas: VentasComponent;
  tipoKardex: number = 1;
  public usuario: Usuario = new Usuario();
  public rangofechas: RangoFechas = new RangoFechas();
  public tipoinforme = 0;
  public funcion: Function = null;
  public isShow: boolean = false;
  public pagina: number = 0;
  public modal = "modal-lg";
  public zindex: number = 10000;
  public cliente: Cliente = new Cliente;
  public listakardex: any[] = [];
  public listakardexval: any[] = [];
  public listageneral: any[] = [];

  public listakardexval_format: any[] = [];
  public totalentradas: number = 0;
  public totalsalidas: number = 0;
  public totaltarjetas: number = 0;
  public totalentradasval: number = 0;
  public totalsalidasval: number = 0;
  public today = new Date();
  public empresa: any;
  public pagventas: any = 0;
  public articulos: Articulo[] = [];
  public alertType: AlertType = new AlertType();
  public articulo: Articulo = new Articulo();
  sucursalNombre: string = '';
  constructor(private data: DataService, private route: Router, private auth: AuthService) { }


  ngOnInit() {

  }

  public show(affterfunction: Function = null) {
    this.funcion = affterfunction;
    this.isShow = true;
    this.setInitialDates();
    this.showTab(1);
    this.getArticulos();
    this.getEmpresa()
    this.tipoKardex = 1
    setTimeout(() => {
      this.btnshow.nativeElement.click();
      this.info.hide();
    }, 10);
  }

  getEmpresa() {
    this.data.GetSimple(this.data.api.empresa).subscribe(r => {
      this.empresa = r[0];
    }), (error) => {
      console.log(error);

    };
  }

  customSearchFn(term: string, item: any): boolean {
    term = term.toLowerCase();
    return item.nombre.toLowerCase().includes(term) || item.codigo.toLowerCase().includes(term);
  }

  async Kardex() {

    await this.GetDataKardex();
    // Llama a GetTotalCompras solo después de que GetData se haya completado
    await this.GetKardex();
    await this.getArticulo();
  }

  async KardexVal() {

    await this.GetDataKardexVal();
    // Llama a GetTotalCompras solo después de que GetData se haya completado
    await this.getKardexVal();
    await this.getArticulo();
  }

  async KardexGeneral() {

    await this.GetDataKardexGeneral();
  }
  async GetDataKardexGeneral() {
    //console.log(this.rangofechas);
    let filtro = new Filtro()
    filtro.fecini = this.rangofechas.fecini
    filtro.fecfin = this.rangofechas.fecfin
    filtro.id = this.rangofechas.id
    filtro.idsucursal = this.data.getSucursalId()
    //console.log("Enviado: ", filtro);
    //console.log("Kardex general");

    await this.data.AsyncPost('kardexgeneral', filtro).then(r => {
      //console.log(r);
      if (r.length < 1) {
        console.error("Error");
      } else {
        this.listageneral = r


      }
    }).catch(e => { console.log(e) });
  }

  async getArticulo() {
    this.data.GetFromId(this.data.api.articulos, this.rangofechas.id).subscribe(r => {
      //console.log("Articulo:", r);
      this.articulo = r;
    }), (error) => {
      console.log(error);

    };
  }


  async GetKardex() {
    this.listakardex.forEach(kardex => {
      if (kardex.tipomovimiento === 'ENTRADA') {
        this.totalentradas += +kardex.cantidad
        //console.log(this.totalentradas);

      } else if (kardex.tipomovimiento === 'SALIDA') {
        this.totalsalidas += +kardex.cantidad
        //console.log(this.totalsalidas);
      }
    });
  }

  showTab(i) {
    this.pagina = i;
    if (this.pagina == 1) { this.modal = 'modal-lg'; }
    else { this.modal = ''; }
  }

  async GetDataKardex() {
    //console.log(this.rangofechas);
    let filtro = new Filtro()
    filtro.fecini = this.rangofechas.fecini
    filtro.fecfin = this.rangofechas.fecfin
    filtro.id = this.rangofechas.id
    filtro.idsucursal = this.data.getSucursalId()
    //console.log("Enviado: ", filtro);

    await this.data.AsyncPost(this.data.api.kardex, filtro).then(r => {
      //console.log(r);
      if (r.length < 1) {
        console.error("Error");
      } else {
        this.listakardex = r;


      }
    }).catch(e => { console.log(e) });
  }

  async GetDataKardexVal() {
    //console.log(this.rangofechas);
    let filtro = new Filtro()
    filtro.fecini = this.rangofechas.fecini
    filtro.fecfin = this.rangofechas.fecfin
    filtro.id = this.rangofechas.id
    filtro.idsucursal = this.data.getSucursalId()
    //console.log("Enviado: ", filtro);

    await this.data.AsyncPost('kardexval', filtro).then(r => {
      //console.log(r);
      if (r.length < 1) {
        console.error("Error");
      } else {
        this.listakardexval = r;
        //console.log("Datos Valorados obtenidos: ", this.listakardexval);
      }
    }).catch(e => { console.log(e) });
  }

  async getKardexVal() {
    const newformat = this.parseKardexRow(this.listakardexval)
    this.listakardexval_format = newformat;
    this.totalentradas = 0
    this.totalsalidas = 0
    this.totalentradasval = 0
    this.totalsalidasval = 0
    this.listakardexval_format.forEach(kardex => {
      this.totalentradas += +kardex.entcantidad
      this.totalsalidas += +kardex.salcantidad
      this.totalentradasval += +kardex.entsaldo
      this.totalsalidasval += +kardex.salidasaldo;

    });
    //console.log(this.listakardexval_format);
  }

  setInitialDates() {
    const today = new Date();
    this.rangofechas.fecfin = this.formatearFechas(today);

    // Obtener el primer día del mes
    const firstDayOfMonth = new Date(today.getFullYear(), today.getMonth(), 1);
    this.rangofechas.fecini = this.formatearFechas(firstDayOfMonth);

    this.data.getSucursalObj().subscribe((obj) => {
      this.sucursalNombre = obj.nombre;
    });
  }

  formatearFechas(fecha) {
    const parsedDate = moment(fecha, 'DD-MM-YYYY');
    fecha = parsedDate.format('YYYY-MM-DD');
    return fecha;
  }

  setRango() {
    let fechainicio = this.formatearFechas(this.rangofechas.fecini);
    let fechafin = this.formatearFechas(this.rangofechas.fecfin);
    this.rangofechas.fecini = fechainicio;
    this.rangofechas.fecfin = fechafin;
  }


  print() {
    if (this.tipoKardex == 1) {
      this.imprimirKardex();
    } else if (this.tipoKardex == 2) {
      this.imprimirKardexVal();
    } else {
      this.imprimirKardexGeneral()
    }
  }

  async imprimirKardex() {

    this.totalentradas = 0
    this.totalsalidas = 0
    this.listakardex = []
    // this.route.navigate(['printer/kardex']);
    await this.Kardex()
    setTimeout(() => {
      this.printerKardex();
    }, 1500);
  }

  async imprimirKardexVal() {
    this.totalentradas = 0
    this.totalsalidas = 0
    this.totalentradasval = 0
    this.totalsalidasval = 0
    this.listakardexval = []
    await this.KardexVal()
    setTimeout(() => {
      this.printerKardexVal();
    }, 1500);
  }

  async imprimirKardexGeneral() {


    this.loading.show("Cargando...")
    this.totalentradas = 0
    this.totalsalidas = 0
    this.listakardexval = []
    await this.KardexGeneral()
    this.loading.hide()
    const formatLista = this.listageneral.map(item => {
      return {
        ...item,
        movimientos: this.parseKardexRow(item.movimientos),
      };
      
    });    
    //console.log("Datos formateados", formatLista);

    setTimeout(() => {
      this.printerKardexValGeneral(formatLista);
    }, 1500);
  }

  printerKardex() {
    const doc = new jsPDF();
    const titulo = { text: 'KARDEX FÍSICO', x: 85, y: 20 };


    // Función para agregar encabezado en cada página
    const addHeader = () => {
      doc.setFontSize(14);
      doc.text(titulo.text, titulo.x, titulo.y);
      const textWidth = doc.getTextWidth(titulo.text);  // Obtener el ancho del texto
      const lineY = titulo.y + 1;  // Posición Y de la línea (1 unidad por debajo del texto)

      doc.setLineWidth(0.5);  // Establecer el grosor de la línea
      doc.line(titulo.x, lineY, titulo.x + textWidth, lineY);
      doc.setFontSize(11);
      doc.text(`Nombre: ${this.articulo.nombre}.`, 10, 28);
      doc.text(`Cod: ${this.articulo.codigo}. Unidad de medida: ${this.articulo.unidad.unidad}.`, 10, 33);
      doc.text(`Del periodo ${this.rangofechas.fecini} al periodo ${this.rangofechas.fecfin}`, 10, 38);
      doc.text(`Generado el dia ${this.formatFecha(this.today, 'dd-MM-yyyy hh:mm')}`, 150, 38);
      if (this.empresa.logo) {
        doc.addImage(this.empresa.logo, 'PNG', 10, 8, 37.5, 7.5);
      } // Añade tu imagen
      doc.setFontSize(12);
    };

    // Columnas de la tabla
    const tableColumn = ['Fecha', 'Hora', 'Doc', 'Serie', 'Número', 'Referencia', 'Entrada', 'Salida', 'Saldo'];
    const tableRows: any[] = [];

    // Obtener filas de una tabla HTML (ejemplo)
    const rows = document.querySelectorAll('#kardex tbody tr');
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
      startY: 40,
      margin: { horizontal: 10, vertical: 30 },
      theme: 'grid',
      columnStyles: {
        6: { halign: 'right' },
        7: { halign: 'right' },
        8: { halign: 'right' }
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

        if (pageNumber == 1) {
          addHeader();
        }

        const pagetext = `Página ${pageNumber} `;
        doc.text(pagetext, 175, 15);  // Añade tu imagen
      },
      didDrawHeader: (data: any) => {
        doc.setFontSize(12);
        doc.text('Fecha', data.settings.margin.left, data.cursor.y);
        doc.text('Hora', data.settings.margin.left, data.cursor.y);
        doc.text('Doc', data.settings.margin.left, data.cursor.y);
        doc.text('Serie', data.settings.margin.left, data.cursor.y);
        doc.text('Numero', data.settings.margin.left, data.cursor.y);
        doc.text('Referencia', data.settings.margin.left, data.cursor.y);
        doc.text('Entrada', data.settings.margin.left, data.cursor.y);
        doc.text('Salida', data.settings.margin.left, data.cursor.y);
        doc.text('Saldo', data.settings.margin.left, data.cursor.y);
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


  printerKardexVal() {
    const doc = new jsPDF('landscape');
    const pageWidth = doc.internal.pageSize.width || doc.internal.pageSize.getWidth();
    
    const tituloText = 'FORMATO 13.1: "REGISTRO DE INVENTARIO PERMANENTE VALORIZADO - DETALLE DEL INVENTARIO VALORIZADO"';
    
    const sunatCodes: { [key: string]: string } = {
    'FAC': '01', 
    'BOL': '03', 
    'NCR': '07', 
    'ND': '08', 
    'GRE': '09', 
    'NDS': '00 Nota salida', 
    'ORDPROD': '00 Orden producción',  
    'ajuste_inventario': '00 Ajuste inventario',
    'PED': '00 Pedido',
  };
  
  const tipoOpe: { [key: string]: string } = {
    'op_salida': '99 OP salida',
    'op_ingreso': '99 OP ingreso'
  };

    const addHeader = () => {
      doc.setFontSize(10); 
      const textWidth = doc.getTextWidth(tituloText);
      const xCenter = (pageWidth - textWidth) / 2;
      const yInicio = 15;

      doc.text(tituloText, xCenter, yInicio);
      doc.setLineWidth(0.5);
      doc.line(xCenter, yInicio + 1, xCenter + textWidth, yInicio + 1);

      doc.setFontSize(9);
      let currentY = 25; 
      const spacing = 5; 

      const anio = this.today instanceof Date ? this.today.getFullYear() : new Date().getFullYear();
      doc.text(`PERIODO: ${anio}`, 10, currentY);
      currentY += spacing;
      doc.text(`RUC: ${this.empresa.ruc}`, 10, currentY);
      currentY += spacing;
      doc.text(`APELLIDOS Y NOMBRES, DENOMINACIÓN O RAZÓN SOCIAL: ${this.empresa.razonsocial}`, 10, currentY);
      currentY += spacing;
      doc.text(`ESTABLECIMIENTO: ${this.empresa.direccion}`, 10, currentY);
      currentY += spacing;
      doc.text(`CÓDIGO DE LA EXISTENCIA: ${this.articulo.codigo}`, 10, currentY);
      currentY += spacing;
      doc.text(`TIPO: ${this.articulo.tipo_exis}`, 10, currentY);
      currentY += spacing;
      doc.text(`DESCRIPCIÓN: ${this.articulo.nombre}`, 10, currentY);
      currentY += spacing;
      doc.text(`CÓDIGO DE LA UNIDAD DE MEDIDA: ${this.articulo.unidad.unidad}`, 10, currentY);
      currentY += spacing;
      doc.text(`MÉTODO DE EVALUACIÓN: COSTO PROMEDIO`, 10, currentY);

      const xDerecha = 210;
      doc.text(`Sucursal: ${this.sucursalNombre}`, xDerecha, 30);
      doc.text(`Del: ${this.rangofechas.fecini} Al: ${this.rangofechas.fecfin}`, xDerecha, 35);
      doc.text(`Generado: ${this.formatFecha(this.today, 'dd-MM-yyyy HH:mm')}`, xDerecha, 40);

      if (this.empresa.logo) {
        doc.addImage(this.empresa.logo, 'PNG', 10, 5, 30, 10);
      }

      return currentY + 10; 
    };

    const tableHead = [
      [
        { content: 'DOCUMENTO DE TRASLADO, COMPROBANTE DE PAGO,\nDOCUMENTO INTERNO O SIMILAR', colSpan: 4, halign: 'center' },
        { content: 'TIPO DE\nOPERACIÓN\n', rowSpan: 2, halign: 'center', valign: 'middle' },
        { content: 'ENTRADAS', colSpan: 3, halign: 'center' },
        { content: 'SALIDAS', colSpan: 3, halign: 'center' },
        { content: 'SALDO FINAL', colSpan: 3, halign: 'center' }
      ],
      [
        { content: 'FECHA', halign: 'center' },
        { content: 'TIPO', halign: 'center' },
        { content: 'SERIE', halign: 'center' },
        { content: 'NÚMERO', halign: 'center' },
        { content: 'CANTIDAD', halign: 'center' },
        { content: 'COSTO UNITARIO', halign: 'center' },
        { content: 'COSTO TOTAL', halign: 'center' },
        { content: 'CANTIDAD', halign: 'center' },
        { content: 'COSTO UNITARIO', halign: 'center' },
        { content: 'COSTO TOTAL', halign: 'center' },
        { content: 'CANTIDAD', halign: 'center' },
        { content: 'COSTO UNITARIO', halign: 'center' },
        { content: 'COSTO TOTAL', halign: 'center' }
      ]
    ];

    const tableRows = this.listakardexval_format.map((mov: any) => {
      const docOriginal = mov.documento ? mov.documento.trim() : '';
      const docTipo = sunatCodes[docOriginal] || mov.documento || '';
      
      const opeTipo = tipoOpe[mov.tipo_ope] || mov.tipo_ope || '';

      return [
        this.formatFecha(mov.fecha, 'dd-MM-yyyy'),
        docTipo,
        mov.serie || '',
        mov.numero || '',
        opeTipo, 
        (Number(mov.entcantidad) || 0).toFixed(3),
        (Number(mov.entcosto) || 0).toFixed(3),
        (Number(mov.entsaldo) || 0).toFixed(3),
        (Number(mov.salcantidad) || 0).toFixed(3),
        (Number(mov.salidacosto) || 0).toFixed(3),
        (Number(mov.salidasaldo) || 0).toFixed(3),
        (Number(mov.saldo) || 0).toFixed(3),
        (Number(mov.costo) || 0).toFixed(3),
        (Number(mov.saldovalorado) || 0).toFixed(3),
      ];
    });

    const yFinalHeader = addHeader();

    (doc as any).autoTable({
      head: tableHead,
      body: tableRows,
      startY: 75,
      margin: { left: 5, right: 5 },
      theme: 'grid', 
      styles: { 
        fontSize: 6.5, 
        cellPadding: 1,
        lineColor: [0, 0, 0], 
        lineWidth: 0.1,       
      },
      headStyles: { 
        fillColor: [43, 179, 159], 
        textColor: [255, 255, 255], 
        halign: 'center',          
        valign: 'middle',          
        fontSize: 7,
        lineWidth: 0.2,            
        lineColor: [0, 0, 0]       
      },
      columnStyles: {
        0: { halign: 'center' }, 
        1: { halign: 'center' }, 
        2: { halign: 'center' }, 
        3: { halign: 'center' }, 
        4: { halign: 'center' }, 
        5: { halign: 'right' }, 6: { halign: 'right' }, 7: { halign: 'right' },
        8: { halign: 'right' }, 9: { halign: 'right' }, 10: { halign: 'right' },
        11: { halign: 'right' }, 12: { halign: 'right' }, 13: { halign: 'right' }
      },
      didDrawPage: (data: any) => {
        doc.setFontSize(8);
        doc.text(`Página ${data.pageNumber}`, pageWidth - 25, 10);
      }
    });

    // Imprimir
    const blob = doc.output('blob');
    const url = URL.createObjectURL(blob);
    const iframe = document.createElement('iframe');
    iframe.style.display = 'none';
    iframe.src = url;
    document.body.appendChild(iframe);
    iframe.onload = () => {
      if (iframe.contentWindow) iframe.contentWindow.print();
    };
  }

  /* VIEJO KARDEX VALORIZADO
  printerKardexVal() {
    const doc = new jsPDF('landscape');
    const titulo = { text: 'KARDEX VALORADO', x: 135, y: 20 };

    // Obtener nombre de sucursal (se captura en variable local)


    // Función para agregar encabezado en cada página
    const addHeader = () => {
      doc.setFontSize(14);
      doc.text(titulo.text, titulo.x, titulo.y);
      const textWidth = doc.getTextWidth(titulo.text);  // Obtener el ancho del texto
      const lineY = titulo.y + 1;  // Posición Y de la línea (1 unidad por debajo del texto)

      doc.setLineWidth(0.5);  // Establecer el grosor de la línea
      doc.line(titulo.x, lineY, titulo.x + textWidth, lineY);
      doc.setFontSize(11);
      doc.text(`Nombre: ${this.articulo.nombre}.`, 10, 28);
      doc.text(`Cod: ${this.articulo.codigo}. Unidad de medida: ${this.articulo.unidad.unidad}.`, 10, 33);
      // Mostrar la sucursal a la derecha, misma altura que la línea de código
      doc.text(`Sucursal: ${this.sucursalNombre}`, 220, 33);
      doc.text(`Del periodo ${this.rangofechas.fecini} al periodo ${this.rangofechas.fecfin}`, 10, 38);
      doc.text(`Generado el dia ${this.formatFecha(this.today, 'dd-MM-yyyy hh:mm')}`, 220, 38);
      if (this.empresa.logo) {
        doc.addImage(this.empresa.logo, 'PNG', 10, 8, 37.5, 7.5);
      } // Añade tu imagen // Añade tu imagen
      doc.setFontSize(12);
    };

    // Columnas de la tabla
    const tableColumn = ['Fecha', 'Doc', 'Serie', 'Numero', 'Tipo', 'Entrada Cantidad', 'Entrada Costo', 'Entrada Costo total', 'Salida Cantidad', 'Salida Costo', 'Salida Costo total', 'Saldo final', 'Costo Promedio', 'Saldo Valorado'];
    const tableRows: any[] = [];

    // Obtener filas de una tabla HTML (ejemplo)
    const rows = document.querySelectorAll('#kardexval tbody tr');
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
      startY: 40,
      margin: { horizontal: 10, vertical: 30 },
      theme: 'grid',
      columnStyles: {
        5: { halign: 'right' },
        6: { halign: 'right' },
        7: { halign: 'right' },
        8: { halign: 'right' },
        9: { halign: 'right' },
        10: { halign: 'right' },
        11: { halign: 'right' },
        12: { halign: 'right' },
        13: { halign: 'right' }
        // Alinear la columna "Cantidad" (índice 3) a la derecha
      },
      styles: {
        fontSize: 10,  // Controla el tamaño de fuente para todo el contenido de la tabla
        cellPadding: 2,  // Espaciado interno de las celdas
      },
      didDrawPage: (data: any) => {
        // Encabezado en cada página

        const pageNumber = data.pageNumber;

        if (pageNumber === 1) {
          addHeader(); // Solo en la primera página
        }
        const pagetext = `Página ${pageNumber} `;
        doc.text(pagetext, 245, 15);  // Añade tu imagen
      },
      didDrawHeader: (data: any) => {
        doc.setFontSize(12);
        doc.text('Fecha', data.settings.margin.left, data.cursor.y);
        doc.text('Hora', data.settings.margin.left, data.cursor.y);
        doc.text('Doc', data.settings.margin.left, data.cursor.y);
        doc.text('Serie', data.settings.margin.left, data.cursor.y);
        doc.text('Numero', data.settings.margin.left, data.cursor.y);
        doc.text('Referencia', data.settings.margin.left, data.cursor.y);
        doc.text('Entrada', data.settings.margin.left, data.cursor.y);
        doc.text('Salida', data.settings.margin.left, data.cursor.y);
        doc.text('Saldo', data.settings.margin.left, data.cursor.y);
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
    */

  formatFecha(fecha: Date | string, format: string): string {
    // Formatear la fecha a 'dd-MM-yyyy'
    const parsedDate = moment(fecha, 'DD-MM-YYYY');
    fecha = parsedDate.format('YYYY-MM-DD');
    return fecha;
  }

  async getArticulos() {
    //console.log("obteniendo artculos");
    await this.data.AsyncGetSimple(this.data.api.articulos).then(r => {
      this.articulos = r;
    })
  }

  close() {
    this.btnclose.nativeElement.click();
  }

  parseKardexRow(list: any[]) {
    let rows: any[] = [];
    //console.log(list);

    list.forEach(kardex => {
      let row: any = {};
      row.fecha = kardex.fecha;
      row.documento = kardex.documento;
      
      row.serie = kardex.serie;
      row.numero = kardex.numero;
      row.tipo_ope = kardex.tipo_ope;
      row.tipo = kardex.tipo;
      //console.log("TIPO OPERACION: ",kardex.tipo_ope) 
      //console.log("Tipo movimiento: ", kardex.tipomovimiento);
      //console.log("Cantidad obtenida: ", kardex.cantidad);

      // asegurar que precompra exista (fallback a costopromedio si backend no lo setea)
      const unitCost = (kardex.precompra !== undefined && kardex.precompra !== null)
        ? Number(kardex.precompra)
        : Number(kardex.costopromedio);

      switch (kardex.tipomovimiento) {
        case "ENTRADA":
          row.entcantidad = Number(kardex.cantidad).toFixed(3);
          // usar precompra (precio real de la compra) como costo unitario en la entrada
          row.entcosto = unitCost.toFixed(3);
          row.entsaldo = Number(kardex.entrada_valorada).toFixed(3);

          row.salcantidad = 0;
          row.salidacosto = (0).toFixed(3);
          row.salidasaldo = (0).toFixed(3);
          //console.log("ENTRADA: ", kardex.cantidad, row.entcantidad);
          break;

        case "SALIDA":
          row.entcantidad = 0;
          row.entcosto = (0).toFixed(3);
          row.entsaldo = (0).toFixed(3);

          row.salcantidad = Number(kardex.cantidad).toFixed(3);
          // usar precompra que el backend debe setear a costo previo (costo_para_valorizacion)
          row.salidacosto = unitCost.toFixed(3);
          row.salidasaldo = Number(kardex.salida_valorada).toFixed(3);
          //console.log("SALIDA: ", kardex.cantidad, row.salcantidad);
          break;

        default:
          row.entcantidad = 0;
          row.entcosto = (0).toFixed(3);
          row.entsaldo = (0).toFixed(3);
          row.salcantidad = 0;
          row.salidacosto = (0).toFixed(3);
          row.salidasaldo = (0).toFixed(3);
          //console.log("Operacion por defecto: ", kardex.cantidad, row.salcantidad);
          break;
      }
      //console.log("Mostrando datos pre saldo valorado", row);

      row.saldo = Number(kardex.saldoinventario).toFixed(3);
      row.costo = Number(kardex.costopromedio).toFixed(3); // promedio recalculado
      row.saldovalorado = Number(kardex.saldo_valorado).toFixed(3);
      //console.log("Introduciendo fila con saldo valorado", row);
      rows.push(row);
    });
    return rows;
  }

 printerKardexValGeneral(datos: Array<any>) {
  const doc = new jsPDF('landscape');
  const pageWidth = doc.internal.pageSize.width || doc.internal.pageSize.getWidth();
  const pageHeight = doc.internal.pageSize.height || doc.internal.pageSize.getHeight();

  const tituloText = 'FORMATO 13.1: "REGISTRO DE INVENTARIO PERMANENTE VALORIZADO - DETALLE DEL INVENTARIO VALORIZADO"';
  
  const sunatCodes: { [key: string]: string } = {
    'FAC': '01', 
    'BOL': '03', 
    'NCR': '07', 
    'ND': '08', 
    'GRE': '09', 
    'NDS': '00 Nota salida', 
    'ORDPROD': '00 Orden producción',  
    'ajuste_inventario': '00 Ajuste inventario',
    'PED': '00 Pedido',
  };
  
  const tipoOpe: { [key: string]: string } = {
    'op_salida': '99 OP salida',
    'op_ingreso': '99 OP ingreso'
  };

  const formatFecha = (fecha: string) => {
    if (!fecha) return '';
    try {
      const d = new Date(fecha);
      return `${d.getDate().toString().padStart(2, '0')}-${(d.getMonth() + 1).toString().padStart(2, '0')}-${d.getFullYear()}`;
    } catch { return fecha; }
  };

  // 1. CABECERA GENERAL (UNA VEZ)
  doc.setFontSize(10);
  const tWidth = doc.getTextWidth(tituloText);
  const xCenter = (pageWidth - tWidth) / 2;
  doc.text(tituloText, xCenter, 15);
  doc.line(xCenter, 16, xCenter + tWidth, 16);

  doc.setFontSize(9);
  let currentY = 25;
  const anio = this.today instanceof Date ? this.today.getFullYear() : new Date().getFullYear();
  
  doc.text(`PERIODO:  ${anio}`, 10, currentY);
  currentY += 5;
  doc.text(`RUC: ${this.empresa.ruc}`, 10, currentY);
  currentY += 5;
  doc.text(`RAZÓN SOCIAL: ${this.empresa.razonsocial}`, 10, currentY);

  const xDerechaInfo = 210;
  doc.text(`Sucursal: ${this.sucursalNombre}`, xDerechaInfo, 30);
  doc.text(`Del: ${this.rangofechas.fecini} Al: ${this.rangofechas.fecfin}`, xDerechaInfo, 35);

  if (this.empresa.logo) doc.addImage(this.empresa.logo, 'PNG', 10, 5, 30, 10);
  currentY += 15;

  const tableHead = [
    [
      { content: 'DOCUMENTO DE TRASLADO, COMPROBANTE DE PAGO,\nDOCUMENTO INTERNO O SIMILAR', colSpan: 4, halign: 'center' },
      { content: 'TIPO DE\nOPERACIÓN\n', rowSpan: 2, halign: 'center', valign: 'middle' },
      { content: 'ENTRADAS', colSpan: 3, halign: 'center' },
      { content: 'SALIDAS', colSpan: 3, halign: 'center' },
      { content: 'SALDO FINAL', colSpan: 3, halign: 'center' }
    ],
    [
      { content: 'FECHA', halign: 'center' }, { content: 'TIPO', halign: 'center' }, { content: 'SERIE', halign: 'center' }, { content: 'NÚMERO', halign: 'center' },
      { content: 'CANTIDAD', halign: 'center' }, { content: 'COSTO UNITARIO', halign: 'center' }, { content: 'COSTO TOTAL', halign: 'center' },
      { content: 'CANTIDAD', halign: 'center' }, { content: 'COSTO UNITARIO', halign: 'center' }, { content: 'COSTO TOTAL', halign: 'center' },
      { content: 'CANTIDAD', halign: 'center' }, { content: 'COSTO UNITARIO', halign: 'center' }, { content: 'COSTO TOTAL', halign: 'center' }
    ]
  ];

  // 2. BUCLE DE PRODUCTOS
  datos.forEach((producto) => {
    if (currentY > pageHeight - 50) {
      doc.addPage();
      currentY = 20;
    }

    // SUB-CABECERA ESTILO IMAGEN (Sin negritas, etiquetas limpias)
    doc.setFontSize(8);
    doc.text(`CÓDIGO DE LA EXISTENCIA: ${producto.codigo || ''}`, 10, currentY);
    doc.text(`TIPO: ${producto.tipo_exis || '01'}`, 120, currentY);
    currentY += 4;
    doc.text(`DESCRIPCIÓN: ${producto.nombre || ''}`, 10, currentY);
    currentY += 4;
    doc.text(`CÓDIGO DE LA UNIDAD DE MEDIDA:${producto.unidad || ''}`, 10, currentY);
    doc.text(`MÉTODO DE VALUACIÓN: COSTO PROMEDIO`, 120, currentY);
    currentY += 3;

    let sEntCant = 0, sEntTot = 0, sSalTot = 0;

    const tableRows = producto.movimientos.map((mov: any) => {
      const docOriginal = mov.documento ? mov.documento.trim() : '';
      const docTipo = sunatCodes[docOriginal] || mov.documento || '';
      const opeTipo = tipoOpe[mov.tipo_ope] || mov.tipo_ope || '';
      
      const eC = Number(mov.entcantidad) || 0, eS = Number(mov.entsaldo) || 0, sS = Number(mov.salidasaldo) || 0;
      sEntCant += eC; sEntTot += eS; sSalTot += sS;

      return [
        formatFecha(mov.fecha), docTipo, mov.serie || '', mov.numero || '', opeTipo,
        eC.toFixed(3), (Number(mov.entcosto) || 0).toFixed(3), eS.toFixed(3),
        (Number(mov.salcantidad) || 0).toFixed(3), (Number(mov.salidacosto) || 0).toFixed(3), sS.toFixed(3),
        (Number(mov.saldo) || 0).toFixed(3), (Number(mov.costo) || 0).toFixed(3), (Number(mov.saldovalorado) || 0).toFixed(3)
      ];
    });

    (doc as any).autoTable({
      head: tableHead,
      body: tableRows,
      startY: currentY,
      margin: { left: 5, right: 5 },
      theme: 'grid',
      styles: { fontSize: 6.5, cellPadding: 1, lineColor: [0, 0, 0], lineWidth: 0.1 },
      headStyles: { 
        fillColor: [43, 179, 159], textColor: [255, 255, 255], 
        halign: 'center', valign: 'middle', fontSize: 7, lineWidth: 0.2, lineColor: [0, 0, 0] 
      },
      columnStyles: {
        5: { halign: 'right' }, 6: { halign: 'right' }, 7: { halign: 'right' },
        8: { halign: 'right' }, 9: { halign: 'right' }, 10: { halign: 'right' },
        11: { halign: 'right' }, 12: { halign: 'right' }, 13: { halign: 'right' }
      },
      didParseCell: (data: any) => {
        if (data.section === 'body' && data.row.raw[4] === 'TOTALES') {
          data.cell.styles.fontStyle = 'bold';
        }
      }
    });

    currentY = (doc as any).lastAutoTable.finalY + 10;
  });

  // 3. PAGINACIÓN
  const pageCount = (doc as any).internal.getNumberOfPages();
  for (let i = 1; i <= pageCount; i++) {
    doc.setPage(i);
    doc.setFontSize(9);
    doc.text(`Página ${i}`, pageWidth - 30, 20);
  }

  const blob = doc.output('blob');
  const url = URL.createObjectURL(blob);
  const iframe = document.createElement('iframe');
  iframe.style.display = 'none';
  iframe.src = url;
  document.body.appendChild(iframe);
  iframe.onload = () => { if (iframe.contentWindow) iframe.contentWindow.print(); };
}

  /* KARDEX VALORIZADO GENERAL VIEJO
  printerKardexValGeneral(datos: Array<any>) {
    const doc = new jsPDF('landscape');
    const titulo = { text: 'KARDEX VALORADO', x: 135, y: 20 };

    // Función para convertir valores a número seguro
    const safeNumber = (value: any, decimals = 3): string => {

      const num = Number(value) || 0;

      return num.toFixed(decimals);
    };

    // Función para formatear fecha
    const formatFecha = (fecha: string) => {
      if (!fecha) return '';
      try {
        const d = new Date(fecha);
        return `${d.getDate().toString().padStart(2, '0')}-${(d.getMonth() + 1).toString().padStart(2, '0')}-${d.getFullYear()}`;
      } catch {
        return fecha; // Devuelve el valor original si no se puede parsear
      }
    };

    // Función para agregar encabezado
    const addHeader = (producto: any) => {
      doc.setFontSize(14);
      doc.text(titulo.text, titulo.x, titulo.y);
      const textWidth = doc.getTextWidth(titulo.text);
      doc.setLineWidth(0.5);
      doc.line(titulo.x, titulo.y + 1, titulo.x + textWidth, titulo.y + 1);

      doc.setFontSize(11);
      doc.text(`Nombre: ${producto.nombre || 'N/A'}`, 10, 28);
      doc.text(`Código: ${producto.codigo || 'N/A'}`, 10, 33);
      doc.text(`Unidad: ${producto.unidad || 'N/A'}`, 10, 38);
      doc.text(`Generado: ${formatFecha(new Date().toISOString())}`, 220, 38);

      if (this.empresa.logo) {
        doc.addImage(this.empresa.logo, 'PNG', 10, 8, 37.5, 7.5);
      }
      doc.setFontSize(12);
    };

    // Columnas de la tabla
    const tableColumn = [
      'Fecha', 'Doc', 'Serie', 'Numero',
      'Entrada Cantidad', 'Entrada Costo', 'Entrada Costo total',
      'Salida Cantidad', 'Salida Costo', 'Salida Costo total',
      'Saldo final', 'Costo Promedio', 'Saldo Valorado'
    ];

    datos.forEach((producto, index) => {
      if (index > 0) {
        doc.addPage();
      }

      addHeader(producto);

      // Construir filas con protección contra NaN
      const tableRows = producto.movimientos.map((mov: any) => {
        // parseo seguro
        const entCantidad = Number(mov.entcantidad) || 0;
        const entCosto = Number(mov.entcosto) || 0;
        const entSaldo = Number(mov.entsaldo) || 0;
        const salCantidad = Number(mov.salcantidad) || 0;
        const salCosto = Number(mov.salidacosto) || 0;
        const salSaldo = Number(mov.salidasaldo) || 0;
        const saldoCantidad = Number(mov.saldo) || 0;
        const costoPromedio = Number(mov.costo) || 0;
        const saldoValorado = Number(mov.saldovalorado) || 0;

        return [
          formatFecha(mov.fecha),            // fecha
          mov.documento || '',             // documento
          mov.serie || '',             // serie
          mov.numero || '',             // número

          // Entradas
          entCantidad.toFixed(3),            // entcantidad
          entCosto.toFixed(3),               // entcosto
          entSaldo.toFixed(3),               // entsaldo

          // Salidas
          salCantidad.toFixed(3),            // salcantidad
          salCosto.toFixed(3),               // salidacosto
          salSaldo.toFixed(3),               // salidasaldo

          // Saldos finales
          saldoCantidad.toFixed(3),          // saldo
          costoPromedio.toFixed(3),          // costo
          saldoValorado.toFixed(3),          // saldovalorado
        ];
      });

      // Generar la tabla
      (doc as any).autoTable({
        head: [tableColumn],
        body: tableRows,
        startY: 40,
        margin: { horizontal: 10, vertical: 30 },
        theme: 'grid',
        columnStyles: {
          5: { halign: 'right' },
          6: { halign: 'right' },
          7: { halign: 'right' },
          8: { halign: 'right' },
          9: { halign: 'right' },
          10: { halign: 'right' },
          11: { halign: 'right' },
          12: { halign: 'right' },
          13: { halign: 'right' }
        },
        styles: {
          fontSize: 9,
          cellPadding: 2,
          overflow: 'linebreak'
        },
        didDrawPage: (data: any) => {
          const pageNumber = doc.getCurrentPageInfo().pageNumber;
          doc.text(`Página ${pageNumber}`, 245, 15);
        }
      });
    });

    // Imprimir automáticamente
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
  */

  GenerarExcel(route: string = null) {
    let ruta = route ? route : this.data.api.kardex
    if (this.tipoKardex == 2) {
      ruta = this.data.api.kardex_valorado;
    } else if (this.tipoKardex == 3) {
      if (!route) {
        ruta = this.data.api.kardex_general;
      }
    }
    this.loading.show("Generando excel...");
    //console.log(this.rangofechas);
    let filtro = new Filtro()
    filtro.fecini = this.rangofechas.fecini
    filtro.fecfin = this.rangofechas.fecfin
    filtro.id = this.rangofechas.id
    filtro.idsucursal = this.data.getSucursalId()
    //console.log("Enviado: ", filtro);
    this.data.GenerateExcel(ruta, filtro).subscribe(r => {
      //console.log(r);
      this.loading.hide();
      if (r.download_url) {
        window.open(this.data.api.apiBaseUrl + 'api/download_excel' + r.download_url, '_blank');
        // Establecer un retraso antes de eliminar el archivo
        setTimeout(() => {
          this.data.DeleteExcel(r.download_url).subscribe(r => console.log(r));
        }, 20000); // 10000 milisegundos = 10 segundos
      }
    }, (error) => {
      console.log(error);
      this.loading.hide();
      console.log(error.error);

      let message = "Error al generar el excel.";
      if (error.error.error == "No se encontraron datos para el artículo") {
        message = "Error: No se encontraron datos para el articulo.";
      }
      this.data.notify(message, "Error", this.alertType.error);
    });
  }

}
