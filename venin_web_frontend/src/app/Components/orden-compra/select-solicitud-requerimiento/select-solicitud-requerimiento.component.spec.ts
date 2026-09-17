import { async, ComponentFixture, TestBed } from '@angular/core/testing';

import { SelectSolicitudRequerimientoComponent } from './select-solicitud-requerimiento.component';

describe('SelectSolicitudRequerimientoComponent', () => {
  let component: SelectSolicitudRequerimientoComponent;
  let fixture: ComponentFixture<SelectSolicitudRequerimientoComponent>;

  beforeEach(async(() => {
    TestBed.configureTestingModule({
      declarations: [ SelectSolicitudRequerimientoComponent ]
    })
    .compileComponents();
  }));

  beforeEach(() => {
    fixture = TestBed.createComponent(SelectSolicitudRequerimientoComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
