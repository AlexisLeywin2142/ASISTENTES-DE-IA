import { Component, ElementRef, OnInit, ViewChild } from '@angular/core';
import { ALertOption } from 'src/app/Models/alert/alert-option';
import { Cliente } from 'src/app/Models/cliente/cliente';
import { ClienteDireccion } from 'src/app/Models/cliente/clientedireccion/cliente-direccion';
import { TipoDocumento } from 'src/app/Models/tipodocumento/tipo-documento';
import { DataService } from 'src/app/Service/data.service';
import { NotifyService } from 'src/app/Service/notify.service';
import { InfoComponent } from '../../objects/info/info/info.component';
import { LoadingComponent } from '../../objects/loading/loading.component';


@Component({
    selector: 'app-cliente-edit',
    templateUrl: './cliente-edit.component.html',
    styleUrls: ['./cliente-edit.component.css']
})
export class ClienteEditComponent implements OnInit {
    @ViewChild('btnshowcli', null) btnshowart: ElementRef;
    @ViewChild('btnclosecli', null) btnclosepg: ElementRef;
    @ViewChild('cliloading', null) cliloading: LoadingComponent;
    @ViewChild('cliinfo', null) cliinfo: InfoComponent;

    public funcion: Function;
    public isShow: boolean = false;
    public iseditable: boolean = false;
    public cliente: Cliente = new Cliente();
    public cliente_estado: string = '';
    public wait = { tipodocumento: false };
    public pgdirecc: any;
    public tipodocumentos: TipoDocumento[] = [];
    public mldocumento: number = 30;
    public isbtnvalida: boolean = true;
    public isbtnsunat: boolean = false;
    public isdisabled: boolean = true;
    public isdisabled_documento = true;
    public zonas: any[] = [];
    public clientedireccion: ClienteDireccion = new ClienteDireccion();
    public clientedirecciones: ClienteDireccion[] = [];
    public lbltitulo: string = 'Crear Nuevo Cliente';
    constructor(private data: DataService, private notify: NotifyService) { }
    ngOnInit() {

    }
    
    public async show(affterfunction: Function = null) {
        this.funcion = affterfunction;
        this.isShow = true;
        await this.getTipoDocumento();
        this.GetZonasUbigeo()
        setTimeout(async () => {
            this.btnshowart.nativeElement.click();
            this.cliloading.show('Cargando datos');
            this.cliloading.hide();
            if (this.iseditable) {
                this.getCliente();
                this.isdisabled = false;
                this.isbtnvalida = false;
                this.isbtnsunat = false;
                this.lbltitulo = 'Modificar cliente CD:' + this.cliente.documento;
            }
        }, 10);

    }

    getCliente() {
        this.data.GetFromId(this.data.api.cliente, this.cliente.idcliente).subscribe(
            (r) => {
                console.log(r);

                this.cliente = r
                this.clientedirecciones = (this.cliente.direcciones || []).slice();
                
            },
            (error) => { })
    }


    async GetZonasUbigeo() {
        await this.data.AsyncGetSimple(this.data.api.ubigeos).then(r => {

            this.zonas = r;
            console.log(this.zonas);
        });
    }

    addDireccion() {
        const newDire = new ClienteDireccion();
        newDire.idcliente = this.cliente.idcliente;
        this.cliente.direcciones.push(newDire);
    }

    removeDireccion(index: number): void {
        this.cliente.direcciones.splice(index, 1);
    }

    trackByDireccion(index: number, direccion: ClienteDireccion): any {
        return direccion.iddireccion || index;
    }

    async getTipoDocumento() {
        this.wait.tipodocumento = true;
        await this.data.AsyncGetSimple(this.data.api.tipodocumento).then(r => {
            this.wait.tipodocumento = false;
            console.log(this.cliente);
            this.tipodocumentos = r;

        });
    }
    public async VerficarDoc() {
        console.log(this.cliente.documento);
    }
    public setMaxLengthDoc() {
        let a = this.tipodocumentos.find(e => (e.codigo == this.cliente.tipodocide));
        if (a != undefined) {

            this.mldocumento = parseInt(a.longitud);
            this.isbtnvalida = true;
            this.isdisabled = true;
            this.isdisabled_documento = false;
        }
    }
    public disable_edit(): string { return ((this.iseditable) ? 'true' : 'false'); }
    public disabled_documento(): string { return ((this.isdisabled_documento) ? 'true' : 'false'); }
    public disabled_form(): string { return (this.isdisabled ? 'true' : 'false'); }
    public disabled_btnvalidate(): string { return (this.validate_length_documento(true) ? null : 'true'); }
    public disabled_btndireccion(): string {

        return (this.data.isset(this.cliente.tipodocide) && this.data.isset(this.cliente.documento) && this.data.isset(this.cliente.nombre) && this.data.isset(this.cliente.direccion) ? null : 'true');
    }
    public validate_length_documento(usedisabled: boolean = false) {

        if (this.cliente.documento != undefined) {

            if (parseInt(this.cliente.tipodocide) == 1) {
                if (this.cliente.documento.length >= 8) { return true; }
                else { if (!usedisabled) { this.data.notify('Estimado(a), ingrese un número de documento (DNI) válido. (8 dígitos)', 'Advertencia', this.data.alertType.warning, new ALertOption(false, false, 'Aceptar')); } return false; }
            } else if (parseInt(this.cliente.tipodocide) == 6) {
                if (this.cliente.documento.length >= 11) { return true; }
                else { if (!usedisabled) { this.data.notify('Estimado(a), ingrese un número de documento (RUC) válido. (11 dígitos)', 'Advertencia', this.data.alertType.warning, new ALertOption(false, false, 'Aceptar')); } return false; }
            } else {
                return true;
            }
        } else { return false; }
    }
    /*buscar cliente en la sunat */
    public async searchClientBD() {
        let a = this.tipodocumentos.find(e => (e.codigo == this.cliente.tipodocide));
        if (a != undefined) {
            if (this.data.isset(this.cliente.documento)) {
                if (this.validate_length_documento()) {
                    await this.data.AsyncGetFromValue(this.data.api.cliente, 'documento', this.cliente.documento).then(r => {
                        try {
                            console.log(r);
                            if (r.length > 0) {
                                this.data.notify('Estimado(a), el número de documento ya está registrado, intente con otro número. Gracias.', 'Advertencia', this.data.alertType.warning, new ALertOption(false, false, 'Aceptar'));
                            } else {
                                if (parseInt(this.cliente.tipodocide) == 1 || parseInt(this.cliente.tipodocide) == 6) { this.isbtnsunat = true; this.isdisabled = true; } else { this.isbtnsunat = false; this.isdisabled = false; }
                                this.isdisabled_documento = true;
                                this.isbtnvalida = false;
                                this.notify.Notify(1, 'Número de documento válido para el registro.');
                            }
                        } catch (ex) { console.log(ex); }
                    });
                }
            } else {
                this.data.notify('Estimado(a), tienes que ingresar el número de documento', 'Advertencia', this.data.alertType.warning, new ALertOption(false, false, 'Aceptar'));
            }

        }

    }

    public async searchSunat() {
        this.data.wait('Espere por favor, estamos buscando el número de documento en SUNAT', 'Buscando Número');
        await this.data.Consulta('ruc', this.cliente.documento).then(r => {
            this.data.notifyClose();
            try {
                if (r.result > 0) {
                    this.cliente.nombre = r.message.razon_social;
                    this.cliente.direccion = r.message.domicilio_fiscal;
                    this.cliente_estado = r.message.estado;
                    this.isdisabled = false;
                    this.isbtnsunat = false;
                } else {
                    this.isdisabled = true;
                    this.cliente_estado = null;
                    this.data.notify('Estimado(a), Número de documento no encontrado en los registros de la SUNAT. ¿Desea continuar con el registro del cliente?', 'RUC no encontrado', this.data.alertType.error, new ALertOption(true, false, 'Sí Continuar', 'No, Cerrar'), () => {
                        this.isdisabled = false;
                        this.isdisabled_documento = true;
                        this.isbtnsunat = false;

                    }, () => {
                        this.isdisabled = true;
                        this.isdisabled_documento = false;
                        this.isbtnsunat = false;
                        this.isbtnvalida = true;
                        this.cliente.documento = null;
                    });
                }
            } catch (ex) { console.log(ex); }
            console.log(r);
        });
    }


    async GetDireccion() {
        await this.data.selectP(this.data.api.clientedireccion, 'cliente', this.cliente.idcliente).then(r => {
            if (r[0].id != '') {
                this.clientedirecciones = r;
                console.log(r);
            } else { this.clientedirecciones = []; }

        }).catch(e => { console.log(e) });
    }
    resetUI() {
        this.isbtnsunat = false;
        this.isbtnvalida = true;
        this.isdisabled_documento = false;
        this.isdisabled = true;
    }


    async SaveItem() {
        if (this.iseditable) {
            await this.updateCliente();
        } else {
            await this.createCliente();
        }
    }


    async updateCliente() {
        this.cliloading.show('modificando datos');
        try {
            const response = await this.data.AsyncPut(
                this.data.api.cliente,
                this.cliente.idcliente,
                this.cliente
            );
            // En lugar de response?.status, haces:
            if (response && response.status === 'success') {
                const actuales = this.cliente.direcciones || [];
                const anteriores = this.clientedirecciones || [];

                const nuevas = actuales.filter(d => d.iddireccion === undefined);
                const existentes = actuales.filter(d => d.iddireccion !== undefined);
                const eliminadas = anteriores.filter(ant =>
                    actuales.every(act => act.iddireccion !== ant.iddireccion)
                );
                

                // POST para nuevas
                for (let dir of nuevas) {
                    dir.idcliente = this.cliente.idcliente;
                    await this.guardarDireccion(dir);
                }
                // PUT para existentes
                for (let dir of existentes) {
                    await this.actualizarDireccion(dir);
                }
                // DELETE para eliminadas
                for (let dir of eliminadas) {
                    await this.eliminarDireccion(dir);
                }

                if (this.funcion) { this.funcion(); }
                this.data.notify(
                    'Cliente actualizado con éxito',
                    'Éxito',
                    this.data.alertType.success,
                    new ALertOption(),
                    () => this.close()
                );
            } else {
                this.data.notify(
                    'Error al actualizar cliente',
                    'Error',
                    this.data.alertType.error,
                    new ALertOption()
                );
            }
        } catch (e) {
            console.error('Error inesperado:', e);
            this.data.notify(
                'Error inesperado al actualizar',
                'Error',
                this.data.alertType.error,
                new ALertOption()
            );
        } finally {
            this.cliloading.hide();
        }
    }

    async createCliente() {
        this.cliloading.show('registrando Nuevo');
        try {
            const a = await this.data.AsyncPost(this.data.api.cliente, this.cliente);
            // En lugar de a.idcliente ?? compruebas:
            if (a && a.idcliente) {
                for (let dir of this.cliente.direcciones) {
                    dir.idcliente = a.idcliente;
                    await this.guardarDireccion(dir);
                }
                this.resetUI();
                this.data.notify(
                    'Registro guardado',
                    'Éxito',
                    this.data.alertType.success,
                    new ALertOption(),
                    () => this.close()
                );
            } else {
                this.data.notify(
                    'Error al registrar cliente',
                    'Error',
                    this.data.alertType.error,
                    new ALertOption()
                );
            }
        } catch (e) {
            console.error(e);
            const msg = e && e.error && e.error.documento && e.error.documento[0]
                ? e.error.documento[0]
                : 'Error desconocido';
            this.data.notify(
                msg,
                'Error al registrar cliente',
                this.data.alertType.error,
                new ALertOption()
            );
        } finally {
            this.cliloading.hide();
        }
    }


    close() {
        this.btnclosepg.nativeElement.click();
        // setTimeout(() => { this.isShow=false; }, 1000);
        // setTimeout(() => {if (this.funcion != null) { this.funcion(); } }, 10);
    }

    guardarDireccion(direccion: any) {
        return this.data.AsyncPost(this.data.api.clientedireccion, direccion)
    }

    actualizarDireccion(direccion: any) {
        return this.data.AsyncPut(this.data.api.clientedireccion, direccion.iddireccion, direccion)
    }

    eliminarDireccion(direccion: any) {
        return this.data.AsyncDelete(this.data.api.clientedireccion, direccion.iddireccion)
    }

}
