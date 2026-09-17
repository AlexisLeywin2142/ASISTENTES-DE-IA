import { async, ComponentFixture, TestBed } from '@angular/core/testing';

import { SelectCotizacionComponent } from './select-cotizacion.component';

describe('SelectCotizacionComponent', () => {
  let component: SelectCotizacionComponent;
  let fixture: ComponentFixture<SelectCotizacionComponent>;

  beforeEach(async(() => {
    TestBed.configureTestingModule({
      declarations: [ SelectCotizacionComponent ]
    })
    .compileComponents();
  }));

  beforeEach(() => {
    fixture = TestBed.createComponent(SelectCotizacionComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
