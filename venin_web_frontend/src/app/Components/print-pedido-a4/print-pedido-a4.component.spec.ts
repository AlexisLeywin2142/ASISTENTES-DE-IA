import { async, ComponentFixture, TestBed } from '@angular/core/testing';

import { PrintPedidoA4Component } from './print-pedido-a4.component';

describe('PrintPedidoA4Component', () => {
  let component: PrintPedidoA4Component;
  let fixture: ComponentFixture<PrintPedidoA4Component>;

  beforeEach(async(() => {
    TestBed.configureTestingModule({
      declarations: [ PrintPedidoA4Component ]
    })
    .compileComponents();
  }));

  beforeEach(() => {
    fixture = TestBed.createComponent(PrintPedidoA4Component);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
