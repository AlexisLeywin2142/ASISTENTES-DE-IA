import { Component, Inject, OnInit } from '@angular/core';
import { FormBuilder, FormGroup, Validators } from '@angular/forms';
import { MatDialogRef, MAT_DIALOG_DATA } from '@angular/material';
import { DataService } from 'src/app/Service/data.service';

@Component({
  selector: 'app-add-documento-compra',
  templateUrl: './add-documento-compra.component.html',
  styleUrls: ['./add-documento-compra.component.css']
})
export class AddDocumentoCompraComponent implements OnInit {
  docForm: FormGroup;
  listaProveedores: any[] = [];
  public search = { top: 100, clase: undefined, subclase: undefined, subgrupo: undefined, nombre: '', codigo: '', opcion: 'nombre', scale: 'DESC' }
  listaDocumentos: any[] = [];

  loadingOrdenCompra: boolean = false;
  constructor(
    private dataService: DataService,
    private fb: FormBuilder,
    public dialogRef: MatDialogRef<AddDocumentoCompraComponent>,
    @Inject(MAT_DIALOG_DATA) public data: any) {
    this.docForm = this.fb.group({
      idcompra: [null],
      id_det: [null],
      proveedor: [null, Validators.required],
      nomproveedor: ['', Validators.required],
      tipodoc: [''],
      documento: [''],
      fecemi: ['', Validators.required],
      moneda: ['PEN'],
      valvta: [0],
      igv: [18],
      igvi: [0],
      total: [0, Validators.required],
      totalsoles: [0, Validators.required],
      tcambio: [1.000],
      tipocosto: [''],
    });
    this.docForm.get('valvta').valueChanges.subscribe(() => this.calcularTotal());
    this.docForm.get('igv').valueChanges.subscribe(() => this.calcularTotal());
    this.docForm.get('tcambio').valueChanges.subscribe(() => this.calcularTotal());
  }

  ngOnInit() {
  }

  getTipocambio() {
    if (this.docForm.get('moneda').value == 'PEN') {
      this.docForm.patchValue({ tcambio: 1 })
      return
    }
    this.dataService.GetTipoCambio().then(r => {
      console.log(r);
      this.docForm.patchValue({ tcambio: r.venta })
    })
  }


  close() {
    this.dialogRef.close();
  }

  guardarDocumento(): void {
    if (this.docForm.invalid) {
      this.docForm.markAllAsTouched()
      return; // Si el formulario es inválido, no se envía
    }
    const doc = this.docForm.value; // Obtiene el objeto del formulario
    this.dialogRef.close(doc); // Envia el objeto seleccionado al otro diálogo
  }

  onSearch(event: { term: string, items: any[] }) {
    const term = event.term;
    this.loadingOrdenCompra = true;
    if (term.length < 1) {
      this.listaProveedores = [];
      this.loadingOrdenCompra = false;
      return;
    }

    // Llamada al servicio para hacer la búsqueda en la API
    this.dataService.GetFromValue("proveedor", "like", term).subscribe(
      (data) => {
        console.log(data);

        this.listaProveedores = data;
        this.loadingOrdenCompra = false;
      },
      (error) => {
        console.error(error);
        this.loadingOrdenCompra = false;
      }
    );
  }

  onSelectProvee(proveedor: any) {

    if (proveedor) {
      this.docForm.patchValue({
        proveedor: proveedor.idprovee,
        nomproveedor: proveedor.razonsocial
      });
    }
  }

  calcularTotal() {
    const frmvalue = this.docForm.getRawValue(); // Para obtener todos los valores, incluso los deshabilitados
    const valvta = Number(frmvalue.valvta) || 0;
    const igv = Number(frmvalue.igv) || 0;
    const tcambio = Number(frmvalue.tcambio) || 1;

    const igvi = (valvta * igv) / 100;
    const total = valvta + igvi;
    const totalsoles = tcambio > 1 ? total * tcambio : total;

    this.docForm.patchValue({
      igvi: igvi.toFixed(3),
      total: total.toFixed(6),
      totalsoles: totalsoles.toFixed(6)
    }, { emitEvent: false }); // Evita loops infinitos
  }

}
