import { async, ComponentFixture, TestBed } from '@angular/core/testing';

import { ComprasDetallesInformesComponent } from './compras-detalles-informes.component';

describe('ComprasDetallesInformesComponent', () => {
  let component: ComprasDetallesInformesComponent;
  let fixture: ComponentFixture<ComprasDetallesInformesComponent>;

  beforeEach(async(() => {
    TestBed.configureTestingModule({
      declarations: [ ComprasDetallesInformesComponent ]
    })
    .compileComponents();
  }));

  beforeEach(() => {
    fixture = TestBed.createComponent(ComprasDetallesInformesComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
