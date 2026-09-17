import { async, ComponentFixture, TestBed } from '@angular/core/testing';

import { PrintEstadosCuentasComponent } from './print-estados-cuentas.component';

describe('PrintEstadosCuentasComponent', () => {
  let component: PrintEstadosCuentasComponent;
  let fixture: ComponentFixture<PrintEstadosCuentasComponent>;

  beforeEach(async(() => {
    TestBed.configureTestingModule({
      declarations: [ PrintEstadosCuentasComponent ]
    })
    .compileComponents();
  }));

  beforeEach(() => {
    fixture = TestBed.createComponent(PrintEstadosCuentasComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
