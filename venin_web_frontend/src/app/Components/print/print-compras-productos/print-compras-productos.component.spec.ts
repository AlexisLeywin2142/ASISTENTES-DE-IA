import { async, ComponentFixture, TestBed } from '@angular/core/testing';

import { PrintComprasProductosComponent } from './print-compras-productos.component';

describe('PrintComprasProductosComponent', () => {
  let component: PrintComprasProductosComponent;
  let fixture: ComponentFixture<PrintComprasProductosComponent>;

  beforeEach(async(() => {
    TestBed.configureTestingModule({
      declarations: [ PrintComprasProductosComponent ]
    })
    .compileComponents();
  }));

  beforeEach(() => {
    fixture = TestBed.createComponent(PrintComprasProductosComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
