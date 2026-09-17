import { async, ComponentFixture, TestBed } from '@angular/core/testing';

import { ReporteSolRequerimientoComponent } from './reporte-sol-requerimiento.component';

describe('ReporteSolRequerimientoComponent', () => {
  let component: ReporteSolRequerimientoComponent;
  let fixture: ComponentFixture<ReporteSolRequerimientoComponent>;

  beforeEach(async(() => {
    TestBed.configureTestingModule({
      declarations: [ ReporteSolRequerimientoComponent ]
    })
    .compileComponents();
  }));

  beforeEach(() => {
    fixture = TestBed.createComponent(ReporteSolRequerimientoComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
