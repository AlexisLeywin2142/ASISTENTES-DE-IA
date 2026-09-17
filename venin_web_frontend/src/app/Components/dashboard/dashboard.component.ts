import { Component, OnInit } from '@angular/core';
import { DataService } from 'src/app/Service/data.service';
import { Chart } from 'chart.js';

@Component({
  selector: 'app-dashboard',
  templateUrl: './dashboard.component.html',
  styleUrls: ['./dashboard.component.css']
})
export class DashboardComponent implements OnInit {
  chartVentasDiarias: any;  // Variable para el primer gráfico
  chartVentasMetodoPago: any;
  charTopVentasMes: any;
  chartStockProductos: any;
  chartVentasMensuales: any;
  totalVentas: number = 0;
  cantidadVentas: number = 0;

  public today = new Date();
  public selectedMonth: string = ''; // Mes seleccionado
  public filtroProducto: string = 'todos'; // Filtro de producto para ventas recientes
  public filtroMetodo: string = 'todos'; // Filtro de método de pago para ventas recientes
  public ventasRecientes: any[] = []; // Datos de ventas recientes
  public metodosPago: any[] = []; // Métodos de pago disponibles
  public meses = [
    { nombre: 'Enero', valor: '01' },
    { nombre: 'Febrero', valor: '02' },
    { nombre: 'Marzo', valor: '03' },
    { nombre: 'Abril', valor: '04' },
    { nombre: 'Mayo', valor: '05' },
    { nombre: 'Junio', valor: '06' },
    { nombre: 'Julio', valor: '07' },
    { nombre: 'Agosto', valor: '08' },
    { nombre: 'Septiembre', valor: '09' },
    { nombre: 'Octubre', valor: '10' },
    { nombre: 'Noviembre', valor: '11' },
    { nombre: 'Diciembre', valor: '12' }
    // Agrega más meses según necesites
  ];

  // Datos recibidos (simulados como ejemplo)
  public DataSetByDay = [];
  public DataSetByPayMethod = [];
  public DaysList = [];
  public SalesByDay = [];
  stockProductos: any[] = [];
  constructor(private data: DataService) { }
  ngOnInit(): void {
    this.selectedMonth = (this.today.getMonth() + 1).toString()
    this.GetData();

  }

  GetData() {
    // this.GetVentasDiarias()
    this.GetMetodosPago()
    const payload = {
      sucursal: this.data.getSucursalId(),
      mes: this.selectedMonth,
      producto: this.filtroProducto,
      metodo: this.filtroMetodo
    };

    this.GetVentasMensuales(payload)
    this.GetVentasPorMetodo(payload)
    this.GetVentasRecientes(payload)
    this.GetTopVentasMes(payload)
    this.GetStockProductos(payload)
  }

  GetMetodosPago() {
    this.data.GetSimple('mediopago').subscribe(
      (data: any[]) => {
        this.metodosPago = data;
        console.log("Metodos de pago obtenidos: ", this.metodosPago);
      },
      (error) => console.error('Error obteniendo métodos de pago:', error)
    );
  }

  GetVentasDiarias(payload: any) {
    this.DataSetByDay = []
    this.data.GetFromValue('dashboard', 'ventasdiarias', this.selectedMonth).subscribe(
      (data) => {
        console.log("Ventas diarias obtenidas: ", data);

        this.DataSetByDay = data

        const { labels, values } = this.processSalesDataForFullMonth(this.DataSetByDay, +this.selectedMonth, this.today.getFullYear());
        this.DaysList = labels
        this.SalesByDay = values
        this.GraficoVentasDiarias(labels, values);
      },
      (error) => console.error(error)
    )
  }

  GetVentasMensuales(payload: any) {
    this.data.Post('dashboard/ventasmensuales', payload).subscribe(
      (data: { mes: string; ventas: number }[]) => {
        console.log("Ventas mensuales obtenidas: ", data);

        const labels = data.map(item => item.mes);
        const values = data.map(item => item.ventas);

        this.GraficoVentasMensuales(labels, values);
      },
      (error) => console.error(error)
    );
  }

  GetVentasRecientes(payload: any) {

    this.data.Post('dashboard/ventasrecientes', payload).subscribe(
      (data: any[]) => {
        this.ventasRecientes = data;
        console.log("Ventas recientes: ", data);
        this.totalVentas = this.ventasRecientes.reduce((sum, venta) => sum + venta.total, 0);
        this.cantidadVentas = this.ventasRecientes.length;

      },
      (error) => console.error('Error obteniendo ventas recientes:', error)
    );
  }

  GetVentasPorMetodo(payload: any) {
    this.DataSetByDay = []
    this.data.Post('dashboard/ventasmetodos', payload).subscribe(
      (data) => {
        console.log("data obtenida", data);

        this.DataSetByPayMethod = data

        const { labels, values, colors } = this.processSalesDataForPaymentMethod(this.DataSetByPayMethod);
        console.log("datos para ventas por metodo de pago", labels, values);

        this.GraficoVentasPorMetodo(labels, values, colors);
      },
      (error) => console.error(error)
    )
  }

  GetTopVentasMes(payload: any) {
    this.data.Post('dashboard/topventasmes', payload).subscribe(
      (data) => {
        console.log("data obtenida", data);


        this.GraficoTopVentasMes(data.labels, data.values);
      },
      (error) => console.error(error)
    )
  }

  GetStockProductos(payload: any) {
    this.data.Post('dashboard/stockproductos', payload).subscribe(
      (data) => {
        console.log("data obtenida", data);
        this.processStockData(data);

        // this.GraficoStockProductos(data.labels, data.values);
      },
      (error) => console.error(error)
    )
  }


  GraficoVentasMensuales(labels: string[], values: number[]): void {
    if (this.chartVentasMensuales) {
      this.chartVentasMensuales.destroy();
    }

    this.chartVentasMensuales = new Chart('ventasChart', {
      type: 'line',  // ← Cambio a línea
      data: {
        labels,
        datasets: [
          {
            label: 'Ventas (S/)',
            data: values,
            borderColor: '#3b82f6',
            backgroundColor: 'rgba(59, 130, 246, 0.1)',
            tension: 0.4,
            fill: true,
            borderWidth: 2
          }
        ]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: {
          yAxes: [{
            ticks: {
              beginAtZero: true,
              callback: function (value) {
                return value;  // Mostrar "45k", "52k", etc.
              }
            }
          }],
          xAxes: [{
            ticks: {
              fontSize: 10
            }
          }]
        },
        legend: {
          display: false
        },
        title: {
          display: true,
          text: 'Ventas por Mes (S/)',
          fontSize: 14,
          fontColor: '#333'
        }
      }
    });
  }

  processSalesDataForFullMonth(
    data: { fecha: string; totaldia: number }[],
    month: number,
    year: number
  ) {

    // Crear un objeto con todos los días del mes inicializados en 0
    const daysInMonth = new Date(year, month, 0).getDate(); // Obtener número de días del mes
    const salesByDay: { [key: string]: number } = {};

    // Inicializar todos los días del mes en 0
    for (let day = 1; day <= daysInMonth; day++) {
      const formattedDay = `${year}-${String(month).padStart(2, '0')}-${String(day).padStart(2, '0')}`;
      salesByDay[formattedDay] = 0;
    }

    // Sumar las ventas de los datos recibidos
    data.forEach((item) => {
      if (salesByDay[item.fecha] !== undefined) {
        salesByDay[item.fecha] += item.totaldia;
      }
    });

    // Extraer las etiquetas y valores para el gráfico
    const labels = Object.keys(salesByDay);
    const values = Object.values(salesByDay);

    console.log("data emitida", salesByDay);

    return { labels, values };
  }


  processSalesDataForPaymentMethod(data: { metodo: string; totalfactu: number }[]): { labels: string[]; values: number[]; colors: string[] } {
    // Normalizar: conservar "MN" o "ME" si aparecen, pero quitar todo lo que venga después (case-insensitive).
    const labels = data.map(item => {
      const raw = String(item.metodo || '');
      // Si hay "MN" o "ME", conservar esa sigla y eliminar lo que venga después.
      let normalized = raw.replace(/(\bMN\b|\bME\b).*$/i, '$1');
      // Si no hubo MN/ME, o por seguridad, quitar números al final y recortar espacios.
      normalized = normalized.replace(/\s*\d+$/g, '').trim();
      return normalized;
    });

    const values = data.map(item => Number(item.totalfactu) || 0);

    // Generar colores rotativos para cada label (paleta corta que se repite)
    const palette = [
      '#3b82f6', '#10b981', '#f59e0b', '#8b5cf6', '#ef4444',
      '#06b6d4', '#f472b6', '#a3a3a3', '#60a5fa', '#f97316'
    ];
    const colors = labels.map((_, i) => palette[i % palette.length]);

    return { labels, values, colors };
  }

  // Crear gráfico de barras
  GraficoVentasDiarias(labels: string[], values: number[]): void {
    if (this.chartVentasDiarias) {
      this.chartVentasDiarias.destroy();
    }

    this.chartVentasDiarias = new Chart('ventasChart', {
      type: 'bar',
      data: {
        labels, // Fechas (Días del mes)
        datasets: [
          {
            label: 'Ventas Diarias (S/)',
            data: values, // Ventas totales
            backgroundColor: 'rgba(75, 192, 192, 0.6)',
            borderColor: 'rgba(75, 192, 192, 1)',
            borderWidth: 1
          }
        ]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: {
          xAxes: [
            {
              ticks: {
                autoSkip: false
              }
            }
          ],
          yAxes: [
            {
              ticks: {
                beginAtZero: true
              }
            }
          ]
        },
        legend: {
          display: false,  // Esto desactiva la leyenda
        },
        title: {
          display: true,
          text: 'Ventas Diarias (S/)', // Título personalizado para el gráfico
          fontSize: 18,
          fontColor: '#333'
        }
      }
    });
  }

  GraficoVentasPorMetodo(labels: string[], values: number[], colors: string[]): void {
    if (this.chartVentasMetodoPago) {
      this.chartVentasMetodoPago.destroy();
    }

    this.chartVentasMetodoPago = new Chart('ventasMetodoPagoChart', {
      type: 'doughnut',
      data: {
        labels: labels,
        datasets: [{
          data: values,
          backgroundColor: colors,
          borderColor: '#ffffff',
          borderWidth: 2
        }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        cutoutPercentage: 50, // Chart.js v2
        legend: {
          position: 'bottom',
          labels: {
            boxWidth: 12,
            fontSize: 9
          }
        },
        tooltips: {
          callbacks: {
            label: function (tooltipItem, data) {
              const dataset = data.datasets[tooltipItem.datasetIndex];
              const currentValue = dataset.data[tooltipItem.index];
              const label = data.labels[tooltipItem.index] || '';
              return label + ': S/ ' + Number(currentValue).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
            }
          }
        }
      }
    });
  }

  GraficoTopVentasMes(labels: string[], values: number[]): void {
    if (this.charTopVentasMes) {
      this.charTopVentasMes.destroy();
    }

    this.charTopVentasMes = new Chart('TopVentasChart', {
      type: 'bar',
      data: {
        labels: labels,
        datasets: [
          {
            label: 'Cantidad',
            data: values,
            backgroundColor: '#10b981',
            borderWidth: 0
          }
        ]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        legend: {
          display: false
        },
        scales: {
          yAxes: [
            {
              ticks: {
                beginAtZero: true,
                fontSize: 10,
                stepSize: 1
              }
            }
          ],
          xAxes: [
            {
              ticks: {
                display: false  // <-- oculta las etiquetas del eje X
              },
              gridLines: {
                display: false  // opcional: oculta las líneas de la cuadrícula vertical
              }
            }
          ]
        },
        title: {
          display: true,
          text: [
            '10 Productos más vendidos de ' + this.meses.find(function (mes) { return mes.valor === this.selectedMonth; }.bind(this)).nombre,
            'en unidades físicas'
          ],
          fontSize: 14,
          fontColor: '#333'
        },
        tooltips: {
          callbacks: {
            label: function (tooltipItem, data) {
              var v = tooltipItem.yLabel !== undefined ? tooltipItem.yLabel : tooltipItem.value;
              return data.datasets[tooltipItem.datasetIndex].label + ': ' + v;
            }
          }
        },
        hover: {
          animationDuration: 200
        }
      }
    });
  }

  GraficoStockProductos(labels: string[], values: number[]): void {
    if (this.chartStockProductos) {
      this.chartStockProductos.destroy();
    }

    this.chartStockProductos = new Chart('StockProductos', {
      type: 'bar',
      data: {
        labels, // Fechas (Días del mes)
        datasets: [
          {
            label: 'Unidades',
            data: values, // Ventas totales
            backgroundColor: [
              'rgba(255, 99, 132, 0.2)',
              'rgba(255, 159, 64, 0.2)',
              'rgba(255, 205, 86, 0.2)',
              'rgba(75, 192, 192, 0.2)',
              'rgba(54, 162, 235, 0.2)',
              'rgba(153, 102, 255, 0.2)',
              'rgba(201, 203, 207, 0.2)'
            ],
            borderColor: [
              'rgb(255, 99, 132)',
              'rgb(255, 159, 64)',
              'rgb(255, 205, 86)',
              'rgb(75, 192, 192)',
              'rgb(54, 162, 235)',
              'rgb(153, 102, 255)',
              'rgb(201, 203, 207)'
            ],
            borderWidth: 1
          }
        ]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: {
          xAxes: [
            {
              ticks: {
                autoSkip: false
              }
            }
          ],
          yAxes: [
            {
              ticks: {
                beginAtZero: true
              }
            }
          ]
        },
        legend: {
          display: false,  // Esto desactiva la leyenda
        },
        title: {
          display: true,
          text: [
            `Stock de Productos`,
            'en unidades físicas'
          ], // Título personalizado para el gráfico
          fontSize: 18,
          fontColor: '#333'
        }
      }
    });
  }

  processStockData(data: any) {
    const maxValue = Math.max(...data.values);
    
    this.stockProductos = data.labels.map((label: string, index: number) => {
        return {
            nombre: label,
            saldo: data.values[index],
            movimiento: data.movimientos_mes[index],
            porcentaje: (data.values[index] / maxValue) * 100
        };
    });
}

  aplicarFiltros() {
    const payload = {
      sucursal: this.data.getSucursalId(),
      mes: this.selectedMonth,
      producto: this.filtroProducto,
      metodo: this.filtroMetodo
    };

    this.GetVentasMensuales(payload)
    this.GetVentasPorMetodo(payload)
    this.GetVentasRecientes(payload)
    this.GetTopVentasMes(payload)
    this.GetStockProductos(payload)
  }

  getBadgeClass(metodo: string): string {
    switch (metodo.toLowerCase()) {
      case 'efectivo': return 'badge-efectivo';
      default: return 'badge-tarjeta';
    }
  }
}
