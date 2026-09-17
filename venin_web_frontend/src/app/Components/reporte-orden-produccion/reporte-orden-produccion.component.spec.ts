import { async, ComponentFixture, TestBed } from '@angular/core/testing';

import { ReporteOrdenProduccionComponent } from './reporte-orden-produccion.component';

describe('ReporteOrdenProduccionComponent', () => {
  let component: ReporteOrdenProduccionComponent;
  let fixture: ComponentFixture<ReporteOrdenProduccionComponent>;

  beforeEach(async(() => {
    TestBed.configureTestingModule({
      declarations: [ ReporteOrdenProduccionComponent ]
    })
    .compileComponents();
  }));

  beforeEach(() => {
    fixture = TestBed.createComponent(ReporteOrdenProduccionComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
