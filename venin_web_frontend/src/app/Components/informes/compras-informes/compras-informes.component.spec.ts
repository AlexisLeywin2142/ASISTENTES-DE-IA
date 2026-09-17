import { async, ComponentFixture, TestBed } from '@angular/core/testing';

import { ComprasInformesComponent } from './compras-informes.component';

describe('ComprasInformesComponent', () => {
  let component: ComprasInformesComponent;
  let fixture: ComponentFixture<ComprasInformesComponent>;

  beforeEach(async(() => {
    TestBed.configureTestingModule({
      declarations: [ ComprasInformesComponent ]
    })
    .compileComponents();
  }));

  beforeEach(() => {
    fixture = TestBed.createComponent(ComprasInformesComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
