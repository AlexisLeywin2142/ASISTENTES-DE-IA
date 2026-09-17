import { async, ComponentFixture, TestBed } from '@angular/core/testing';

import { PrintCotizacionA4Component } from './print-cotizacion-a4.component';

describe('PrintCotizacionA4Component', () => {
  let component: PrintCotizacionA4Component;
  let fixture: ComponentFixture<PrintCotizacionA4Component>;

  beforeEach(async(() => {
    TestBed.configureTestingModule({
      declarations: [ PrintCotizacionA4Component ]
    })
    .compileComponents();
  }));

  beforeEach(() => {
    fixture = TestBed.createComponent(PrintCotizacionA4Component);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
