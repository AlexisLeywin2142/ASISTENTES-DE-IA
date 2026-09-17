import { async, ComponentFixture, TestBed } from '@angular/core/testing';

import { PrintBoletaComponent } from './print-boleta.component';

describe('PrintBoletaComponent', () => {
  let component: PrintBoletaComponent;
  let fixture: ComponentFixture<PrintBoletaComponent>;

  beforeEach(async(() => {
    TestBed.configureTestingModule({
      declarations: [ PrintBoletaComponent ]
    })
    .compileComponents();
  }));

  beforeEach(() => {
    fixture = TestBed.createComponent(PrintBoletaComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
