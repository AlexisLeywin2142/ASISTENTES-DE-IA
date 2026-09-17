import { async, ComponentFixture, TestBed } from '@angular/core/testing';

import { VentaProductDetalladoComponent } from './venta-product-detallado.component';

describe('VentaProductDetalladoComponent', () => {
  let component: VentaProductDetalladoComponent;
  let fixture: ComponentFixture<VentaProductDetalladoComponent>;

  beforeEach(async(() => {
    TestBed.configureTestingModule({
      declarations: [ VentaProductDetalladoComponent ]
    })
    .compileComponents();
  }));

  beforeEach(() => {
    fixture = TestBed.createComponent(VentaProductDetalladoComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
