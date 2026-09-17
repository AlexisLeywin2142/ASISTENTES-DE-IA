import { async, ComponentFixture, TestBed } from '@angular/core/testing';

import { PrintGuiaComponent } from './print-guia.component';

describe('PrintGuiaComponent', () => {
  let component: PrintGuiaComponent;
  let fixture: ComponentFixture<PrintGuiaComponent>;

  beforeEach(async(() => {
    TestBed.configureTestingModule({
      declarations: [ PrintGuiaComponent ]
    })
    .compileComponents();
  }));

  beforeEach(() => {
    fixture = TestBed.createComponent(PrintGuiaComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
