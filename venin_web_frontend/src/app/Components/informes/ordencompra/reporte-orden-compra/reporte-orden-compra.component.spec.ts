import { async, ComponentFixture, TestBed } from '@angular/core/testing';

import { ReporteOrdenCompraComponent } from './reporte-orden-compra.component';

describe('ReporteOrdenCompraComponent', () => {
  let component: ReporteOrdenCompraComponent;
  let fixture: ComponentFixture<ReporteOrdenCompraComponent>;

  beforeEach(async(() => {
    TestBed.configureTestingModule({
      declarations: [ ReporteOrdenCompraComponent ]
    })
    .compileComponents();
  }));

  beforeEach(() => {
    fixture = TestBed.createComponent(ReporteOrdenCompraComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
