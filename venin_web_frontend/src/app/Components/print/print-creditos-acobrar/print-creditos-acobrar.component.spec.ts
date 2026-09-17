import { async, ComponentFixture, TestBed } from '@angular/core/testing';

import { PrintCreditosACobrarComponent } from './print-creditos-acobrar.component';

describe('PrintCreditosACobrarComponent', () => {
  let component: PrintCreditosACobrarComponent;
  let fixture: ComponentFixture<PrintCreditosACobrarComponent>;

  beforeEach(async(() => {
    TestBed.configureTestingModule({
      declarations: [ PrintCreditosACobrarComponent ]
    })
    .compileComponents();
  }));

  beforeEach(() => {
    fixture = TestBed.createComponent(PrintCreditosACobrarComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
