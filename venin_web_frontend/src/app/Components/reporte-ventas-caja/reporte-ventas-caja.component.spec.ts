import { async, ComponentFixture, TestBed } from '@angular/core/testing';

import { ReporteVentasCajaComponent } from './reporte-ventas-caja.component';

describe('ReporteVentasCajaComponent', () => {
  let component: ReporteVentasCajaComponent;
  let fixture: ComponentFixture<ReporteVentasCajaComponent>;

  beforeEach(async(() => {
    TestBed.configureTestingModule({
      declarations: [ ReporteVentasCajaComponent ]
    })
    .compileComponents();
  }));

  beforeEach(() => {
    fixture = TestBed.createComponent(ReporteVentasCajaComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
