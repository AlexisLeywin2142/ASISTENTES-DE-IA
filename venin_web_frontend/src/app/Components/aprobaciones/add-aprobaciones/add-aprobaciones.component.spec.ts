import { async, ComponentFixture, TestBed } from '@angular/core/testing';

import { AddAprobacionesComponent } from './add-aprobaciones.component';

describe('AddAprobacionesComponent', () => {
  let component: AddAprobacionesComponent;
  let fixture: ComponentFixture<AddAprobacionesComponent>;

  beforeEach(async(() => {
    TestBed.configureTestingModule({
      declarations: [ AddAprobacionesComponent ]
    })
    .compileComponents();
  }));

  beforeEach(() => {
    fixture = TestBed.createComponent(AddAprobacionesComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
