import { async, ComponentFixture, TestBed } from '@angular/core/testing';

import { PedidoDialogComponent } from './pedido-dialog.component';

describe('PedidoDialogComponent', () => {
  let component: PedidoDialogComponent;
  let fixture: ComponentFixture<PedidoDialogComponent>;

  beforeEach(async(() => {
    TestBed.configureTestingModule({
      declarations: [ PedidoDialogComponent ]
    })
    .compileComponents();
  }));

  beforeEach(() => {
    fixture = TestBed.createComponent(PedidoDialogComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
