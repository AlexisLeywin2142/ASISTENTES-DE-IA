import { AfterViewInit, Component, ElementRef, HostListener, NgZone, OnDestroy, OnInit, QueryList, ViewChild, ViewChildren } from '@angular/core';
import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { DomSanitizer, SafeResourceUrl } from '@angular/platform-browser';
import { Subscription } from 'rxjs';
import { DataService } from 'src/app/Service/data.service';
import { AuthService } from 'src/app/Service/auth.service';

/** Serie de un gráfico. nombresCompletos conserva la etiqueta sin recortar
 *  para mostrarla en el tooltip cuando el nombre va truncado en el eje. */
type GraficoDatos = {
  labels: string[];
  valores: number[];
  tipo: string;
  titulo: string;
  nombresCompletos?: string[];
  horizontal?: boolean;
};

type TextoSegmento = { texto: string; negrita: boolean };

/** Parte el texto en segmentos para pintar **cifras** sin innerHTML. */
function segmentarTexto(valor: string | null | undefined): TextoSegmento[] {
  const texto = String(valor || '');
  return texto.split(/(\*\*[^*]+\*\*)/g)
    .filter(p => p.length > 0)
    .map(p => p.startsWith('**') && p.endsWith('**')
      ? { texto: p.slice(2, -2), negrita: true }
      : { texto: p, negrita: false });
}

class MensajeChat {
  tipo: string;
  texto: string;
  columnas: any[];
  filas: any[];
  excelUrl: string;
  excelNombre: string;
  pdfUrl: string;
  pdfNombre: string;
  logId: number;
  totalFilas: number;
  tiempoMs: number;
  rating: number;
  maxRowsAlcanzado: boolean;
  sucursal: string;
  resumenEjecutivo: string;
  excelGraficoUrl: string;
  excelGraficoNombre: string;
  pdfGraficoUrl: string;
  pdfGraficoNombre: string;
  tieneGrafico: boolean;
  mostrarDropdown: boolean;
  preguntaOriginal: string;
  totales: any;
  sugerencia: string;
  puedeGenerarReporte: boolean;
  mostrarTabla: boolean;
  tablaVisible: boolean;
  mostrar: string;
  ordenMostrar: string;
  ofrecerReporte: boolean;
  esperandoTipoDiseno: boolean;
  generandoReporte: boolean;
  reporteGenerado: boolean;
  avisoReporte: string;
  colorReporte: string;
  tipoRespuesta: string;
  vistaPreviaDatos: any;
  plantillaDisponible: any;
  listadoPlantillas: any[];
  verificacionDatos: any;
  tablaVerificacion: any;
  sqlUsado: string;
  archivoNombre: string;
  colsRenombradas: string[];
  colInfos: { key: string; etiqueta: string; originalEtiqueta: string; visible: boolean; esOpcional: boolean }[];
  mostrarMenuColumnas: boolean;
  colFiltro: string;
  colEditando: string | null;
  colEditandoTexto: string;
  // ── Wizard ────────────────────────────────────────────────────────────────
  modoEleccionTipo: boolean;
  wizardPaso: number;
  wizardColsDisponibles: { key: string; etiqueta: string; esOpcional: boolean }[];
  wizardColsSeleccionadas: string[];
  wizardColsSugeridas: string[];
  wizardOpcionesOrden: { key: string; label: string; columna: string; desc: boolean; recomendado: boolean }[];
  wizardOrdenSeleccionado: string;
  wizardTituloSugerido: string;
  wizardCambiandoTitulo: boolean;
  wizardTituloCustom: string;
  wizardSourceLogId: number;
  wizardSourceColumnas: string[];
  wizardSourceFilas: any[][];
  wizardSourceOpcionalesKeys: string[];
  ofrecerGuardarPlantilla: boolean;
  plantillaGuardada: boolean | null;
  plantillaDataParaGuardar: any;
  // ── Wizard v2 ──────────────────────────────────────────────────────────────
  esRespuestaWizard: boolean;
  wizardRespuestaPasoIdx: number;
  wizardGrupoOpciones: { key: string; label: string; detail: string; columnas: string[]; sugerido: boolean }[];
  wizardGrupoOpcionSeleccionada: string;
  wizardGrupoActivo: boolean;
  wizardConfColChips: { label: string; colorClass: string }[];
  wizardConfCols: string[];
  wizardConfOrdenLabel: string;
  wizardTipoGrafico: string;
  wizardGraficoOpciones: { key: string; label: string; recomendado: boolean }[];
  wizardGraficoActivo: boolean;
  wizardDudaActiva: boolean;
  wizardDudaTexto: string;
  vistaPreviaGraficoDropdown: boolean;
  vistaPreviaTipoGrafico: string;
  vistaPreviaGraficoOpciones: { key: string; label: string }[];
  desdeWizard: boolean;
  wizardElegido: boolean;
  wizardEditandoTabla: boolean;
  wizardTablaOculta: boolean;
  wizardGraficoOculto: boolean;
  wizardGraficoDisponible: boolean;
  wizardOculto: boolean;
  wizardEditColsSet: string[];
  // ── Edición de columnas local ──────────────────────────────────────────────
  esRespuestaLocalCol: boolean;
  disambigOpciones: { label: string; colKey: string }[];
  disambigAccion: string;
  disambigVistaIdx: number;
  suggestCol: { label: string; colKey: string } | null;
  suggestAccion: string;
  suggestVistaIdx: number;
  vistaPreviaAnterior: boolean;
  // Chips de preguntas relacionadas + gráfico
  preguntasRelacionadas: string[];
  graficoDatos: GraficoDatos | null;
  graficVisible: boolean;
  graficSinDatos: boolean;
  chartId: number;
  // ── Comparación de períodos ──────────────────────────────────────────────
  periodoTipo: 'semana' | 'mes' | null;
  periodoInicio: string | null;
  periodoFin: string | null;
  comparacionDatos: {
    labelsDisplay: string[];
    fechasActual: string[];
    valoresActual: any[];
    validosActual?: boolean[];
    fechasAnterior: string[];
    valoresAnterior: any[];
    validosAnterior?: boolean[];
    totalActual: number;
    totalAnterior: number;
    labelA?: string;
    labelB?: string;
    esLibre?: boolean;
    tipoGrafico?: string;
    tablaVariacion?: { columnas: string[]; filas: any[][] } | null;
    hoyDia?: number | null;
    nombresEntidad?: string[] | null;
  } | null;
  comparacionCargando: boolean;
  comparacionError: string | null;
  // ── Comparación libre de dos períodos ────────────────────────────────────
  comparacionLibre: boolean;
  comparacionLibreInicio: string | null;
  comparacionLibreFin: string | null;
  comparacionLibreInicioB: string | null;
  comparacionLibreFinB: string | null;
  comparacionLibreFinBComparado: string | null;
  comparacionLibreGranularidad: string | null;
  comparacionLibreLabelA: string | null;
  comparacionLibreLabelB: string | null;
  comparacionLibreCargando: boolean;
  comparacionLibreError: string | null;
  tablaLibreVisible: boolean;
  // ── Reporte conversacional ────────────────────────────────────────────────
  tablaOpciones: { columnas: string[]; filas: string[][]; pregunta_final?: string; intro?: string } | null;
  graficoSolicitado: boolean;
  comparacionSolicitada: boolean;
  desdeReporteConv: boolean;
  esComparacionVP: boolean;
  modoEditor: boolean;
  // ── Puntos UX 3 y 5 ──────────────────────────────────────────────────────
  listaRanking: { titulo: string; cabecera: string[]; filas: string[][]; nota: string } | null;
  tarjetas: { etiqueta: string; valor: string; tono: string }[];
  // ── Formato estándar de respuesta (punto 5) ──────────────────────────────
  titulo: string;
  textoEstructurado: string;
  lista: string[];
  conclusion: string;
  preguntaFinal: string;
  ejemplos: string[];
  // HTML cacheado para evitar recalcular en cada tecla
  _htmlTitulo: string;
  _htmlTextoEstructurado: string;
  _htmlTexto: string;
  _htmlLista: string[];
  _htmlConclusion: string;
  _htmlPreguntaFinal: string;

  constructor() {
    this.tipo = 'assistant';
    this.texto = '';
    this.columnas = [];
    this.filas = [];
    this.excelUrl = '';
    this.excelNombre = '';
    this.pdfUrl = '';
    this.pdfNombre = '';
    this.logId = 0;
    this.totalFilas = 0;
    this.tiempoMs = 0;
    this.rating = 0;
    this.maxRowsAlcanzado = false;
    this.sucursal = '';
    this.resumenEjecutivo = '';
    this.excelGraficoUrl = '';
    this.excelGraficoNombre = '';
    this.pdfGraficoUrl = '';
    this.pdfGraficoNombre = '';
    this.tieneGrafico = false;
    this.mostrarDropdown = false;
    this.preguntaOriginal = '';
    this.totales = {};
    this.sugerencia = '';
    this.puedeGenerarReporte = false;
    this.mostrarTabla = false;
    this.tablaVisible = false;
    this.mostrar = 'texto';
    this.ordenMostrar = '';
    this.ofrecerReporte = false;
    this.esperandoTipoDiseno = false;
    this.generandoReporte = false;
    this.reporteGenerado = false;
    this.avisoReporte = '';
    this.colorReporte = '';
    this.tipoRespuesta = 'consulta';
    this.vistaPreviaDatos = null;
    this.plantillaDisponible = null;
    this.listadoPlantillas = [];
    this.verificacionDatos = null;
    this.tablaVerificacion = null;
    this.sqlUsado = '';
    this.archivoNombre = '';
    this.colsRenombradas = [];
    this.colInfos = [];
    this.mostrarMenuColumnas = false;
    this.colFiltro = '';
    this.colEditando = null;
    this.colEditandoTexto = '';
    this.modoEleccionTipo = false;
    this.wizardPaso = 0;
    this.wizardColsDisponibles = [];
    this.wizardColsSeleccionadas = [];
    this.wizardColsSugeridas = [];
    this.wizardOpcionesOrden = [];
    this.wizardOrdenSeleccionado = '';
    this.wizardTituloSugerido = '';
    this.wizardCambiandoTitulo = false;
    this.wizardTituloCustom = '';
    this.wizardSourceLogId = 0;
    this.wizardSourceColumnas = [];
    this.wizardSourceFilas = [];
    this.wizardSourceOpcionalesKeys = [];
    this.ofrecerGuardarPlantilla = false;
    this.plantillaGuardada = null;
    this.plantillaDataParaGuardar = null;
    this.esRespuestaWizard = false;
    this.wizardRespuestaPasoIdx = -1;
    this.wizardGrupoOpciones = [];
    this.wizardGrupoOpcionSeleccionada = '';
    this.wizardGrupoActivo = false;
    this.wizardConfColChips = [];
    this.wizardConfCols = [];
    this.wizardConfOrdenLabel = '';
    this.wizardTipoGrafico = '';
    this.wizardGraficoOpciones = [];
    this.wizardGraficoActivo = false;
    this.wizardDudaActiva = false;
    this.wizardDudaTexto = '';
    this.vistaPreviaGraficoDropdown = false;
    this.vistaPreviaTipoGrafico = '';
    this.vistaPreviaGraficoOpciones = [];
    this.desdeWizard = false;
    this.wizardElegido = false;
    this.wizardEditandoTabla = false;
    this.wizardTablaOculta = false;
    this.wizardGraficoOculto = false;
    this.wizardGraficoDisponible = false;
    this.wizardOculto = false;
    this.wizardEditColsSet = [];
    this.esRespuestaLocalCol = false;
    this.disambigOpciones = [];
    this.disambigAccion = '';
    this.disambigVistaIdx = -1;
    this.suggestCol = null;
    this.suggestAccion = '';
    this.suggestVistaIdx = -1;
    this.vistaPreviaAnterior = false;
    this.preguntasRelacionadas = [];
    this.graficoDatos = null;
    this.graficVisible = false;
    this.graficSinDatos = false;
    this.chartId = Date.now() + Math.floor(Math.random() * 100000);
    this.periodoTipo = null;
    this.periodoInicio = null;
    this.periodoFin = null;
    this.comparacionDatos = null;
    this.comparacionCargando = false;
    this.comparacionError = null;
    this.comparacionLibre = false;
    this.comparacionLibreInicio = null;
    this.comparacionLibreFin = null;
    this.comparacionLibreInicioB = null;
    this.comparacionLibreFinB = null;
    this.comparacionLibreFinBComparado = null;
    this.comparacionLibreGranularidad = null;
    this.comparacionLibreLabelA = null;
    this.comparacionLibreLabelB = null;
    this.comparacionLibreCargando = false;
    this.comparacionLibreError = null;
    this.tablaLibreVisible = false;
    this.tablaOpciones = null;
    this.graficoSolicitado = false;
    this.comparacionSolicitada = false;
    this.desdeReporteConv = false;
    this.esComparacionVP = false;
    this.modoEditor = false;
    this.listaRanking = null;
    this.tarjetas = [];
    this.titulo = '';
    this.textoEstructurado = '';
    this.lista = [];
    this.conclusion = '';
    this.preguntaFinal = '';
    this.ejemplos = [];
    this._htmlTitulo = '';
    this._htmlTextoEstructurado = '';
    this._htmlTexto = '';
    this._htmlLista = [];
    this._htmlConclusion = '';
    this._htmlPreguntaFinal = '';
  }
}

@Component({
  selector: 'app-asistente',
  templateUrl: './asistente.component.html',
  styleUrls: ['./asistente.component.css']
})
export class AsistenteComponent implements OnInit, AfterViewInit, OnDestroy {
  @ViewChild('chatBox', null) chatBox: ElementRef;
  @ViewChild('inputArchivo', null) inputArchivo: ElementRef;
  @ViewChild('chatTextarea', null) chatTextarea: ElementRef;
  /** Canvas de gráficos (vista previa, editor y tarjetas). Se suscribe a changes
   *  para crear el Chart solo cuando el elemento ya está en el DOM. */
  @ViewChildren('chartCanvas') private chartCanvases: QueryList<ElementRef<HTMLCanvasElement>>;
  private _chartsPendientes: number[] = [];
  private _chartsSubscription: Subscription = null;
  private _resizeTextareaRaf = 0;

  public pregunta: string = '';
  public mensajes: MensajeChat[] = [];
  public consultando: boolean = false;
  public estadoOk: boolean = false;
  public estadoTexto: string = '';
  public maxPreviewRows: number = 25;
  public mostrandoHistorial: boolean = false;
  public mostrarConfirmacionVaciar: boolean = false;
  public alertas: any[] = [];
  public estaEscuchando: boolean = false;
  public nombreUsuario: string = '';
  // ── Verificación ──────────────────────────────────────────────────────────
  public archivoParaVerificar: File = null;
  public mostrarMenuMas: boolean = false;
  public modoSeleccionReporte: boolean = false;
  // ── Mis Reportes ──────────────────────────────────────────────────────────
  public mostrandoReportes: boolean = false;
  public reportes: any[] = [];
  public reportesFiltrados: any[] = [];
  public cargandoReportes: boolean = false;
  public filtroTipo: string = 'todos';
  public buscarTexto: string = '';
  public rangoDias: string = '30';
  public reporteAEliminar: any = null;
  public mostrarConfirmEliminar: boolean = false;
  // ── Vista previa lateral del documento generado ───────────────────────────
  public visorAbierto: boolean = false;
  public visorTipo: 'pdf' | 'excel' = 'pdf';
  public visorTitulo: string = '';
  public visorNombre: string = '';
  public visorPdfSrc: string = '';
  public visorPdfSrcSeguro: SafeResourceUrl = null;
  public visorExcelUrl: string = '';
  public visorExcelColumnas: string[] = [];
  public visorExcelFilas: any[][] = [];
  public visorExcelMontos: number[] = [];
  public visorExcelHojas: string[] = [];
  public visorExcelHoja: string = '';
  public visorCargando: boolean = false;
  public visorError: string = '';
  public visorColor: string = '';
  public visorPantallaCompleta: boolean = false;
  public visorToken: any = null;
  public visorMensaje: MensajeChat = null;
  public visorTienePdf: boolean = false;
  public visorTieneExcel: boolean = false;
  public visorPdfNombre: string = '';
  public visorPdfUrl: string = '';
  public visorExcelNombreReal: string = '';
  public visorExcelUrlReal: string = '';
  private _visorBlobUrl: string = '';
  private recognition: any = null;
  private historialCount: number = 0;
  private _wiz: any = null;
  wizEsperaDuda: boolean = false;
  private wizardPendingTitulo: string = '';
  private _pendingWizardOpcionales: string[] = [];

  constructor(
    private http: HttpClient,
    private elRef: ElementRef,
    private data: DataService,
    private auth: AuthService,
    private ngZone: NgZone,
    private sanitizer: DomSanitizer
  ) { }

  get hayMensajesUsuario(): boolean {
    return this.mensajes.some(m => m.tipo === 'user');
  }

  ngOnInit() {
    this.cargarEstado();
    this.cargarAlertas();
    this.computarNombreUsuario();
  }

  ngAfterViewInit() {
    this._chartsSubscription = this.chartCanvases.changes.subscribe(() => this._pintarChartsListos());
  }

  ngOnDestroy() {
    if (this._chartsSubscription) { this._chartsSubscription.unsubscribe(); }
    this._liberarBlob();
  }

  private computarNombreUsuario(): void {
    const user = this.auth.getCurrentUser();
    if (!user) { this.nombreUsuario = ''; return; }
    const fn: string = ((user.first_name || user.nombre || '') + '').trim();
    const raw: string = fn || ((user.username || '') + '').trim();
    if (!raw) { this.nombreUsuario = ''; return; }
    this.nombreUsuario = raw.charAt(0).toUpperCase() + raw.slice(1);
  }

  enviarAtajo(texto: string) {
    if (this.consultando) { return; }
    this.pregunta = texto;
    this.consultar();
  }

  // ── Mis Reportes ──────────────────────────────────────────────────────────

  get gruposReportes(): { fecha: string; label: string; items: any[] }[] {
    const groups: { [k: string]: any[] } = {};
    for (const r of this.reportesFiltrados) {
      const f = r.fecha || '';
      if (!groups[f]) { groups[f] = []; }
      groups[f].push(r);
    }
    const hoy  = new Date().toISOString().slice(0, 10);
    const ayer = new Date(Date.now() - 86400000).toISOString().slice(0, 10);
    return Object.keys(groups).sort().reverse().map(fecha => {
      let label: string;
      if (fecha === hoy)  { label = 'Hoy · '  + this.formatFechaLabel(fecha); }
      else if (fecha === ayer) { label = 'Ayer · ' + this.formatFechaLabel(fecha); }
      else { label = this.formatFechaLabel(fecha); }
      return { fecha, label, items: groups[fecha] };
    });
  }

  private formatFechaLabel(iso: string): string {
    const meses = ['ene','feb','mar','abr','may','jun','jul','ago','sep','oct','nov','dic'];
    try {
      const p = iso.split('-');
      return parseInt(p[2], 10) + ' ' + meses[parseInt(p[1], 10) - 1] + ' ' + p[0];
    } catch (e) { return iso; }
  }

  abrirMisReportes(): void {
    this.mostrandoReportes = true;
    this.cargarMisReportes();
  }

  cerrarMisReportes(): void {
    this.mostrandoReportes = false;
  }

  cargarMisReportes(): void {
    this.cargandoReportes = true;
    const dias = parseInt(this.rangoDias, 10) || 30;
    this.http.get<any>(
      this.data.api.apiUrl + 'asistente/reportes/?dias=' + dias,
      { withCredentials: true }
    ).subscribe(
      (r) => {
        this.cargandoReportes = false;
        if (r && r.success && Array.isArray(r.reportes)) {
          this.reportes = r.reportes.map((item: any) => {
            const titulo = ((item.explicacion || item.resumen || item.pregunta || '') + '').slice(0, 60);
            const created: string = item.created_at || '';
            const fecha = created.slice(0, 10);
            const hora  = created.length >= 16 ? created.slice(11, 16) : '';
            return { ...item, titulo, fecha, hora };
          });
          this.aplicarFiltroReportes();
        }
      },
      () => { this.cargandoReportes = false; }
    );
  }

  aplicarFiltroReportes(): void {
    let lista = this.reportes.slice();
    if (this.filtroTipo === 'pdf') {
      lista = lista.filter(r => r.pdf_filename);
    } else if (this.filtroTipo === 'excel') {
      lista = lista.filter(r => r.excel_filename);
    }
    const q = (this.buscarTexto || '').trim().toLowerCase();
    if (q) {
      lista = lista.filter(r =>
        (r.pregunta   || '').toLowerCase().includes(q) ||
        (r.resumen    || '').toLowerCase().includes(q) ||
        (r.categoria  || '').toLowerCase().includes(q)
      );
    }
    this.reportesFiltrados = lista;
  }

  setFiltroTipo(tipo: string): void {
    this.filtroTipo = tipo;
    this.aplicarFiltroReportes();
  }

  contarTipoReporte(tipo: string): number {
    if (tipo === 'pdf')   { return this.reportes.filter(r => r.pdf_filename).length; }
    if (tipo === 'excel') { return this.reportes.filter(r => r.excel_filename).length; }
    return this.reportes.length;
  }

  descargarReporteItem(r: any): void {
    let url = '';
    let filename = '';
    if (r.pdf_existe && r.pdf_filename) {
      filename = r.pdf_filename;
      url = this.data.api.apiUrl + 'asistente/descargar_pdf/' + filename + '/';
    } else if (r.excel_existe && r.excel_filename) {
      filename = r.excel_filename;
      url = this.data.api.apiUrl + 'asistente/descargar/' + filename + '/';
    } else { return; }
    this.http.get(url, { withCredentials: true, responseType: 'blob' }).subscribe(
      (blob: Blob) => {
        const obj = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = obj; a.download = filename;
        document.body.appendChild(a); a.click();
        document.body.removeChild(a);
        window.URL.revokeObjectURL(obj);
      },
      (err: HttpErrorResponse) => {
        this.pushError(this.textoErrorHttp(err, 'No se pudo descargar el archivo.'));
      }
    );
  }

  descargarPdfItem(r: any): void {
    if (!r.pdf_existe || !r.pdf_filename) { return; }
    const filename = r.pdf_filename;
    const url = this.data.api.apiUrl + 'asistente/descargar_pdf/' + filename + '/';
    this.http.get(url, { withCredentials: true, responseType: 'blob' }).subscribe(
      (blob: Blob) => {
        const obj = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = obj; a.download = filename;
        document.body.appendChild(a); a.click();
        document.body.removeChild(a);
        window.URL.revokeObjectURL(obj);
      },
      (err: HttpErrorResponse) => {
        this.pushError(this.textoErrorHttp(err, 'No se pudo descargar el PDF.'));
      }
    );
  }

  descargarExcelItem(r: any): void {
    if (!r.excel_existe || !r.excel_filename) { return; }
    const filename = r.excel_filename;
    const url = this.data.api.apiUrl + 'asistente/descargar/' + filename + '/';
    this.http.get(url, { withCredentials: true, responseType: 'blob' }).subscribe(
      (blob: Blob) => {
        const obj = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = obj; a.download = filename;
        document.body.appendChild(a); a.click();
        document.body.removeChild(a);
        window.URL.revokeObjectURL(obj);
      },
      (err: HttpErrorResponse) => {
        this.pushError(this.textoErrorHttp(err, 'No se pudo descargar el Excel.'));
      }
    );
  }

  verEnChatReporte(r: any): void {
    this.mostrandoReportes = false;
    this.pregunta = r.pregunta || '';
    this.consultar();
  }

  confirmarEliminarReporte(r: any): void {
    this.reporteAEliminar = r;
    this.mostrarConfirmEliminar = true;
  }

  cancelarEliminarReporte(): void {
    this.mostrarConfirmEliminar = false;
    this.reporteAEliminar = null;
  }

  ejecutarEliminarReporte(): void {
    if (!this.reporteAEliminar) { return; }
    const id = this.reporteAEliminar.id;
    this.mostrarConfirmEliminar = false;
    this.http.delete<any>(
      this.data.api.apiUrl + 'asistente/reportes/' + id + '/',
      { withCredentials: true }
    ).subscribe(
      () => {
        this.reportes = this.reportes.filter(r => r.id !== id);
        this.aplicarFiltroReportes();
        this.reporteAEliminar = null;
      },
      (err: HttpErrorResponse) => {
        this.pushError(this.textoErrorHttp(err, 'No se pudo eliminar el reporte.'));
        this.reporteAEliminar = null;
      }
    );
  }

  // ── Verificación de archivos ───────────────────────────────────────────────

  toggleMenuMas(event: MouseEvent) {
    event.stopPropagation();
    this.mostrarMenuMas = !this.mostrarMenuMas;
  }

  seleccionarArchivoPorTipo(tipo: string) {
    this.mostrarMenuMas = false;
    if (!this.inputArchivo) { return; }
    const el: HTMLInputElement = this.inputArchivo.nativeElement;
    el.accept = tipo === 'pdf' ? '.pdf' : '.xlsx,.xls';
    el.click();
  }

  onArchivoSeleccionado(event: any) {
    const file: File = event.target.files && event.target.files[0];
    if (!this.inputArchivo) { return; }
    (this.inputArchivo.nativeElement as HTMLInputElement).value = '';
    if (!file) { return; }
    if (file.size > 10 * 1024 * 1024) {
      this.pushError('El archivo excede el límite de 10 MB.');
      return;
    }
    const ext = file.name.split('.').pop().toLowerCase();
    if (!['pdf', 'xlsx', 'xls'].includes(ext)) {
      this.pushError('Solo se aceptan archivos PDF o Excel (.xlsx).');
      return;
    }
    this.archivoParaVerificar = file;
  }

  quitarArchivo() {
    this.archivoParaVerificar = null;
  }

  abrirSeleccionReporte() {
    this.mostrarMenuMas = false;
    this.modoSeleccionReporte = true;
    this.mostrandoReportes = true;
    this.cargarMisReportes();
  }

  seleccionarReporteParaVerificar(r: any) {
    if (!this.modoSeleccionReporte) { return; }
    this.modoSeleccionReporte = false;
    this.mostrandoReportes = false;
    // Lanzar verificación de reporte propio (sin archivo físico: enviar log_id solo)
    this._verificarConLogId(r.id, r.pregunta || r.titulo || 'Reporte');
  }

  private _verificarConLogId(logId: number, label: string) {
    if (this.consultando) { return; }
    const msgUser = new MensajeChat();
    msgUser.tipo = 'user';
    msgUser.texto = 'Verificar reporte: ' + label;
    this._registrarMensaje(msgUser);
    this.scrollAlFinal();
    this.consultando = true;

    const fd = new FormData();
    fd.append('log_id', String(logId));
    // Crear un archivo vacío de placeholder para que el campo 'archivo' sea válido
    // En realidad para Case A no se necesita archivo, pero el endpoint lo valida.
    // El backend Case A ignora el contenido del archivo si log_id está presente.
    // Enviamos solo log_id sin archivo: el backend debe aceptarlo para Case A.
    this.http.post<any>(
      this.data.api.apiUrl + 'asistente/verificar/',
      fd,
      { withCredentials: true }
    ).subscribe(
      (r) => {
        this.consultando = false;
        this._registrarMensaje(this.mapearRespuesta(r, label));
        this.scrollAlFinal();
      },
      (err: HttpErrorResponse) => {
        this.consultando = false;
        this._registrarMensaje(this.mapearError(err));
        this.scrollAlFinal();
      }
    );
  }

  generarReporteVerificacion(msg: MensajeChat) {
    if (!msg.verificacionDatos || msg.generandoReporte) { return; }
    msg.generandoReporte = true;
    this.http.post<any>(
      this.data.api.apiUrl + 'asistente/verificar/' + (msg.logId || 0) + '/reporte/',
      { columnas: msg.columnas, filas: msg.filas, titulo: msg.texto },
      { withCredentials: true }
    ).subscribe(
      (r) => {
        msg.generandoReporte = false;
        if (r && r.success) {
          msg.excelUrl     = r.excel_url    || '';
          msg.excelNombre  = r.excel_nombre || '';
          msg.pdfUrl       = r.pdf_url      || '';
          msg.pdfNombre    = r.pdf_nombre   || '';
          msg.avisoReporte = r.aviso        || '';
          msg.reporteGenerado = true;
          msg.puedeGenerarReporte = false;
        }
      },
      (err: HttpErrorResponse) => {
        msg.generandoReporte = false;
        this.pushError(this.textoErrorHttp(err, 'No se pudo generar el reporte de verificación.'));
        this.scrollAlFinal();
      }
    );
  }

  // ── Consulta principal ─────────────────────────────────────────────────────

  consultar() {
    const texto = (this.pregunta || '').trim();
    // Si hay archivo adjunto, enviar a verificar aunque no haya texto
    if (this.archivoParaVerificar) {
      this._verificarArchivo(this.archivoParaVerificar, texto);
      return;
    }
    if (!texto || this.consultando) {
      return;
    }
    if (texto.length > 500) {
      this.pushError('La pregunta no puede exceder los 500 caracteres.');
      return;
    }

    if (this._tryHandleColEditCommand(texto)) {
      this.pregunta = '';
      return;
    }

    // ── Interceptar "editar" / "listo" para modo editor de reporte conv ──────
    const _textoNorm = texto.toLowerCase().trim().replace(/[áéíóú]/g, c => ({á:'a',é:'e',í:'i',ó:'o',ú:'u'}[c]));
    const _esEditar = [
      'editar', 'quiero editar', 'modo editar', 'editar de manera manual',
      'quiero personalizar', 'personalizar manualmente', 'modificar el reporte',
    ].includes(_textoNorm);
    const _esListo  = _textoNorm === 'listo';
    if (_esEditar || _esListo) {
      const _vpMsg = [...this.mensajes].reverse().find(
        m => m.tipo === 'assistant' && m.desdeReporteConv && m.tipoRespuesta === 'vista_previa'
          && (_esEditar || m.wizardPaso === 30)
      );
      if (_vpMsg) {
        const _mu = new MensajeChat(); _mu.tipo = 'user'; _mu.texto = texto;
        this._registrarMensaje(_mu);
        if (_esEditar) {
          _vpMsg.modoEditor             = true;
          _vpMsg.wizardTituloSugerido   = (_vpMsg.vistaPreviaDatos && _vpMsg.vistaPreviaDatos.titulo) || '';
          _vpMsg.wizardTituloCustom     = _vpMsg.wizardTituloSugerido;
          _vpMsg.wizardTipoGrafico      = _vpMsg.vistaPreviaTipoGrafico || 'ninguno';
          _vpMsg.wizardGraficoDisponible = (_vpMsg.vistaPreviaGraficoOpciones || []).length > 0;
          _vpMsg.wizardConfOrdenLabel   = '';
          _vpMsg.wizardOculto           = false;
          _vpMsg.wizardTablaOculta      = false;
          _vpMsg.wizardPaso             = 30;
          // El editor del reporte conversacional también usa los botones del
          // wizard (Gráfico ▼, Generar reporte), que necesitan este estado mínimo.
          if (!this._wiz) {
            this._wiz = {
              choiceMsg: _vpMsg,
              preguntas: [],
              respuestas: {},
              ordenSeleccionado: '',
              tipoGrafico: _vpMsg.wizardTipoGrafico,
              preguntaOriginal: _vpMsg.preguntaOriginal || '',
            };
          }
          // El canvas del editor es distinto al de la vista previa: hay que
          // sincronizar la serie y programar el gráfico para el nuevo elemento del DOM.
          const _tgEditor = _vpMsg.vistaPreviaTipoGrafico || _vpMsg.wizardTipoGrafico || 'ninguno';
          this._sincronizarGraficoDesdeVistaPrevia(_vpMsg, _tgEditor);
          const _ma = new MensajeChat();
          _ma.tipo = 'assistant'; _ma.tipoRespuesta = 'conversacion';
          _ma.texto = 'Listo, aquí puedes editar tu reporte. Cuando termines escribe «listo».';
          this._registrarMensaje(_ma);
        } else {
          _vpMsg.modoEditor = false;
          _vpMsg.wizardPaso = 0;
          const _tipoGraf = _vpMsg.vistaPreviaTipoGrafico || _vpMsg.wizardTipoGrafico || 'ninguno';
          this._sincronizarGraficoDesdeVistaPrevia(_vpMsg, _tipoGraf);
          const _ma = new MensajeChat();
          _ma.tipo = 'assistant'; _ma.tipoRespuesta = 'conversacion';
          _ma.texto = 'Perfecto, así quedó tu reporte. ¿Lo descargo en PDF o Excel?';
          this._registrarMensaje(_ma);
        }
        this.pregunta = '';
        this.scrollAlFinal();
        return;
      }
    }
    // ─────────────────────────────────────────────────────────────────────────

    if (this.wizEsperaDuda) {
      this.pregunta = '';
      this._wizEnviarDudaMain(texto);
      return;
    }

    const msgUser = new MensajeChat();
    msgUser.tipo = 'user';
    msgUser.texto = texto;
    this._registrarMensaje(msgUser);
    this.pregunta = '';
    this.resetTextarea();
    this.scrollAlFinal();

    this.consultando = true;

    this.http.post<any>(
      this.data.api.apiUrl + 'asistente/consultar/',
      { pregunta: texto },
      { withCredentials: true }
    ).subscribe(
      (r) => {
        this.consultando = false;
        const _nm = this.mapearRespuesta(r, texto);
        if (!_nm.preguntaOriginal) { _nm.preguntaOriginal = texto; }
        // If editor mode active (wizardPaso===30), update existing VP in place
        const _editorVp = this.mensajes.find(
          m => m.desdeReporteConv && m.wizardPaso === 30 && m.tipoRespuesta === 'vista_previa'
        );
        if (_editorVp && _nm.tipoRespuesta === 'vista_previa') {
          _editorVp.vistaPreviaDatos           = _nm.vistaPreviaDatos;
          _editorVp.colInfos                   = _nm.colInfos;
          _editorVp.vistaPreviaTipoGrafico     = _nm.vistaPreviaTipoGrafico;
          _editorVp.vistaPreviaGraficoOpciones = _nm.vistaPreviaGraficoOpciones;
          _editorVp.wizardTituloSugerido       = (_nm.vistaPreviaDatos && _nm.vistaPreviaDatos.titulo) || _editorVp.wizardTituloSugerido;
          _editorVp.wizardTituloCustom         = _editorVp.wizardTituloSugerido;
          _editorVp.wizardTipoGrafico          = _nm.vistaPreviaTipoGrafico || 'ninguno';
          _editorVp.wizardGraficoDisponible    = (_nm.vistaPreviaGraficoOpciones || []).length > 0;
          _editorVp.wizardTablaOculta          = false;
          if (_nm.periodoInicio) { _editorVp.periodoInicio = _nm.periodoInicio; }
          if (_nm.periodoFin)    { _editorVp.periodoFin    = _nm.periodoFin; }
          if (_nm.periodoTipo)   { _editorVp.periodoTipo   = _nm.periodoTipo; }
          // La vista previa ya trae serie_grafico: sincronizar el estado del canvas
          // directamente, sin depender de las 5 filas ni de columnas visibles.
          this._sincronizarGraficoDesdeVistaPrevia(
            _editorVp,
            _nm.vistaPreviaTipoGrafico || _editorVp.wizardTipoGrafico || 'ninguno'
          );
          const _convResp = new MensajeChat();
          _convResp.tipo = 'assistant'; _convResp.tipoRespuesta = 'conversacion';
          _convResp.texto = _nm.texto || 'Listo, actualicé el reporte. Cuando termines escribe «listo».';
          this._registrarMensaje(_convResp);
          this.scrollAlFinal();
          return;
        }
        // Cambio de gráfico por chat sobre un reporte activo: el backend devuelve
        // la misma vista previa y el mismo log_id. Actualizar la tarjeta en sitio
        // (sin marcarla como anterior ni crear un gráfico suelto debajo).
        if (_nm.tipoRespuesta === 'vista_previa' && _nm.desdeReporteConv && _nm.logId > 0) {
          const _vpMismoReporte = this.mensajes.find(
            m => m.tipo === 'assistant' && m.desdeReporteConv && m.tipoRespuesta === 'vista_previa'
              && m.logId === _nm.logId && !m.vistaPreviaAnterior
          );
          if (_vpMismoReporte) {
            this._actualizarVistaPreviaEnSitio(_vpMismoReporte, _nm);
            const _respCambio = new MensajeChat();
            _respCambio.tipo = 'assistant';
            _respCambio.tipoRespuesta = 'conversacion';
            _respCambio.texto = _nm.texto || 'Listo, actualicé el gráfico del reporte.';
            this._registrarMensaje(_respCambio);
            this.scrollAlFinal();
            return;
          }
        }
        if (_nm.tipoRespuesta === 'vista_previa') {
          this.mensajes.forEach(m => { if (m.tipoRespuesta === 'vista_previa') { m.vistaPreviaAnterior = true; } });
        }
        this._registrarMensaje(_nm);
        this.scrollAlFinal();
        if (_nm.colsRenombradas && _nm.colsRenombradas.length > 0) {
          setTimeout(() => { _nm.colsRenombradas = []; }, 2000);
        }
      },
      (err: HttpErrorResponse) => {
        this.consultando = false;
        const errMsg = this.mapearError(err);
        errMsg.preguntaOriginal = texto;
        this._registrarMensaje(errMsg);
        this.scrollAlFinal();
      }
    );
  }

  private _verificarArchivo(archivo: File, contexto: string) {
    if (this.consultando) { return; }
    const label = archivo.name;
    const msgUser = new MensajeChat();
    msgUser.tipo = 'user';
    msgUser.texto = (contexto ? contexto + ' — ' : '') + 'Verificar: ' + label;
    this._registrarMensaje(msgUser);
    this.pregunta = '';
    this.archivoParaVerificar = null;
    this.scrollAlFinal();
    this.consultando = true;

    const fd = new FormData();
    fd.append('archivo', archivo, label);

    this.http.post<any>(
      this.data.api.apiUrl + 'asistente/verificar/',
      fd,
      { withCredentials: true }
    ).subscribe(
      (r) => {
        this.consultando = false;
        this._registrarMensaje(this.mapearRespuesta(r, label));
        this.scrollAlFinal();
      },
      (err: HttpErrorResponse) => {
        this.consultando = false;
        this._registrarMensaje(this.mapearError(err));
        this.scrollAlFinal();
      }
    );
  }

  onEnter(event: KeyboardEvent) {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault();
      this.consultar();
    }
  }

  /** La caja crece con el texto hasta ~40% de la ventana y luego hace scroll. */
  ajustarTextarea(event?: any): void {
    const el: HTMLTextAreaElement = event && event.target
      ? event.target as HTMLTextAreaElement
      : (this.chatTextarea ? this.chatTextarea.nativeElement : null);
    if (!el) { return; }
    if (this._resizeTextareaRaf) { cancelAnimationFrame(this._resizeTextareaRaf); }
    this.ngZone.runOutsideAngular(() => {
      this._resizeTextareaRaf = requestAnimationFrame(() => {
        this._resizeTextareaRaf = 0;
        el.style.height = 'auto';
        const max = Math.max(96, window.innerHeight * 0.4);
        el.style.height = Math.min(el.scrollHeight, max) + 'px';
        el.style.overflowY = el.scrollHeight > max ? 'auto' : 'hidden';
      });
    });
  }

  resetTextarea(): void {
    if (this.chatTextarea) {
      const el: HTMLTextAreaElement = this.chatTextarea.nativeElement;
      el.style.height = '';
      el.style.overflowY = 'hidden';
    }
  }

  filasPreview(msg: MensajeChat): any[] {
    if (!msg.filas || msg.filas.length === 0) {
      return [];
    }
    return msg.filas.slice(0, this.maxPreviewRows);
  }

  tieneGrafico(msg: MensajeChat): boolean {
    return msg.tieneGrafico;
  }

  descargarExcel(msg: MensajeChat) {
    if (!msg.excelNombre && !msg.excelUrl) {
      return;
    }
    let url = '';
    if (msg.excelUrl) {
      if (msg.excelUrl.indexOf('http') === 0) {
        url = msg.excelUrl;
      } else {
        const base = (this.data.api.apiBaseUrl || '').replace(/\/$/, '');
        url = base + msg.excelUrl;
      }
    } else {
      url = this.data.api.apiUrl + 'asistente/descargar/' + msg.excelNombre + '/';
    }

    this.http.get(url, { withCredentials: true, responseType: 'blob' }).subscribe(
      (blob: Blob) => {
        const nombre = msg.excelNombre ? msg.excelNombre : 'reporte_asistente.xlsx';
        const objectUrl = window.URL.createObjectURL(blob);
        const link = document.createElement('a');
        link.href = objectUrl;
        link.download = nombre;
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
        window.URL.revokeObjectURL(objectUrl);
      },
      (err: HttpErrorResponse) => {
        this.pushError(this.textoErrorHttp(err, 'No se pudo descargar el Excel.'));
        this.scrollAlFinal();
      }
    );
  }

  descargarPdf(msg: MensajeChat) {
    if (!msg.pdfNombre && !msg.pdfUrl) { return; }
    let url = '';
    if (msg.pdfUrl) {
      if (msg.pdfUrl.indexOf('http') === 0) {
        url = msg.pdfUrl;
      } else {
        const base = (this.data.api.apiBaseUrl || '').replace(/\/$/, '');
        url = base + msg.pdfUrl;
      }
    } else {
      url = this.data.api.apiUrl + 'asistente/descargar_pdf/' + msg.pdfNombre + '/';
    }
    this.http.get(url, { withCredentials: true, responseType: 'blob' }).subscribe(
      (blob: Blob) => {
        const nombre = msg.pdfNombre ? msg.pdfNombre : 'reporte_asistente.pdf';
        const objectUrl = window.URL.createObjectURL(blob);
        const link = document.createElement('a');
        link.href = objectUrl;
        link.download = nombre;
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
        window.URL.revokeObjectURL(objectUrl);
      },
      (err: HttpErrorResponse) => {
        this.pushError(this.textoErrorHttp(err, 'No se pudo descargar el PDF.'));
        this.scrollAlFinal();
      }
    );
  }

  // ── Vista previa lateral ───────────────────────────────────────────────────
  private _urlDeArchivo(tipo: 'pdf' | 'excel', nombre: string, url?: string): string {
    if (url) {
      return url.indexOf('http') === 0
        ? url
        : (this.data.api.apiBaseUrl || '').replace(/\/$/, '') + url;
    }
    const endpoint = tipo === 'pdf' ? 'descargar_pdf' : 'descargar';
    return this.data.api.apiUrl + 'asistente/' + endpoint + '/'
      + encodeURIComponent(nombre || '') + '/';
  }

  private _liberarBlob(): void {
    if (this._visorBlobUrl) {
      window.URL.revokeObjectURL(this._visorBlobUrl);
      this._visorBlobUrl = '';
    }
    this.visorPdfSrc = '';
    this.visorPdfSrcSeguro = null;
  }

  private _prepararVisor(token: any, titulo: string): void {
    this._liberarBlob();
    this.visorToken = token;
    this.visorMensaje = (token instanceof MensajeChat) ? token : null;
    this.visorTitulo = String(titulo || 'Reporte').trim();
    this.visorNombre = '';
    this.visorError = '';
    this.visorExcelColumnas = [];
    this.visorExcelFilas = [];
    this.visorExcelMontos = [];
    this.visorExcelHojas = [];
    this.visorExcelHoja = '';
    this.visorExcelUrl = '';
    this.visorColor = (token instanceof MensajeChat ? token.colorReporte : '') || '';
    this.visorPantallaCompleta = false;
    this.visorCargando = true;
    this.visorAbierto = true;
    this.visorTienePdf = false;
    this.visorTieneExcel = false;
    this.visorPdfNombre = '';
    this.visorPdfUrl = '';
    this.visorExcelNombreReal = '';
    this.visorExcelUrlReal = '';
  }

  public colorExcelHex(color: string): string {
    const mapa: { [k: string]: string } = {
      azul: '#1F4E78', verde: '#276749', rojo: '#C53030',
      naranja: '#F39C12', gris: '#718096'
    };
    return mapa[color] || '#1f3b57';
  }

  private _abrirPdfVisor(nombre: string, url: string, token: any): void {
    this.visorTipo = 'pdf';
    this.visorNombre = nombre || 'reporte.pdf';
    const endpoint = this._urlDeArchivo('pdf', nombre, url);
    this.http.get(endpoint, { withCredentials: true, responseType: 'blob' }).subscribe(
      (blob: Blob) => {
        if (this.visorToken !== token || this.visorTipo !== 'pdf') { return; }
        this._visorBlobUrl = window.URL.createObjectURL(blob);
        // Chrome/Edge: ajustar al ancho y ocultar miniaturas desde la propia URL.
        this.visorPdfSrc = this._visorBlobUrl + '#view=FitH&navpanes=0';
        this.visorPdfSrcSeguro = this.sanitizer.bypassSecurityTrustResourceUrl(this.visorPdfSrc);
        this.visorCargando = false;
      },
      (err: HttpErrorResponse) => {
        if (this.visorToken !== token) { return; }
        this.visorCargando = false;
        this.visorError = this.textoErrorHttp(err, 'No se pudo abrir el PDF.');
      }
    );
  }

  private _cargarExcelVisor(nombre: string, token: any, hoja: string = ''): void {
    const base = this.data.api.apiUrl + 'asistente/vista_previa_excel/'
      + encodeURIComponent(nombre || this.visorNombre || 'reporte.xlsx') + '/';
    const endpoint = hoja ? (base + '?sheet=' + encodeURIComponent(hoja)) : base;
    this.http.get(endpoint, { withCredentials: true }).subscribe(
      (r: any) => {
        if (this.visorToken !== token || this.visorTipo !== 'excel') { return; }
        this.visorExcelColumnas = Array.isArray(r && r.columnas) ? r.columnas : [];
        this.visorExcelFilas = Array.isArray(r && r.filas) ? r.filas : [];
        this.visorExcelMontos = Array.isArray(r && r.columnas_monto) ? r.columnas_monto : [];
        this.visorExcelHojas = Array.isArray(r && r.hojas) ? r.hojas : this.visorExcelHojas;
        this.visorExcelHoja = (r && r.hoja) ? String(r.hoja) : (hoja || this.visorExcelHoja);
        this.visorCargando = false;
      },
      (err: HttpErrorResponse) => {
        if (this.visorToken !== token) { return; }
        this.visorCargando = false;
        this.visorError = this.textoErrorHttp(err, 'No se pudo abrir la vista previa del Excel.');
      }
    );
  }

  private _abrirExcelVisor(nombre: string, url: string, token: any, hoja: string = ''): void {
    this.visorTipo = 'excel';
    this.visorNombre = nombre || 'reporte.xlsx';
    this.visorExcelNombreReal = this.visorNombre;
    this.visorExcelUrlReal = url || this.visorExcelUrlReal;
    this.visorExcelUrl = this._urlDeArchivo('excel', this.visorNombre, this.visorExcelUrlReal);
    this._cargarExcelVisor(this.visorNombre, token, hoja);
  }

  abrirVisorDesdeMensaje(msg: MensajeChat): void {
    if (!msg) { return; }
    if (this.visorAbierto && this.visorToken === msg) {
      this.cerrarVisor();
      return;
    }
    const titulo = msg.titulo || this._tituloDesdeTexto(msg.texto);
    this._prepararVisor(msg, titulo);
    this.visorTienePdf = !!(msg.pdfNombre || msg.pdfUrl);
    this.visorTieneExcel = !!(msg.excelNombre || msg.excelUrl);
    this.visorPdfNombre = msg.pdfNombre || '';
    this.visorPdfUrl = msg.pdfUrl || '';
    this.visorExcelNombreReal = msg.excelNombre || '';
    this.visorExcelUrlReal = msg.excelUrl || '';
    if (this.visorTienePdf) {
      this._abrirPdfVisor(this.visorPdfNombre, this.visorPdfUrl, msg);
    } else if (this.visorTieneExcel) {
      this._abrirExcelVisor(this.visorExcelNombreReal, this.visorExcelUrlReal, msg);
    } else {
      this.visorCargando = false;
      this.visorError = 'Este mensaje no tiene un archivo para mostrar.';
    }
  }

  abrirVisorDesdeReporte(r: any): void {
    if (!r) { return; }
    if (this.visorAbierto && this.visorToken === r) {
      this.cerrarVisor();
      return;
    }
    this._prepararVisor(r, r.titulo || 'Reporte');
    this.visorTienePdf = !!(r.pdf_existe && r.pdf_filename);
    this.visorTieneExcel = !!(r.excel_existe && r.excel_filename);
    this.visorPdfNombre = r.pdf_filename || '';
    this.visorPdfUrl = '';
    this.visorExcelNombreReal = r.excel_filename || '';
    this.visorExcelUrlReal = '';
    if (this.visorTienePdf) {
      this._abrirPdfVisor(this.visorPdfNombre, this.visorPdfUrl, r);
    } else if (this.visorTieneExcel) {
      this._abrirExcelVisor(this.visorExcelNombreReal, this.visorExcelUrlReal, r);
    } else {
      this.visorCargando = false;
      this.visorError = 'El archivo de este reporte ya no está disponible.';
    }
  }

  cambiarPestanaVisor(tipo: 'pdf' | 'excel'): void {
    if (this.visorTipo === tipo) { return; }
    if (tipo === 'pdf' && !this.visorTienePdf) { return; }
    if (tipo === 'excel' && !this.visorTieneExcel) { return; }
    this.visorError = '';
    if (tipo === 'pdf') {
      this.visorTipo = 'pdf';
      this.visorNombre = this.visorPdfNombre || 'reporte.pdf';
      if (!this.visorPdfSrcSeguro) {
        this.visorCargando = true;
        this._abrirPdfVisor(this.visorPdfNombre, this.visorPdfUrl, this.visorToken);
      }
      return;
    }
    // excel
    this._liberarBlob();
    this.visorTipo = 'excel';
    this.visorNombre = this.visorExcelNombreReal || 'reporte.xlsx';
    this.visorExcelUrl = this._urlDeArchivo('excel', this.visorNombre, this.visorExcelUrlReal);
    if (!this.visorExcelColumnas.length) {
      this.visorCargando = true;
      this._cargarExcelVisor(this.visorExcelNombreReal || this.visorNombre, this.visorToken, this.visorExcelHoja || '');
    }
  }

  cambiarHojaVisor(hoja: string): void {
    if (!hoja || hoja === this.visorExcelHoja) { return; }
    this.visorExcelHoja = hoja;
    this.visorExcelColumnas = [];
    this.visorExcelFilas = [];
    this.visorCargando = true;
    this.visorError = '';
    this._cargarExcelVisor(this.visorExcelNombreReal || this.visorNombre, this.visorToken, hoja);
  }

  private _tituloDesdeTexto(texto: string): string {
    const encontrado = String(texto || '').match(/Gener[ée]\s+\*\*([^*]+)\*\*/);
    return encontrado ? encontrado[1] : 'Reporte';
  }

  cerrarVisor(): void {
    this._liberarBlob();
    this.visorAbierto = false;
    this.visorToken = null;
    this.visorMensaje = null;
    this.visorTipo = 'pdf';
    this.visorTitulo = '';
    this.visorNombre = '';
    this.visorExcelColumnas = [];
    this.visorExcelFilas = [];
    this.visorExcelMontos = [];
    this.visorExcelHojas = [];
    this.visorExcelHoja = '';
    this.visorExcelUrl = '';
    this.visorCargando = false;
    this.visorError = '';
    this.visorPantallaCompleta = false;
    this.visorTienePdf = false;
    this.visorTieneExcel = false;
    this.visorPdfNombre = '';
    this.visorPdfUrl = '';
    this.visorExcelNombreReal = '';
    this.visorExcelUrlReal = '';
  }

  alternarPantallaCompleta(): void {
    this.visorPantallaCompleta = !this.visorPantallaCompleta;
  }

  descargarDesdeVisor(): void {
    if (!this.visorNombre && !this.visorExcelUrl) { return; }
    if (this.visorTipo === 'pdf' && this.visorPdfSrc) {
      const a = document.createElement('a');
      // El fragmento #view=... es solo para el visor; la descarga usa el blob limpio.
      a.href = this._visorBlobUrl || this.visorPdfSrc.split('#')[0];
      a.download = this.visorNombre || 'reporte.pdf';
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      return;
    }
    this.http.get(this.visorExcelUrl, { withCredentials: true, responseType: 'blob' }).subscribe(
      (blob: Blob) => {
        const obj = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = obj;
        a.download = this.visorNombre || 'reporte.xlsx';
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        window.URL.revokeObjectURL(obj);
      },
      (err: HttpErrorResponse) => {
        this.visorError = this.textoErrorHttp(err, 'No se pudo descargar el archivo.');
      }
    );
  }

  esCeldaMonto(idx: number): boolean {
    return this.visorExcelMontos.indexOf(idx) >= 0;
  }

  formatearCeldaVisor(valor: any, idx: number): string {
    if (valor === null || valor === undefined) { return ''; }
    if (this.esCeldaMonto(idx) && typeof valor === 'number') {
      return 'S/ ' + valor.toLocaleString('es-PE', {
        minimumFractionDigits: 2, maximumFractionDigits: 2,
      });
    }
    return String(valor);
  }

  totalVisorExcel(): number {
    let total = 0;
    for (const fila of this.visorExcelFilas) {
      for (const idx of this.visorExcelMontos) {
        const valor = fila[idx];
        if (typeof valor === 'number') { total += valor; }
      }
    }
    return total;
  }

  textoBotonVistaPrevia(msg: MensajeChat): string {
    return (this.visorAbierto && this.visorToken === msg)
      ? 'Ocultar vista previa' : 'Vista previa';
  }

  textoBotonVistaPreviaReporte(r: any): string {
    return (this.visorAbierto && this.visorToken === r)
      ? 'Ocultar vista previa' : 'Vista previa';
  }

  descargarExcelGrafico(msg: MensajeChat) {
    if (!msg.excelGraficoNombre && !msg.excelGraficoUrl) { return; }
    let url = '';
    if (msg.excelGraficoUrl) {
      url = msg.excelGraficoUrl.indexOf('http') === 0
        ? msg.excelGraficoUrl
        : (this.data.api.apiBaseUrl || '').replace(/\/$/, '') + msg.excelGraficoUrl;
    } else {
      url = this.data.api.apiUrl + 'asistente/descargar/' + msg.excelGraficoNombre + '/';
    }
    this.http.get(url, { withCredentials: true, responseType: 'blob' }).subscribe(
      (blob: Blob) => {
        const nombre = msg.excelGraficoNombre || 'reporte_grafico.xlsx';
        const objectUrl = window.URL.createObjectURL(blob);
        const link = document.createElement('a');
        link.href = objectUrl;
        link.download = nombre;
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
        window.URL.revokeObjectURL(objectUrl);
      },
      (err: HttpErrorResponse) => {
        this.pushError(this.textoErrorHttp(err, 'No se pudo descargar el Excel con gráfico.'));
        this.scrollAlFinal();
      }
    );
  }

  descargarPdfGrafico(msg: MensajeChat) {
    if (!msg.pdfGraficoNombre && !msg.pdfGraficoUrl) { return; }
    let url = '';
    if (msg.pdfGraficoUrl) {
      url = msg.pdfGraficoUrl.indexOf('http') === 0
        ? msg.pdfGraficoUrl
        : (this.data.api.apiBaseUrl || '').replace(/\/$/, '') + msg.pdfGraficoUrl;
    } else {
      url = this.data.api.apiUrl + 'asistente/descargar_pdf/' + msg.pdfGraficoNombre + '/';
    }
    this.http.get(url, { withCredentials: true, responseType: 'blob' }).subscribe(
      (blob: Blob) => {
        const nombre = msg.pdfGraficoNombre || 'reporte_grafico.pdf';
        const objectUrl = window.URL.createObjectURL(blob);
        const link = document.createElement('a');
        link.href = objectUrl;
        link.download = nombre;
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
        window.URL.revokeObjectURL(objectUrl);
      },
      (err: HttpErrorResponse) => {
        this.pushError(this.textoErrorHttp(err, 'No se pudo descargar el PDF con gráfico.'));
        this.scrollAlFinal();
      }
    );
  }

  formatCelda(col: string, val: any): string {
    const colL = col.toLowerCase();

    // Columnas delta con signo — None/undefined → "—"
    if (colL === 'diferencia_mes' || colL === 'variacion_pct') {
      if (val === null || val === undefined) { return '—'; }
      if (typeof val !== 'number') { return String(val); }
      const sign = val >= 0 ? '▲' : '▼';
      if (colL === 'diferencia_mes') {
        return sign + ' S/ ' + Math.abs(val).toLocaleString('en-US',
               { minimumFractionDigits: 2, maximumFractionDigits: 2 });
      }
      return sign + ' ' + Math.abs(val).toFixed(1) + ' %';
    }

    if (val === null || val === undefined) { return ''; }

    const MONEY_COLS = ['total_vendido', 'total_facturas', 'total_boletas', 'igv',
                        'ganancia_neta', 'monto_total', 'subtotal', 'total', 'diferencia_mes',
                        'valor_inventario', 'costo', 'precio_venta'];
    const COUNT_KEYS = ['num_', 'facturas', 'boletas', 'comprobantes', 'cantidad',
                        'total_productos', 'con_stock', 'sin_stock', 'criticos', 'en_alerta'];
    const TEXT_KEYS  = ['ruc', 'dni', 'codigo', 'serie', 'numero',
                        'telefono', 'anio', 'mes'];
    const DATE_COLS  = ['fecha', 'fecha_emision', 'fecha_registro', 'fecha_creacion',
                        'fecha_venta', 'fecha_compra', 'fecha_pago',
                        'ultima_compra', 'fecha_ingreso', 'fecha_vencimiento'];
    const ESTADO_MAP: { [k: string]: string } = {
      'EMI': 'Emitido', 'CAN': 'Cancelado', 'CJE': 'Canje',    'ANU': 'Anulado',
      'FAC': 'Factura', 'BOL': 'Boleta',    'NCR': 'Nota de crédito',
    };

    if (TEXT_KEYS.some(k => colL.includes(k))) { return String(val); }

    if (['estado', 'tipo_documento', 'tipo_comprobante', 'tipo', 'documento'].includes(colL)) {
      const s = String(val).trim().toUpperCase();
      return ESTADO_MAP[s] !== undefined ? ESTADO_MAP[s] : String(val);
    }

    if (typeof val === 'string') {
      const m = val.match(/^(\d{4})-(\d{2})-(\d{2})/);
      if (m && (DATE_COLS.includes(colL) || colL.includes('fecha') || colL.includes('compra'))) {
        return `${m[3]}/${m[2]}/${m[1]}`;
      }
      return String(val);
    }

    if (typeof val !== 'number') { return String(val); }

    if (colL.startsWith('porcentaje_') || colL === 'porcentaje') {
      return `${val.toFixed(1)} %`;
    }
    if (colL.startsWith('variacion_')) {   // variacion_* genérico (diferencia_mes/variacion_pct ya capturados)
      const sign = val >= 0 ? '▲' : '▼';
      return `${sign} ${Math.abs(val).toFixed(1)} %`;
    }
    if (MONEY_COLS.includes(colL)) {
      return 'S/ ' + val.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    }
    if (COUNT_KEYS.some(k => colL.includes(k))) {
      return val === Math.floor(val) ? String(Math.floor(val)) : val.toFixed(2);
    }
    if (val === Math.floor(val)) { return String(Math.floor(val)); }
    return val.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }

  private readonly HEADER_MAP: { [k: string]: string } = {
    'linea':            'Línea',
    'codigo':           'Código',
    'telefono':         'Teléfono',
    'direccion':        'Dirección',
    'posicion':         '#',
    'ruc':              'RUC / DNI',
    'num_compras':      'N° Compras',
    'num_facturas':     'N° Facturas',
    'num_boletas':      'N° Boletas',
    'num_comprobantes': 'N° Comprobantes',
    'monto_total':      'Monto Total',
    'ultima_compra':    'Última Compra',
    'facturas':         'Facturas',
    'boletas':          'Boletas',
    'comprobantes':     'Comprobantes',
    'total_facturas':   'Total Facturas',
    'total_boletas':    'Total Boletas',
    'total_vendido':    'Total Vendido',
    'igv':              'IGV',
    'ganancia_neta':    'Venta neta (sin IGV)',
    'diferencia_mes':   'Diferencia vs Mes Ant.',
    'variacion_pct':    'Variación %',
    'dia':              'Día',
    'periodo':          'Período',
    'tipo_documento':   'Tipo',
    'documento':        'Tipo',
    'vence':            'Vence',
    'porcentaje_total': '% del Total',
    'stock_minimo':     'Stock Mín.',
    'valor_inventario': 'Valor Inventario',
    'precio_venta':     'Precio Venta',
    'nivel_stock':      'Nivel Stock',
    'total_productos':  'Total Productos',
    'con_stock':        'Con Stock',
    'sin_stock':        'Sin Stock',
    'criticos':         'Críticos',
    'en_alerta':        'En Alerta',
  };

  formatHeader(col: string): string {
    const k = col.toLowerCase();
    return this.HEADER_MAP[k] !== undefined
      ? this.HEADER_MAP[k]
      : col.replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase());
  }

  colClass(col: string): string {
    const c = col.toLowerCase();
    if (c === 'posicion' || c === '#') { return 'col-pos'; }
    const MONEY_COLS = ['total_vendido', 'total_facturas', 'total_boletas', 'igv',
                        'ganancia_neta', 'monto_total', 'subtotal', 'total', 'diferencia_mes',
                        'valor_inventario', 'costo', 'precio_venta'];
    const COUNT_KEYS = ['num_', 'facturas', 'boletas', 'comprobantes', 'cantidad',
                        'total_productos', 'con_stock', 'sin_stock', 'criticos', 'en_alerta',
                        'variacion_pct', 'porcentaje'];
    if (MONEY_COLS.includes(c) || c.startsWith('variacion_') || c.startsWith('porcentaje')) {
      return 'col-right';
    }
    if (COUNT_KEYS.some(k => c.includes(k))) { return 'col-right'; }
    const NOWRAP_KEYS = ['serie_numero', 'numero_comprobante', 'ruc', 'dni', 'vence', 'ultima_compra'];
    if (NOWRAP_KEYS.some(k => c.includes(k)) || c.startsWith('fecha')) { return 'col-nowrap'; }
    return '';
  }

  hasTotales(msg: MensajeChat): boolean {
    return msg.totalFilas > 1 && msg.totales && typeof msg.totales === 'object' && Object.keys(msg.totales).length > 0;
  }

  hasTotalesVista(msg: MensajeChat): boolean {
    const vp = msg.vistaPreviaDatos;
    if (!vp || !vp.totales) { return false; }
    return typeof vp.totales === 'object' && Object.keys(vp.totales).length > 0;
  }

  enviarFeedback(msg: MensajeChat, rating: number) {
    if (!msg.logId || msg.rating === rating) {
      return;
    }
    this.http.post<any>(
      this.data.api.apiUrl + 'asistente/feedback/',
      { log_id: msg.logId, rating: rating, comentario: '' },
      { withCredentials: true }
    ).subscribe(
      (r) => {
        if (r && r.success) {
          msg.rating = rating;
        }
      },
      () => { }
    );
  }

  toggleTabla(msg: MensajeChat) {
    msg.tablaVisible = !msg.tablaVisible;
  }

  generarReporte(msg: MensajeChat) {
    this.iniciarEleccionTipo(msg);
  }

  rechazarSugerencia(msg: MensajeChat) {
    msg.ofrecerReporte = false;
    msg.esperandoTipoDiseno = false;
    msg.puedeGenerarReporte = false;
    msg.sugerencia = '';
    this.enviarRespuesta('cancelar');
  }

  usarMismoDiseno(msg: MensajeChat) {
    msg.plantillaDisponible = null;
    msg.ofrecerReporte = false;
    msg.esperandoTipoDiseno = false;
    msg.puedeGenerarReporte = false;
    msg.sugerencia = '';
    this.enviarRespuesta('el mismo', this.buildColumnaConfig(msg));
  }

  crearNuevoDiseno(msg: MensajeChat) {
    msg.plantillaDisponible = null;
    msg.ofrecerReporte = false;
    msg.esperandoTipoDiseno = false;
    msg.puedeGenerarReporte = false;
    msg.sugerencia = '';
    this.enviarRespuesta('nuevo', this.buildColumnaConfig(msg));
  }

  eliminarPlantilla(id: number, lista: any[], i: number) {
    this.http.delete<any>(
      this.data.api.apiUrl + 'asistente/plantillas/' + id + '/',
      { withCredentials: true }
    ).subscribe(
      () => { lista.splice(i, 1); },
      () => {}
    );
  }

  enviarRespuesta(texto: string, colsConfig: { key: string; etiqueta: string }[] = null, disenoConfig: any = null, guardarPlantilla: boolean = true, accion: string = null) {
    if (this.consultando) { return; }
    const msgUser = new MensajeChat();
    msgUser.tipo = 'user';
    msgUser.texto = texto;
    this._registrarMensaje(msgUser);
    this.scrollAlFinal();

    this.consultando = true;
    const payload: any = { pregunta: texto };
    if (colsConfig && colsConfig.length > 0) { payload.columnas_config = colsConfig; }
    if (disenoConfig) { payload.diseno_config = disenoConfig; }
    if (!guardarPlantilla) { payload.guardar_plantilla = false; }
    if (accion) { payload.accion = accion; }
    this.http.post<any>(
      this.data.api.apiUrl + 'asistente/consultar/',
      payload,
      { withCredentials: true }
    ).subscribe(
      (r) => {
        this.consultando = false;
        const _nm = this.mapearRespuesta(r, texto);
        if (!_nm.preguntaOriginal) { _nm.preguntaOriginal = texto; }
        // Si el usuario está editando, la respuesta por chat actualiza la misma
        // tarjeta: hay que sincronizar también su canvas, no solo el mensaje nuevo.
        const _editorActivo = this.mensajes.find(
          m => m.desdeReporteConv && m.wizardPaso === 30 && m.tipoRespuesta === 'vista_previa'
        );
        if (_editorActivo && _nm.tipoRespuesta === 'vista_previa') {
          _editorActivo.vistaPreviaDatos = _nm.vistaPreviaDatos;
          _editorActivo.colInfos = _nm.colInfos;
          _editorActivo.vistaPreviaTipoGrafico = _nm.vistaPreviaTipoGrafico;
          _editorActivo.vistaPreviaGraficoOpciones = _nm.vistaPreviaGraficoOpciones;
          _editorActivo.wizardTipoGrafico = _nm.vistaPreviaTipoGrafico || 'ninguno';
          if (_nm.periodoInicio) { _editorActivo.periodoInicio = _nm.periodoInicio; }
          if (_nm.periodoFin) { _editorActivo.periodoFin = _nm.periodoFin; }
          if (_nm.periodoTipo) { _editorActivo.periodoTipo = _nm.periodoTipo; }
          this._sincronizarGraficoDesdeVistaPrevia(
            _editorActivo, _editorActivo.wizardTipoGrafico
          );
        }
        if (_nm.tipoRespuesta === 'vista_previa') {
          this.mensajes.forEach(m => { if (m.tipoRespuesta === 'vista_previa') { m.vistaPreviaAnterior = true; } });
        }
        this._registrarMensaje(_nm);
        this.scrollAlFinal();
        if (_nm.colsRenombradas && _nm.colsRenombradas.length > 0) {
          setTimeout(() => { _nm.colsRenombradas = []; }, 2000);
        }
      },
      (err: HttpErrorResponse) => {
        this.consultando = false;
        const errMsg = this.mapearError(err);
        errMsg.preguntaOriginal = texto;
        this._registrarMensaje(errMsg);
        this.scrollAlFinal();
      }
    );
  }

  private cargarEstado() {
    this.http.get<any>(
      this.data.api.apiUrl + 'asistente/estado/',
      { withCredentials: true }
    ).subscribe(
      (r) => {
        if (r && r.success) {
          this.estadoOk = r.is_configured === true;
          if (this.estadoOk) {
            this.estadoTexto = 'Listo';
          } else {
            this.estadoTexto = 'IA no configurada';
          }
        } else {
          this.estadoOk = false;
          this.estadoTexto = 'Sin conexión';
        }
      },
      () => {
        this.estadoOk = false;
        this.estadoTexto = 'Sin conexión';
      }
    );
  }

  cargarAlertas() {
    this.http.get<any>(
      this.data.api.apiUrl + 'asistente/alertas/',
      { withCredentials: true }
    ).subscribe(
      (r) => {
        if (r && r.success && Array.isArray(r.alertas)) {
          this.alertas = r.alertas;
        }
      },
      () => { }
    );
  }

  iniciarDictado() {
    const SpeechRecognition = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SpeechRecognition) {
      alert('Tu navegador no soporta el dictado por voz.');
      return;
    }

    if (this.estaEscuchando) {
      this.estaEscuchando = false;
      if (this.recognition) { this.recognition.stop(); }
      return;
    }

    this.pregunta = '';
    const recognition = new SpeechRecognition();
    this.recognition = recognition;
    recognition.lang = 'es-PE';
    recognition.interimResults = true;
    recognition.maxAlternatives = 1;
    this.estaEscuchando = true;

    recognition.onresult = (event: any) => {
      let texto = '';
      for (let i = 0; i < event.results.length; i++) {
        texto += event.results[i][0].transcript;
      }
      this.pregunta = texto;
    };

    recognition.onerror = () => {
      this.estaEscuchando = false;
      this.recognition = null;
    };
    recognition.onend = () => {
      this.estaEscuchando = false;
      this.recognition = null;
    };

    recognition.start();
  }

  reejecutarPregunta(pregunta: string) {
    if (!pregunta || this.consultando) { return; }
    this.pregunta = pregunta;
    this.consultar();
  }

  toggleDropdown(msg: MensajeChat, event: MouseEvent) {
    event.stopPropagation();
    const nuevoEstado = !msg.mostrarDropdown;
    this.mensajes.forEach(m => m.mostrarDropdown = false);
    msg.mostrarDropdown = nuevoEstado;
  }

  @HostListener('document:click')
  cerrarDropdowns() {
    this.mensajes.forEach(m => {
      m.mostrarDropdown = false; m.mostrarMenuColumnas = false;
      m.colEditando = null; m.colFiltro = '';
    });
    this.mostrarMenuMas = false;
  }

  @HostListener('document:keydown.escape')
  cerrarMenuColumnasPorEsc() {
    this.mensajes.forEach(m => {
      m.mostrarMenuColumnas = false;
      m.colEditando = null;
      m.colFiltro = '';
    });
  }

  vaciarHistorial() {
    this.mostrarConfirmacionVaciar = true;
  }

  cerrarConfirmacionVaciar() {
    this.mostrarConfirmacionVaciar = false;
  }

  ejecutarVaciarHistorial() {
    this.mostrarConfirmacionVaciar = false;
    this.http.delete<any>(
      this.data.api.apiUrl + 'asistente/historial/vaciar/',
      { withCredentials: true }
    ).subscribe(
      () => {
        this.mensajes = this.mensajes.filter(m => m.tipo !== 'separator');
        this.historialCount = 0;
        this.mostrandoHistorial = false;
      },
      (err: HttpErrorResponse) => {
        this.pushError(this.textoErrorHttp(err, 'No se pudo vaciar el historial.'));
        this.scrollAlFinal();
      }
    );
  }

  toggleHistorial() {
    if (this.mostrandoHistorial) {
      this.mensajes = this.mensajes.slice(this.historialCount);
      this.historialCount = 0;
      this.mostrandoHistorial = false;
    } else {
      this.cargarHistorial();
      this.mostrandoHistorial = true;
    }
  }

  cargarHistorial() {
    if (this.consultando) { return; }
    this.http.get<any>(
      this.data.api.apiUrl + 'asistente/historial/',
      { withCredentials: true }
    ).subscribe(
      (r) => {
        if (!r || !r.success || !r.historial) {
          return;
        }
        const historialMsgs: MensajeChat[] = [];
        const items = r.historial.slice().reverse();
        for (let i = 0; i < items.length; i++) {
          const item = items[i];
          const userMsg = new MensajeChat();
          userMsg.tipo = 'user';
          userMsg.texto = item.pregunta || '';
          historialMsgs.push(userMsg);

          const botMsg = new MensajeChat();
          botMsg.logId = item.id || 0;
          botMsg.totalFilas = item.filas_devueltas || 0;
          botMsg.tiempoMs = item.tiempo_ejecucion_ms || 0;
          botMsg.preguntaOriginal = item.pregunta || '';
          if (item.estado === 'OK') {
            botMsg.tipo = 'assistant';
            botMsg.excelNombre        = item.excel_filename         || '';
            botMsg.pdfNombre          = item.pdf_filename           || '';
            botMsg.excelGraficoNombre = item.excel_grafico_filename || '';
            botMsg.pdfGraficoNombre   = item.pdf_grafico_filename   || '';
            botMsg.tieneGrafico       = !!(item.excel_grafico_filename || item.pdf_grafico_filename);
            botMsg.texto = 'Consulta anterior (' + botMsg.totalFilas + ' filas).';
          } else {
            botMsg.tipo = 'error';
            botMsg.texto = 'Consulta anterior sin resultado.';
          }
          historialMsgs.push(botMsg);
        }
        const separador = new MensajeChat();
        separador.tipo = 'separator';
        separador.texto = '— Sesión actual —';
        historialMsgs.push(separador);
        historialMsgs.forEach(m => this._prepararMensaje(m));
        this.historialCount = historialMsgs.length;
        this.mensajes = [...historialMsgs, ...this.mensajes];
        this.scrollAlFinal();
      },
      () => { }
    );
  }

  private mapearRespuesta(r: any, pregunta: string): MensajeChat {
    const msg = new MensajeChat();
    if (!r || r.success === false) {
      msg.tipo = 'error';
      msg.texto = (r && r.error) ? r.error : 'No pude completar la consulta.';
      msg.titulo = (r && r.titulo) || 'No pude completar la consulta';
      msg.textoEstructurado = (r && r.texto) || msg.texto;
      msg.preguntaFinal = (r && r.pregunta) || '¿Lo intentamos de nuevo?';
      return msg;
    }
    msg.tipo = 'assistant';
    msg.tipoRespuesta = r.tipo_respuesta || 'consulta';
    msg.logId = r.log_id ? r.log_id : 0;
    msg.texto = r.respuesta || (r.explicacion ? r.explicacion : 'Consulta procesada.');
    // Formato estándar: la interfaz pinta estos campos con interpolación segura.
    msg.titulo = r.titulo || '';
    msg.textoEstructurado = r.texto || '';
    msg.lista = Array.isArray(r.lista) ? r.lista.map((x: any) => String(x)) : [];
    msg.conclusion = r.conclusion || '';
    msg.preguntaFinal = r.pregunta || '';
    msg.ejemplos = Array.isArray(r.ejemplos) ? r.ejemplos.map((x: any) => String(x)) : [];
    // Menús de opciones (tema del gráfico, temas vagos, "no entendí", periodo).
    if (r.tabla_opciones && Array.isArray(r.tabla_opciones.columnas)
        && Array.isArray(r.tabla_opciones.filas)) {
      msg.tablaOpciones = r.tabla_opciones;
    }
    msg.graficoSolicitado = r.grafico_solicitado === true
      || r.mostrar === 'grafico' || r.mostrar === 'tabla_grafico';
    msg.comparacionSolicitada = r.comparacion_solicitada === true;

    // Elección de tipo de reporte (usuario escribió "quiero generar un reporte")
    if (msg.tipoRespuesta === 'eleccion_tipo') {
      msg.modoEleccionTipo = true;
      msg.plantillaDisponible = r.plantilla_disponible || null;
      const cols: string[] = Array.isArray(r.columnas) ? r.columnas : [];
      const filas: any[][] = Array.isArray(r.filas) ? r.filas : [];
      msg.columnas = cols;
      msg.filas = filas;
      msg.wizardSourceLogId = r.log_id || 0;
      this._initColInfos(msg, Array.isArray(r.columnas_opcionales) ? r.columnas_opcionales : []);
      msg.wizardSourceColumnas = (msg.colInfos || []).map(c => c.key);
      msg.wizardSourceOpcionalesKeys = (msg.colInfos || []).filter(c => c.esOpcional).map(c => c.key);
      msg.wizardSourceFilas = filas;
      const lastData = [...this.mensajes].reverse().find(
        m => m.tipo === 'assistant' && m.logId > 0 && !!m.preguntaOriginal
      );
      if (lastData) {
        msg.preguntaOriginal = lastData.preguntaOriginal;
        msg.sucursal = lastData.sucursal || '';
        // La comparación necesita la serie completa de la consulta anterior.
        msg.graficoDatos = lastData.graficoDatos;
        msg.periodoTipo = lastData.periodoTipo;
        msg.periodoInicio = lastData.periodoInicio;
        msg.periodoFin = lastData.periodoFin;
      }
      return msg;
    }

    // Comparación libre de dos períodos arbitrarios
    if (msg.tipoRespuesta === 'comparacion_libre') {
      msg.ordenMostrar            = (r as any).orden_mostrar || '';
      msg.tarjetas                = Array.isArray(r.tarjetas) ? r.tarjetas : [];
      if (r.tabla_libre === true || r.mostrar === 'tabla_grafico') {
        msg.tablaLibreVisible = true;
      }
      msg.comparacionLibre        = true;
      (msg as any).soloDias       = (r as any).solo_dias === true;
      msg.comparacionLibreInicio  = r.inicio_a  || null;
      msg.comparacionLibreFin     = r.fin_a     || null;
      msg.comparacionLibreInicioB = r.inicio_b  || null;
      msg.comparacionLibreFinB    = r.fin_b     || null;
      msg.comparacionLibreFinBComparado = r.fin_b_comparado || null;
      msg.comparacionLibreGranularidad = r.granularidad || 'mes';
      msg.comparacionLibreLabelA  = r.label_a   || 'Período A';
      msg.comparacionLibreLabelB  = r.label_b   || 'Período B';
      // «Aquí tienes el gráfico y la tabla…» es texto final: compararLibre()
      // no debe sobrescribirlo con el resumen de datos que trae la 2.ª petición.
      (msg as any).textoDefinitivo = (r as any).texto_definitivo === true;
      // Asegurar que la pregunta final del backend se muestre (el texto corto no la incluye).
      if (msg.preguntaFinal && msg.textoEstructurado
          && !msg.textoEstructurado.includes(msg.preguntaFinal.slice(0, 25))) {
        msg.textoEstructurado = (msg.textoEstructurado.trim() + ' ' + msg.preguntaFinal).trim();
        msg.preguntaFinal = '';
      }
      // Minimal graficoDatos so the chart canvas is rendered
      const _tipoMapCL: {[k: string]: string} = {barras: 'bar', lineas: 'line', apiladas: 'bar', barras_h: 'horizontalBar'};
      const _tipoChartCL = _tipoMapCL[r.grafico_tipo] || 'bar';
      msg.graficoDatos = { labels: [], valores: [], tipo: _tipoChartCL, titulo: '' };
      msg.graficVisible = true;
      setTimeout(() => this.compararLibre(msg), 150);
      return msg;
    }

    // Vista previa (aceptar_reporte / editar_tabla)
    if (msg.tipoRespuesta === 'vista_previa' && r.vista_previa) {
      msg.vistaPreviaDatos = r.vista_previa;
      msg.totalFilas = r.vista_previa.total_filas || 0;
      msg.colsRenombradas = Array.isArray(r.cols_renombradas) ? r.cols_renombradas : [];
      msg.columnas = Array.isArray(r.vista_previa.columnas_visibles) ? r.vista_previa.columnas_visibles : [];
      const resGrp = this._resumenGrupado(r.vista_previa, msg.columnas);
      if (resGrp) { msg.vistaPreviaDatos.resumen = resGrp; }
      msg.filas = [];
      msg.puedeGenerarReporte = false;
      msg.sugerencia = '';
      msg.desdeWizard = !!r.desde_wizard;
      this._initColInfos(msg, Array.isArray(r.columnas_opcionales) ? r.columnas_opcionales : []);
      if (msg.desdeWizard) {
        const colsSel: string[] = Array.isArray(r.vista_previa.columnas_seleccionadas)
          ? r.vista_previa.columnas_seleccionadas : [];
        if (colsSel.length > 0) {
          const selSet = new Set(colsSel);
          msg.colInfos.forEach(c => { if (!selSet.has(c.key)) { c.visible = false; } });
        }
      }
      if (r.vista_previa.encabezados) {
        msg.colInfos.forEach(c => {
          const enc = r.vista_previa.encabezados[c.key];
          if (enc) { c.etiqueta = enc; c.originalEtiqueta = enc; }
        });
      }
      // Punto 5/6: tipo_grafico y opciones dropdown VP
      const tgRaw: string = (r.vista_previa.tipo_grafico || 'ninguno');
      msg.vistaPreviaTipoGrafico = tgRaw;
      const vpCols: string[] = Array.isArray(r.vista_previa.columnas_seleccionadas)
        ? r.vista_previa.columnas_seleccionadas
        : (Array.isArray(r.vista_previa.columnas) ? r.vista_previa.columnas : []);
      // El backend puede entregar la serie completa en serie_grafico; si no,
      // se busca un mensaje anterior con la serie sin acortar.
      const hayFuente = !!r.vista_previa.serie_grafico || this.mensajes.some(m =>
        m.tipo === 'assistant' && m.logId && m.logId === msg.logId &&
        m.filas && m.filas.length > 1 && m.graficoDatos && m.periodoTipo
      );
      msg.vistaPreviaGraficoOpciones = this._opcionesGrafico(hayFuente);
      msg.desdeReporteConv = !!r.reporte_conv_vp;
      msg.esComparacionVP = !!r.vista_previa.comparacion;
      msg.modoEditor = false;
      // La tarjeta vieja de solo lectura fue eliminada: promover a wizardPaso 30
      // para que la vista previa siga siendo visible y descargable.
      if (msg.desdeReporteConv && msg.wizardPaso !== 30) {
        msg.wizardPaso = 30;
        msg.wizardTituloSugerido = (msg.vistaPreviaDatos && msg.vistaPreviaDatos.titulo) || '';
        msg.wizardTituloCustom = msg.wizardTituloCustom || msg.wizardTituloSugerido;
        msg.wizardTipoGrafico = msg.vistaPreviaTipoGrafico || 'ninguno';
        msg.wizardGraficoDisponible = (msg.vistaPreviaGraficoOpciones || []).length > 0;
      }
      // La tabla de la tarjeta se muestra por defecto; el botón Ocultar/Mostrar
      // añadido abajo controla esta misma bandera.
      msg.tablaVisible = true;
      // Extract period data for comparacion chart support
      if (r.vista_previa.periodo_inicio) { msg.periodoInicio = r.vista_previa.periodo_inicio; }
      if (r.vista_previa.periodo_fin)    { msg.periodoFin    = r.vista_previa.periodo_fin; }
      if (r.vista_previa.periodo_tipo)   { msg.periodoTipo   = r.vista_previa.periodo_tipo; }
      // El gráfico se construye al final: la comparación necesita el periodo ya asignado.
      this._sincronizarGraficoDesdeVistaPrevia(msg, tgRaw);
      return msg;
    }

    // Lista de plantillas guardadas
    if (msg.tipoRespuesta === 'lista_plantillas') {
      msg.listadoPlantillas = r.lista_plantillas || [];
      return msg;
    }

    // Respuesta conversacional: solo texto, sin tabla ni reporte
    if (msg.tipoRespuesta === 'conversacion') {
      msg.columnas = [];
      msg.filas = [];
      msg.totalFilas = 0;
      msg.puedeGenerarReporte = false;
      msg.sugerencia = '';
      msg.resumenEjecutivo = '';
      msg.totales = {};
      return msg;
    }

    // Verificación de archivo
    if (msg.tipoRespuesta === 'verificacion') {
      msg.verificacionDatos  = r.verificacion        || null;
      msg.tablaVerificacion  = r.tabla_verificacion  || null;
      msg.sqlUsado           = r.sql_usado            || '';
      msg.archivoNombre      = r.nombre_archivo       || '';
      msg.columnas           = r.columnas             || [];
      msg.filas              = r.filas                || [];
      msg.totalFilas         = r.total_filas          || 0;
      msg.logId              = r.log_verificacion_id  || 0;
      msg.puedeGenerarReporte = r.puede_generar_reporte === true;
      return msg;
    }

    // Reporte generado (confirmar_generar)
    if (msg.tipoRespuesta === 'reporte_generado') {
      msg.excelUrl           = r.excel_url            || '';
      msg.excelNombre        = r.excel_nombre         || '';
      msg.pdfUrl             = r.pdf_url              || '';
      msg.pdfNombre          = r.pdf_nombre           || '';
      msg.excelGraficoUrl    = r.excel_grafico_url    || '';
      msg.excelGraficoNombre = r.excel_grafico_nombre || '';
      msg.pdfGraficoUrl      = r.pdf_grafico_url      || '';
      msg.pdfGraficoNombre   = r.pdf_grafico_nombre   || '';
      msg.tieneGrafico       = r.tiene_grafico === true;
      msg.reporteGenerado    = true;
      msg.colorReporte       = r.color             || '';
      msg.columnas = [];
      msg.filas = [];
      if (this.wizardPendingTitulo) {
        msg.texto = 'Listo, tu reporte \u00ab' + this.wizardPendingTitulo + '\u00bb está listo para descargar.';
        this.wizardPendingTitulo = '';
      }
      if (r.solicitar_guardar_plantilla && msg.texto.toLowerCase().indexOf('plantilla') < 0) {
        msg.texto += ' ¿Quieres guardarlo como plantilla?';
      }
      if (r.solicitar_guardar_plantilla && r.plantilla_data) {
        msg.ofrecerGuardarPlantilla = true;
        msg.plantillaDataParaGuardar = r.plantilla_data;
        msg.plantillaGuardada = null;
      }
      // Abrir el panel en cuanto termina la generación ( también tras editar
      // título/color, que vuelve por este mismo mapper ).
      if (msg.pdfNombre || msg.pdfUrl || msg.excelNombre || msg.excelUrl) {
        this.abrirVisorDesdeMensaje(msg);
      }
      return msg;
    }

    // cancelado o consulta normal
    msg.columnas = r.columnas ? r.columnas : [];
    msg.filas = r.filas ? r.filas : [];
    msg.totalFilas = typeof r.total_filas === 'number' ? r.total_filas : msg.filas.length;
    if (!r.respuesta && msg.totalFilas === 0) {
      msg.texto = msg.texto + ' No se encontraron filas para: "' + pregunta + '".';
    }
    msg.excelUrl           = r.excel_url            || '';
    msg.excelNombre        = r.excel_nombre         || '';
    msg.pdfUrl             = r.pdf_url              || '';
    msg.pdfNombre          = r.pdf_nombre           || '';
    msg.tiempoMs           = r.tiempo_ms            || 0;
    msg.maxRowsAlcanzado   = r.max_rows_alcanzado === true;
    msg.sucursal           = r.sucursal             || '';
    msg.resumenEjecutivo   = r.resumen_ejecutivo    || '';
    msg.excelGraficoUrl    = r.excel_grafico_url    || '';
    msg.excelGraficoNombre = r.excel_grafico_nombre || '';
    msg.pdfGraficoUrl      = r.pdf_grafico_url      || '';
    msg.pdfGraficoNombre   = r.pdf_grafico_nombre   || '';
    msg.tieneGrafico       = r.tiene_grafico === true;
    msg.sugerencia          = r.sugerencia            || '';
    msg.puedeGenerarReporte = r.puede_generar_reporte === true;
    msg.mostrarTabla        = r.mostrar_tabla === true;
    msg.mostrar             = r.mostrar || 'texto';
    msg.ordenMostrar        = (r as any).orden_mostrar || '';
    msg.tablaVisible        = r.mostrar === 'tabla';
    msg.esperandoTipoDiseno = false;
    msg.ofrecerReporte      = false;
    msg.plantillaDisponible = r.plantilla_disponible  || null;
    msg.totales = (r.totales && typeof r.totales === 'object') ? r.totales : {};
    this._initColInfos(msg, Array.isArray(r.columnas_opcionales) ? r.columnas_opcionales : []);
    msg.preguntasRelacionadas = Array.isArray(r.preguntas_relacionadas) ? r.preguntas_relacionadas : [];
    msg.listaRanking = (r.lista_ranking && r.lista_ranking.filas && r.lista_ranking.filas.length)
      ? r.lista_ranking : null;
    msg.tarjetas = Array.isArray(r.tarjetas) ? r.tarjetas : [];
    // Los clientes nuevos piden barras horizontales del total comprado en el
    // periodo, con el nombre del cliente como etiqueta (no la fecha de la
    // primera compra, que es otra columna de la tabla).
    const _esClienteNuevo = r.categoria === 'clientes_nuevos'
      || msg.columnas.indexOf('total_comprado_periodo') !== -1;
    // El backend fija etiqueta/valor cuando prepara la serie (nombres o fechas).
    // Si no los envía, se mantiene el caso histórico de clientes nuevos.
    const _etiqGrafico = (r as any).grafico_etiqueta || '';
    const _valorGrafico = (r as any).grafico_valor || '';
    const _optsGrafico = _etiqGrafico && _valorGrafico
      ? {
          etiqueta: _etiqGrafico,
          valor: _valorGrafico,
          horizontal: r.grafico_tipo === 'barras_h'
        }
      : (r.grafico_tipo === 'barras_h' && _esClienteNuevo)
        ? { etiqueta: 'cliente', valor: 'total_comprado_periodo', horizontal: true }
        : undefined;
    // Cuando el backend envía gráfico + tabla en un mismo mensaje, la tabla usa
    // `columnas/filas` y la serie del gráfico viene aparte.
    const _colsGrafico = Array.isArray((r as any).grafico_columnas) && (r as any).grafico_columnas.length
      ? (r as any).grafico_columnas : msg.columnas;
    const _filasGrafico = Array.isArray((r as any).grafico_filas) && (r as any).grafico_filas.length
      ? (r as any).grafico_filas : msg.filas;
    msg.graficoDatos   = this._buildGraficoDatos(_colsGrafico, _filasGrafico, _optsGrafico);
    if (msg.graficoDatos && r.grafico_tipo) {
      const _gmap: {[k: string]: string} = {
        barras: 'bar', barras_h: 'horizontalBar', apiladas: 'bar',
        lineas: 'line', lineal: 'line'
      };
      const _gt = _gmap[r.grafico_tipo as string];
      if (_gt) { msg.graficoDatos.tipo = _gt; }
    }
    // Avisar solo cuando el usuario pidió un gráfico: una respuesta de texto
    // (p. ej. stock bajo) no debe mostrar "No hay datos para graficar".
    msg.graficSinDatos = msg.tieneGrafico && msg.graficoDatos === null
      && (r.mostrar === 'grafico' || r.mostrar === 'tabla_grafico');
    if ((r.mostrar === 'grafico' || r.mostrar === 'tabla_grafico') && msg.graficoDatos) {
      msg.graficVisible = true;
      this._scheduleChart(msg);
    }
    if (r.mostrar === 'tabla_grafico') {
      msg.tablaVisible = true;
      msg.mostrarTabla = true;
    }
    if (msg.graficoDatos) {
      const _per = this._detectarPeriodo(msg.graficoDatos);
      msg.periodoTipo   = _per ? _per.tipo   : null;
      msg.periodoInicio = _per ? _per.inicio : null;
      msg.periodoFin    = _per ? _per.fin    : null;
    }
    this._prepararMensaje(msg);
    return msg;
  }

  private mapearError(err: HttpErrorResponse): MensajeChat {
    const msg = new MensajeChat();
    msg.tipo = 'error';
    msg.texto = this.textoErrorHttp(err, 'No pude completar la consulta. Intenta de nuevo.');
    this._prepararMensaje(msg);
    return msg;
  }

  private textoErrorHttp(err: HttpErrorResponse, fallback: string): string {
    if (err && err.error && err.error.error) {
      return err.error.error;
    }
    if (err && (err.status === 401 || err.status === 403)) {
      return 'No tienes sesión válida para el Asistente. Cierra sesión, vuelve a ingresar e intenta de nuevo.';
    }
    if (err && err.status === 0) {
      return 'No hay conexión con el servidor. Verifica que el backend esté en ejecución.';
    }
    return fallback;
  }

  private pushError(texto: string) {
    const msg = new MensajeChat();
    msg.tipo = 'error';
    msg.texto = texto;
    this._registrarMensaje(msg);
  }

  // ── Selector de columnas ───────────────────────────────────────────────────

  private _initColInfos(msg: MensajeChat, opcionales: string[]): void {
    const optSet = new Set<string>(opcionales);
    const baseInfos = (msg.columnas || []).map(key => ({
      key,
      etiqueta: this.formatHeader(key),
      originalEtiqueta: this.formatHeader(key),
      visible: !optSet.has(key),
      esOpcional: optSet.has(key),
    }));
    // Append optional-only cols not already in msg.columnas (e.g. vista_previa path
    // where msg.columnas = columnas_visibles from diseno, without enrichment cols).
    const baseKeys = new Set<string>((msg.columnas || []).map(k => k));
    const extraOpcionales = opcionales
      .filter(key => !baseKeys.has(key))
      .map(key => ({
        key,
        etiqueta: this.formatHeader(key),
        originalEtiqueta: this.formatHeader(key),
        visible: false,
        esOpcional: true,
      }));
    msg.colInfos = [...baseInfos, ...extraOpcionales];
  }

  colsVisibles(msg: MensajeChat): string[] {
    if (!msg.colInfos || msg.colInfos.length === 0) {
      if (msg.columnas && msg.columnas.length > 0) { return msg.columnas; }
      if (msg.vistaPreviaDatos && Array.isArray(msg.vistaPreviaDatos.columnas_visibles)) {
        return msg.vistaPreviaDatos.columnas_visibles;
      }
      return [];
    }
    return msg.colInfos.filter(c => c.visible).map(c => c.key);
  }

  toggleCol(msg: MensajeChat, key: string): void {
    const info = msg.colInfos ? msg.colInfos.find(c => c.key === key) : null;
    if (!info) { return; }
    const visibleCount = msg.colInfos.filter(c => c.visible).length;
    if (info.visible && visibleCount <= 1) { return; }
    info.visible = !info.visible;
  }

  toggleMenuColumnas(msg: MensajeChat, event: MouseEvent): void {
    event.stopPropagation();
    const nuevoEstado = !msg.mostrarMenuColumnas;
    this.mensajes.forEach(m => {
      m.mostrarDropdown = false; m.mostrarMenuColumnas = false;
      m.vistaPreviaGraficoDropdown = false;
      m.colEditando = null; m.colFiltro = '';
    });
    msg.mostrarMenuColumnas = nuevoEstado;
  }

  tieneOpcionales(msg: MensajeChat): boolean {
    return !!(msg.colInfos && msg.colInfos.some(c => c.esOpcional));
  }

  buildColumnaConfig(msg: MensajeChat): { key: string; etiqueta: string }[] | null {
    if (!msg.colInfos || msg.colInfos.length === 0) { return null; }
    const allDefault = msg.colInfos.every(c => c.visible === !c.esOpcional && c.etiqueta === c.originalEtiqueta);
    if (allDefault) { return null; }
    return msg.colInfos.filter(c => c.visible).map(c => ({ key: c.key, etiqueta: c.etiqueta }));
  }

  colsFiltradas(msg: MensajeChat, esOpcional: boolean): any[] {
    if (!msg.colInfos) { return []; }
    const base = msg.colInfos.filter(c => c.esOpcional === esOpcional);
    if (!msg.colFiltro) { return base; }
    const q = msg.colFiltro.toLowerCase();
    return base.filter(c =>
      c.etiqueta.toLowerCase().includes(q) || c.originalEtiqueta.toLowerCase().includes(q)
    );
  }

  esTodoSeleccionado(msg: MensajeChat): boolean {
    const all = [...this.colsFiltradas(msg, false), ...this.colsFiltradas(msg, true)];
    return all.length > 0 && all.every(c => c.visible);
  }

  esIndeterminado(msg: MensajeChat): boolean {
    const all = [...this.colsFiltradas(msg, false), ...this.colsFiltradas(msg, true)];
    const vis = all.filter(c => c.visible).length;
    return vis > 0 && vis < all.length;
  }

  toggleSeleccionarTodo(msg: MensajeChat): void {
    const all = [...this.colsFiltradas(msg, false), ...this.colsFiltradas(msg, true)];
    const allSelected = all.every(c => c.visible);
    if (allSelected) {
      const totalVisible = msg.colInfos.filter(c => c.visible).length;
      const wouldRemove = all.filter(c => c.visible).length;
      if (totalVisible - wouldRemove < 1) {
        all.slice(1).forEach(c => { c.visible = false; });
      } else {
        all.forEach(c => { c.visible = false; });
      }
    } else {
      all.forEach(c => { c.visible = true; });
    }
  }

  iniciarRenombrar(msg: MensajeChat, key: string, event: MouseEvent): void {
    event.stopPropagation();
    const info = msg.colInfos ? msg.colInfos.find(c => c.key === key) : null;
    if (!info) { return; }
    msg.colEditando = key;
    msg.colEditandoTexto = info.etiqueta;
  }

  confirmarRenombre(msg: MensajeChat): void {
    const texto = (msg.colEditandoTexto || '').trim();
    if (texto && msg.colEditando) {
      const info = msg.colInfos ? msg.colInfos.find(c => c.key === msg.colEditando) : null;
      if (info) { info.etiqueta = texto; }
    }
    msg.colEditando = null;
    msg.colEditandoTexto = '';
  }

  cancelarRenombre(msg: MensajeChat): void {
    msg.colEditando = null;
    msg.colEditandoTexto = '';
  }

  etiquetaCol(msg: MensajeChat, key: string): string {
    if (msg.colInfos) {
      const info = msg.colInfos.find(c => c.key === key);
      if (info) { return info.etiqueta; }
    }
    if (msg.vistaPreviaDatos && msg.vistaPreviaDatos.encabezados && msg.vistaPreviaDatos.encabezados[key]) {
      return msg.vistaPreviaDatos.encabezados[key];
    }
    return this.formatHeader(key);
  }

  labelCol(msg: MensajeChat, col: string): string {
    const info = msg.colInfos ? msg.colInfos.find(c => c.key === col) : null;
    return ((info && info.etiqueta) || this.formatHeader(col)).toUpperCase();
  }

  // ── Edición de columnas por chat (procesamiento local) ────────────────────

  private _normText(s: string): string {
    return (s || '').toLowerCase()
      .normalize('NFD').replace(/[\u0300-\u036f]/g, '').trim();
  }

  private _editDistance(a: string, b: string): number {
    const m = a.length, n = b.length;
    const dp: number[][] = Array.from({ length: m + 1 }, (_, i) =>
      Array.from({ length: n + 1 }, (_, j) => i === 0 ? j : j === 0 ? i : 0));
    for (let i = 1; i <= m; i++) {
      for (let j = 1; j <= n; j++) {
        dp[i][j] = a[i - 1] === b[j - 1]
          ? dp[i - 1][j - 1]
          : 1 + Math.min(dp[i - 1][j], dp[i][j - 1], dp[i - 1][j - 1]);
      }
    }
    return dp[m][n];
  }

  private _similarity(a: string, b: string): number {
    if (!a || !b) { return 0; }
    const dist = this._editDistance(a, b);
    return 1 - dist / Math.max(a.length, b.length);
  }

  private _activeVistaPreviaMsg(): MensajeChat | null {
    for (let i = this.mensajes.length - 1; i >= 0; i--) {
      const m = this.mensajes[i];
      if (m.tipoRespuesta === 'vista_previa' && m.colInfos && m.colInfos.length > 0 && !m.vistaPreviaAnterior) { return m; }
    }
    return null;
  }

  private _extractColRef(normInput: string): string {
    let s = normInput
      .replace(/\b(elimina|elemina|elimna|borra|quita|kita|kitame|quitame|saca|sacame|oculta|remueve|agrega|agregame|a[n\u00f1]ade|muestra|ponme|pon)\b/, '')
      .replace(/colum[nm][na]s?\s*(de\s*)?/g, '')
      .replace(/\b(la columna de|la columna|el campo|la|el|los|las|total de|columna)\b/g, ' ')
      .replace(/\s+/g, ' ').trim();
    return s;
  }

  private _matchColInfos(colInfos: any[], normRef: string): { key: string; etiqueta: string }[] {
    const norm = (x: string) => this._normText(x);
    const exact: { key: string; etiqueta: string }[] = [];
    const partial: { key: string; etiqueta: string }[] = [];
    const fuzzy: { key: string; etiqueta: string; score: number }[] = [];
    for (const ci of colInfos) {
      const label = norm(ci.etiqueta || ci.originalEtiqueta || ci.key);
      const keyN = norm(ci.key);
      const entry = { key: ci.key, etiqueta: ci.etiqueta || ci.originalEtiqueta || ci.key };
      if (label === normRef || keyN === normRef) {
        exact.push(entry);
      } else if (label.includes(normRef) || normRef.includes(label)) {
        partial.push(entry);
      } else {
        const score = Math.max(this._similarity(normRef, label), this._similarity(normRef, keyN));
        if (score >= 0.75) { fuzzy.push({ ...entry, score }); }
      }
    }
    if (exact.length > 0) { return exact; }
    if (partial.length > 0) { return partial; }
    fuzzy.sort((a, b) => b.score - a.score);
    return fuzzy.map(f => ({ key: f.key, etiqueta: f.etiqueta }));
  }

  private _tryHandleColEditCommand(texto: string): boolean {
    const vpMsg = this._activeVistaPreviaMsg();
    if (!vpMsg) { return false; }
    const norm = this._normText(texto);
    const HIDE_RE = /\b(elimina|elemina|elimna|borra|quita|kita|kitame|quitame|saca|sacame|oculta|remueve)\b/i;
    const SHOW_RE = /\b(agrega|agregame|a[n\u00f1]ade|muestra|ponme|pon)\b/i;
    let accion: 'hide' | 'show' | null = null;
    if (HIDE_RE.test(norm)) { accion = 'hide'; }
    else if (SHOW_RE.test(norm)) { accion = 'show'; }
    if (!accion) { return false; }

    const colRef = this._extractColRef(norm);
    if (!colRef || colRef.length < 2) { return false; }

    const userBubble = new MensajeChat();
    userBubble.tipo = 'user';
    userBubble.texto = texto;
    this._registrarMensaje(userBubble);

    const matches = this._matchColInfos(vpMsg.colInfos, colRef);

    if (matches.length === 0) {
      const labels = vpMsg.colInfos.map((c: any) => c.etiqueta || c.key).join(', ');
      const rm = new MensajeChat();
      rm.tipo = 'assistant'; rm.esRespuestaLocalCol = true;
      rm.texto = `No encontré la columna "${colRef}". Las disponibles son: ${labels}.`;
      this._registrarMensaje(rm);
      this.scrollAlFinal();
      return true;
    }

    if (matches.length === 1) {
      // Check if match was exact/partial or just fuzzy
      const n = (x: string) => this._normText(x);
      const matchLabel = n(matches[0].etiqueta);
      const matchKey = n(matches[0].key);
      const isExactOrPartial = matchLabel === colRef || matchKey === colRef
        || matchLabel.includes(colRef) || colRef.includes(matchLabel);
      if (!isExactOrPartial) {
        // Fuzzy match — ask for confirmation
        const sm = new MensajeChat();
        sm.tipo = 'assistant'; sm.esRespuestaLocalCol = true;
        sm.texto = `\u00bfQui\u0073iste decir "${matches[0].etiqueta}"?`;
        sm.suggestCol = { label: matches[0].etiqueta, colKey: matches[0].key };
        sm.suggestAccion = accion;
        sm.suggestVistaIdx = this.mensajes.indexOf(vpMsg);
        this._registrarMensaje(sm);
        this.scrollAlFinal();
        return true;
      }
      // Exact/partial — deep-copy colInfos, apply change to copy, push confirmation then clone
      const newColInfos = JSON.parse(JSON.stringify(vpMsg.colInfos));
      const ci = newColInfos.find((c: any) => c.key === matches[0].key);
      if (ci) { ci.visible = (accion === 'show'); }
      const vis = newColInfos.filter((c: any) => c.visible).length;
      const total = newColInfos.length;
      const verb = accion === 'hide' ? 'quit\u00e9' : 'agregu\u00e9';
      const rm = new MensajeChat();
      rm.tipo = 'assistant'; rm.esRespuestaLocalCol = true;
      rm.texto = `Listo, ${verb} ${matches[0].etiqueta}. Quedan ${vis} de ${total} columnas.`;
      this._registrarMensaje(rm);
      if (vpMsg.wizardPaso === 30) { vpMsg.colInfos = newColInfos; }
      else { this._clonarVistaPreviaMsg(vpMsg, newColInfos); }
      this.scrollAlFinal();
      return true;
    }

    const dm = new MensajeChat();
    dm.tipo = 'assistant'; dm.esRespuestaLocalCol = true;
    dm.texto = `\u00bfTe refieres a "${matches[0].etiqueta}" o a "${matches[1].etiqueta}"?`;
    dm.disambigOpciones = matches.slice(0, 2).map(m => ({ label: m.etiqueta, colKey: m.key }));
    dm.disambigAccion = accion;
    dm.disambigVistaIdx = this.mensajes.indexOf(vpMsg);
    this._registrarMensaje(dm);
    this.scrollAlFinal();
    return true;
  }

  _resolverDisambig(disambigMsg: MensajeChat, colKey: string, label: string): void {
    const vpMsg = this.mensajes[disambigMsg.disambigVistaIdx];
    if (!vpMsg) { return; }
    const newColInfos = JSON.parse(JSON.stringify(vpMsg.colInfos));
    const ci = newColInfos.find((c: any) => c.key === colKey);
    if (ci) { ci.visible = (disambigMsg.disambigAccion === 'show'); }
    disambigMsg.disambigOpciones = [];
    const vis = newColInfos.filter((c: any) => c.visible).length;
    const total = newColInfos.length;
    const verb = disambigMsg.disambigAccion === 'hide' ? 'quit\u00e9' : 'agregu\u00e9';
    disambigMsg.texto = `Listo, ${verb} ${label}. Quedan ${vis} de ${total} columnas.`;
    if (vpMsg.wizardPaso === 30) { vpMsg.colInfos = newColInfos; }
    else { this._clonarVistaPreviaMsg(vpMsg, newColInfos); }
    this.scrollAlFinal();
  }

  _confirmarSugest(suggestMsg: MensajeChat, confirma: boolean): void {
    if (!confirma) {
      suggestMsg.suggestCol = null;
      suggestMsg.texto = 'Entendido, no se hizo ningún cambio.';
      this.scrollAlFinal();
      return;
    }
    const vpMsg = this.mensajes[suggestMsg.suggestVistaIdx];
    if (!vpMsg) { return; }
    const newColInfos = JSON.parse(JSON.stringify(vpMsg.colInfos));
    const ci = newColInfos.find((c: any) => c.key === suggestMsg.suggestCol!.colKey);
    if (ci) { ci.visible = (suggestMsg.suggestAccion === 'show'); }
    const vis = newColInfos.filter((c: any) => c.visible).length;
    const total = newColInfos.length;
    const verb = suggestMsg.suggestAccion === 'hide' ? 'quit\u00e9' : 'agregu\u00e9';
    const label = suggestMsg.suggestCol!.label;
    suggestMsg.suggestCol = null;
    suggestMsg.texto = `Listo, ${verb} ${label}. Quedan ${vis} de ${total} columnas.`;
    if (vpMsg.wizardPaso === 30) { vpMsg.colInfos = newColInfos; }
    else { this._clonarVistaPreviaMsg(vpMsg, newColInfos); }
    this.scrollAlFinal();
  }

  // ── Gráfico en pantalla (Chart.js) ────────────────────────────────────────

  /** Altura del contenedor del canvas. Siempre fija para un mismo mensaje:
   *  Chart.js no debe recalcular su alto desde un padre con height:auto. */
  _chartWrapHeightPx(msg: MensajeChat): number {
    if (!msg) { return 320; }
    if (msg.comparacionDatos) { return 380; }
    const d = msg.graficoDatos;
    if (d && (d.horizontal || d.tipo === 'horizontalBar')) {
      return Math.max(260, d.labels.length * 32 + 56);
    }
    return 320;
  }

  private _esEtiquetaNombre(valor: any): boolean {
    const s = String(valor == null ? '' : valor).trim();
    if (!s) { return false; }
    if (/^\d{1,2}\/\d{1,2}\/\d{4}$/.test(s) || /^\d{4}-\d{2}-\d{2}$/.test(s)) { return false; }
    if (/^[0-9.,%S/ ]+$/.test(s)) { return false; }
    return /[A-Za-zÁÉÍÓÚáéíóúÑñ]/.test(s);
  }

  /** Barras horizontales para nombres o más de 8 categorías: orden descendente,
   *  como máximo 10 (el resto se agrupa en "Otros") y etiquetas de ~28 caracteres. */
  private _prepararSerieBarra(labels0: string[], valores0: number[], tipo0: string): GraficoDatos | null {
    if (!labels0 || !labels0.length) { return null; }
    const forzado = tipo0 === 'horizontalBar' || tipo0 === 'bar_h';
    const primera = String(labels0[0] == null ? '' : labels0[0]);
    const esFecha = /^\d{1,2}\/\d{1,2}\/\d{4}$/.test(primera) || /^\d{4}-\d{2}-\d{2}$/.test(primera);
    const esNombre = labels0.some(l => this._esEtiquetaNombre(l));
    const horizontal = forzado || (!esFecha && (esNombre || labels0.length > 8));
    if (!horizontal) { return null; }
    const pares = labels0.map((l, i) => ({
      label: String(l == null ? '' : l),
      valor: Number(valores0[i]) || 0,
    }));
    pares.sort((a, b) => b.valor - a.valor);
    let elegidos = pares;
    if (pares.length > 10) {
      const otros = pares.slice(9).reduce((s, p) => s + p.valor, 0);
      elegidos = pares.slice(0, 9).concat([{
        label: 'Otros', valor: Math.round(otros * 100) / 100,
      }]);
    }
    const nombresCompletos = elegidos.map(p => p.label);
    const labels = nombresCompletos.map(n =>
      n.length > 28 ? n.slice(0, 27).replace(/\s+$/, '') + '…' : n
    );
    return {
      labels,
      valores: elegidos.map(p => p.valor),
      tipo: 'horizontalBar',
      titulo: '',
      horizontal: true,
      nombresCompletos,
    };
  }

  private _prepararGrafico(d: GraficoDatos): GraficoDatos {
    if (d.tipo !== 'bar' && d.tipo !== 'horizontalBar') { return d; }
    const preparado = this._prepararSerieBarra(d.labels, d.valores, d.tipo);
    if (!preparado) { return d; }
    preparado.titulo = d.titulo;
    return preparado;
  }

  private _buildGraficoDatos(columnas: string[], filas: any[][],
                            opts?: { etiqueta?: string; valor?: string; horizontal?: boolean }): GraficoDatos | null {
    if (!columnas || !filas || filas.length < 1 || filas.length > 31) { return null; }
    const cl = columnas.map(c => c.toLowerCase());
    // El back-end puede fijar etiqueta/valor cuando pidió barras horizontales.
    let labelIdx = opts && opts.etiqueta ? cl.indexOf(opts.etiqueta.toLowerCase()) : -1;
    let tipo = opts && opts.horizontal ? 'bar' : 'line';
    if (labelIdx === -1) {
      // Buscar columna etiqueta: primero fecha/día, luego categoría
      labelIdx = cl.findIndex(c =>
        c.includes('fecha') || c.includes('dia') || c.includes('semana') || c.includes('periodo') || c.includes('mes')
      );
    }
    if (labelIdx === -1) {
      labelIdx = cl.findIndex(c =>
        c.includes('linea') || c.includes('cliente') || c.includes('producto') ||
        c.includes('articulo') || c.includes('sucursal') || c.includes('categoria') || c.includes('vendedor')
      );
      tipo = 'bar';
    }
    if (labelIdx === -1) { return null; }
    // Helpers de clasificación
    const COUNT_WORDS = ['factura', 'boleta', 'comprobante', 'pedido', 'orden'];
    const isCount  = (c: string) => COUNT_WORDS.some(w => c.includes(w));
    const isMoney  = (c: string) =>
      (c.includes('total') || c.includes('monto') || c.includes('venta') || c.includes('importe')) && !isCount(c);
    const isStock  = (c: string) => c.includes('stock') || c.includes('saldo') || c.includes('cantidad');
    // Tier 1: orden de prioridad explícito para columnas de monto
    const MONEY_PRIORITY = ['total_vendido', 'total', 'monto_total', 'venta_neta'];
    let valorIdx = opts && opts.valor ? cl.indexOf(opts.valor.toLowerCase()) : -1;
    if (valorIdx === labelIdx) { valorIdx = -1; }
    for (const key of MONEY_PRIORITY) {
      if (valorIdx !== -1) { break; }
      const idx = cl.findIndex((c, i) => i !== labelIdx && c === key);
      if (idx !== -1) { valorIdx = idx; break; }
    }
    // Tier 1 fallback: cualquier columna de monto (excluye conteos)
    if (valorIdx === -1) {
      valorIdx = cl.findIndex((c, i) => i !== labelIdx && isMoney(c));
    }
    // Tier 2: stock / saldo / cantidad (solo si no hay monto)
    if (valorIdx === -1) {
      valorIdx = cl.findIndex((c, i) => i !== labelIdx && isStock(c));
    }
    // Tier 3: conteo como último recurso
    if (valorIdx === -1) {
      valorIdx = cl.findIndex((c, i) => i !== labelIdx && isCount(c));
    }
    if (valorIdx === -1) { return null; }
    // La fila TOTAL GENERAL es un resumen, no un punto de la serie.
    filas = filas.filter(f => !/^\s*total\b/i.test(String(f[labelIdx] != null ? f[labelIdx] : '')));
    if (filas.length < 2) { return null; }
    let labels = filas.map(f => String(f[labelIdx] != null ? f[labelIdx] : ''));
    let valores = filas.map(f => {
      const v = f[valorIdx];
      if (typeof v === 'number') { return v; }
      return parseFloat(String(v).replace(/[^0-9.-]/g, '')) || 0;
    });
    const titulo = this.formatHeader(columnas[valorIdx]);
    // Agrupar por fecha con SUM antes de dibujar cualquier gráfico del chat:
    // la consulta devuelve una fila por comprobante, por eso el mismo día
    // aparecía repetido y el total salía partido (24/11: 192.93 en vez de 889.13).
    const ddmmRe    = /^\d{2}\/\d{2}\/\d{4}$/;
    const yyyyRe    = /^\d{4}-\d{2}-\d{2}$/;
    const isDateCol = labels.length > 0 && (ddmmRe.test(labels[0]) || yyyyRe.test(labels[0]));
    if (isDateCol) {
      const parseD = (s: string): Date => {
        if (yyyyRe.test(s)) { const [y, m, d] = s.split('-'); return new Date(+y, +m - 1, +d); }
        const [d, m, y] = s.split('/'); return new Date(+y, +m - 1, +d);
      };
      const fmtD = (dt: Date) => `${String(dt.getDate()).padStart(2,'0')}/${String(dt.getMonth()+1).padStart(2,'0')}/${dt.getFullYear()}`;
      const valMap = new Map<string, number>();
      labels.forEach((l, i) => {
        const k = fmtD(parseD(l));
        valMap.set(k, (valMap.get(k) || 0) + valores[i]);
      });
      // Orden ascendente, sin duplicados, con la suma del día.
      labels = Array.from(valMap.keys())
        .sort((a, b) => parseD(a).getTime() - parseD(b).getTime());
      valores = labels.map(k => Math.round((valMap.get(k) || 0) * 100) / 100);
      // Completar días sin venta con 0 en series de línea.
      if (tipo === 'line') {
        const times = labels.map(l => parseD(l).getTime());
        const minT  = Math.min(...times);
        const maxT  = Math.max(...times);
        const filledL: string[] = [];
        const filledV: number[] = [];
        const cur  = new Date(minT);
        const last = new Date(maxT);
        while (cur <= last) {
          const lbl = fmtD(cur);
          filledL.push(lbl);
          filledV.push(valMap.has(lbl) ? valMap.get(lbl)! : 0);
          cur.setDate(cur.getDate() + 1);
        }
        if (filledL.length === 0) {
          console.warn('[Gráfico] Fill-gaps produjo 0 labels — fechas inválidas o rango vacío', labels);
          return null;
        }
        labels = filledL;
        valores = filledV;
      }
    }
    if (tipo === 'line' && labels.length <= 2) { tipo = 'bar'; }
    return this._prepararGrafico({ labels, valores, tipo, titulo });
  }

  /** La VP conversacional es solo lectura hasta que el usuario diga «editar». */
  controlesVPVisibles(msg: MensajeChat): boolean {
    return !!msg && (msg.modoEditor || !msg.desdeReporteConv || msg.wizardPaso === 30);
  }

  private _escHtml(texto: string): string {
    return String(texto || '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  htmlDesdeTexto(texto: string | null | undefined): string {
    return segmentarTexto(texto).map(s =>
      s.negrita ? `<strong>${this._escHtml(s.texto)}</strong>` : this._escHtml(s.texto)
    ).join('');
  }

  private _prepararMensaje(msg: MensajeChat): void {
    if (!msg) { return; }
    msg._htmlTitulo = this.htmlDesdeTexto(msg.titulo);
    msg._htmlTextoEstructurado = this.htmlDesdeTexto(msg.textoEstructurado);
    msg._htmlTexto = this.htmlDesdeTexto(msg.texto);
    msg._htmlConclusion = this.htmlDesdeTexto(msg.conclusion);
    msg._htmlPreguntaFinal = this.htmlDesdeTexto(msg.preguntaFinal);
    msg._htmlLista = Array.isArray(msg.lista) ? msg.lista.map(it => this.htmlDesdeTexto(it)) : [];
  }

  private _registrarMensaje(msg: MensajeChat): void {
    this._prepararMensaje(msg);
    this.mensajes.push(msg);
  }

  trackByMensaje(_i: number, msg: MensajeChat): any {
    return msg ? msg.chartId : _i;
  }

  trackByIndice(i: number): number { return i; }

  trackByCol(_i: number, col: any): string {
    return String(col && col.key ? col.key : col);
  }

  private _opcionesGrafico(tieneComparacion: boolean): Array<{ key: string; label: string }> {
    const ops: any[] = [
      { key: 'barras', label: 'Barras' },
      { key: 'lineas', label: 'Líneas' },
    ];
    if (tieneComparacion) { ops.push({ key: 'comparacion', label: 'Comparación' }); }
    ops.push({ key: 'ninguno', label: 'Sin gráfico' });
    return ops;
  }

  _wizGraficoLabel(key: string): string {
    const map: {[k: string]: string} = {
      barras: 'Barras', lineas: 'Líneas', comparacion: 'Comparación', ninguno: 'Sin gráfico'
    };
    return map[key] || key || 'Sin gráfico';
  }

  toggleGrafico(msg: MensajeChat): void {
    msg.graficVisible = !msg.graficVisible;
    if (msg.graficVisible && msg.graficoDatos) {
      this._scheduleChart(msg);
    }
  }

  /** Dibuja el gráfico solo cuando el canvas ya existe. Si Angular todavía no
   *  lo renderizó, queda pendiente y se dibuja desde QueryList.changes. */
  private _scheduleChart(msg: MensajeChat): void {
    if (!msg || !msg.graficVisible || !msg.graficoDatos) { return; }
    const canvas = this._canvasPara(msg.chartId);
    if (canvas) {
      this.ngZone.runOutsideAngular(() => this._initChart(msg, canvas));
      return;
    }
    if (this._chartsPendientes.indexOf(msg.chartId) < 0) {
      this._chartsPendientes.push(msg.chartId);
    }
  }

  private _canvasPara(chartId: number): HTMLCanvasElement {
    let encontrado: HTMLCanvasElement = null;
    if (this.chartCanvases) {
      this.chartCanvases.forEach(ref => {
        if (!encontrado && Number(ref.nativeElement.getAttribute('data-chart-id')) === chartId) {
          encontrado = ref.nativeElement;
        }
      });
    }
    return encontrado || (document.getElementById('chart-' + chartId) as HTMLCanvasElement);
  }

  private _pintarChartsListos(): void {
    // Angular destruye y vuelve a crear el <canvas> al cambiar entre vista previa,
    // editor y "listo". Todo canvas nuevo sin instancia debe repintarse, aunque no
    // estuviera en la lista de pendientes.
    const pendientes = this._chartsPendientes.slice();
    if (this.chartCanvases) {
      this.chartCanvases.forEach(ref => {
        const canvas = ref.nativeElement;
        const id = Number(canvas.getAttribute('data-chart-id'));
        if (!id || (canvas as any)._chartInst || pendientes.indexOf(id) >= 0) { return; }
        const msg = this.mensajes.find(m => m.chartId === id);
        if (!msg || !msg.graficVisible || !msg.graficoDatos || msg.wizardOculto) { return; }
        pendientes.push(id);
      });
    }
    this._chartsPendientes = [];
    this.ngZone.runOutsideAngular(() => {
      pendientes.forEach(id => {
        const msg = this.mensajes.find(m => m.chartId === id);
        if (!msg || !msg.graficVisible) { return; }
        const canvas = this._canvasPara(id);
        if (canvas) { this._initChart(msg, canvas); }
        else { this._chartsPendientes.push(id); }
      });
    });
  }

  private _initChart(msg: MensajeChat, canvasArg?: HTMLCanvasElement): void {
    const canvas = canvasArg || this._canvasPara(msg.chartId);
    if (!canvas) { return; }
    const C = (window as any).Chart;
    if (!C) { return; }
    // Destruir cualquier instancia previa en este mismo canvas (Chart.js 2
    // mantiene C.instances y también guardamos la nuestra en _chartInst).
    if (C.instances) {
      Object.keys(C.instances).forEach(k => {
        const inst = C.instances[k];
        if (inst && inst.canvas === canvas) { inst.destroy(); }
      });
    }
    if ((canvas as any)._chartInst) {
      (canvas as any)._chartInst.destroy();
      (canvas as any)._chartInst = null;
    }
    const d    = msg.graficoDatos!;
    const comp = msg.comparacionDatos;
    const esPuntos = !comp && d.tipo === 'puntos';
    const esHorizontal = d.tipo === 'horizontalBar' || d.horizontal === true
      || !!(comp && (comp as any).tipoGrafico === 'horizontalBar');
    const nombresCompletos = d.nombresCompletos || d.labels;
    const yFmt = (v: any) => v >= 1000 ? 'S/ ' + v.toLocaleString('es-PE') : String(v);
    const valorFmt = (v: any) => {
      const n = Number(v);
      if (isNaN(n)) { return '—'; }
      return 'S/ ' + n.toLocaleString('es-PE', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    };
    const datasets = comp ? [
      {
        label: comp.labelA || 'Período A',
        data: comp.valoresActual,
        backgroundColor: comp.esLibre ? 'rgba(255, 140, 0, 0.6)' : 'rgba(255, 140, 0, 0.2)',
        borderColor: '#e07b00',
        borderWidth: 2,
        fill: false,
        lineTension: 0,
        pointRadius: 3,
      },
      {
        label: comp.labelB || 'Período B',
        data: comp.valoresAnterior,
        backgroundColor: comp.esLibre ? 'rgba(156, 163, 175, 0.6)' : 'rgba(156, 163, 175, 0.1)',
        borderColor: '#9ca3af',
        borderWidth: 2,
        borderDash: comp.esLibre ? undefined : [5, 5],
        fill: false,
        lineTension: 0,
        pointRadius: 3,
      }
    ] : [{
      label: d.titulo,
      data: d.valores,
      backgroundColor: 'rgba(255, 140, 0, 0.25)',
      borderColor: '#e07b00',
      borderWidth: 2,
      showLine: !esPuntos,
      fill: !msg.comparacionDatos && d.tipo === 'line',
      lineTension: 0,
      pointRadius: esPuntos ? 4 : 3,
    }];
    const tooltipsCfg: any = comp ? {
      mode: 'index',
      intersect: false,
      callbacks: {
        title: (items: any[]) => {
          if (!items.length) { return ''; }
          const idx = items[0].index;
          const _nombres = (comp as any).nombresEntidad;
          if (_nombres && _nombres[idx]) {
            return `N.º ${comp.labelsDisplay[idx]} — ${_nombres[idx]}`;
          }
          const a = comp.fechasActual[idx]   || '';
          const b = comp.fechasAnterior[idx] || '';
          return b ? `${a} vs ${b}` : a;
        },
        label: (item: any, data: any) => {
          const val = item.yLabel as number;
          const lbl = data.datasets[item.datasetIndex].label;
          if (val === null || val === undefined) { return `${lbl}: —`; }
          const fmt = val >= 1000 ? 'S/ ' + val.toLocaleString('es-PE') : 'S/ ' + val.toFixed(2);
          return `${lbl}: ${fmt}`;
        }
      }
    } : esHorizontal ? {
      mode: 'nearest',
      intersect: false,
      callbacks: {
        // El eje muestra el nombre recortado; el tooltip muestra el completo.
        title: (items: any[]) => {
          if (!items.length) { return ''; }
          const idx = items[0].index;
          return nombresCompletos[idx] || d.labels[idx] || '';
        },
        label: (item: any) => {
          const valor = item.xLabel != null ? item.xLabel : item.yLabel;
          return valorFmt(valor);
        },
      },
    } : {};
    const escalas: any = esHorizontal ? {
      xAxes: [{ ticks: { beginAtZero: true, callback: yFmt } }],
      yAxes: [{ ticks: { autoSkip: false, maxTicksLimit: 12 }, gridLines: { display: false } }],
    } : {
      yAxes: [{ ticks: { beginAtZero: true, callback: yFmt } }],
      xAxes: [{ ticks: { maxRotation: 45, autoSkip: true, maxTicksLimit: 15 } }]
    };
    // Línea vertical roja "Hoy" para gráfico de mes en curso (Opción B)
    const _hoyDiaIdx = (comp && comp.hoyDia != null) ? (comp.hoyDia - 1) : -1;
    const _plugins = _hoyDiaIdx >= 0 ? [{
      afterDraw: (chart: any) => {
        const meta0 = chart.getDatasetMeta(0);
        if (!meta0 || !meta0.data || !meta0.data[_hoyDiaIdx]) { return; }
        const _x    = meta0.data[_hoyDiaIdx]._model.x;
        const _top  = chart.chartArea.top;
        const _bot  = chart.chartArea.bottom;
        const _ctx  = chart.ctx;
        _ctx.save();
        _ctx.beginPath();
        _ctx.moveTo(_x, _top);
        _ctx.lineTo(_x, _bot);
        _ctx.lineWidth = 2;
        _ctx.strokeStyle = '#e53e3e';
        _ctx.setLineDash([6, 3]);
        _ctx.stroke();
        _ctx.setLineDash([]);
        const _hd  = comp!.hoyDia!;
        const _iso = msg.comparacionLibreFinBComparado || msg.comparacionLibreFin || '';
        const _mm  = _iso.substring(5, 7);
        const _dd  = String(_hd).padStart(2, '0');
        _ctx.fillStyle  = '#e53e3e';
        _ctx.font       = 'bold 11px Arial';
        _ctx.textAlign  = 'center';
        _ctx.fillText('Hoy (' + _dd + '/' + _mm + ')', _x, _top - 4);
        _ctx.restore();
      }
    }] : [];
    this.ngZone.runOutsideAngular(() => {
      (canvas as any)._chartInst = new C(canvas, {
        type: (comp && comp.esLibre) ? (comp.tipoGrafico || 'bar')
          : ((esPuntos && !comp) ? 'line' : d.tipo),
        data: { labels: comp ? comp.labelsDisplay : d.labels, datasets },
        plugins: _plugins,
        options: {
          responsive: true,
          maintainAspectRatio: false,
          legend: { display: true, position: 'top' },
          tooltips: tooltipsCfg,
          scales: escalas
        }
      });
    });
  }

  // ── Comparación de períodos ──────────────────────────────────────────────

  private _parseDD_MM_YYYY(s: string): Date {
    const [d, m, y] = s.split('/');
    return new Date(+y, +m - 1, +d);
  }

  private _fmtDD_MM_YYYY(dt: Date): string {
    return `${String(dt.getDate()).padStart(2,'0')}/${String(dt.getMonth()+1).padStart(2,'0')}/${dt.getFullYear()}`;
  }

  private _detectarPeriodo(gd: { labels: string[]; tipo: string }): { tipo: 'semana' | 'mes'; inicio: string; fin: string } | null {
  if (gd.tipo !== 'line' && gd.tipo !== 'bar') { return null; }
  const dateRe = /^\d{2}\/\d{2}\/\d{4}$/;
  const parseadas = gd.labels.filter(l => dateRe.test(l)).map(l => this._parseDD_MM_YYYY(l));
  if (parseadas.length < 2) { return null; }
  // Ignorar fechas futuras al detectar el período (la BD de prueba las tiene).
  const hoy = new Date();
  hoy.setHours(23, 59, 59, 999);
  let usadas = parseadas.filter(d => d.getTime() <= hoy.getTime());
  if (usadas.length < 2) { usadas = parseadas; }
  const minDt = new Date(Math.min(...usadas.map(d => d.getTime())));
  const maxDt = new Date(Math.max(...usadas.map(d => d.getTime())));
  const diffDays = Math.round((maxDt.getTime() - minDt.getTime()) / 86400000);
  const toISO = (dt: Date) => `${dt.getFullYear()}-${String(dt.getMonth() + 1).padStart(2, '0')}-${String(dt.getDate()).padStart(2, '0')}`;
  if (diffDays <= 7) { return { tipo: 'semana', inicio: toISO(minDt), fin: toISO(maxDt) }; }
  if (minDt.getMonth() === maxDt.getMonth() && minDt.getFullYear() === maxDt.getFullYear()) {
    return { tipo: 'mes', inicio: toISO(minDt), fin: toISO(maxDt) };
  }
  if (diffDays <= 32) { return { tipo: 'mes', inicio: toISO(minDt), fin: toISO(maxDt) }; }
  return null;
}

  private _buildComparacionDatos(msg: MensajeChat, prevCols: string[], prevFilas: any[][]): void {
    const tipo    = msg.periodoTipo as 'semana' | 'mes';
    const grafAct = msg.graficoDatos!;
    const cl      = prevCols.map(c => c.toLowerCase());
    const prevDateIdx = cl.findIndex(c => c.includes('dia') || c.includes('fecha'));
    const prevValIdx  = cl.findIndex(c => c.includes('total_vendido') || (c.includes('total') && !c.includes('factor')));
    const prevMap = new Map<string, number>();
    if (prevDateIdx >= 0 && prevValIdx >= 0) {
      prevFilas.forEach(r => prevMap.set(String(r[prevDateIdx]), Number(r[prevValIdx]) || 0));
    }
    const DIAS = ['Lun', 'Mar', 'Mié', 'Jue', 'Vie', 'Sáb', 'Dom'];
    const labelsDisplay: string[]   = [];
    const fechasActual: string[]    = [];
    const valoresActual: any[]      = [];
    const fechasAnterior: string[]  = [];
    const valoresAnterior: any[]    = [];
    let maxDays = 0;
    // Build current-period lookup map (dd/mm/yyyy → value)
    const actMap = new Map<string, number>();
    grafAct.labels.forEach((l, i) => actMap.set(l, grafAct.valores[i]));
    if (tipo === 'semana') {
      // Ventana móvil de 7 días que termina en periodoFin (coincide con el backend).
      const finStr = msg.periodoFin!;  // 'yyyy-mm-dd'
      const [fy, fm, fd] = finStr.split('-').map(Number);
      const finDt = new Date(fy, fm - 1, fd);
      for (let d = 6; d >= 0; d--) {
        const curDt  = new Date(finDt.getTime() - d * 86400000);
        const prevDt = new Date(curDt.getTime() - 7 * 86400000);
        const curFecha  = this._fmtDD_MM_YYYY(curDt);
        const prevFecha = this._fmtDD_MM_YYYY(prevDt);
        labelsDisplay.push(DIAS[(curDt.getDay() + 6) % 7]);
        fechasActual.push(curFecha);
        valoresActual.push(actMap.get(curFecha) || 0);
        fechasAnterior.push(prevFecha);
        valoresAnterior.push(prevMap.get(prevFecha) || 0);
      }
    } else {
      // Misma ventana de días en ambos meses: hasta hoy, no hasta el final del
      // mes. La serie se corta en ese día (no hay puntos de días futuros).
      const piStr = msg.periodoInicio!;  // 'yyyy-mm-dd'
      const [py, pm] = piStr.split('-').map(Number);
      const prevYear  = pm === 1 ? py - 1 : py;
      const prevMonth = pm === 1 ? 12 : pm - 1;
      maxDays = new Date(py, pm, 0).getDate();
      const mFin = /^(\d{4})-(\d{2})-(\d{2})$/.exec(msg.periodoFin || '');
      if (mFin) {
        const finDt = new Date(Number(mFin[1]), Number(mFin[2]) - 1, Number(mFin[3]));
        if (finDt.getFullYear() === py && finDt.getMonth() + 1 === pm) {
          maxDays = finDt.getDate();
        }
      }
      // Cap to today if comparing the current month (no future days)
      const _today = new Date();
      if (py === _today.getFullYear() && pm === _today.getMonth() + 1) {
        maxDays = Math.min(maxDays, _today.getDate());
      }
      for (let day = 1; day <= maxDays; day++) {
        labelsDisplay.push(String(day));
        const curFecha = this._fmtDD_MM_YYYY(new Date(py, pm - 1, day));
        const prevFecha = this._fmtDD_MM_YYYY(new Date(prevYear, prevMonth - 1, day));
        fechasActual.push(curFecha);
        valoresActual.push(actMap.has(curFecha) ? (actMap.get(curFecha) || 0) : 0);
        fechasAnterior.push(prevFecha);
        valoresAnterior.push(prevMap.has(prevFecha) ? (prevMap.get(prevFecha) || 0) : 0);
      }
    }
    const validosActual = valoresActual.map(v => v !== null && v !== undefined);
    const validosAnterior = valoresAnterior.map(v => v !== null && v !== undefined);
    const totalActual   = valoresActual.reduce((a: number, b: any) => a + (Number(b) || 0), 0);
    const totalAnterior = valoresAnterior.reduce((a: number, b: any) => a + (Number(b) || 0), 0);
    const fmtS = (n: number) => 'S/ ' + n.toLocaleString('es-PE', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    const vars = (a: number, b: number): [string, string] => {
      if (!a && !b) { return ['—', '—']; }
      const d = a - b;
      const s = d >= 0 ? '▲ ' : '▼ ';
      if (!b) { return [s + fmtS(Math.abs(d)), 'nuevo']; }
      return [s + fmtS(Math.abs(d)), s + (Math.abs(d) / b * 100).toFixed(1) + ' %'];
    };
    const filasVar: any[][] = labelsDisplay.map((lbl, i) => {
      const a = Number(valoresActual[i]) || 0;
      const b = Number(valoresAnterior[i]) || 0;
      const [ds, ps] = vars(a, b);
      return [lbl, validosActual[i] ? fmtS(a) : '—', validosAnterior[i] ? fmtS(b) : '—', ds, ps];
    });
    const [dTot, pTot] = vars(totalActual, totalAnterior);
    filasVar.push(['TOTAL', fmtS(totalActual), fmtS(totalAnterior), dTot, pTot]);
    const labelA = tipo === 'semana' ? 'Esta semana' : 'Este mes';
    const labelB = tipo === 'semana' ? 'Semana anterior' : 'Mes anterior';
    msg.texto = (msg.texto || '').trim()
      ? msg.texto
      : (tipo === 'mes'
          ? `Comparando del 1 al ${maxDays} de cada mes. ¿Quieres la tabla de variación?`
          : 'Comparando la misma ventana de días. ¿Quieres la tabla de variación?');
    msg.comparacionDatos = {
      labelsDisplay, fechasActual, valoresActual, validosActual,
      fechasAnterior, valoresAnterior, validosAnterior, totalActual, totalAnterior,
      labelA, labelB,
      tablaVariacion: {
        columnas: [tipo === 'semana' ? 'Día' : 'Día', labelA, labelB, 'Variación S/', 'Variación %'],
        filas: filasVar,
      },
    };
  }

  /** Botón único «Comparación»: usa el periodo activo del gráfico. */
  compararGrafico(msg: MensajeChat): void {
    if (!msg.periodoTipo) { return; }
    this.compararPeriodo(msg, msg.periodoTipo);
  }

  compararPeriodo(msg: MensajeChat, tipo: 'semana' | 'mes'): void {
    if (msg.comparacionCargando) { return; }
    msg.comparacionCargando = true;
    msg.comparacionError = null;
    const payload = JSON.stringify({ fecha_inicio: msg.periodoInicio, fecha_fin: msg.periodoFin, tipo });
    this.http.post<any>(
      this.data.api.apiUrl + 'asistente/consultar/',
      { pregunta: payload, accion: 'comparar_periodo' },
      { withCredentials: true }
    ).subscribe(
      (r) => {
        msg.comparacionCargando = false;
        if (r && r.success && Array.isArray(r.columnas) && Array.isArray(r.filas)) {
          this._buildComparacionDatos(msg, r.columnas, r.filas);
          msg.graficVisible = true;
          this._scheduleChart(msg);
        } else {
          msg.comparacionError = (r && r.error) ? r.error : 'El servidor no devolvió datos de comparación.';
        }
      },
      (err) => {
        msg.comparacionCargando = false;
        msg.comparacionError = (err && err.status && err.status > 0)
          ? 'Error del servidor (' + err.status + '). Revisa los logs.'
          : 'No pude conectar con el servidor. Intenta de nuevo.';
      }
    );
  }

  // Carga la comparación contra el periodo anterior en cualquier tarjeta (wizard o
  // vista previa). La serie actual se toma del mensaje origen, no de las 5 filas VP.
  private _cargarComparacionPara(destino: MensajeChat, origen: MensajeChat | null): void {
    if (!origen || !origen.periodoTipo || !origen.periodoInicio || !origen.periodoFin || !origen.graficoDatos) {
      destino.comparacionDatos = null;
      destino.comparacionCargando = false;
      destino.comparacionError = 'Este reporte no tiene una serie de fechas para comparar con el periodo anterior.';
      return;
    }
    if (origen.comparacionDatos) {
      destino.comparacionDatos = origen.comparacionDatos;
      destino.comparacionError = null;
      destino.comparacionCargando = false;
      if (destino.graficVisible) { this._scheduleChart(destino); }
      return;
    }
    destino.comparacionCargando = true;
    destino.comparacionError = null;
    const payload = JSON.stringify({
      fecha_inicio: origen.periodoInicio,
      fecha_fin: origen.periodoFin,
      tipo: origen.periodoTipo
    });
    this.http.post<any>(
      this.data.api.apiUrl + 'asistente/consultar/',
      { pregunta: payload, accion: 'comparar_periodo' },
      { withCredentials: true }
    ).subscribe(
      (r) => {
        destino.comparacionCargando = false;
        if (r && r.success && Array.isArray(r.columnas) && Array.isArray(r.filas)) {
          this._buildComparacionDatos(origen, r.columnas, r.filas);
          destino.comparacionDatos = origen.comparacionDatos;
          destino.comparacionError = null;
          if (destino.graficVisible) { this._scheduleChart(destino); }
        } else {
          destino.comparacionError = (r && r.error) ? r.error : 'No se pudo cargar la comparación.';
        }
      },
      () => {
        destino.comparacionCargando = false;
        destino.comparacionError = 'No se pudo conectar para cargar la comparación.';
      }
    );
  }

  quitarComparacion(msg: MensajeChat): void {
    msg.comparacionDatos = null;
    msg.comparacionError = null;
    if (msg.graficVisible) { this._scheduleChart(msg); }
  }

  compararLibre(msg: MensajeChat): void {
    if (msg.comparacionLibreCargando) { return; }
    msg.comparacionLibreCargando = true;
    msg.comparacionLibreError = null;
    const payload = JSON.stringify({
      inicio_a:    msg.comparacionLibreInicio,
      fin_a:       msg.comparacionLibreFin,
      inicio_b:    msg.comparacionLibreInicioB,
      fin_b:       msg.comparacionLibreFinB,
      fin_b_comparado: (msg as any).comparacionLibreFinBComparado || null,
      granularidad: msg.comparacionLibreGranularidad || 'mes',
      label_a:     msg.comparacionLibreLabelA || 'Período A',
      label_b:     msg.comparacionLibreLabelB || 'Período B',
      solo_dias:   (msg as any).soloDias === true,
    });
    this.http.post<any>(
      this.data.api.apiUrl + 'asistente/consultar/',
      { pregunta: payload, accion: 'comparar_libre' },
      { withCredentials: true }
    ).subscribe(
      (r) => {
        msg.comparacionLibreCargando = false;
        if (r && r.success && r.periodo_vacio) {
          const pv = r.periodo_vacio;
          if (pv.which === 'both') {
            msg.texto = 'No hay ventas registradas en ninguno de los dos períodos.';
          } else {
            const MESES_L = ['enero','febrero','marzo','abril','mayo','junio','julio',
                             'agosto','septiembre','octubre','noviembre','diciembre'];
            let minStr = '';
            if (pv.min_fecha) {
              const [my, mm] = (pv.min_fecha as string).split('-').map(Number);
              minStr = MESES_L[mm - 1] + ' ' + my;
            }
            const sufijo = minStr ? ` (los datos disponibles empiezan en ${minStr})` : '';
            msg.texto = `No hay ventas en ${pv.label_vacio}${sufijo}. Te muestro solo ${pv.label_con_datos}.`;
            if (r.periodo_unico) {
              msg.graficoDatos = this._buildGraficoDatos(r.periodo_unico.columnas, r.periodo_unico.filas);
              msg.graficVisible = !!msg.graficoDatos;
              if (msg.graficVisible) { this._scheduleChart(msg); }
            }
          }
          return;
        }
        if (r && r.success && r.periodo_a && r.periodo_b) {
          if (r.inicio_a) { msg.comparacionLibreInicio = r.inicio_a; }
          if (r.fin_a)    { msg.comparacionLibreFin = r.fin_a; }
          if (r.inicio_b) { msg.comparacionLibreInicioB = r.inicio_b; }
          if (r.fin_b)    { msg.comparacionLibreFinB = r.fin_b; }
          if (r.mes_en_curso && r.periodo_b_completo && r.fin_b_completo) {
            // Opción B: eje completo (1–31). finBComparado = corte alineado a hoy;
            // finB = fin del mes completo; periodoB_full = datos del mes entero.
            msg.comparacionLibreFinBComparado = r.fin_b;
            msg.comparacionLibreFinB          = r.fin_b_completo;
            (msg as any).hoyDia             = r.hoy_dia  || null;
            (msg as any).totalRestoAnterior = r.total_resto_anterior || 0;
            this._buildComparacionDatosLibre(msg, r.granularidad, r.periodo_a, r.periodo_b_completo);
            if (msg.comparacionDatos) {
              msg.comparacionDatos.hoyDia = r.hoy_dia || null;
              const restoN = Number(r.total_resto_anterior || 0);
              const restoFmt = 'S/ ' + restoN.toLocaleString('es-PE',
                { minimumFractionDigits: 2, maximumFractionDigits: 2 });
              const hd      = r.hoy_dia as number;
              const fbStr   = String(r.fin_b_completo || '');
              const fbDay   = Number(fbStr.substring(8, 10));
              const fbMonth = Number(fbStr.substring(5, 7));
              const desdeDd = String(hd + 1).padStart(2, '0');
              const hastaDd = String(fbDay).padStart(2, '0');
              const mmStr   = String(fbMonth).padStart(2, '0');
              (msg as any).notaMesEnCurso = restoN > 0
                ? `El año pasado, del ${desdeDd}/${mmStr} al ${hastaDd}/${mmStr} se vendió ${restoFmt} más.`
                : `El año pasado, del ${desdeDd}/${mmStr} al ${hastaDd}/${mmStr} no hubo ventas adicionales.`;
            }
          } else {
            this._buildComparacionDatosLibre(msg, r.granularidad, r.periodo_a, r.periodo_b);
          }
          msg.tablaLibreVisible = true;
          if (Array.isArray(r.tarjetas)) { msg.tarjetas = r.tarjetas; }
          // La petición «comparar_libre» devuelve el texto con datos reales.
          // La respuesta «en gráfico y tabla» no trae respuesta_texto y conserva
          // el texto concreto que el backend puso en ese turno.
          // La plantilla prefiere `textoEstructurado` sobre `texto`, así que hay
          // que reemplazar AMBOS; si no, seguía visible el «Comparando …» inicial.
          if (r.respuesta_texto && !(msg as any).textoDefinitivo) {
            msg.texto = r.respuesta_texto;
            msg.textoEstructurado = r.respuesta_texto;
            msg.preguntaFinal = '';   // el texto ya termina con UNA pregunta útil
            this._prepararMensaje(msg);
          }
          this._scheduleChart(msg);
        } else {
          msg.comparacionLibreError = (r && r.error) ? r.error : 'No se obtuvieron datos.';
        }
      },
      () => {
        msg.comparacionLibreCargando = false;
        msg.comparacionLibreError = 'Error del servidor. Intenta de nuevo.';
      }
    );
  }

  private _buildComparacionDatosLibre(
    msg: MensajeChat,
    granularidad: string,
    periodoA: { columnas: string[]; filas: any[][] },
    periodoB: { columnas: string[]; filas: any[][] }
  ): void {
    const DIAS  = ['Lun', 'Mar', 'Mié', 'Jue', 'Vie', 'Sáb', 'Dom'];
    const MESES = ['Ene', 'Feb', 'Mar', 'Abr', 'May', 'Jun', 'Jul', 'Ago', 'Sep', 'Oct', 'Nov', 'Dic'];

    const makeMap = (cols: string[], filas: any[][]): Map<string, number> => {
      const m = new Map<string, number>();
      const cl = cols.map(c => c.toLowerCase());
      const dIdx = cl.findIndex(c => c.includes('dia') || c.includes('fecha'));
      const vIdx = cl.findIndex(c => c.includes('total_vendido') || (c.includes('total') && !c.includes('factor')));
      if (dIdx >= 0 && vIdx >= 0) {
        filas.forEach(r => m.set(String(r[dIdx]), Number(r[vIdx]) || 0));
      }
      return m;
    };

    const mapA = makeMap(periodoA.columnas, periodoA.filas);
    const mapB = makeMap(periodoB.columnas, periodoB.filas);

    // Período más reciente → naranja (actual); más antiguo → gris (anterior)
    const inicioA = msg.comparacionLibreInicio  || '';
    const inicioB = msg.comparacionLibreInicioB || '';
    const finA    = msg.comparacionLibreFin     || '';
    const finB    = msg.comparacionLibreFinB    || '';
    const isoFecha = (d: Date): string =>
      d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
    const enPeriodo = (fecha: string, ini: string, fin: string): boolean =>
      !ini || !fin || (fecha >= ini && fecha <= fin);
    const aEsMasReciente = inicioA >= inicioB;
    const mapActual   = aEsMasReciente ? mapA : mapB;
    const mapAnterior = aEsMasReciente ? mapB : mapA;
    const inicioActual   = aEsMasReciente ? inicioA : inicioB;
    const inicioAnterior = aEsMasReciente ? inicioB : inicioA;
    const finActual      = aEsMasReciente ? finA : finB;
    const finAnterior    = aEsMasReciente ? finB : finA;
    // El gráfico muestra la semana anterior completa; la tabla y el total
    // comparan solo los mismos días transcurridos del período actual.
    const finComparadoAnterior = (aEsMasReciente
      ? ((msg as any).comparacionLibreFinBComparado || '')
      : '') || finAnterior;
    const labelActual   = aEsMasReciente
      ? (msg.comparacionLibreLabelA || 'Período A')
      : (msg.comparacionLibreLabelB || 'Período B');
    const labelAnterior = aEsMasReciente
      ? (msg.comparacionLibreLabelB || 'Período B')
      : (msg.comparacionLibreLabelA || 'Período A');

    const labelsDisplay: string[] = [];
    const fechasActual: string[]  = [];
    const valoresActual: number[] = [];
    const validosActual: boolean[] = [];
    const fechasAnterior: string[]  = [];
    const valoresAnterior: number[] = [];
    const validosAnterior: boolean[] = [];

    if (granularidad === 'semana') {
      const [ay, am, ad] = inicioActual.split('-').map(Number);
      const [by, bm, bd] = inicioAnterior.split('-').map(Number);
      for (let i = 0; i < 7; i++) {
        const dA  = new Date(ay, am - 1, ad + i);
        const dB  = new Date(by, bm - 1, bd + i);
        const kA  = this._fmtDD_MM_YYYY(dA);
        const kB  = this._fmtDD_MM_YYYY(dB);
        labelsDisplay.push(DIAS[i]);
        const okA = enPeriodo(isoFecha(dA), inicioActual, finActual);
        const okB = enPeriodo(isoFecha(dB), inicioAnterior, finAnterior);
        fechasActual.push(kA);   valoresActual.push(okA ? (mapActual.get(kA) !== undefined ? mapActual.get(kA) : 0) : null);
        validosActual.push(okA);
        fechasAnterior.push(kB); valoresAnterior.push(okB ? (mapAnterior.get(kB) !== undefined ? mapAnterior.get(kB) : 0) : null);
        validosAnterior.push(okB);
      }
    } else if (granularidad === 'año') {
      const [yA] = inicioActual.split('-').map(Number);
      const [yB] = inicioAnterior.split('-').map(Number);
      // Si el periodo comparado termina a mitad de mes, etiquetar ese mes (ej. "Dic (hasta el 06/12)").
      const _finRef = finActual || finAnterior || '';
      const [_fy, _fm, _fd] = _finRef ? _finRef.split('-').map(Number) : [0, 0, 0];
      const _finRefDia = _fd;
      const _finRefMes = _fm;
      const _finRefUltimoDia = (_fy && _fm) ? new Date(_fy, _fm, 0).getDate() : 0;
      const _mesParcial = (_finRefDia > 0 && _finRefUltimoDia > 0 && _finRefDia < _finRefUltimoDia) ? _finRefMes : 0;
      for (let m = 1; m <= 12; m++) {
        const kA = String(m).padStart(2, '0') + '/' + yA;
        const kB = String(m).padStart(2, '0') + '/' + yB;
        let _labelMes = MESES[m - 1];
        if (_mesParcial && m === _mesParcial) {
          _labelMes = MESES[m - 1] + ' (hasta el ' + String(_finRefDia).padStart(2, '0') + '/' + String(_finRefMes).padStart(2, '0') + ')';
        }
        labelsDisplay.push(_labelMes);
        const okA = enPeriodo(isoFecha(new Date(yA, m - 1, 1)), inicioActual, finActual);
        const okB = enPeriodo(isoFecha(new Date(yB, m - 1, 1)), inicioAnterior, finAnterior);
        fechasActual.push(kA);   valoresActual.push(okA ? (mapActual.get(kA) !== undefined ? mapActual.get(kA) : 0) : null);
        validosActual.push(okA);
        fechasAnterior.push(kB); valoresAnterior.push(okB ? (mapAnterior.get(kB) !== undefined ? mapAnterior.get(kB) : 0) : null);
        validosAnterior.push(okB);
      }
    } else if (granularidad === 'producto' || granularidad === 'cliente' || granularidad === 'marca') {
      const makeMapProd = (cols: string[], filas: any[][]): Map<string, number> => {
        const m = new Map<string, number>();
        const cl = cols.map(c => c.toLowerCase());
        const nIdx = cl.findIndex(c => c.includes('producto') || c.includes('nombre') || c.includes('articulo') || c.includes('cliente') || c.includes('marca'));
        const vIdx = cl.findIndex(c => c.includes('monto') || (c.includes('total') && !c.includes('factor')));
        if (nIdx >= 0 && vIdx >= 0) {
          filas.forEach(r => m.set(String(r[nIdx]), Number(r[vIdx]) || 0));
        }
        return m;
      };
      const mapProdActual   = aEsMasReciente
        ? makeMapProd(periodoA.columnas, periodoA.filas)
        : makeMapProd(periodoB.columnas, periodoB.filas);
      const mapProdAnterior = aEsMasReciente
        ? makeMapProd(periodoB.columnas, periodoB.filas)
        : makeMapProd(periodoA.columnas, periodoA.filas);
      const allProductos = Array.from(new Set([
        ...Array.from(mapProdActual.keys()),
        ...Array.from(mapProdAnterior.keys()),
      ])).sort((a, b) => (mapProdActual.get(b) || 0) - (mapProdActual.get(a) || 0));
      (msg as any)._nombresEntidad = [];
      let _nEnt = 0;
      for (const prod of allProductos) {
        _nEnt++;
        labelsDisplay.push(String(_nEnt));
        (msg as any)._nombresEntidad.push(prod);
        fechasActual.push(prod);    valoresActual.push(mapProdActual.get(prod) || 0);    validosActual.push(true);
        fechasAnterior.push(prod);  valoresAnterior.push(mapProdAnterior.get(prod) || 0); validosAnterior.push(true);
      }
    } else {
      const [yA, mA] = inicioActual.split('-').map(Number);
      const [yB, mB] = inicioAnterior.split('-').map(Number);
      const lastA  = new Date(yA, mA, 0).getDate();
      const lastB  = new Date(yB, mB, 0).getDate();
      const maxDaysFull = Math.max(lastA, lastB);
      let maxDays = maxDaysFull;
      // Opcion A (solo dias comparados) o comparaciones parciales: no mostrar dias vacios al final.
      // Opcion B usa finBComparado + finB completo para mostrar el mes entero.
      const _esOpcionB = !!(msg as any).comparacionLibreFinBComparado && !(msg as any).soloDias;
      if (!_esOpcionB) {
        const limA = finActual ? Math.min(Number(finActual.slice(8, 10)) || lastA, lastA) : lastA;
        const limB = finAnterior ? Math.min(Number(finAnterior.slice(8, 10)) || lastB, lastB) : lastB;
        const lim = Math.max(limA, limB);
        if (lim > 0 && lim < maxDaysFull) { maxDays = lim; }
      }
      for (let day = 1; day <= maxDays; day++) {
        labelsDisplay.push(String(day));
        if (day <= lastA) {
          const dA = new Date(yA, mA - 1, day);
          const kA = this._fmtDD_MM_YYYY(dA);
          const okA = enPeriodo(isoFecha(dA), inicioActual, finActual);
          fechasActual.push(kA); valoresActual.push(okA ? (mapActual.get(kA) !== undefined ? mapActual.get(kA) : 0) : null);
          validosActual.push(okA);
        } else { fechasActual.push(''); valoresActual.push(null); validosActual.push(false); }
        if (day <= lastB) {
          const dB = new Date(yB, mB - 1, day);
          const kB = this._fmtDD_MM_YYYY(dB);
          const okB = enPeriodo(isoFecha(dB), inicioAnterior, finAnterior);
          fechasAnterior.push(kB); valoresAnterior.push(okB ? (mapAnterior.get(kB) !== undefined ? mapAnterior.get(kB) : 0) : null);
          validosAnterior.push(okB);
        } else { fechasAnterior.push(''); valoresAnterior.push(null); validosAnterior.push(false); }
      }
    }

    const isoDesdeDDMMYYYY = (s: string): string => {
      const p = String(s || '').split('/');
      if (p.length < 3) { return ''; }
      return p[2] + '-' + p[1] + '-' + p[0];
    };
    const comparableAnterior: boolean[] = fechasAnterior.map((f, i) =>
      validosAnterior[i] !== false
      && (!finComparadoAnterior || isoDesdeDDMMYYYY(f) <= finComparadoAnterior)
    );
    const totalActual   = valoresActual.reduce((a, b) => a + (b || 0), 0);
    const totalAnterior = valoresAnterior.reduce(
      (a, b, i) => a + (comparableAnterior[i] ? (b || 0) : 0), 0
    );

    // Tabla comparativa: actual | anterior | variación S/ | variación %.
    const fmtS = (n: number) => 'S/ ' + n.toLocaleString('es-PE', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    const vars = (actual: number, anterior: number): [string, string] => {
      if (actual === 0 && anterior === 0) { return ['—', '—']; }
      const diff = actual - anterior;
      const flecha = diff >= 0 ? '▲ ' : '▼ ';
      const diffS = flecha + fmtS(Math.abs(diff));
      if (anterior === 0) { return [diffS, 'nuevo']; }
      const pct = Math.round((diff / anterior) * 1000) / 10;
      return [diffS, flecha + Math.abs(pct) + ' %'];
    };
    const filasVariacion: any[][] = [];
    const _esEntidad = (granularidad === 'producto' || granularidad === 'cliente' || granularidad === 'marca');
    const _nombresEntidad: string[] = (msg as any)._nombresEntidad || [];
    for (let i = 0; i < labelsDisplay.length; i++) {
      const okA = validosActual[i] !== false;
      const okB = comparableAnterior[i] !== false;
      if (!okA && !okB) { continue; }
      const [d, p] = (okA && okB)
        ? vars(valoresActual[i] || 0, valoresAnterior[i] || 0)
        : ['—', '—'];
      if (_esEntidad) {
        filasVariacion.push([
          labelsDisplay[i],
          _nombresEntidad[i] || labelsDisplay[i],
          okA ? fmtS(valoresActual[i] || 0) : '—',
          okB ? fmtS(valoresAnterior[i] || 0) : '—',
          d, p,
        ]);
      } else {
        filasVariacion.push([
          labelsDisplay[i],
          okA ? fmtS(valoresActual[i] || 0) : '—',
          okB ? fmtS(valoresAnterior[i] || 0) : '—',
          d, p,
        ]);
      }
    }
    const [dTotal, pTotal] = vars(totalActual, totalAnterior);
    if (_esEntidad) {
      filasVariacion.push(['', 'TOTAL', fmtS(totalActual), fmtS(totalAnterior), dTotal, pTotal]);
    } else {
      filasVariacion.push(['TOTAL', fmtS(totalActual), fmtS(totalAnterior), dTotal, pTotal]);
    }

    msg.comparacionDatos = {
      labelsDisplay, fechasActual, valoresActual, validosActual,
      fechasAnterior, valoresAnterior, validosAnterior,
      totalActual, totalAnterior,
      labelA: labelActual,
      labelB: labelAnterior,
      esLibre: true,
      nombresEntidad: (msg as any)._nombresEntidad || null,
      tipoGrafico: (msg.graficoDatos ? msg.graficoDatos.tipo : null) || 'bar',
      tablaVariacion: {
        columnas: (() => {
          const _esEnt = (granularidad === 'producto' || granularidad === 'cliente' || granularidad === 'marca');
          if (_esEnt) {
            const _nomEnt = granularidad === 'cliente' ? 'Cliente' : (granularidad === 'marca' ? 'Marca' : 'Producto');
            return ['N.º', _nomEnt, labelActual, labelAnterior, 'Variación S/', 'Variación %'];
          }
          return [
            granularidad === 'semana' ? 'Día' : (granularidad === 'año' ? 'Mes' : 'Día'),
            granularidad === 'semana' ? 'Semana actual' : labelActual,
            granularidad === 'semana' ? 'Semana anterior' : labelAnterior,
            'Variación S/', 'Variación %'
          ];
        })(),
        filas: filasVariacion,
      },
    };
  }

  _variacionColor(txt: string): string {
    if (txt && txt.indexOf('▼') >= 0) { return '#c0392b'; }
    if (txt && txt.indexOf('▲') >= 0) { return '#1e8449'; }
    return '#666666';
  }

  _fmtS(n: number): string {
    return 'S/ ' + n.toLocaleString('es-PE', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }

  _comparacionTexto(msg: MensajeChat): string {
    if (!msg.comparacionDatos) { return ''; }
    const { totalActual, totalAnterior, labelA, labelB, esLibre } = msg.comparacionDatos;
    const fmt = (n: number) => 'S/ ' + n.toLocaleString('es-PE', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    const conArticulo = (valor: string, mayuscula = false): string => {
      let txt = String(valor || '').trim();
      const bajo = txt.toLowerCase();
      if (bajo.startsWith('semana ')) {
        txt = (mayuscula ? 'La ' : 'la ') + bajo;
      } else if (bajo.startsWith('mes ')) {
        txt = (mayuscula ? 'El ' : 'el ') + bajo;
      } else {
        txt = mayuscula
          ? txt.charAt(0).toUpperCase() + txt.slice(1)
          : txt.charAt(0).toLowerCase() + txt.slice(1);
      }
      return txt;
    };
    const frase = (reciente: string, totReciente: number, anterior: string, totAnterior: number): string => {
      const lblReciente = conArticulo(reciente, true);
      const lblAnterior = conArticulo(anterior);
      if (totAnterior === 0) {
        return `${lblReciente} vendió ${fmt(totReciente)}, sin ventas en ${lblAnterior}.`;
      }
      const diff = totReciente - totAnterior;
      const pct = Math.abs(Math.round((diff / totAnterior) * 1000) / 10);
      return `${lblReciente} vendió ${fmt(totReciente)}, un ${pct} % ${diff >= 0 ? 'más' : 'menos'} que ${lblAnterior} (${fmt(totAnterior)}).`;
    };
    if (esLibre) {
      // _buildComparacionDatosLibre ya guarda labelA/totalActual como el
      // período más reciente; invertir de nuevo por las fechas originales
      // anteponía el mes antiguo en el resumen del gráfico.
      return frase(
        labelA || 'Período A', totalActual,
        labelB || 'Período B', totalAnterior
      );
    }
    const lA = labelA || (msg.periodoTipo === 'semana' ? 'Esta semana' : 'Este mes');
    const lB = labelB || (msg.periodoTipo === 'semana' ? 'Semana anterior' : 'Mes anterior');
    return frase(lA, totalActual, lB, totalAnterior);
  }

  _comparacionClase(msg: MensajeChat): string {
    if (!msg.comparacionDatos) { return ''; }
    return msg.comparacionDatos.totalActual >= msg.comparacionDatos.totalAnterior
      ? 'comparacion-sube' : 'comparacion-baja';
  }

  private _clonarVistaPreviaMsg(vpMsg: MensajeChat, newColInfos: any[]): void {
    // Mark the source as anterior — its own colInfos stay unchanged (original state)
    vpMsg.vistaPreviaAnterior = true;
    // Build a clone with the deep-copied, already-modified colInfos
    const clone = new MensajeChat();
    clone.tipo = 'assistant';
    clone.tipoRespuesta = 'vista_previa';
    clone.vistaPreviaDatos = vpMsg.vistaPreviaDatos;
    clone.colInfos = newColInfos;
    clone.logId = vpMsg.logId;
    clone.preguntaOriginal = vpMsg.preguntaOriginal;
    clone.sucursal = vpMsg.sucursal || '';
    clone.plantillaDisponible = vpMsg.plantillaDisponible;
    clone.puedeGenerarReporte = vpMsg.puedeGenerarReporte;
    clone.vistaPreviaAnterior = false;
    clone.modoEditor = vpMsg.modoEditor;
    // Push at end so it appears after the confirmation message
    this._registrarMensaje(clone);
  }

  // ── Wizard: elección de tipo ───────────────────────────────────────────────

  iniciarEleccionTipo(msg: MensajeChat): void {
    msg.ofrecerReporte = false;
    msg.puedeGenerarReporte = false;
    msg.sugerencia = '';

    const choiceMsg = new MensajeChat();
    choiceMsg.tipo = 'assistant';
    choiceMsg.modoEleccionTipo = true;
    choiceMsg.texto = '¿Cómo quieres armar tu reporte?';
    choiceMsg.plantillaDisponible = msg.plantillaDisponible;
    choiceMsg.colInfos = msg.colInfos ? msg.colInfos.slice() : [];
    choiceMsg.columnas = msg.columnas ? msg.columnas.slice() : [];
    choiceMsg.wizardSourceColumnas = (msg.colInfos || []).map(c => c.key);
    choiceMsg.wizardSourceOpcionalesKeys = (msg.colInfos || []).filter(c => c.esOpcional).map(c => c.key);
    choiceMsg.wizardSourceLogId = msg.logId;
    choiceMsg.logId = msg.logId;
    // Serie completa de la consulta original: la comparación necesita todas las
    // fechas, no solo las 5 filas que se muestran en la vista previa.
    choiceMsg.graficoDatos = msg.graficoDatos;
    choiceMsg.periodoTipo = msg.periodoTipo;
    choiceMsg.periodoInicio = msg.periodoInicio;
    choiceMsg.periodoFin = msg.periodoFin;
    choiceMsg.wizardSourceFilas = msg.filas ? msg.filas.slice() : [];
    // La tarjeta de confirmación construye su vista previa desde choiceMsg.filas;
    // sin esta copia la tabla aparece vacía tras elegir "Usar el estándar".
    choiceMsg.filas = msg.filas ? msg.filas.slice() : [];
    choiceMsg.preguntaOriginal = msg.preguntaOriginal;
    choiceMsg.sucursal = msg.sucursal || '';
    choiceMsg.vistaPreviaDatos = msg.vistaPreviaDatos;

    this._registrarMensaje(choiceMsg);
    this.scrollAlFinal();
  }

  elegirTablaEstandar(msg: MensajeChat): void {
    msg.modoEleccionTipo = false;
    this._wizIniciarConSugerido(msg);
  }

  private _wizIniciarConSugerido(choiceMsg: MensajeChat): void {
    choiceMsg.wizardElegido = true;
    const cols = choiceMsg.wizardSourceColumnas || [];
    const opts = choiceMsg.wizardSourceOpcionalesKeys || [];
    const grupos = this._agruparColumnas(cols, opts);
    const colsAutoincluidas: string[] = [];
    const preguntas: Array<{grupoKey: string; grupoColorClass: string; texto: string; opciones: any[]}> = [];
    const ID_PATS = ['linea', 'producto', 'cliente', 'nombre', 'codigo', 'sucursal', 'vendedor', 'marca', 'categoria'];
    const esIdentificador = (k: string) => { const c = k.toLowerCase(); return ID_PATS.some(p => c === p || c.startsWith(p + '_') || c.endsWith('_' + p)); };
    for (const g of grupos) {
      let gCols = g.columnas;
      if (g.key === 'texto') {
        colsAutoincluidas.push(...gCols.filter(c => esIdentificador(c)));
        gCols = gCols.filter(c => !esIdentificador(c));
      }
      if (gCols.length === 0) { continue; }
      const gFilt = {...g, columnas: gCols};
      if (gFilt.key.startsWith('extra_') || gFilt.columnas.length >= 2) {
        preguntas.push({grupoKey: gFilt.key, grupoColorClass: gFilt.colorClass,
          texto: this._generarTextoPregunta(gFilt), opciones: this._generarOpciones(gFilt)});
      } else {
        colsAutoincluidas.push(...gFilt.columnas);
      }
    }
    this._wiz = {
      choiceMsg,
      preguntas: preguntas.slice(0, 4),
      colsAutoincluidas,
      respuestas: {} as {[k: string]: string},
      ordenSeleccionado: '',
      _lastOrdenOpts: [] as any[],
      tituloSugerido: this._calcularTituloSugerido(choiceMsg.preguntaOriginal, choiceMsg.sucursal),
      tituloCustom: '',
      tipoGrafico: 'barras',
      preguntaOriginal: choiceMsg.preguntaOriginal,
      msgIndices: [] as number[],
    };
    // Auto-select suggested option for each question group
    for (const pq of this._wiz.preguntas) {
      const sug: any = pq.opciones.find((o: any) => o.sugerido);
      this._wiz.respuestas[pq.grupoKey] = sug ? sug.key : (pq.opciones[0] || {key: ''}).key;
    }
    const colsElegidas = this._wizColsElegidas();
    const ordOpts = this._wizCalcOrdenOpts(colsElegidas);
    const recOrd = ordOpts.find(o => o.sugerido);
    this._wiz.ordenSeleccionado = recOrd ? recOrd.key : (ordOpts[0] ? ordOpts[0].key : '');
    this._wiz._lastOrdenOpts = ordOpts;
    this._wizCrearConfirmacion();
  }

  private _wizIniciarConPlantilla(choiceMsg: MensajeChat): void {
    choiceMsg.wizardElegido = true;
    const cols = choiceMsg.wizardSourceColumnas || [];
    const opts = choiceMsg.wizardSourceOpcionalesKeys || [];
    const grupos = this._agruparColumnas(cols, opts);
    const colsAutoincluidas: string[] = [];
    const preguntas: Array<{grupoKey: string; grupoColorClass: string; texto: string; opciones: any[]}> = [];
    const ID_PATS = ['linea', 'producto', 'cliente', 'nombre', 'codigo', 'sucursal', 'vendedor', 'marca', 'categoria'];
    const esIdentificador = (k: string) => { const c = k.toLowerCase(); return ID_PATS.some(p => c === p || c.startsWith(p + '_') || c.endsWith('_' + p)); };
    for (const g of grupos) {
      let gCols = g.columnas;
      if (g.key === 'texto') {
        colsAutoincluidas.push(...gCols.filter(c => esIdentificador(c)));
        gCols = gCols.filter(c => !esIdentificador(c));
      }
      if (gCols.length === 0) { continue; }
      const gFilt = {...g, columnas: gCols};
      if (gFilt.key.startsWith('extra_') || gFilt.columnas.length >= 2) {
        preguntas.push({grupoKey: gFilt.key, grupoColorClass: gFilt.colorClass,
          texto: this._generarTextoPregunta(gFilt), opciones: this._generarOpciones(gFilt)});
      } else {
        colsAutoincluidas.push(...gFilt.columnas);
      }
    }
    const plantilla = choiceMsg.plantillaDisponible;
    const diseno = (plantilla && plantilla.diseno) ? plantilla.diseno : null;
    const plantillaCols: string[] = (diseno && Array.isArray(diseno.columnas_seleccionadas))
      ? diseno.columnas_seleccionadas : [];
    const tipoGraficoRaw = (diseno && diseno.tipo_grafico) ? diseno.tipo_grafico : 'barras';
    const tipoGrafico = tipoGraficoRaw === 'puntos' ? 'barras' : tipoGraficoRaw;
    this._wiz = {
      choiceMsg,
      preguntas: preguntas.slice(0, 4),
      colsAutoincluidas,
      respuestas: {} as {[k: string]: string},
      ordenSeleccionado: '',
      _lastOrdenOpts: [] as any[],
      tituloSugerido: this._calcularTituloSugerido(choiceMsg.preguntaOriginal, choiceMsg.sucursal),
      tituloCustom: '',
      tipoGrafico,
      preguntaOriginal: choiceMsg.preguntaOriginal,
      msgIndices: [] as number[],
    };
    // For each question group, pick the option whose columns have most overlap with plantilla
    for (const pq of this._wiz.preguntas) {
      if (plantillaCols.length > 0) {
        let bestOpt = '';
        let bestScore = -1;
        for (const o of pq.opciones) {
          const oCols: string[] = o.columnas || [];
          const score = oCols.filter((c: string) => plantillaCols.includes(c)).length;
          if (score > bestScore) { bestScore = score; bestOpt = o.key; }
        }
        this._wiz.respuestas[pq.grupoKey] = bestOpt || pq.opciones[0].key;
      } else {
        const sug: any = pq.opciones.find((o: any) => o.sugerido);
        this._wiz.respuestas[pq.grupoKey] = sug ? sug.key : (pq.opciones[0] || {key: ''}).key;
      }
    }
    const colsElegidas = this._wizColsElegidas();
    const ordOpts = this._wizCalcOrdenOpts(colsElegidas);
    let matchedOrder = '';
    if (diseno && diseno.orden && diseno.orden.columna) {
      const match: any = ordOpts.find((o: any) => o.columna === diseno.orden.columna && o.desc === diseno.orden.desc);
      if (match) { matchedOrder = match.key; }
    }
    if (!matchedOrder) {
      const rec = ordOpts.find((o: any) => o.sugerido);
      matchedOrder = rec ? rec.key : (ordOpts[0] ? ordOpts[0].key : '');
    }
    this._wiz.ordenSeleccionado = matchedOrder;
    this._wiz._lastOrdenOpts = ordOpts;
    this._wizCrearConfirmacion();
  }

  private _postSilencioso(payload: any, textoOrig: string): void {
    if (this.consultando) { return; }
    this.consultando = true;
    this.http.post<any>(
      this.data.api.apiUrl + 'asistente/consultar/',
      payload,
      { withCredentials: true }
    ).subscribe(
      (r) => {
        this.consultando = false;
        const _nm = this.mapearRespuesta(r, textoOrig);
        if (!_nm.preguntaOriginal) { _nm.preguntaOriginal = textoOrig; }
        if (_nm.tipoRespuesta === 'vista_previa') {
          this.mensajes.forEach(m => { if (m.tipoRespuesta === 'vista_previa') { m.vistaPreviaAnterior = true; } });
        }
        this._registrarMensaje(_nm);
        this.scrollAlFinal();
      },
      (err: HttpErrorResponse) => {
        this.consultando = false;
        const errMsg = this.mapearError(err);
        errMsg.preguntaOriginal = textoOrig;
        this._registrarMensaje(errMsg);
        this.scrollAlFinal();
      }
    );
  }

  elegirMiPlantilla(msg: MensajeChat): void {
    msg.modoEleccionTipo = false;
    this._wizIniciarConPlantilla(msg);
  }

  elegirCrearNuevo(msg: MensajeChat): void {
    msg.modoEleccionTipo = false;
    this.enviarRespuesta('sí', null);
  }

  elegirArmarlo(msg: MensajeChat): void {
    this._wizIniciar(msg);
  }

  // ── Wizard v2: grupo-based conversation ──────────────────────────────────

  private _etiquetaCol(key: string): string {
    if (key === 'ganancia_neta') { return 'Venta neta (sin IGV)'; }
    return this.formatHeader(key);
  }

  /** Solo estas columnas pueden aportar a la fila TOTAL. Nunca identificadores. */
  private _esColumnaImporte(key: string): boolean {
    const c = (key || '').toLowerCase();
    const excluidas = ['ruc', 'dni', 'codigo', 'código', 'serie', 'numero', 'número', 'nro',
      'telefono', 'teléfono', 'celular', 'documen', 'clasepago', 'moneda', 'id',
      'fecha', 'anio', 'año', 'mes', 'dia', 'periodo', 'estado', 'vendedor',
      'porcentaje', 'variacion', 'diferencia', 'promedio', 'precio', 'costo', 'unitario'];
    if (excluidas.some(k => c.includes(k))) { return false; }
    return ['total', 'subtotal', 'igv', 'monto', 'importe', 'cantidad', 'saldo',
      'ganancia', 'neto', 'stock'].some(k => c.includes(k));
  }

  private _claseColumna(key: string, optSet: Set<string>): string {
    if (optSet.has(key)) { return 'extra'; }
    const c = key.toLowerCase();
    if (['fecha', 'dia', 'mes', 'semana', 'trimestre', 'periodo'].some(k => c.includes(k))) { return 'tiempo'; }
    if (c.startsWith('num_') || c.startsWith('stock_') || c.includes('cantidad') ||
        ['facturas', 'boletas', 'comprobantes', 'total_productos', 'con_stock', 'sin_stock', 'criticos', 'en_alerta'].includes(c)) { return 'cantidades'; }
    if (['igv', 'ganancia_neta', 'variacion_pct', 'porcentaje_total', 'porcentaje'].some(k => c.includes(k))) { return 'impuestos'; }
    if (['total_vendido', 'total_facturas', 'total_boletas', 'monto_total', 'monto', 'subtotal',
         'costo', 'precio_venta', 'valor_inventario', 'diferencia_mes'].some(k => c.includes(k))) { return 'montos'; }
    return 'texto';
  }

  private _agruparColumnas(cols: string[], opcionalesKeys: string[]): Array<{key: string; label: string; colorClass: string; columnas: string[]}> {
    const optSet = new Set(opcionalesKeys);
    const buckets: {[k: string]: string[]} = {tiempo: [], texto: [], cantidades: [], montos: [], impuestos: []};
    const extras: string[] = [];
    for (const col of cols) {
      const clase = this._claseColumna(col, optSet);
      if (clase === 'extra') { extras.push(col); } else { buckets[clase].push(col); }
    }
    const result: Array<{key: string; label: string; colorClass: string; columnas: string[]}> = [];
    if (buckets.tiempo.length)     { result.push({key: 'tiempo',     label: 'Tiempo',      colorClass: 'chip-wiz-tiempo',     columnas: buckets.tiempo}); }
    if (buckets.texto.length)      { result.push({key: 'texto',      label: 'Descripción', colorClass: 'chip-wiz-texto',      columnas: buckets.texto}); }
    if (buckets.cantidades.length) { result.push({key: 'cantidades', label: 'Cantidades',  colorClass: 'chip-wiz-cantidades', columnas: buckets.cantidades}); }
    if (buckets.montos.length)     { result.push({key: 'montos',     label: 'Montos',      colorClass: 'chip-wiz-montos',     columnas: buckets.montos}); }
    if (buckets.impuestos.length)  { result.push({key: 'impuestos',  label: 'Impuestos',   colorClass: 'chip-wiz-impuestos',  columnas: buckets.impuestos}); }
    for (const col of extras) {
      result.push({key: 'extra_' + col, label: 'Extra', colorClass: 'chip-wiz-extras', columnas: [col]});
    }
    return result;
  }

  private _generarOpciones(grupo: {key: string; columnas: string[]}): Array<{key: string; label: string; detail: string; columnas: string[]; sugerido: boolean}> {
    const cols = grupo.columnas;
    const etqs = cols.map(c => this._etiquetaCol(c));
    if (grupo.key.startsWith('extra_')) {
      return [
        {key: 'no', label: 'No, gracias', detail: 'No incluir esta columna', columnas: [], sugerido: true},
        {key: 'si', label: 'Sí, agregar ' + etqs[0], detail: '', columnas: cols.slice(), sugerido: false},
      ];
    }
    const plural = cols.length === 2 ? 'las dos' : 'todas';
    const detalle = etqs.length <= 4 ? etqs.join(', ') : etqs.slice(0, 3).join(', ') + '…';
    const opts: Array<{key: string; label: string; detail: string; columnas: string[]; sugerido: boolean}> = [
      {key: 'todas', label: 'Sí, ' + plural, detail: detalle, columnas: cols.slice(), sugerido: true},
    ];
    if (cols.length <= 4) {
      for (let i = 0; i < cols.length; i++) {
        opts.push({key: 'solo_' + cols[i], label: 'Solo ' + etqs[i], detail: '', columnas: [cols[i]], sugerido: false});
      }
    }
    opts.push({key: 'ninguna', label: 'Ninguna', detail: 'No incluir este grupo', columnas: [], sugerido: false});
    return opts;
  }

  private _generarTextoPregunta(grupo: {key: string; columnas: string[]}): string {
    const etqs = grupo.columnas.map(c => this._etiquetaCol(c));
    const listar = (arr: string[]) =>
      arr.length <= 3
        ? arr.slice(0, -1).join(', ') + (arr.length > 1 ? ' y ' : '') + arr[arr.length - 1]
        : arr.slice(0, 3).join(', ') + ' y más';
    if (grupo.key.startsWith('extra_')) { return '¿Quieres agregar ' + (etqs[0] || 'esta columna') + '?'; }
    const textos: {[k: string]: string} = {
      cantidades: '¿Quieres ver ' + listar(etqs) + '?',
      montos:     '¿Quieres ver los montos de ' + listar(etqs) + '?',
      impuestos:  '¿Quieres incluir ' + listar(etqs) + '?',
      tiempo:     '¿Qué período de tiempo quieres ver — ' + listar(etqs) + '?',
      texto:      '¿Qué información de ' + listar(etqs) + ' quieres incluir?',
    };
    return textos[grupo.key] || '¿Qué columnas de ' + grupo.key + ' quieres incluir?';
  }

  private _resumenGrupado(vp: any, columnas: string[]): string | null {
    const ID_MAP: {[k: string]: string} = {
      linea: 'líneas', categoria: 'categorías', sucursal: 'sucursales',
      producto: 'productos', vendedor: 'vendedores', marca: 'marcas', cliente: 'clientes',
    };
    const ALERT_COLS = ['criticos', 'en_alerta', 'sin_stock'];
    const cols = (columnas || []).map(c => c.toLowerCase());
    if (ALERT_COLS.some(a => cols.includes(a))) { return null; }
    const idKey = Object.keys(ID_MAP).find(k => cols.includes(k));
    if (!idKey) { return null; }
    const stockCol = columnas.find(c => c.toLowerCase().startsWith('stock_') || c.toLowerCase() === 'con_stock');
    if (!stockCol) { return null; }
    const plural = ID_MAP[idKey];
    const nLineas = vp.total_filas !== undefined && vp.total_filas !== null ? vp.total_filas : 0;
    const parts: string[] = [`${nLineas} ${plural}`];
    const totalStock = vp.totales && vp.totales[stockCol] !== undefined ? vp.totales[stockCol] : null;
    if (totalStock !== undefined && totalStock !== null) {
      parts.push(Number(totalStock).toLocaleString('es-PE') + ' unidades en stock');
    }
    const primFila = Array.isArray(vp.primeras_filas) ? vp.primeras_filas[0] : null;
    const colsVis: string[] = Array.isArray(vp.columnas_visibles) ? vp.columnas_visibles : [];
    if (primFila) {
      const idIdx = colsVis.findIndex(c => c.toLowerCase() === idKey);
      const stIdx = colsVis.indexOf(stockCol);
      if (idIdx >= 0 && stIdx >= 0) {
        const idVal = primFila[idIdx] !== undefined && primFila[idIdx] !== null ? primFila[idIdx] : '';
        const stVal = Number(primFila[stIdx]).toLocaleString('es-PE');
        parts.push('mayor: ' + idVal + ' (' + stVal + ')');
      }
    }
    return parts.join(' · ');
  }

  private _wizCalcOrdenOpts(cols: string[]): Array<{key: string; label: string; detail: string; columna: string; desc: boolean; sugerido: boolean}> {
    const MONEY = ['total_vendido', 'total_facturas', 'total_boletas', 'igv', 'ganancia_neta',
                   'monto_total', 'subtotal', 'costo', 'precio_venta', 'valor_inventario', 'diferencia_mes'];
    const DATE  = ['fecha', 'dia', 'mes', 'semana', 'periodo', 'trimestre'];
    const COUNT = ['num_facturas', 'num_boletas', 'num_comprobantes', 'facturas', 'boletas', 'comprobantes',
                   'cantidad', 'total_productos', 'con_stock', 'sin_stock', 'criticos', 'en_alerta'];
    const ID_PATS = ['linea', 'producto', 'cliente', 'nombre', 'codigo', 'sucursal', 'vendedor', 'marca', 'categoria'];
    const opts: Array<{key: string; label: string; detail: string; columna: string; desc: boolean; sugerido: boolean; prio: number}> = [];
    for (const col of cols) {
      const c = col.toLowerCase();
      const etq = this._etiquetaCol(col);
      const isMoney = MONEY.some(k => c.includes(k)) || c.startsWith('stock_');
      const isDate  = DATE.some(k => c.includes(k));
      const isCount = COUNT.some(k => c === k) || c.startsWith('num_') || c.includes('cantidad');
      const isId    = !isDate && !isMoney && !isCount &&
                      ID_PATS.some(p => c === p || c.startsWith(p + '_') || c.endsWith('_' + p));
      if (isDate)  { opts.push({key: col + '_desc', label: 'Por ' + etq, detail: 'del más reciente al más antiguo', columna: col, desc: true,  sugerido: false, prio: 1}); }
      if (isMoney) { opts.push({key: col + '_desc', label: 'Por ' + etq, detail: 'de mayor a menor',                columna: col, desc: true,  sugerido: false, prio: 2}); }
      if (isCount) { opts.push({key: col + '_desc', label: 'Por ' + etq, detail: 'de mayor a menor',                columna: col, desc: true,  sugerido: false, prio: 3}); }
      if (isId)    { opts.push({key: col + '_asc',  label: 'Por ' + etq, detail: 'de A a Z',                        columna: col, desc: false, sugerido: false, prio: 10}); }
    }
    opts.sort((a: any, b: any) => a.prio - b.prio);
    if (opts.length === 0 && cols.length > 0) {
      opts.push({key: cols[0] + '_asc', label: 'Por ' + this._etiquetaCol(cols[0]), detail: 'de A a Z', columna: cols[0], desc: false, sugerido: false, prio: 10});
    }
    const top3 = opts.slice(0, 3);
    if (top3.length > 0) { top3[0].sugerido = true; }
    return top3;
  }

  _wizIniciar(choiceMsg: MensajeChat): void {
    choiceMsg.modoEleccionTipo = false;
    choiceMsg.wizardElegido = true;
    const cols = choiceMsg.wizardSourceColumnas || [];
    const opts = choiceMsg.wizardSourceOpcionalesKeys || [];
    const grupos = this._agruparColumnas(cols, opts);
    const colsAutoincluidas: string[] = [];
    const preguntas: Array<{grupoKey: string; grupoColorClass: string; texto: string; opciones: any[]}> = [];
    const ID_PATS = ['linea', 'producto', 'cliente', 'nombre', 'codigo', 'sucursal', 'vendedor', 'marca', 'categoria'];
    const esIdentificador = (k: string) => { const c = k.toLowerCase(); return ID_PATS.some(p => c === p || c.startsWith(p + '_') || c.endsWith('_' + p)); };
    for (const g of grupos) {
      let gCols = g.columnas;
      if (g.key === 'texto') {
        const idCols = gCols.filter(c => esIdentificador(c));
        gCols = gCols.filter(c => !esIdentificador(c));
        colsAutoincluidas.push(...idCols);
      }
      if (gCols.length === 0) { continue; }
      const gFilt = {...g, columnas: gCols};
      if (gFilt.key.startsWith('extra_') || gFilt.columnas.length >= 2) {
        preguntas.push({grupoKey: gFilt.key, grupoColorClass: gFilt.colorClass,
          texto: this._generarTextoPregunta(gFilt), opciones: this._generarOpciones(gFilt)});
      } else {
        colsAutoincluidas.push(...gFilt.columnas);
      }
    }
    this._wiz = {
      choiceMsg,
      preguntas: preguntas.slice(0, 4),
      colsAutoincluidas,
      respuestas: {} as {[k: string]: string},
      ordenSeleccionado: '',
      _lastOrdenOpts: [] as any[],
      tituloSugerido: this._calcularTituloSugerido(choiceMsg.preguntaOriginal, choiceMsg.sucursal),
      tituloCustom: '',
      tipoGrafico: '',
      preguntaOriginal: choiceMsg.preguntaOriginal,
      msgIndices: [] as number[],
    };
    this._wizCrearPregunta(0);
  }

  private _wizCrearPregunta(idx: number): void {
    if (!this._wiz) { return; }
    if (idx >= this._wiz.preguntas.length) { this._wizCrearOrden(); return; }
    const pq = this._wiz.preguntas[idx];
    const qMsg = new MensajeChat();
    qMsg.tipo = 'assistant';
    qMsg.wizardPaso = 10 + idx;
    qMsg.texto = pq.texto;
    qMsg.wizardGrupoOpciones = pq.opciones;
    const sug: any = pq.opciones.find((o: any) => o.sugerido);
    qMsg.wizardGrupoOpcionSeleccionada = sug ? sug.key : (pq.opciones[0] || {key: ''}).key;
    qMsg.wizardGrupoActivo = true;
    this._wiz.msgIndices[idx] = this.mensajes.length;
    this._registrarMensaje(qMsg);
    this.scrollAlFinal();
  }

  _wizResponderGrupo(qMsg: MensajeChat, opcionKey: string): void {
    if (!this._wiz) { return; }
    const paso = qMsg.wizardPaso - 10;
    const pq = this._wiz.preguntas[paso];
    if (opcionKey === 'ninguna') {
      const simResp = {...this._wiz.respuestas, [pq.grupoKey]: 'ninguna'};
      let groupCols = 0;
      for (const p of this._wiz.preguntas) {
        const resKey = simResp[p.grupoKey];
        const usedKey = resKey || ((p.opciones.find((o: any) => o.sugerido) || p.opciones[0] || {key: ''}).key);
        const opt2: any = p.opciones.find((o: any) => o.key === usedKey);
        if (opt2) { groupCols += opt2.columnas.length; }
      }
      if (groupCols === 0) {
        qMsg.wizardGrupoActivo = false;
        qMsg.wizardGrupoOpcionSeleccionada = 'ninguna';
        const ningunaMsg = new MensajeChat();
        ningunaMsg.tipo = 'user';
        ningunaMsg.texto = 'Ninguna';
        ningunaMsg.esRespuestaWizard = true;
        this._registrarMensaje(ningunaMsg);
        const errMsg = new MensajeChat();
        errMsg.tipo = 'assistant';
        errMsg.texto = 'El reporte necesita al menos una columna. Por favor elige al menos una opción.';
        this._registrarMensaje(errMsg);
        this._wizCrearPregunta(paso);
        return;
      }
    }
    qMsg.wizardGrupoActivo = false;
    qMsg.wizardGrupoOpcionSeleccionada = opcionKey;
    this._wiz.respuestas[pq.grupoKey] = opcionKey;
    const opt: any = pq.opciones.find((o: any) => o.key === opcionKey);
    const userMsg = new MensajeChat();
    userMsg.tipo = 'user';
    userMsg.texto = opt ? opt.label : opcionKey;
    userMsg.esRespuestaWizard = true;
    userMsg.wizardRespuestaPasoIdx = paso;
    this._registrarMensaje(userMsg);
    this._wiz.pregActual = paso + 1;
    this._wizCrearPregunta(paso + 1);
  }

  _wizEditarPaso(userBubble: MensajeChat): void {
    if (!this._wiz) { return; }
    const paso = userBubble.wizardRespuestaPasoIdx;
    const bubbleIdx = this.mensajes.indexOf(userBubble);
    if (bubbleIdx < 0) { return; }
    this.mensajes.splice(bubbleIdx, this.mensajes.length - bubbleIdx);
    const qIdx = this._wiz.msgIndices[paso];
    if (typeof qIdx === 'number' && qIdx < this.mensajes.length) {
      this.mensajes.splice(qIdx, this.mensajes.length - qIdx);
    }
    for (let i = paso; i < this._wiz.preguntas.length; i++) {
      delete this._wiz.respuestas[this._wiz.preguntas[i].grupoKey];
    }
    this._wiz.ordenSeleccionado = '';
    this._wiz.msgIndices = this._wiz.msgIndices.slice(0, paso);
    this._wiz.pregActual = paso;
    this._wizCrearPregunta(paso);
  }

  private _wizCrearOrden(): void {
    if (!this._wiz) { return; }
    const cols = this._wizColsElegidas();
    const opts = this._wizCalcOrdenOpts(cols);
    if (opts.length === 0) { this._wiz.ordenSeleccionado = ''; this._wizCrearConfirmacion(); return; }
    const ordMsg = new MensajeChat();
    ordMsg.tipo = 'assistant';
    ordMsg.wizardPaso = 20;
    ordMsg.texto = '¿Cómo quieres ordenar el reporte?';
    ordMsg.wizardOpcionesOrden = opts as any;
    const rec = opts.find(o => o.sugerido);
    ordMsg.wizardOrdenSeleccionado = rec ? rec.key : opts[0].key;
    ordMsg.wizardGrupoActivo = true;
    this._wiz.msgIndices[this._wiz.preguntas.length] = this.mensajes.length;
    this._registrarMensaje(ordMsg);
    this.scrollAlFinal();
  }

  _wizResponderOrden(ordMsg: MensajeChat, key: string): void {
    if (!this._wiz) { return; }
    ordMsg.wizardOrdenSeleccionado = key;
    ordMsg.wizardGrupoActivo = false;
    this._wiz.ordenSeleccionado = key;
    this._wiz._lastOrdenOpts = ordMsg.wizardOpcionesOrden || [];
    const opt: any = (ordMsg.wizardOpcionesOrden || []).find((o: any) => o.key === key);
    const userMsg = new MensajeChat();
    userMsg.tipo = 'user';
    userMsg.texto = opt ? opt.label + ' — ' + opt.detail : key;
    userMsg.esRespuestaWizard = true;
    userMsg.wizardRespuestaPasoIdx = this._wiz.preguntas.length;
    this._registrarMensaje(userMsg);
    this._wizCrearPreguntaGrafico();
  }

  private _wizColsElegidas(): string[] {
    if (!this._wiz) { return []; }
    const cols: string[] = [...this._wiz.colsAutoincluidas];
    for (const pq of this._wiz.preguntas) {
      const resKey = this._wiz.respuestas[pq.grupoKey];
      const usedKey = resKey || ((pq.opciones.find((o: any) => o.sugerido) || pq.opciones[0] || {key: ''}).key);
      const opt: any = pq.opciones.find((o: any) => o.key === usedKey);
      if (opt) { cols.push(...opt.columnas); }
    }
    return cols;
  }

  private _wizBuildChips(cols: string[]): Array<{label: string; colorClass: string}> {
    const optSet = new Set<string>();
    return cols.map(key => {
      const clase = this._claseColumna(key, optSet);
      const colorMap: {[k: string]: string} = {
        tiempo: 'chip-wiz-tiempo', cantidades: 'chip-wiz-cantidades', montos: 'chip-wiz-montos',
        impuestos: 'chip-wiz-impuestos', texto: 'chip-wiz-texto', extra: 'chip-wiz-extras',
      };
      return {label: this._etiquetaCol(key), colorClass: colorMap[clase] || 'chip-wiz-texto'};
    });
  }

  colChipClass(msg: MensajeChat, col: string): string {
    const chip = (msg.wizardConfColChips || []).find((c: any) => this._etiquetaCol(col) === c.label || col === c.label);
    if (chip) { return 'th-wiz-' + chip.colorClass.replace('chip-wiz-', ''); }
    const optSet = new Set<string>();
    const clase = this._claseColumna(col, optSet);
    // 'extra' no tiene clase CSS propia; usa la misma paleta que el chip 'extras'.
    return 'th-wiz-' + (clase === 'extra' ? 'extras' : clase);
  }

  private _wizCrearConfirmacion(): void {
    if (!this._wiz) { return; }
    const cols = this._wizColsElegidas();
    if (cols.length === 0) { return; }   // Issue 2: skip empty card
    let ordenLabel = '';
    for (const m of this.mensajes) {
      if (m.wizardPaso === 20 && m.wizardOpcionesOrden) {
        const o: any = (m.wizardOpcionesOrden as any[]).find((x: any) => x.key === this._wiz.ordenSeleccionado);
        if (o) { ordenLabel = 'Ordenado: ' + o.label + ', ' + o.detail; break; }
      }
    }
    if (!ordenLabel && this._wiz._lastOrdenOpts) {
      const o: any = (this._wiz._lastOrdenOpts as any[]).find((x: any) => x.key === this._wiz.ordenSeleccionado);
      if (o) { ordenLabel = 'Ordenado: ' + o.label + ', ' + o.detail; }
    }
    const confMsg = new MensajeChat();
    confMsg.tipo = 'assistant';
    confMsg.wizardPaso = 30;
    confMsg.texto = 'Tu reporte está listo para generar';
    confMsg.wizardConfColChips = this._wizBuildChips(cols);
    confMsg.wizardConfCols = cols.slice();
    confMsg.colInfos = ((this._wiz.choiceMsg && this._wiz.choiceMsg.colInfos) || [])
      .map(c => ({ ...c, visible: cols.includes(c.key) }));
    confMsg.wizardConfOrdenLabel = ordenLabel;
    confMsg.wizardTituloSugerido = this._wiz.tituloSugerido;
    confMsg.wizardCambiandoTitulo = true;
    confMsg.wizardTituloCustom = this._wiz.tituloCustom || this._wiz.tituloSugerido;
    confMsg.wizardTipoGrafico = this._wiz.tipoGrafico || 'ninguno';
    // Build vistaPreviaDatos from source data (choiceMsg.vistaPreviaDatos OR filas / wizardSourceFilas)
    const choiceMsg = this._wiz.choiceMsg;
    const filasFuente: any[] = (choiceMsg && Array.isArray(choiceMsg.filas) && choiceMsg.filas.length)
      ? choiceMsg.filas
      : ((choiceMsg && Array.isArray(choiceMsg.wizardSourceFilas)) ? choiceMsg.wizardSourceFilas : []);
    let srcVP: any = choiceMsg ? choiceMsg.vistaPreviaDatos : null;
    if (!srcVP && filasFuente.length > 0) {
      // Conservar TODAS las columnas (incluidas las opcionales) para que al marcarlas
      // aparezcan de inmediato en la vista previa con sus valores y su total.
      const allCols: string[] = (choiceMsg && Array.isArray(choiceMsg.columnas)) ? choiceMsg.columnas.slice() : [];
      (confMsg.colInfos || []).forEach((c: any) => { if (allCols.indexOf(c.key) < 0) { allCols.push(c.key); } });
      const _srcFilas: any[] = filasFuente;
      const primeras = _srcFilas.slice(0, 5).map((row: any) => {
        const obj: any = {};
        if (Array.isArray(row)) {
          allCols.forEach((c: string, i: number) => { obj[c] = row[i]; });
        } else {
          allCols.forEach((c: string) => { obj[c] = row[c]; });
        }
        return obj;
      });
      const totales: any = {};
      const _optSet5 = new Set<string>();
      for (const c of allCols) {
        if (!this._esColumnaImporte(c)) { continue; }
        const idx = allCols.indexOf(c);
        const vals = _srcFilas.map((r: any) => Number(Array.isArray(r) ? r[idx] : r[c])).filter((n: number) => !isNaN(n));
        if (vals.length > 0 && vals.some((v: number) => v !== 0)) { totales[c] = vals.reduce((a: number, b: number) => a + b, 0); }
      }
      srcVP = { columnas_visibles: allCols, primeras_filas: primeras, totales, total_filas: filasFuente.length };
      // Mantener sincronizada la copia usada por el modo edición y el gráfico.
      if (choiceMsg && (!choiceMsg.filas || choiceMsg.filas.length === 0)) {
        choiceMsg.filas = filasFuente.slice();
      }
    }
    if (!srcVP) {
      // Sin filas no hay vista previa ni edición posible: solo aviso, sin tarjeta de wizard.
      const aviso = new MensajeChat();
      aviso.tipo = 'assistant';
      aviso.texto = 'No hay datos para previsualizar este reporte.';
      this._registrarMensaje(aviso);
      this.scrollAlFinal();
      return;
    }
    if (srcVP) {
      const vpCopy: any = { ...srcVP };
      // Ensure rows are objects (convert array rows to keyed objects)
      const vpCols: string[] = Array.isArray(srcVP.columnas_visibles) ? srcVP.columnas_visibles : cols;
      if (Array.isArray(srcVP.primeras_filas)) {
        vpCopy.primeras_filas = srcVP.primeras_filas.map((r: any) => {
          if (Array.isArray(r)) {
            const obj: any = {};
            vpCols.forEach((c: string, i: number) => { obj[c] = r[i]; });
            return obj;
          }
          return { ...r };
        });
        // Sort by chosen order
        let sortOpt: any = null;
        if (this._wiz._lastOrdenOpts) {
          sortOpt = (this._wiz._lastOrdenOpts as any[]).find((o: any) => o.key === this._wiz.ordenSeleccionado);
        }
        if (sortOpt && vpCopy.primeras_filas.length > 1) {
          const col: string = sortOpt.columna;
          const desc: boolean = sortOpt.desc;
          const parseVal = (v: any) => {
            if (v == null) { return ''; }
            const s = String(v);
            // dd/mm/yyyy → yyyymmdd for string sort
            const dm = s.match(/^(\d{1,2})\/(\d{1,2})\/(\d{2,4})$/);
            if (dm) { return dm[3].padStart(4, '0') + dm[2].padStart(2, '0') + dm[1].padStart(2, '0'); }
            return isNaN(Number(s)) ? s : Number(s);
          };
          vpCopy.primeras_filas.sort((a: any, b: any) => {
            const va = parseVal(a[col]);
            const vb = parseVal(b[col]);
            if (va < vb) { return desc ? 1 : -1; }
            if (va > vb) { return desc ? -1 : 1; }
            return 0;
          });
        }
      }
      confMsg.vistaPreviaDatos = vpCopy;
      this._wizCompletarColumnasVP(confMsg, this._wiz.choiceMsg);
      // Serie completa del reporte (todas las filas), no solo las 5 de la vista previa.
      const allColsVP: string[] = Array.isArray(vpCopy.columnas_visibles) ? vpCopy.columnas_visibles : cols;
      let chartCols: string[] = allColsVP.filter((c: string) => cols.indexOf(c) >= 0);
      if (chartCols.length === 0) { chartCols = allColsVP.slice(); }
      const chartRows: any[] = filasFuente.map((row: any) => {
        const obj: any = {};
        if (Array.isArray(row)) {
          allColsVP.forEach((c: string, i: number) => { obj[c] = row[i]; });
        } else {
          allColsVP.forEach((c: string) => { obj[c] = row[c]; });
        }
        return obj;
      });
      const parseNum = (v: any): number => {
        if (typeof v === 'number') { return v; }
        const n = Number(String(v == null ? '' : v).replace(/[^0-9.,-]/g, '').replace(/,/g, ''));
        return isNaN(n) ? NaN : n;
      };
      const labelCol = chartCols.find((c: string) => /fecha|date|dia|mes|periodo|semana/i.test(c)) || chartCols[0] || '';
      const numCols2 = chartCols.slice(1).filter((c: string) => {
        const sample = chartRows[0];
        return !!sample && !isNaN(parseNum(sample[c]));
      });
      const optSet3 = new Set<string>();
      const montosCol = numCols2.find((c: string) => this._claseColumna(c, optSet3) === 'montos');
      const valCol = montosCol || numCols2[0] || chartCols[1] || '';
      if (labelCol && valCol && chartRows.length > 0) {
        const labels = chartRows.map((r: any) => String(r[labelCol] !== undefined && r[labelCol] !== null ? r[labelCol] : ''));
        const valores = chartRows.map((r: any) => {
          const n = parseNum(r[valCol]);
          return isNaN(n) ? 0 : n;
        });
        const tg = confMsg.wizardTipoGrafico;
        const tipoGraf = (tg === 'lineas' || tg === 'comparacion') ? 'line' : 'bar';
        confMsg.graficoDatos = { labels, valores, tipo: tipoGraf, titulo: this._etiquetaCol(valCol) };
        confMsg.graficVisible = tg !== 'ninguno';
        confMsg.wizardGraficoDisponible = true;
      } else if (choiceMsg && choiceMsg.graficoDatos) {
        confMsg.graficoDatos = { ...choiceMsg.graficoDatos };
        confMsg.graficVisible = confMsg.wizardTipoGrafico !== 'ninguno';
        confMsg.wizardGraficoDisponible = true;
      }
    } else {
      confMsg.vistaPreviaDatos = null;
    }
    confMsg.periodoTipo   = choiceMsg ? choiceMsg.periodoTipo : null;
    confMsg.periodoInicio = choiceMsg ? choiceMsg.periodoInicio : null;
    confMsg.periodoFin    = choiceMsg ? choiceMsg.periodoFin : null;
    const colsSrc: string[] = ((choiceMsg && choiceMsg.columnas) || []).map((c: string) => c.toLowerCase());
    const esVentas = colsSrc.some((c: string) => c.includes('total_vendido') || c.includes('monto_total') || c.includes('venta'));
    const tieneComparacion = !!(confMsg.periodoTipo && esVentas);
    confMsg.vistaPreviaTipoGrafico = confMsg.wizardTipoGrafico || 'ninguno';
    confMsg.vistaPreviaGraficoOpciones = this._opcionesGrafico(tieneComparacion);
    if (!tieneComparacion) { confMsg.comparacionDatos = null; }
    this._registrarMensaje(confMsg);
    this.scrollAlFinal();
    if (confMsg.graficVisible) { this._scheduleChart(confMsg); }
    if (confMsg.wizardTipoGrafico === 'comparacion' && tieneComparacion) {
      this._cargarComparacionPara(confMsg, choiceMsg);
    }
  }

  // Asegura que la vista previa del wizard tenga valores y totales para TODAS las
  // columnas del reporte, incluidas las opcionales que llegan desmarcadas.
  private _wizCompletarColumnasVP(confMsg: MensajeChat, choiceMsg: MensajeChat): void {
    const vp = confMsg.vistaPreviaDatos;
    if (!vp || !Array.isArray(vp.primeras_filas)) { return; }
    const allCols: string[] = [];
    const srcCols: string[] = (choiceMsg && Array.isArray(choiceMsg.columnas)) ? choiceMsg.columnas : [];
    srcCols.forEach((c: string) => { if (allCols.indexOf(c) < 0) { allCols.push(c); } });
    (confMsg.colInfos || []).forEach((c: any) => { if (allCols.indexOf(c.key) < 0) { allCols.push(c.key); } });
    if (!Array.isArray(vp.columnas_visibles)) { vp.columnas_visibles = []; }
    allCols.forEach((c: string) => { if (vp.columnas_visibles.indexOf(c) < 0) { vp.columnas_visibles.push(c); } });

    const sourceFilas: any[] = (choiceMsg && Array.isArray(choiceMsg.filas)) ? choiceMsg.filas : [];
    const valorDe = (fila: any, c: string): any => {
      if (!fila) { return undefined; }
      if (Array.isArray(fila)) { const i = srcCols.indexOf(c); return i >= 0 ? fila[i] : undefined; }
      return fila[c];
    };
    vp.primeras_filas.forEach((fila: any, i: number) => {
      const src = sourceFilas[i];
      allCols.forEach((c: string) => {
        if (fila[c] === undefined || fila[c] === null) {
          const v = valorDe(fila, c);
          if (v !== undefined) { fila[c] = v; }
          else if (src) { const s = valorDe(src, c); if (s !== undefined) { fila[c] = s; } }
        }
      });
    });

    if (!vp.totales || typeof vp.totales !== 'object') { vp.totales = {}; }
    const filasTotales: any[] = sourceFilas.length > 0 ? sourceFilas : vp.primeras_filas;
    const optSet = new Set<string>();
    allCols.forEach((c: string) => {
      if (vp.totales[c] !== undefined && vp.totales[c] !== null) { return; }
      if (!this._esColumnaImporte(c)) { return; }
      const vals = filasTotales
        .map((r: any) => Number(String(valorDe(r, c) != null ? valorDe(r, c) : '').replace(/,/g, '')))
        .filter((n: number) => !isNaN(n));
      if (vals.length > 0 && vals.some((v: number) => v !== 0)) {
        vp.totales[c] = vals.reduce((a: number, b: number) => a + b, 0);
      }
    });
  }

  _wizCambiarGrafico(msg: MensajeChat, key: string): void {
    if (!msg) { return; }
    // En el editor del reporte conversacional _wiz no existe (se crea solo en
    // el flujo B0-B5). Antes esto hacía que "Gráfico ▼" no hiciera nada.
    if (!this._wiz) {
      this._wiz = {
        choiceMsg: msg,
        preguntas: [],
        respuestas: {},
        ordenSeleccionado: '',
        tipoGrafico: msg.wizardTipoGrafico || key,
        preguntaOriginal: msg.preguntaOriginal || '',
      };
    }
    this._wiz.tipoGrafico = key;
    msg.vistaPreviaGraficoDropdown = false;
    msg.wizardTipoGrafico = key;
    msg.vistaPreviaTipoGrafico = key;
    msg.wizardGraficoDisponible = true;
    if (msg.vistaPreviaDatos) { msg.vistaPreviaDatos.tipo_grafico = key; }
    msg.wizardGraficoOculto = false;
    this._sincronizarGraficoDesdeVistaPrevia(msg, key);
  }

  _wizToggleGraficoVisible(msg: MensajeChat): void {
    if (!msg.wizardGraficoDisponible) { return; }
    if (msg.wizardTipoGrafico === 'ninguno') {
      // "Mostrar gráfico" tras elegir "Sin gráfico" restaura el gráfico de barras.
      this._wizCambiarGrafico(msg, 'barras');
      return;
    }
    msg.wizardGraficoOculto = !msg.wizardGraficoOculto;
    if (!msg.wizardGraficoOculto && msg.graficoDatos) { this._scheduleChart(msg); }
  }

  _wizGenerarReporte(confMsg: MensajeChat): void {
    if (!this._wiz || confMsg.generandoReporte) { return; }
    // Estado único: las columnas visibles del menú son las que se generan.
    const cols = (confMsg.colInfos && confMsg.colInfos.length > 0)
      ? confMsg.colInfos.filter(c => c.visible).map(c => c.key)
      : this._wizColsElegidas();
    const titulo = (confMsg.wizardTituloCustom || '').trim() || confMsg.wizardTituloSugerido;
    const choiceMsg = this._wiz.choiceMsg;
    let colsConfig: {key: string; etiqueta: string}[] | null = null;
    if (confMsg.colInfos && confMsg.colInfos.length > 0) {
      colsConfig = confMsg.colInfos.filter(c => c.visible).map(c => ({key: c.key, etiqueta: c.etiqueta}));
    } else if (choiceMsg && choiceMsg.colInfos && choiceMsg.colInfos.length > 0) {
      const selSet = new Set<string>(cols);
      colsConfig = (choiceMsg.colInfos as any[])
        .filter((c: any) => selSet.has(c.key))
        .map((c: any) => ({key: c.key, etiqueta: c.etiqueta}));
    }
    if (!colsConfig || colsConfig.length === 0) {
      colsConfig = cols.map(c => ({key: c, etiqueta: this._etiquetaCol(c)}));
    }
    const tgElegido = this._wiz.tipoGrafico || 'ninguno';
    const esComparacion = tgElegido === 'comparacion';
    const tieneComparacion = !!(confMsg.comparacionDatos &&
      confMsg.comparacionDatos.valoresActual && confMsg.comparacionDatos.valoresActual.length >= 2);
    const disenoCfg: any = {
      titulo,
      tipo_grafico: esComparacion && !tieneComparacion ? 'lineas' : tgElegido,
    };
    if (esComparacion && tieneComparacion) {
      const cmp = confMsg.comparacionDatos;
      disenoCfg.comparacion = {
        labels: cmp.labelsDisplay || [],
        actual: cmp.valoresActual || [],
        anterior: cmp.valoresAnterior || [],
        label_actual: cmp.labelA || 'Período actual',
        label_anterior: cmp.labelB || 'Período anterior',
        // El backend valida estas claves; se envían también para mantener compatibilidad.
        label_a: cmp.labelA || 'Periodo actual',
        label_b: cmp.labelB || 'Periodo anterior'
      };
    }
    let ordenOpt: any = null;
    if (this._wiz._lastOrdenOpts && (this._wiz._lastOrdenOpts as any[]).length > 0) {
      ordenOpt = (this._wiz._lastOrdenOpts as any[]).find((o: any) => o.key === this._wiz.ordenSeleccionado);
    }
    if (!ordenOpt) {
      for (const m of this.mensajes) {
        if (m.wizardPaso === 20 && m.wizardOpcionesOrden) {
          ordenOpt = (m.wizardOpcionesOrden as any[]).find((o: any) => o.key === this._wiz.ordenSeleccionado);
          if (ordenOpt) { break; }
        }
      }
    }
    if (ordenOpt) { disenoCfg.orden = {columna: ordenOpt.columna, desc: ordenOpt.desc}; }
    confMsg.generandoReporte = true;
    this.wizardPendingTitulo = titulo;
    this.http.post<any>(
      this.data.api.apiUrl + 'asistente/consultar/',
      { pregunta: 'genéralo', accion: 'wizard_generar', columnas_config: colsConfig, diseno_config: disenoCfg },
      { withCredentials: true }
    ).subscribe(
      (r) => {
        confMsg.generandoReporte = false;
        // Ocultar por completo la tarjeta de confirmación: sin texto, sin gráfico
        // de 300px y sin menús abiertos. Queda sólo la tarjeta compacta del reporte.
        confMsg.wizardPaso = 0;
        confMsg.wizardOculto = true;
        confMsg.texto = '';
        confMsg.graficVisible = false;
        confMsg.wizardEditandoTabla = false;
        confMsg.mostrarMenuColumnas = false;
        confMsg.vistaPreviaGraficoDropdown = false;
        const nm = this.mapearRespuesta(r, 'genéralo');
        this._registrarMensaje(nm);
        this.scrollAlFinal();
      },
      (err: HttpErrorResponse) => {
        confMsg.generandoReporte = false;
        this.pushError(this.textoErrorHttp(err, 'No se pudo generar el reporte.'));
        this.scrollAlFinal();
      }
    );
  }

  private _wizCrearPreguntaGrafico(): void {
    if (!this._wiz) { return; }
    const cols: string[] = (this._wiz.choiceMsg && this._wiz.choiceMsg.wizardSourceColumnas) ? this._wiz.choiceMsg.wizardSourceColumnas : [];
    const DATE_PATS = /^(fecha|date|dia|dia_emision|fecha_emision|semana|mes|periodo|trimestre)/i;
    const tieneFecha = cols.some((c: string) => DATE_PATS.test(c)) ||
      (() => {
        const filas: any[] = (this._wiz.choiceMsg && this._wiz.choiceMsg.wizardSourceFilas) ? this._wiz.choiceMsg.wizardSourceFilas : [];
        if (filas.length === 0) { return false; }
        const sample = filas[0];
        const vals = Array.isArray(sample) ? sample : Object.values(sample);
        return vals.some((v: any) => typeof v === 'string' && /^\d{1,2}\/\d{1,2}\/\d{2,4}$/.test(v.trim()));
      })();
    // Solo se ofrece comparación si hay serie de fechas Y el backend detectó un periodo.
    const tieneComparacion = tieneFecha && !!(this._wiz.choiceMsg && this._wiz.choiceMsg.periodoTipo);
    const LABELS_PASO25: any = {
      barras:      { label: 'Barras (recomendado)',             recomendado: true  },
      comparacion: { label: 'Comparación con periodo anterior', recomendado: false },
    };
    const opciones = this._opcionesGrafico(tieneComparacion).map((o: any) => {
      const especial = LABELS_PASO25[o.key];
      return {
        key: o.key,
        label: especial ? especial.label : o.label,
        recomendado: especial ? especial.recomendado : false,
      };
    });
    const grafMsg = new MensajeChat();
    grafMsg.tipo = 'assistant';
    grafMsg.wizardPaso = 25;
    grafMsg.texto = '¿Quieres agregar un gráfico?';
    grafMsg.wizardGraficoOpciones = opciones;
    grafMsg.wizardTipoGrafico = opciones[0].key;
    grafMsg.wizardGraficoActivo = true;
    this._registrarMensaje(grafMsg);
    this.scrollAlFinal();
  }

  _wizResponderGrafico(grafMsg: MensajeChat, key: string): void {
    if (!this._wiz) { return; }
    grafMsg.wizardGraficoActivo = false;
    grafMsg.wizardTipoGrafico = key;
    this._wiz.tipoGrafico = key;
    const opt = (grafMsg.wizardGraficoOpciones || []).find((o: any) => o.key === key);
    const userMsg = new MensajeChat();
    userMsg.tipo = 'user';
    userMsg.texto = opt ? opt.label : key;
    userMsg.esRespuestaWizard = true;
    this._registrarMensaje(userMsg);
    this._wizCrearPreguntaDuda();
  }

  private _wizCrearPreguntaDuda(texto: string = '¿Tienes alguna duda antes de generar?'): void {
    if (!this._wiz) { return; }
    const dudaMsg = new MensajeChat();
    dudaMsg.tipo = 'assistant';
    dudaMsg.wizardPaso = 27;
    dudaMsg.texto = texto;
    dudaMsg.wizardDudaActiva = true;
    this._registrarMensaje(dudaMsg);
    this.scrollAlFinal();
  }

  _wizResponderDuda(dudaMsg: MensajeChat, si: boolean): void {
    if (!this._wiz) { return; }
    dudaMsg.wizardDudaActiva = false;
    const userMsg = new MensajeChat();
    userMsg.tipo = 'user';
    userMsg.texto = si ? 'Sí' : 'No';
    userMsg.esRespuestaWizard = true;
    this._registrarMensaje(userMsg);
    if (si) {
      const inputMsg = new MensajeChat();
      inputMsg.tipo = 'assistant';
      inputMsg.wizardPaso = 28;
      inputMsg.texto = 'Escribe tu duda abajo y pulsa Enviar.';
      this._registrarMensaje(inputMsg);
      this.wizEsperaDuda = true;
      this.scrollAlFinal();
    } else {
      this._wizCrearConfirmacion();
    }
  }

  _wizEnviarDuda(inputMsg: MensajeChat): void {
    if (!this._wiz || !(inputMsg.wizardDudaTexto || '').trim()) { return; }
    inputMsg.wizardDudaActiva = false;
    const duda = inputMsg.wizardDudaTexto.trim();
    this._wizProcesarDuda(duda);
  }

  private _wizEnviarDudaMain(duda: string): void {
    if (!this._wiz || !duda.trim()) { return; }
    this.wizEsperaDuda = false;
    this._wizProcesarDuda(duda);
  }

  private _wizProcesarDuda(duda: string): void {
    const userMsg = new MensajeChat();
    userMsg.tipo = 'user';
    userMsg.texto = duda;
    userMsg.esRespuestaWizard = true;
    this._registrarMensaje(userMsg);
    const cambioResp = this._wizAplicarCambio(duda);
    const cols = this._wizColsElegidas();
    const respuesta = cambioResp || this._wizResponderContexto(duda, cols);
    const respMsg = new MensajeChat();
    respMsg.tipo = 'assistant';
    respMsg.texto = respuesta;
    this._registrarMensaje(respMsg);
    this._wizCrearPreguntaDuda('¿Tienes otra duda?');
  }

  private _wizAplicarCambio(duda: string): string | null {
    if (!this._wiz) { return null; }
    const d = duda.toLowerCase();
    // Order change: "ordena por X" / "orden X"
    const ordenMatch = d.match(/(?:ordena(?:r)?|orden)\s+(?:por\s+)?(.+)/);
    if (ordenMatch) {
      const keyword = ordenMatch[1].trim();
      for (const m of this.mensajes) {
        if (m.wizardPaso === 20 && m.wizardOpcionesOrden) {
          const opt: any = (m.wizardOpcionesOrden as any[]).find(
            (o: any) => o.label.toLowerCase().includes(keyword) || (o.columna || '').toLowerCase().includes(keyword)
          );
          if (opt) {
            this._wiz.ordenSeleccionado = opt.key;
            return `Listo. El reporte se ordenará por: ${opt.label}.`;
          }
        }
      }
    }
    // Graph type change
    if (/sin\s+gr[aá]fico|quita.*gr[aá]fico|elimina.*gr[aá]fico/.test(d)) {
      this._wiz.tipoGrafico = 'ninguno';
      return 'Listo. Se quitará el gráfico.';
    }
    if (/\bbarras?\b/.test(d)) {
      this._wiz.tipoGrafico = 'barras';
      return 'Listo. El gráfico será de barras.';
    }
    if (/\bl[ií]neas?\b/.test(d)) {
      this._wiz.tipoGrafico = 'lineas';
      return 'Listo. El gráfico será de líneas.';
    }
    if (/comparaci[oó]n|periodo anterior|semana pasada|mes pasado/.test(d)) {
      this._wiz.tipoGrafico = 'comparacion';
      return 'Listo. Se agregará la comparación con el periodo anterior.';
    }
    return null;
  }

  private _wizResponderContexto(duda: string, cols: string[]): string {
    const d = duda.toLowerCase();
    const colLabels = cols.map((c: string) => this._etiquetaCol(c)).join(', ');

    // Definiciones de conceptos
    if (/venta\s+neta|ganancia\s+neta/.test(d)) {
      return 'La Venta neta (sin IGV) es el monto cobrado al cliente menos el impuesto IGV. Es el ingreso real de la empresa antes de impuestos.';
    }
    if (/\bigv\b|impuesto/.test(d)) {
      return 'El IGV (Impuesto General a las Ventas) es el 18% que se aplica sobre el precio de venta. Es el impuesto al consumo en Perú.';
    }
    if (/total\s+vendido|monto\s+total/.test(d)) {
      return 'El Total vendido es el monto total cobrado al cliente, incluyendo IGV. Es la suma de todos los importes de venta del período.';
    }
    if (/comprobante/.test(d)) {
      return 'Los Comprobantes son todos los documentos de venta emitidos: facturas + boletas. Es la cantidad total de operaciones realizadas.';
    }
    if (/\bfactura/.test(d)) {
      return 'Las Facturas son comprobantes emitidos a empresas o personas con RUC. Permiten al cliente usar el IGV como crédito fiscal.';
    }
    if (/\bboleta/.test(d)) {
      return 'Las Boletas son comprobantes para consumidores finales (personas naturales sin RUC). No permiten crédito fiscal.';
    }

    // Cambios de configuración
    if (/quita.*igv|elimina.*igv|sin\s+igv|no.*igv/.test(d)) {
      const igvCols = cols.filter(c => /igv/i.test(c));
      if (igvCols.length === 0) {
        return 'El IGV no está incluido en las columnas seleccionadas actualmente.';
      }
      // Remove IGV from _wiz state
      for (const pq of this._wiz.preguntas) {
        if (pq.grupoKey === 'impuestos') { this._wiz.respuestas['impuestos'] = 'ninguna'; }
      }
      return 'Listo, se quitó el IGV del reporte.';
    }
    if (/quita.*ganancia|elimina.*ganancia|sin\s+ganancia/.test(d)) {
      for (const pq of this._wiz.preguntas) {
        if (pq.grupoKey === 'impuestos') { this._wiz.respuestas['impuestos'] = 'ninguna'; }
      }
      return 'Listo, se quitó la Venta neta del reporte.';
    }

    // Info sobre columnas/configuración
    if (/columna|campo|dato|incluye|incluir|qu[eé]\s+tiene/.test(d)) {
      return `El reporte incluirá: ${colLabels || 'las columnas seleccionadas'}.`;
    }
    if (/orden|ordenar|sort/.test(d)) {
      const ord = this._wiz.ordenSeleccionado || 'ninguno';
      return `El reporte se ordenará por: ${ord}.`;
    }
    if (/título|titulo|nombre/.test(d)) {
      return `El título será: "${this._wiz.tituloCustom || this._wiz.tituloSugerido}". Puedes cambiarlo en la tarjeta de confirmación.`;
    }
    if (/gráfico|grafico|chart/.test(d)) {
      const tg = this._wiz.tipoGrafico || 'ninguno';
      return `El gráfico seleccionado es: ${tg}. Puedes cambiarlo aquí: escribe "barras", "líneas" o "sin gráfico".`;
    }
    return `El reporte contendrá: ${colLabels || 'las columnas seleccionadas'}. ¿Tienes alguna otra duda?`;
  }

  _wizEditarTabla(confMsg: MensajeChat): void {
    if (!this._wiz) { return; }
    confMsg.wizardEditandoTabla = true;
    confMsg.wizardEditColsSet = (confMsg.colInfos && confMsg.colInfos.length > 0)
      ? confMsg.colInfos.filter(c => c.visible).map(c => c.key)
      : (confMsg.wizardConfCols || []).slice();
    this.scrollAlFinal();
  }

  _wizToggleEditCol(confMsg: MensajeChat, colKey: string): void {
    const set = confMsg.wizardEditColsSet || [];
    const idx = set.indexOf(colKey);
    if (idx >= 0) { set.splice(idx, 1); } else { set.push(colKey); }
    confMsg.wizardEditColsSet = set.slice();
  }

  _wizTerminarEdicion(confMsg: MensajeChat): void {
    if (!this._wiz) { return; }
    confMsg.wizardEditandoTabla = false;
    const cols = (confMsg.colInfos && confMsg.colInfos.length > 0)
      ? confMsg.colInfos.filter(c => c.visible).map(c => c.key)
      : (confMsg.wizardEditColsSet && confMsg.wizardEditColsSet.length
          ? confMsg.wizardEditColsSet.slice()
          : this._wizColsElegidas());
    confMsg.wizardConfColChips = this._wizBuildChips(cols);
    confMsg.wizardConfCols = cols.slice();
    confMsg.wizardEditColsSet = cols.slice();
    confMsg.wizardTipoGrafico = this._wiz.tipoGrafico || 'ninguno';
    this.scrollAlFinal();
  }

  _wizReiniciar(confMsg: MensajeChat): void {
    if (!this._wiz) { return; }
    const firstQIdx = this._wiz.msgIndices[0];
    if (typeof firstQIdx === 'number' && firstQIdx <= this.mensajes.length) {
      this.mensajes.splice(firstQIdx, this.mensajes.length - firstQIdx);
    }
    if (this._wiz.choiceMsg) { this._wiz.choiceMsg.modoEleccionTipo = true; }
    this._wiz = null;
    this.scrollAlFinal();
  }

  _wizUsarSugerido(msg: MensajeChat): void {
    if (!this._wiz) { return; }
    msg.wizardGrupoActivo = false;
    const paso = msg.wizardPaso >= 20 ? this._wiz.preguntas.length : msg.wizardPaso - 10;
    for (let i = paso; i < this._wiz.preguntas.length; i++) {
      const pq = this._wiz.preguntas[i];
      const sug: any = pq.opciones.find((o: any) => o.sugerido);
      if (sug) { this._wiz.respuestas[pq.grupoKey] = sug.key; }
    }
    const colsElegidas = this._wizColsElegidas();
    const ordOpts = this._wizCalcOrdenOpts(colsElegidas);
    const recOrd = ordOpts.find(o => o.sugerido);
    this._wiz.ordenSeleccionado = recOrd ? recOrd.key : (ordOpts[0] ? ordOpts[0].key : '');
    this._wiz._lastOrdenOpts = ordOpts;
    this._wizCrearConfirmacion();
  }

  // ── Guardar plantilla tras wizard ─────────────────────────────────────────

  guardarPlantillaWizard(msg: MensajeChat): void {
    if (!msg.plantillaDataParaGuardar) { return; }
    msg.plantillaGuardada = null;
    const pd = msg.plantillaDataParaGuardar;
    this.http.post<any>(
      this.data.api.apiUrl + 'asistente/plantillas/guardar/',
      { firma: pd.firma, nombre: pd.nombre, categoria: pd.categoria, pregunta: pd.pregunta, diseno: pd.diseno },
      { withCredentials: true }
    ).subscribe(
      (r) => {
        msg.plantillaGuardada = !!(r && r.success);
        msg.ofrecerGuardarPlantilla = false;
      },
      () => {
        msg.plantillaGuardada = false;
        msg.ofrecerGuardarPlantilla = false;
      }
    );
  }

  omitirGuardarPlantilla(msg: MensajeChat): void {
    msg.ofrecerGuardarPlantilla = false;
    msg.plantillaGuardada = false;
  }

  toggleGraficoVP(msg: MensajeChat, event: Event): void {
    event.stopPropagation();
    msg.vistaPreviaGraficoDropdown = !msg.vistaPreviaGraficoDropdown;
  }

  seleccionarGraficoVP(msg: MensajeChat, key: string): void {
    msg.vistaPreviaTipoGrafico = key;
    msg.wizardTipoGrafico = key;
    msg.vistaPreviaGraficoDropdown = false;
    msg.wizardGraficoDisponible = true;
    if (msg.vistaPreviaDatos) { msg.vistaPreviaDatos.tipo_grafico = key; }
    this._sincronizarGraficoDesdeVistaPrevia(msg, key);
  }

  // Reemplaza los datos de una tarjeta de vista previa ya visible por los de una
  // respuesta del backend con el mismo log_id (cambio de gráfico por chat).
  private _actualizarVistaPreviaEnSitio(dest: MensajeChat, nm: MensajeChat): void {
    dest.vistaPreviaDatos = nm.vistaPreviaDatos;
    dest.colInfos = nm.colInfos;
    dest.vistaPreviaTipoGrafico = nm.vistaPreviaTipoGrafico;
    dest.vistaPreviaGraficoOpciones = nm.vistaPreviaGraficoOpciones;
    if (nm.periodoInicio) { dest.periodoInicio = nm.periodoInicio; }
    if (nm.periodoFin) { dest.periodoFin = nm.periodoFin; }
    if (nm.periodoTipo) { dest.periodoTipo = nm.periodoTipo; }
    dest.wizardTituloSugerido = (nm.vistaPreviaDatos && nm.vistaPreviaDatos.titulo) || dest.wizardTituloSugerido;
    dest.wizardTipoGrafico = nm.vistaPreviaTipoGrafico || 'ninguno';
    dest.wizardGraficoDisponible = (nm.vistaPreviaGraficoOpciones || []).length > 0;
    dest.wizardTablaOculta = false;
    this._sincronizarGraficoDesdeVistaPrevia(
      dest,
      nm.vistaPreviaTipoGrafico || dest.wizardTipoGrafico || 'ninguno'
    );
  }

  // La fuente explícita del gráfico es vistaPreviaDatos.serie_grafico. Antes se
  // dependía de primeras_filas/columnas y la función podía salir antes de usar la
  // serie, dejando graficoDatos en null aunque el backend enviara los datos.
  private _sincronizarGraficoDesdeVistaPrevia(msg: MensajeChat, tipo?: string): void {
    if (!msg) { return; }
    // Si el reporte estaba en comparación, conservar las dos series al pasar
    // a barras o líneas (el backend reenvía serie_grafico.comparacion).
    const _cmpPrevioReporte = (msg.comparacionDatos && !msg.comparacionDatos.esLibre)
      ? msg.comparacionDatos : null;
    const vp: any = msg.vistaPreviaDatos;
    const elegido = String(tipo || (vp && vp.tipo_grafico) || msg.vistaPreviaTipoGrafico
      || msg.wizardTipoGrafico || 'ninguno').trim().toLowerCase();
    const sinGrafico = elegido === '' || elegido === 'ninguno' || elegido === 'sin' || elegido === 'none';
    if (!vp || sinGrafico) {
      msg.graficoDatos = null;
      msg.graficVisible = false;
      msg.graficSinDatos = false;
      msg.wizardGraficoActivo = false;
      msg.comparacionDatos = null;
      msg.comparacionError = null;
      msg.comparacionCargando = false;
      return;
    }

    const serie: any = vp.serie_grafico;
    // El backend puede entregar la comparación ya armada en vista_previa.comparacion.
    const cmpFuente: any = vp.comparacion || (serie && serie.comparacion);
    if (!serie || !Array.isArray(serie.labels) || serie.labels.length === 0) {
      this._buildVistaPreviaChartDesdeFilas(msg, elegido);
      if (elegido === 'comparacion' && cmpFuente) {
        const cmpSolo = this._comparacionDesdeSerieVP({ comparacion: cmpFuente });
        if (cmpSolo) {
          msg.comparacionDatos = cmpSolo;
          msg.comparacionError = null;
        }
      }
      return;
    }

    msg.graficoDatos = this._prepararGrafico({
      labels: serie.labels.slice(),
      valores: (Array.isArray(serie.valores) ? serie.valores : [])
        .map((v: any) => { const n = Number(v); return isNaN(n) ? 0 : n; }),
      tipo: this._tipoChartVP(elegido),
      titulo: serie.titulo || '',
    });
    msg.vistaPreviaTipoGrafico = elegido;
    msg.wizardTipoGrafico = elegido;
    msg.wizardGraficoDisponible = true;
    msg.wizardGraficoActivo = true;
    msg.graficVisible = true;
    msg.graficSinDatos = false;
    msg.comparacionCargando = false;

    if (elegido === 'comparacion' || (_cmpPrevioReporte && cmpFuente)) {
      const cmp = this._comparacionDesdeSerieVP({ comparacion: cmpFuente });
      if (cmp) {
        msg.comparacionDatos = cmp;
        msg.comparacionError = null;
      } else {
        msg.comparacionDatos = null;
        this._cargarComparacionPara(msg, msg);
        return;
      }
    } else {
      msg.comparacionDatos = null;
      msg.comparacionError = null;
    }
    this._scheduleChart(msg);
  }

  private _comparacionDesdeSerieVP(serie: any): any {
    const cmp: any = serie && serie.comparacion;
    if (!cmp) { return null; }
    // El backend envía actual/anterior como listas (comparación de dos meses);
    // las respuestas antiguas usaban objetos con { valores, fechas }.
    const actual: any = cmp.actual || {};
    const anterior: any = cmp.anterior || {};
    const valoresFuenteA = Array.isArray(cmp.actual) ? cmp.actual : actual.valores;
    const valoresFuenteB = Array.isArray(cmp.anterior) ? cmp.anterior : anterior.valores;
    const etiquetas: any = cmp.labels_display || cmp.labelsDisplay || cmp.labels;
    const labelsDisplay: string[] = Array.isArray(etiquetas)
      ? etiquetas.slice().map((x: any) => String(x))
      : (Array.isArray(actual.fechas) ? actual.fechas.slice() : []);
    // null = día aún no ocurrido: se conserva para que Chart.js corte la serie.
    const mapSerie = (arr: any): any[] => (Array.isArray(arr) ? arr : [])
      .map((v: any) => {
        if (v === null || v === undefined || v === '') { return null; }
        const n = Number(v);
        return isNaN(n) ? null : n;
      });
    const valoresActual: any[] = mapSerie(valoresFuenteA);
    const valoresAnterior: any[] = mapSerie(valoresFuenteB);
    if (!labelsDisplay.length || !valoresActual.length) { return null; }
    const totalActual = cmp.total_actual !== undefined && cmp.total_actual !== null
      ? Number(cmp.total_actual) || 0
      : valoresActual.reduce((a: number, b: any) => a + (b || 0), 0);
    const totalAnterior = cmp.total_anterior !== undefined && cmp.total_anterior !== null
      ? Number(cmp.total_anterior) || 0
      : valoresAnterior.reduce((a: number, b: any) => a + (b || 0), 0);
    const fechasA = cmp.fechas_actual || actual.fechas || etiquetas || [];
    const fechasB = cmp.fechas_anterior || anterior.fechas || etiquetas || [];
    const tabla = cmp.tabla_variacion || cmp.tablaVariacion || null;
    return {
      labelsDisplay,
      fechasActual: Array.isArray(fechasA) ? fechasA.slice().map((x: any) => String(x)) : labelsDisplay.slice(),
      valoresActual,
      fechasAnterior: Array.isArray(fechasB) ? fechasB.slice().map((x: any) => String(x)) : labelsDisplay.slice(),
      valoresAnterior,
      totalActual,
      totalAnterior,
      labelA: cmp.label_a || cmp.label_actual || cmp.labelA || 'Actual',
      labelB: cmp.label_b || cmp.label_anterior || cmp.labelB || 'Anterior',
      tablaVariacion: tabla
        ? { columnas: Array.isArray(tabla.columnas) ? tabla.columnas.slice() : [],
            filas: Array.isArray(tabla.filas) ? tabla.filas.slice() : [] }
        : null,
    };
  }

  private _tipoChartVP(tipo: string): string {
    const t = String(tipo || '').toLowerCase();
    if (t === 'lineas' || t === 'lineal' || t === 'line' || t === 'comparacion') { return 'line'; }
    if (t === 'puntos') { return 'puntos'; }
    if (t === 'barras_h' || t === 'horizontalbar') { return 'horizontalBar'; }
    return 'bar';
  }

  private _buildVistaPreviaChart(msg: MensajeChat, tipo: string): void {
    if (msg && msg.vistaPreviaDatos && msg.vistaPreviaDatos.serie_grafico) {
      this._sincronizarGraficoDesdeVistaPrevia(msg, tipo);
      return;
    }
    this._buildVistaPreviaChartDesdeFilas(msg, tipo);
  }

  private _buildVistaPreviaChartDesdeFilas(msg: MensajeChat, tipo: string): void {
    if (tipo === 'ninguno' || tipo === 'sin' || !msg.vistaPreviaDatos) {
      msg.graficoDatos = null;
      msg.graficVisible = false;
      msg.wizardGraficoActivo = false;
      return;
    }
    const datos = msg.vistaPreviaDatos;
    const cols: string[] = datos.columnas_seleccionadas || datos.columnas_visibles || datos.columnas || [];
    const rawFilas: any[] = datos.primeras_filas || [];
    if (!rawFilas.length || !cols.length) { msg.graficVisible = false; return; }
    // Convert array rows to objects keyed by column name
    const filas: any[] = rawFilas.map((row: any) => {
      if (!Array.isArray(row)) { return row; }
      const obj: any = {};
      cols.forEach((c: string, i: number) => { obj[c] = row[i]; });
      return obj;
    });
    const labelCol = cols.find((c: string) => /fecha|date|dia|mes|periodo/i.test(c)) || cols[0];
    const numCol = cols.find((c: string) => {
      if (c === labelCol) { return false; }
      const v = filas[0][c];
      return v !== null && v !== '' && !isNaN(parseFloat(String(v)));
    });
    if (!numCol) { msg.graficVisible = false; return; }
    const labels: string[] = filas.map((r: any) => String(r[labelCol] != null ? r[labelCol] : ''));
    const valores: number[] = filas.map((r: any) => {
      const v = r[numCol];
      return typeof v === 'number' ? v : parseFloat(String(v).replace(/[^0-9.-]/g, '')) || 0;
    });
    msg.graficoDatos = this._prepararGrafico({
      labels, valores,
      tipo: this._tipoChartVP(tipo),
      titulo: this._etiquetaCol(numCol),
    });
    msg.vistaPreviaTipoGrafico = tipo;
    msg.wizardTipoGrafico = tipo;
    msg.wizardGraficoDisponible = true;
    msg.wizardGraficoActivo = true;
    msg.graficVisible = true;
    msg.graficSinDatos = false;
    if (tipo === 'comparacion') {
      this._cargarComparacionPara(msg, msg);
    } else {
      msg.comparacionDatos = null;
      msg.comparacionError = null;
      this._scheduleChart(msg);
    }
  }

  private _calcularTituloSugerido(pregunta: string, sucursal: string = ''): string {
    if (!pregunta) { return 'Mi reporte'; }
    let t = pregunta.trim().replace(/\?+$/, '').trim();
    // Strip leading filler verbs/phrases (case-insensitive, with optional accents)
    const fillerPhrases = [
      'como nos fue con', 'como nos fue en', 'como nos fue', 'como le fue',
      'muestrame cuanto', 'muestrame', 'mostrame', 'dime cuanto', 'dime la', 'dime el', 'dime los', 'dime las', 'dime',
      'quiero ver', 'quiero saber', 'quiero un reporte de', 'quiero el reporte de', 'quiero', 'quisiera',
      'necesito ver', 'necesito saber', 'necesito',
      'dame', 'pasame', 'pasame',
      'cuanto fue', 'cuantos fueron', 'cuantas fueron', 'cuanto', 'cuantos', 'cuantas',
      'que tal estuvo', 'que tal fue', 'que tal', 'como estuvo',
      'puedes darme', 'puedes mostrarme', 'puedes decirme',
      'quienes son mis', 'quien es mi', 'quienes son',
      'me muestra la', 'me muestra el', 'me muestra los', 'me muestra las', 'me muestra',
    ];
    const normalize = (s: string) => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
    const tn = normalize(t);
    for (const fp of fillerPhrases) {
      if (tn.startsWith(normalize(fp) + ' ')) {
        t = t.slice(fp.length + 1).trim();
        break;
      }
    }
    // Capitalize first letter of key topic words
    const TOPIC_MAP: {[k: string]: string} = {
      'venta': 'Ventas', 'ventas': 'Ventas', 'factura': 'Facturas', 'facturas': 'Facturas',
      'boleta': 'Boletas', 'boletas': 'Boletas', 'comprobante': 'Comprobantes', 'comprobantes': 'Comprobantes',
      'stock': 'Stock', 'inventario': 'Inventario', 'pedido': 'Pedidos', 'pedidos': 'Pedidos',
      'cliente': 'Clientes', 'clientes': 'Clientes', 'producto': 'Productos', 'productos': 'Productos',
    };
    const firstWord = t.split(' ')[0].toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');
    if (TOPIC_MAP[firstWord]) {
      t = TOPIC_MAP[firstWord] + t.slice(t.split(' ')[0].length);
    }
    // Fix missing accents
    const _A: {[k: string]: string} = {
      'dia': 'día', 'dias': 'días',
      'numero': 'número', 'numeros': 'números',
      'periodo': 'período', 'periodos': 'períodos',
      'mes': 'mes', 'meses': 'meses',
      'ano': 'año', 'anos': 'años',
      'segun': 'según', 'tambien': 'también',
      'linea': 'línea', 'lineas': 'líneas',
      'codigo': 'código', 'codigos': 'códigos',
      'semana': 'semana', 'semanas': 'semanas',
    };
    t = t.replace(/[a-záéíóúüñ]+/gi, w => _A[w.toLowerCase()] !== undefined ? _A[w.toLowerCase()] : w);
    t = t.charAt(0).toUpperCase() + t.slice(1);
    if (sucursal) { const nombre = sucursal.replace(/^Sucursal\s+/i, ''); t = t + ' \u2013 Sucursal ' + nombre; }
    return t.slice(0, 80) || 'Mi reporte';
  }

  private scrollAlFinal() {
    setTimeout(() => {
      let el = null;
      if (this.chatBox && this.chatBox.nativeElement) {
        el = this.chatBox.nativeElement;
      } else if (this.elRef && this.elRef.nativeElement) {
        el = this.elRef.nativeElement.querySelector('.chat-box');
      }
      if (el) {
        el.scrollTop = el.scrollHeight;
      }
    }, 50);
  }
}
