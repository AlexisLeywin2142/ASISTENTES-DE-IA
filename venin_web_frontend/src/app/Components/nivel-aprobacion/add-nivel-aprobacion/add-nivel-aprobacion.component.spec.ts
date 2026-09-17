import { async, ComponentFixture, TestBed } from '@angular/core/testing';

import { AddNivelAprobacionComponent } from './add-nivel-aprobacion.component';

describe('AddNivelAprobacionComponent', () => {
  let component: AddNivelAprobacionComponent;
  let fixture: ComponentFixture<AddNivelAprobacionComponent>;

  beforeEach(async(() => {
    TestBed.configureTestingModule({
      declarations: [ AddNivelAprobacionComponent ]
    })
    .compileComponents();
  }));

  beforeEach(() => {
    fixture = TestBed.createComponent(AddNivelAprobacionComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
