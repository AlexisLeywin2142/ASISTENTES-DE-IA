import { async, ComponentFixture, TestBed } from '@angular/core/testing';

import { PrintKardexComponent } from './print-kardex.component';

describe('PrintKardexComponent', () => {
  let component: PrintKardexComponent;
  let fixture: ComponentFixture<PrintKardexComponent>;

  beforeEach(async(() => {
    TestBed.configureTestingModule({
      declarations: [ PrintKardexComponent ]
    })
    .compileComponents();
  }));

  beforeEach(() => {
    fixture = TestBed.createComponent(PrintKardexComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
