import { async, ComponentFixture, TestBed } from '@angular/core/testing';

import { ListaSaldosComponent } from './lista-saldos.component';

describe('ListaSaldosComponent', () => {
  let component: ListaSaldosComponent;
  let fixture: ComponentFixture<ListaSaldosComponent>;

  beforeEach(async(() => {
    TestBed.configureTestingModule({
      declarations: [ ListaSaldosComponent ]
    })
    .compileComponents();
  }));

  beforeEach(() => {
    fixture = TestBed.createComponent(ListaSaldosComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
