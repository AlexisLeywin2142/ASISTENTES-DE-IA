import { async, ComponentFixture, TestBed } from '@angular/core/testing';

import { AddDocumentoCompraComponent } from './add-documento-compra.component';

describe('AddDocumentoCompraComponent', () => {
  let component: AddDocumentoCompraComponent;
  let fixture: ComponentFixture<AddDocumentoCompraComponent>;

  beforeEach(async(() => {
    TestBed.configureTestingModule({
      declarations: [ AddDocumentoCompraComponent ]
    })
    .compileComponents();
  }));

  beforeEach(() => {
    fixture = TestBed.createComponent(AddDocumentoCompraComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
