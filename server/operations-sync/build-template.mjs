import fs from 'node:fs/promises';
import {Workbook, SpreadsheetFile} from '@oai/artifact-tool';
const directory = new URL('.', import.meta.url).pathname;
const headers = JSON.parse(await fs.readFile(directory+'headers.json','utf8'));
const wb = Workbook.create();
const widths = {
 Companies:[48,40,22,38,18,64],
 Requests:[32,48,34,24,23,26,40,12,23,48,62,22,24,45,22,24,30,55,24,24,55,64],
 Communications:[32,24,42,55,62,72]
};
for (const [name, fields] of Object.entries(headers)) {
 const s=wb.worksheets.add(name), end=String.fromCharCode(64+fields.length);
 s.showGridLines=false; s.getRange(`A1:${end}7`).format.font={name:'Helvetica Neue',size:10,color:'#263C4A'};
 s.getRange(`A1:${end}7`).format.verticalAlignment='center';
 s.getRange('A2').values=[['KCAP Operations Register']];
 s.getRange(`A2:${end}2`).format.font={name:'Helvetica Neue',size:14,color:'#0B3154'};
 s.getRange(`A2:${end}2`).format.borders={bottom:{style:'thin',color:'#B8D2D2'}};
 s.getRange('A3:D3').values=[[name,'TEST only','As of (Tashkent)',new Date('2026-12-05T00:00:00Z')]];
 s.getRange('D3').setNumberFormat('yyyy-mm-dd hh:mm:ss');
 s.getRange(`A5:${end}5`).values=[fields];
 s.getRange(`A5:${end}5`).format={fill:'#0B3154',font:{name:'Helvetica Neue',size:10,bold:true,color:'#FFFFFF'},horizontalAlignment:'center',verticalAlignment:'center',wrapText:true,rowHeight:28};
 s.getRange(`A6:${end}6`).values=[fields.map(()=> '')];
 s.getRange(`A6:${end}6`).format={font:{name:'Helvetica Neue',size:10,color:'#263C4A'},verticalAlignment:'center',wrapText:true,rowHeight:14};
 fields.forEach((_,i)=>s.getRangeByIndexes(0,i,7,1).format.columnWidth=widths[name][i]);
 if(name==='Companies') {s.getRange('E6').values=[[0]];s.getRange('E6').setNumberFormat('#,##0');s.getRange('E6').format.horizontalAlignment='right';}
 if(name==='Requests') {
  for(const col of ['D','S','T']){s.getRange(col+'6').values=[[new Date('2026-12-05T00:00:00Z')]];s.getRange(col+'6').setNumberFormat('yyyy-mm-dd hh:mm');}
  s.getRange('S7').values=[[new Date('2026-12-05T00:00:00Z')]];s.getRange('S7').setNumberFormat('yyyy-mm-dd');
  for(const [status,fill,color] of [['New','#EEF2F5','#263C4A'],['In Progress','#E6EFF7','#173D66'],['Awaiting Response','#FFF2D5','#725012'],['Closed','#E7F1E9','#295A37']])
   s.getRange('P6:P10005').conditionalFormats.add('containsText',{text:status,format:{fill,font:{color}}});
 }
 if(name==='Communications'){s.getRange('B6').values=[[new Date('2026-12-05T00:00:00Z')]];s.getRange('B6').setNumberFormat('yyyy-mm-dd hh:mm:ss');}
 const table=s.tables.add(`A5:${end}6`,true,'KCAP'+name);table.showFilterButton=true;
 s.freezePanes.freezeRows(5);s.freezePanes.freezeColumns(name==='Requests'?3:name==='Companies'?2:1);
}
wb.recalculate();
const file=await SpreadsheetFile.exportXlsx(wb);await file.save(directory+'register-template.xlsx');
console.log('Three-sheet template exported.');
