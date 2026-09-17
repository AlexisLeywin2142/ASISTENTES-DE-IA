import { async, ComponentFixture, TestBed } from '@angular/core/testing';

import { PrintNotaCreditoA4Component } from './print-nota-credito-a4.component';

describe('PrintNotaCreditoA4Component', () => {
  let component: PrintNotaCreditoA4Component;
  let fixture: ComponentFixture<PrintNotaCreditoA4Component>;

  beforeEach(async(() => {
    TestBed.configureTestingModule({
      declarations: [ PrintNotaCreditoA4Component ]
    })
    .compileComponents();
  }));

  beforeEach(() => {
    fixture = TestBed.createComponent(PrintNotaCreditoA4Component);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
