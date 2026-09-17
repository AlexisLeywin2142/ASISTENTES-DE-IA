import { async, ComponentFixture, TestBed } from '@angular/core/testing';

import { DialogAfectoIgvComponent } from './dialog-afecto-igv.component';

describe('DialogAfectoIgvComponent', () => {
  let component: DialogAfectoIgvComponent;
  let fixture: ComponentFixture<DialogAfectoIgvComponent>;

  beforeEach(async(() => {
    TestBed.configureTestingModule({
      declarations: [ DialogAfectoIgvComponent ]
    })
    .compileComponents();
  }));

  beforeEach(() => {
    fixture = TestBed.createComponent(DialogAfectoIgvComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
