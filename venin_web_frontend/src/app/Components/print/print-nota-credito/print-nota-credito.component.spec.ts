import { async, ComponentFixture, TestBed } from '@angular/core/testing';

import { PrintNotaCreditoComponent } from './print-nota-credito.component';

describe('PrintNotaCreditoComponent', () => {
  let component: PrintNotaCreditoComponent;
  let fixture: ComponentFixture<PrintNotaCreditoComponent>;

  beforeEach(async(() => {
    TestBed.configureTestingModule({
      declarations: [ PrintNotaCreditoComponent ]
    })
    .compileComponents();
  }));

  beforeEach(() => {
    fixture = TestBed.createComponent(PrintNotaCreditoComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
