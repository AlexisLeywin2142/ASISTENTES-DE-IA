import { async, ComponentFixture, TestBed } from '@angular/core/testing';

import { PrintPedidoComponent } from './print-pedido.component';

describe('PrintPedidoComponent', () => {
  let component: PrintPedidoComponent;
  let fixture: ComponentFixture<PrintPedidoComponent>;

  beforeEach(async(() => {
    TestBed.configureTestingModule({
      declarations: [ PrintPedidoComponent ]
    })
    .compileComponents();
  }));

  beforeEach(() => {
    fixture = TestBed.createComponent(PrintPedidoComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
