'use strict';
(() => {
 function normalize(value){
  value=value.trim();
  if(!value)return '';
  if(/^[a-z][a-z0-9+.-]*:/i.test(value)||value.startsWith('//'))return value.startsWith('//')?'https:'+value:value;
  return 'https://'+value;
 }
 for(const input of document.querySelectorAll('input[name="company_website"]')){
  input.type='text';input.inputMode='url';input.autocapitalize='none';input.spellcheck=false;
  if(!input.placeholder)input.placeholder='www.example.com';
  const update=()=>{input.value=normalize(input.value);input.setCustomValidity('');};
  input.addEventListener('blur',update);input.addEventListener('change',update);
 }
 document.addEventListener('submit',event=>{
  if(!(event.target instanceof HTMLFormElement))return;
  const input=event.target.elements.namedItem('company_website');
  if(input)input.value=normalize(input.value);
 },true);
})();
