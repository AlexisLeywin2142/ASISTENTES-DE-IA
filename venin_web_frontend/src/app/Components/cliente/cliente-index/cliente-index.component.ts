import { Component, OnInit, ViewChild } from '@angular/core';
import { AlertComponent } from '../../objects/alert/alert/alert.component';
import { LoadingComponent } from '../../objects/loading/loading.component';
import { NothingComponent } from '../../objects/nothing/nothing.component';
import { Cliente } from 'src/app/Models/cliente/cliente';
import { DataService } from 'src/app/Service/data.service';
import { NotifyService } from 'src/app/Service/notify.service';
import { ClienteEditComponent } from '../cliente-edit/cliente-edit.component';
import { ALertOption } from 'src/app/Models/alert/alert-option';
import { Title } from '@angular/platform-browser';
import { TipoDocumento } from 'src/app/Models/tipodocumento/tipo-documento';

@Component({
    selector: 'app-cliente-index',
    templateUrl: './cliente-index.component.html',
    styleUrls: ['./cliente-index.component.css']
})
export class ClienteIndexComponent implements OnInit {
    @ViewChild(LoadingComponent, null) public loading: LoadingComponent;
    @ViewChild(NothingComponent, null) public nothing: NothingComponent;
    @ViewChild(AlertComponent, null) public alert: AlertComponent;
    @ViewChild(ClienteEditComponent, null) public fmclienteedit: ClienteEditComponent;
    public cliente: Cliente = new Cliente();
    public clientes: Cliente[] = [];
    public total: number = 0;
    public pgcliente:any;
    public busqueda:string='';
    public tipodocumentos: TipoDocumento[] = [];
    public search = { top: 10, clase: 0, subclase: 0, subgrupo: 0, nombre: '', codigo:'', opcion:'nombre',  scale: 'DESC', fechaprogd: this.data.DateNowCurrent(), fechaprogh: this.data.DateNowCurrent(),text:"" }
    constructor(private title: Title,private data: DataService, private notify: NotifyService) {
        this.getTipoDocumento();
     }

    ngOnInit() {
        this.title.setTitle('Clientes | Sistema Venin');
        this.GetCliente();
        
    }

    GetCliente() {
        this.loading.show('cargando datos');
        this.clientes = [];
        
        this.data.GetSimple(this.data.api.cliente).subscribe(r => {
            this.loading.hide();
            if (this.data.Exists(r)) {
                console.log(r);
                
                this.clientes = r;
                this.total = this.clientes.length;
            } else { this.clientes = []; this.total = 0; }
        }, e => { console.log(e.error.text) });
    }

    busquedaClientes(){
        this.loading.show('cargando datos');
        this.clientes = [];
        
        this.data.GetFromValue(this.data.api.cliente,'like',this.busqueda).subscribe(r => {
            this.loading.hide();
            if (this.data.Exists(r)) {
                console.log(r);
                
                this.clientes = r;
                this.total = this.clientes.length;
            } else { this.clientes = []; this.total = 0; }
        }, e => { console.log(e.error.text) });
    }

    searchCliente(){
        if (this.busqueda!='') {
            this.busquedaClientes();
        }else{
            this.GetCliente();
        }
    }

    getTipoDocumento(){
        
        this.data.GetSimple(this.data.api.tipodocumento).subscribe(r =>{
            
            try {
                this.tipodocumentos = r;
                console.log(this.tipodocumentos);
                
            } catch (ex) { console.log(ex); }
        });
    }

    
    ShowNewCliente() {
        this.fmclienteedit.cliente = new Cliente();
        this.fmclienteedit.iseditable = false;
        this.fmclienteedit.clientedirecciones =[];
        this.fmclienteedit.show(() => { this.GetCliente() });
    }
    ShowEditCliente(id) {
        
        this.fmclienteedit.cliente = null;
        this.fmclienteedit.iseditable = true;
        this.fmclienteedit.cliente = new Cliente();
        this.fmclienteedit.cliente.idcliente = id;
        this.fmclienteedit.show(() => { this.GetCliente() });
    }
    async ShowDeleteCliente(i) {
        this.cliente = i;
        if (this.cliente != undefined) {
            await this.data.AsyncGetFromValue(this.data.api.cliente, 'idcliente', this.cliente.idcliente).then(r => {
                try {
                    if (r.idcliente != '' || r.idcliente != undefined) {
                        this.data.notify('Estimado(a), ¿Estas seguro de eliminar el cliente seleccionado: [' + this.cliente.documento + ' | ' + this.cliente.apellidos + ']?', 'Eliminar cliente', this.data.alertType.question, new ALertOption(true, true, 'Sí, ELiminar', 'Cerrar'), async (r) => {
                            
                            /*erliminar clientedireccion x idcliente */
                            this.data.wait('Espere por favor, estamos eliminando el cliente seleccionado. Gracias','Eliminando Cliente');

                            await this.data.AsyncDelete(this.data.api.cliente, this.cliente.idcliente).then(r => {
                                if (r.status == 'success') {
                                    this.data.notify(r.message, 'Cliente eliminado', this.data.alertType.error, new ALertOption());
                                    this.GetCliente();
                                } else {
                                    this.data.notify(r.message, 'Error al eliminar', this.data.alertType.error, new ALertOption());
                                }
                            }).catch(e => { this.data.notifyClose(); this.data.notify("Error",'Error al registrar cliente',this.data.alertType.error,new ALertOption()); });
                        });
                    } else {
                        this.data.notify('Estimado(a), el cliente no puede ser eliminado, debido a que está asociado a otros documentos electrónicos.', 'Advertencia', this.data.alertType.warning, new ALertOption());
                    }
                } catch (ex) { console.log(ex); }
            });
        }
    }
}
