import { async, ComponentFixture, TestBed } from '@angular/core/testing';

import { PrintEstadoCuentaComponent } from './print-estado-cuenta.component';

describe('PrintEstadoCuentaComponent', () => {
  let component: PrintEstadoCuentaComponent;
  let fixture: ComponentFixture<PrintEstadoCuentaComponent>;

  beforeEach(async(() => {
    TestBed.configureTestingModule({
      declarations: [ PrintEstadoCuentaComponent ]
    })
    .compileComponents();
  }));

  beforeEach(() => {
    fixture = TestBed.createComponent(PrintEstadoCuentaComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
