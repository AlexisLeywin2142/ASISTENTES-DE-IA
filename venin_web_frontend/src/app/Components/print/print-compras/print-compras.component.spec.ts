import { async, ComponentFixture, TestBed } from '@angular/core/testing';

import { PrintComprasComponent } from './print-compras.component';

describe('PrintComprasComponent', () => {
  let component: PrintComprasComponent;
  let fixture: ComponentFixture<PrintComprasComponent>;

  beforeEach(async(() => {
    TestBed.configureTestingModule({
      declarations: [ PrintComprasComponent ]
    })
    .compileComponents();
  }));

  beforeEach(() => {
    fixture = TestBed.createComponent(PrintComprasComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
