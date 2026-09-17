import { async, ComponentFixture, TestBed } from '@angular/core/testing';

import { PrintBoletaA4Component } from './print-boleta-a4.component';

describe('PrintBoletaA4Component', () => {
  let component: PrintBoletaA4Component;
  let fixture: ComponentFixture<PrintBoletaA4Component>;

  beforeEach(async(() => {
    TestBed.configureTestingModule({
      declarations: [ PrintBoletaA4Component ]
    })
    .compileComponents();
  }));

  beforeEach(() => {
    fixture = TestBed.createComponent(PrintBoletaA4Component);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
