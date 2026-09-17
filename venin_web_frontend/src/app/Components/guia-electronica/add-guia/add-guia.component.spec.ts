import { async, ComponentFixture, TestBed } from '@angular/core/testing';

import { AddGuiaComponent } from './add-guia.component';

describe('AddGuiaComponent', () => {
  let component: AddGuiaComponent;
  let fixture: ComponentFixture<AddGuiaComponent>;

  beforeEach(async(() => {
    TestBed.configureTestingModule({
      declarations: [ AddGuiaComponent ]
    })
    .compileComponents();
  }));

  beforeEach(() => {
    fixture = TestBed.createComponent(AddGuiaComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
