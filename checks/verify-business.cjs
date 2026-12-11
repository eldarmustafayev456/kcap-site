const fs=require('fs'),vm=require('vm'),assert=require('assert');
const script=fs.readFileSync(__dirname+'/../website/assets/business-enquiry.js','utf8');
const cases=JSON.parse(fs.readFileSync(__dirname+'/business-services.json','utf8'));
for(const [language,titles]of Object.entries(cases)){
 const message={value:'',dispatchEvent(){}},mode={value:'membership'};
 const form={dataset:{language},elements:{namedItem:name=>name==='message'?message:mode}};
 const links=titles.map(title=>({dataset:{enquireService:title},addEventListener(type,handler){this.handler=handler;}}));
 const document={querySelector:()=>form,querySelectorAll:()=>links};
 vm.runInNewContext(script,{document,Event:class{constructor(type){this.type=type;}}});
 links[0].handler();message.value+='Synthetic visitor text · 회사 & company';
 links[4].handler();const before=message.value;links[4].handler();assert.equal(message.value,before);
 assert(message.value.endsWith('Synthetic visitor text · 회사 & company'));
 assert(message.value.startsWith({en:'Service',ru:'Услуга',ko:'문의 서비스'}[language]+': '+titles[4]+'\n\n'));
 assert.equal(mode.value,'membership');
 for(const link of links){link.handler();assert(message.value.endsWith('Synthetic visitor text · 회사 & company'));assert.equal(mode.value,'membership');}
}
console.log('All '+Object.values(cases).flat().length+' localized service links preserve visitor text and the selected membership mode.');
