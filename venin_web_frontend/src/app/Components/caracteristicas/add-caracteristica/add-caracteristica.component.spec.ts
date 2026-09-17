import { async, ComponentFixture, TestBed } from '@angular/core/testing';

import { AddCaracteristicaComponent } from './add-caracteristica.component';

describe('AddCaracteristicaComponent', () => {
  let component: AddCaracteristicaComponent;
  let fixture: ComponentFixture<AddCaracteristicaComponent>;

  beforeEach(async(() => {
    TestBed.configureTestingModule({
      declarations: [ AddCaracteristicaComponent ]
    })
    .compileComponents();
  }));

  beforeEach(() => {
    fixture = TestBed.createComponent(AddCaracteristicaComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
