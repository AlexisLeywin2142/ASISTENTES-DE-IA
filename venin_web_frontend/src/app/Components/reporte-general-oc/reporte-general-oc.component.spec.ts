import { async, ComponentFixture, TestBed } from '@angular/core/testing';

import { ReporteGeneralOCComponent } from './reporte-general-oc.component';

describe('ReporteGeneralOCComponent', () => {
  let component: ReporteGeneralOCComponent;
  let fixture: ComponentFixture<ReporteGeneralOCComponent>;

  beforeEach(async(() => {
    TestBed.configureTestingModule({
      declarations: [ ReporteGeneralOCComponent ]
    })
    .compileComponents();
  }));

  beforeEach(() => {
    fixture = TestBed.createComponent(ReporteGeneralOCComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
