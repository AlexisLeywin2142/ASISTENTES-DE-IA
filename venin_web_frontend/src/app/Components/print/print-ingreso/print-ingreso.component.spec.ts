import { async, ComponentFixture, TestBed } from '@angular/core/testing';

import { PrintIngresoComponent } from './print-ingreso.component';

describe('PrintIngresoComponent', () => {
  let component: PrintIngresoComponent;
  let fixture: ComponentFixture<PrintIngresoComponent>;

  beforeEach(async(() => {
    TestBed.configureTestingModule({
      declarations: [ PrintIngresoComponent ]
    })
    .compileComponents();
  }));

  beforeEach(() => {
    fixture = TestBed.createComponent(PrintIngresoComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
