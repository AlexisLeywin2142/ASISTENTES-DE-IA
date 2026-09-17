import { async, ComponentFixture, TestBed } from '@angular/core/testing';

import { PrintFacturaA4Component } from './print-factura-a4.component';

describe('PrintFacturaA4Component', () => {
  let component: PrintFacturaA4Component;
  let fixture: ComponentFixture<PrintFacturaA4Component>;

  beforeEach(async(() => {
    TestBed.configureTestingModule({
      declarations: [ PrintFacturaA4Component ]
    })
    .compileComponents();
  }));

  beforeEach(() => {
    fixture = TestBed.createComponent(PrintFacturaA4Component);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
