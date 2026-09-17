import { async, ComponentFixture, TestBed } from '@angular/core/testing';

import { ComprasinfComponent } from './comprasinf.component';

describe('ComprasComponent', () => {
  let component: ComprasinfComponent;
  let fixture: ComponentFixture<ComprasinfComponent>;

  beforeEach(async(() => {
    TestBed.configureTestingModule({
      declarations: [ ComprasinfComponent ]
    })
    .compileComponents();
  }));

  beforeEach(() => {
    fixture = TestBed.createComponent(ComprasinfComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
