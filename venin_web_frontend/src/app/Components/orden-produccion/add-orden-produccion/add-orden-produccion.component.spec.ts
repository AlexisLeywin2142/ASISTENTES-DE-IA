import { async, ComponentFixture, TestBed } from '@angular/core/testing';

import { AddOrdenProduccionComponent } from './add-orden-produccion.component';

describe('AddOrdenProduccionComponent', () => {
  let component: AddOrdenProduccionComponent;
  let fixture: ComponentFixture<AddOrdenProduccionComponent>;

  beforeEach(async(() => {
    TestBed.configureTestingModule({
      declarations: [ AddOrdenProduccionComponent ]
    })
    .compileComponents();
  }));

  beforeEach(() => {
    fixture = TestBed.createComponent(AddOrdenProduccionComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
