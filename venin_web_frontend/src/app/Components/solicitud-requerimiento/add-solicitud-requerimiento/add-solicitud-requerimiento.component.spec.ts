import { async, ComponentFixture, TestBed } from '@angular/core/testing';

import { AddSolicitudRequerimientoComponent } from './add-solicitud-requerimiento.component';

describe('AddSolicitudRequerimientoComponent', () => {
  let component: AddSolicitudRequerimientoComponent;
  let fixture: ComponentFixture<AddSolicitudRequerimientoComponent>;

  beforeEach(async(() => {
    TestBed.configureTestingModule({
      declarations: [ AddSolicitudRequerimientoComponent ]
    })
    .compileComponents();
  }));

  beforeEach(() => {
    fixture = TestBed.createComponent(AddSolicitudRequerimientoComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
