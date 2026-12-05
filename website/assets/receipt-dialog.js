'use strict';
(() => {
 const lang=document.documentElement.lang;
 const text={en:['Thank you! Your enquiry is registered.','Your reference','Keep this number for future correspondence with KCAP.','Copy reference','Close','Copied','Select and copy the reference below.'],ru:['Спасибо! Ваша заявка зарегистрирована.','Номер заявки','Сохраните этот номер для дальнейшего обращения в KCAP.','Скопировать номер','Закрыть','Скопировано','Выделите и скопируйте номер ниже.'],ko:['감사합니다. 문의가 등록되었습니다.','접수 번호','KCAP에 다시 문의하실 때 이 번호를 알려 주세요.','접수 번호 복사','닫기','복사되었습니다','아래 접수 번호를 선택하여 복사해 주세요.']}[lang]||['Thank you! Your enquiry is registered.','Your reference','Keep this number for future correspondence with KCAP.','Copy reference','Close','Copied','Select and copy the reference below.'];
 const locale=['en','ko','ru'].includes(lang)?lang:'en';
 function returnTarget(status){
  const kind=status.closest('form')?.dataset.intake||'contact';
  const module=kind==='project_interest'?'projects':kind==='showroom_offer'?'showroom':kind==='business_landing'?'business-landing':new URLSearchParams(location.search).has('solution')?'showroom':'home';
  let path='/'+locale+'/'+(module==='home'?'':module+'/');
  if(module==='projects'||module==='showroom'){
   try{const previous=new URL(document.referrer);if(previous.origin===location.origin&&previous.pathname===path)path+=previous.search;}catch(_){}
  }
  const labels={en:{projects:'Back to projects',showroom:'Back to Showroom','business-landing':'Back to Business Landing',home:'Back to home'},ru:{projects:'Вернуться к проектам',showroom:'Вернуться в Showroom','business-landing':'Вернуться в Business Landing',home:'На главную'},ko:{projects:'프로젝트 목록으로',showroom:'쇼룸으로','business-landing':'비즈니스 랜딩으로',home:'홈으로'}};
  return {path,label:labels[locale][module]};
 }
 const shown=new Set();
 function receipt(status){
  if(status.dataset.state!=='accepted')return;
  const id=status.textContent.match(/\bKCAP-R-[0-9]{4}-[0-9]{4,12}\b/)?.[0];
  if(!id||shown.has(id))return;
  shown.add(id);
  const old=document.querySelector('#kcap-receipt-dialog');if(old)old.remove();
  const destination=returnTarget(status);
  const dialog=document.createElement('dialog');dialog.id='kcap-receipt-dialog';dialog.className='receipt-dialog';dialog.setAttribute('aria-labelledby','receipt-title');dialog.setAttribute('aria-describedby','receipt-description');
  const mark=document.createElement('span');mark.className='receipt-mark';mark.textContent='✓';mark.setAttribute('aria-hidden','true');
  const title=document.createElement('h2');title.id='receipt-title';title.textContent=text[0];
  const label=document.createElement('p');label.className='receipt-label';label.textContent=text[1];
  const reference=document.createElement('p');reference.className='receipt-reference';reference.textContent=id;
  const description=document.createElement('p');description.id='receipt-description';description.textContent=text[2];
  const actions=document.createElement('div');actions.className='receipt-actions';
  const copy=document.createElement('button');copy.type='button';copy.className='action secondary';copy.textContent=text[3];
  const close=document.createElement('button');close.type='button';close.className='action';close.textContent=destination.label;close.autofocus=true;
  const feedback=document.createElement('p');feedback.className='receipt-feedback';feedback.setAttribute('role','status');
  copy.addEventListener('click',async()=>{try{await navigator.clipboard.writeText(id);feedback.textContent=text[5];}catch(_){const range=document.createRange();range.selectNodeContents(reference);const selection=window.getSelection();selection.removeAllRanges();selection.addRange(range);feedback.textContent=text[6];}});
  close.addEventListener('click',()=>dialog.close());
  dialog.addEventListener('close',()=>{const form=status.closest('form');if(form)form.hidden=true;window.location.replace(destination.path);});
  actions.append(copy,close);dialog.append(mark,title,label,reference,description,actions,feedback);document.body.append(dialog);dialog.showModal();
 }
 if(!document.querySelector('#receipt-dialog-style')){
  const style=document.createElement('style');style.id='receipt-dialog-style';style.textContent='.receipt-dialog{width:min(520px,calc(100% - 32px));max-height:calc(100dvh - 32px);overflow:auto;padding:28px;border:1px solid var(--line);border-radius:8px;background:var(--surface);color:var(--ink);box-shadow:0 20px 80px #0005;margin:auto}.receipt-dialog::backdrop{background:#061b2bcc}.receipt-mark{display:flex;width:44px;height:44px;align-items:center;justify-content:center;border-radius:50%;background:var(--tint);color:var(--accent);font-size:26px;margin-bottom:18px}.receipt-dialog h2{font-size:1.5rem;margin:0 0 20px}.receipt-label{font-size:.875rem!important;margin:0 0 6px!important}.receipt-reference{font-size:1.25rem!important;font-weight:700;color:var(--accent)!important;background:var(--tint);padding:14px 16px;border-radius:3px;overflow-wrap:anywhere;margin:0 0 18px!important}.receipt-dialog p{font-size:1rem;line-height:1.7}.receipt-actions{display:flex;flex-wrap:wrap;gap:12px;margin-top:24px}.receipt-feedback{font-size:.875rem!important;min-height:1.5em;margin-top:12px!important}';document.head.append(style);
 }
 for(const status of document.querySelectorAll('form[data-endpoint] [role="status"]')){
  new MutationObserver(()=>receipt(status)).observe(status,{childList:true,subtree:true,characterData:true,attributes:true,attributeFilter:['data-state']});
  receipt(status);
 }
})();
