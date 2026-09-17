import { async, ComponentFixture, TestBed } from '@angular/core/testing';

import { PrintVentasProductosComponent } from './print-ventas-productos.component';

describe('PrintVentasProductosComponent', () => {
  let component: PrintVentasProductosComponent;
  let fixture: ComponentFixture<PrintVentasProductosComponent>;

  beforeEach(async(() => {
    TestBed.configureTestingModule({
      declarations: [ PrintVentasProductosComponent ]
    })
    .compileComponents();
  }));

  beforeEach(() => {
    fixture = TestBed.createComponent(PrintVentasProductosComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
