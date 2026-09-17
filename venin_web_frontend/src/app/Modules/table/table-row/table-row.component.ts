import { Component, EventEmitter, Input, OnInit, Output } from '@angular/core';

@Component({
  selector: 'app-table-row',
  templateUrl: './table-row.component.html',
  styleUrls: ['./table-row.component.css']
})
export class TableRowComponent implements OnInit {
  @Input() cliente?;
  @Input() documen?;
  @Input() hora?;
  @Input() index=0;
  @Output() event: EventEmitter<number> = new EventEmitter<number>();
  isselect:boolean = false;
  constructor() { 

  }

  ngOnInit() {
  }
  mouseenter(){
    this.isselect = true;
  }
  mouseleave(){
    this.isselect = false;
  }
  selected(){
    this.event.emit(this.index);
  }


}
