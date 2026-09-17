import { async, ComponentFixture, TestBed } from '@angular/core/testing';

import { NivelAprobacionComponent } from './nivel-aprobacion.component';

describe('NivelAprobacionComponent', () => {
  let component: NivelAprobacionComponent;
  let fixture: ComponentFixture<NivelAprobacionComponent>;

  beforeEach(async(() => {
    TestBed.configureTestingModule({
      declarations: [ NivelAprobacionComponent ]
    })
    .compileComponents();
  }));

  beforeEach(() => {
    fixture = TestBed.createComponent(NivelAprobacionComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
