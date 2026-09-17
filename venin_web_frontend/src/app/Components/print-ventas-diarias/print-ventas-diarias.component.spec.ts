import { async, ComponentFixture, TestBed } from '@angular/core/testing';

import { PrintVentasDiariasComponent } from './print-ventas-diarias.component';

describe('PrintVentasDiariasComponent', () => {
  let component: PrintVentasDiariasComponent;
  let fixture: ComponentFixture<PrintVentasDiariasComponent>;

  beforeEach(async(() => {
    TestBed.configureTestingModule({
      declarations: [ PrintVentasDiariasComponent ]
    })
    .compileComponents();
  }));

  beforeEach(() => {
    fixture = TestBed.createComponent(PrintVentasDiariasComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
