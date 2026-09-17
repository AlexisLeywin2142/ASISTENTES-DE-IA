import { async, ComponentFixture, TestBed } from '@angular/core/testing';

import { PrintVentasComponent } from './print-ventas.component';

describe('PrintVentasComponent', () => {
  let component: PrintVentasComponent;
  let fixture: ComponentFixture<PrintVentasComponent>;

  beforeEach(async(() => {
    TestBed.configureTestingModule({
      declarations: [ PrintVentasComponent ]
    })
    .compileComponents();
  }));

  beforeEach(() => {
    fixture = TestBed.createComponent(PrintVentasComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
