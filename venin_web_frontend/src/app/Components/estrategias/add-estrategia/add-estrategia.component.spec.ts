import { async, ComponentFixture, TestBed } from '@angular/core/testing';

import { AddEstrategiaComponent } from './add-estrategia.component';

describe('AddEstrategiaComponent', () => {
  let component: AddEstrategiaComponent;
  let fixture: ComponentFixture<AddEstrategiaComponent>;

  beforeEach(async(() => {
    TestBed.configureTestingModule({
      declarations: [ AddEstrategiaComponent ]
    })
    .compileComponents();
  }));

  beforeEach(() => {
    fixture = TestBed.createComponent(AddEstrategiaComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
