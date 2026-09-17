import { Area } from "../area/area";
import { TipoCargo } from '../tipocargo/tipo-cargo';

export class Cargo {
    n?:string;
    id?:string;
    nombre?:string;
    fechareg?:string;
    fechamod?:string;
    activo?:number;
    descripcion?:string;
    usuario_id?:string;
    area?:Area;
    tipocargo?:TipoCargo;
    constructor(){
        this.area = new Area();
        this.tipocargo = new TipoCargo();
    }
}
