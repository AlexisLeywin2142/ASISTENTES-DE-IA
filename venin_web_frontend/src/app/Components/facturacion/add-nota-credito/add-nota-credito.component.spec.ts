import { async, ComponentFixture, TestBed } from '@angular/core/testing';

import { AddNotaCreditoComponent } from './add-nota-credito.component';

describe('AddNotaCreditoComponent', () => {
  let component: AddNotaCreditoComponent;
  let fixture: ComponentFixture<AddNotaCreditoComponent>;

  beforeEach(async(() => {
    TestBed.configureTestingModule({
      declarations: [ AddNotaCreditoComponent ]
    })
    .compileComponents();
  }));

  beforeEach(() => {
    fixture = TestBed.createComponent(AddNotaCreditoComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
