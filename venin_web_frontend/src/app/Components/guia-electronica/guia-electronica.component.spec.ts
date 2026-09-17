import { async, ComponentFixture, TestBed } from '@angular/core/testing';

import { GuiaElectronicaComponent } from './guia-electronica.component';

describe('GuiaElectronicaComponent', () => {
  let component: GuiaElectronicaComponent;
  let fixture: ComponentFixture<GuiaElectronicaComponent>;

  beforeEach(async(() => {
    TestBed.configureTestingModule({
      declarations: [ GuiaElectronicaComponent ]
    })
    .compileComponents();
  }));

  beforeEach(() => {
    fixture = TestBed.createComponent(GuiaElectronicaComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
