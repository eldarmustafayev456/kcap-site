'use strict';
(() => {
 const labels=JSON.parse(document.querySelector('#ui-labels')?.textContent||'{}');
 const errors={en:{url:'Use a valid http:// or https:// link.',permission:'Confirm publication permission or remove the buyer contact.',buyer:'Provide a buyer email or clear the publication permission.',length:'Please shorten this field to {max} characters.'},ru:{url:'Введите действительную ссылку http:// или https://.',permission:'Разрешите публикацию либо удалите контакт для покупателей.',buyer:'Укажите почту для покупателей либо снимите согласие на публикацию.',length:'Сократите текст до {max} символов.'},ko:{url:'유효한 http:// 또는 https:// 링크를 입력해 주세요.',permission:'연락처 공개에 동의하거나 구매자 연락처를 삭제해 주세요.',buyer:'구매자 이메일을 입력하거나 공개 동의를 해제해 주세요.',length:'입력 내용을 {max}자 이내로 줄여 주세요.'}}[document.documentElement.lang]||{};
 const theme=document.querySelector('[data-theme-toggle]');
 function themeLabel(){if(theme)theme.setAttribute('aria-label',labels.theme+' · '+(document.documentElement.dataset.theme==='dark'?labels.dark:labels.light));}
 themeLabel();theme?.addEventListener('click',()=>{const value=document.documentElement.dataset.theme==='dark'?'light':'dark';document.documentElement.dataset.theme=value;try{localStorage.setItem('kcap-theme',value);}catch(_){}themeLabel();});
 document.addEventListener('click',event=>{for(const menu of document.querySelectorAll('.secondary-menu[open]'))if(!menu.contains(event.target))menu.open=false;});
 document.addEventListener('keydown',event=>{if(event.key==='Escape')for(const menu of document.querySelectorAll('.secondary-menu[open]')){menu.open=false;menu.querySelector('summary').focus();}});
 const syncLanguage=()=>document.querySelectorAll('.language-link').forEach(a=>{a.href=a.href.split('?')[0].split('#')[0]+location.search+location.hash;});syncLanguage();
 const businessForm=document.querySelector('form[data-intake="business_landing"]');
 if(businessForm){
  const section=document.querySelector('#business-landing'),fields=section.querySelector('[data-business-fields]'),mode=businessForm.elements.namedItem('service_mode');
  if(location.hash==='#business-landing'){fields.hidden=false;section.querySelector('[data-business-open]').hidden=true;}
  const syncMode=()=>document.querySelectorAll('[data-business-mode]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.businessMode===mode.value)));
  mode.addEventListener('change',syncMode);
  document.addEventListener('click',event=>{
   const trigger=event.target.closest('[data-business-start],[data-business-mode],[data-enquire-service]');if(!trigger)return;
   fields.hidden=false;section.querySelector('[data-business-open]').hidden=true;
   if(trigger.dataset.businessMode){mode.value=trigger.dataset.businessMode;mode.dispatchEvent(new Event('change',{bubbles:true}));syncMode();}
   if(trigger.dataset.enquireService){section.querySelector('[data-business-selected]').hidden=false;section.querySelector('[data-business-service-name]').textContent=trigger.dataset.enquireService;}
   if(trigger.tagName==='BUTTON')section.scrollIntoView({block:'start',behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth'});
   businessForm.elements.namedItem('company_name').focus({preventScroll:true});
  },true);
 }
 for(const form of document.querySelectorAll('form[data-filter]')){
  const kind=form.dataset.filter,container=document.querySelector('[data-catalogue="'+kind+'"]');if(!container)continue;
  const initial=new URLSearchParams(location.search);
  for(const control of form.elements)if(control.name&&initial.has(control.name))control.value=initial.get(control.name);
  let selectedKind=initial.get('type')||'all';
  function update(push=true){
   const data=new FormData(form),q=String(data.get('search')||'').trim().toLocaleLowerCase(),country=String(data.get('country')||'all'),sector=String(data.get('sector')||'all');let count=0;
   for(const row of container.querySelectorAll('[data-item]')){row.hidden=!(row.dataset.search.toLocaleLowerCase().includes(q)&&(country==='all'||row.dataset.country===country)&&(sector==='all'||row.dataset.sector===sector)&&(selectedKind==='all'||row.dataset.kind===selectedKind));if(!row.hidden)count++;}
   document.querySelector('[data-count]').textContent=count;document.querySelector('[data-empty]').hidden=count>0;
   document.querySelectorAll('.showroom-sidebar [data-sector]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.sector===sector)));
   form.querySelectorAll('[data-kind]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.kind===selectedKind)));
   if(push){const params=new URLSearchParams();for(const [name,value]of data)if(value&&value!=='all')params.set(name,value);if(selectedKind!=='all')params.set('type',selectedKind);history.replaceState(null,'',location.pathname+(params.size?'?'+params:'')+location.hash);syncLanguage();}
  }
  form.addEventListener('submit',e=>e.preventDefault());form.addEventListener('input',()=>update());form.addEventListener('change',()=>update());
  for(const b of form.querySelectorAll('[data-kind]'))b.addEventListener('click',()=>{selectedKind=b.dataset.kind;update();});
  for(const b of document.querySelectorAll('.showroom-sidebar [data-sector]'))b.addEventListener('click',()=>{form.elements.sector.value=b.dataset.sector;update();});
  update(false);
 }
 function validHttp(value){if(!value)return true;try{const u=new URL(value);return ['http:','https:'].includes(u.protocol)&&!!u.hostname&&!u.username&&!u.password&&!/\s/.test(value);}catch(_){return false;}}
 function fieldLabel(el){const label=el.closest('label');return(label?.querySelector('span')?.textContent||Array.from(label?.childNodes||[]).filter(n=>n.nodeType===3).map(n=>n.textContent).join('')||el.name).trim().replace(/\s*\*$/,'');}
 for(const form of document.querySelectorAll('form[data-mailto]')){
  const status=form.querySelector('[role=status]')||document.createElement('p');if(!status.parentNode){status.className='form-status';status.setAttribute('role','status');form.append(status);}
  const params=new URLSearchParams(location.search),message=form.elements.namedItem('message');
  if(form.id==='enquiry'){
   const project=params.get('project');if(project&&form.dataset.projectRoutes){try{const routes=JSON.parse(form.dataset.projectRoutes);if(Object.hasOwn(routes,project)){location.replace(routes[project]);continue;}}catch(_){}}
   if(form.elements.topic&&params.get('topic')==='project')form.elements.topic.value='project';
   const solution=params.get('solution');const allowed={'industrial-pumps':'Industrial Pumps','water-treatment-systems':'Water Treatment Systems','household-chemicals':'Household Chemicals','engineering-design':'Engineering & Design'};
   if(message&&Object.hasOwn(allowed,solution))message.value='Showroom: '+allowed[solution]+'\n\n';
  }
  const clear=()=>{for(const el of form.elements)if(el.setCustomValidity)el.setCustomValidity('');};form.addEventListener('input',clear);form.addEventListener('change',clear);
  form.addEventListener('submit',event=>{
   event.preventDefault();clear();
   for(const el of form.querySelectorAll('input[required]:not([type=checkbox]),textarea[required]'))if(!el.value.trim()){el.setCustomValidity(el.closest('label')?.textContent.trim()||'Required');form.reportValidity();return;}
   for(const el of form.querySelectorAll('input[maxlength],textarea[maxlength]'))if(el.value.length>el.maxLength){el.setCustomValidity(errors.length.replace('{max}',String(el.maxLength)));form.reportValidity();return;}
   for(const name of ['company_website','offer_url']){const el=form.elements.namedItem(name);if(el&&!validHttp(el.value.trim())){el.setCustomValidity(errors.url);form.reportValidity();return;}}
   const buyer=form.elements.namedItem('buyer_email'),permission=form.elements.namedItem('buyer_contact_publication_consent');
   if(buyer&&permission&&Boolean(buyer.value.trim())!==permission.checked){(buyer.value.trim()?permission:buyer).setCustomValidity(buyer.value.trim()?errors.permission:errors.buyer);form.reportValidity();return;}
   if(form.elements.namedItem('website')?.value)return;
   if(!form.reportValidity())return;
   const kind=form.dataset.intake||'contact',title=form.elements.namedItem('project_title')?.value||form.elements.namedItem('offer_name')?.value||document.title.replace(/\s*[—|]\s*KCAP.*$/,'');
   const subject='KCAP | '+kind.replaceAll('_',' ')+' | '+title;
   const lines=[];
   if(form.elements.namedItem('project_id')?.value)lines.push('Project: '+form.elements.namedItem('project_id').value);
   for(const el of form.elements){if(!el.name||el.type==='hidden'||['website','privacy_consent'].includes(el.name)||el.type==='submit')continue;let value=el.type==='checkbox'?(el.checked?'Yes':'No'):el.tagName==='SELECT'?(el.selectedOptions[0]?.textContent||el.value):el.value.trim();if(value)lines.push(fieldLabel(el)+': '+value);}
   lines.push('Page: '+location.origin+location.pathname);
   const body=lines.join('\n\n'),mailto='mailto:project@koreacentralasia.com?subject='+encodeURIComponent(subject)+'&body='+encodeURIComponent(body);
   let result=form.querySelector('.mail-result');if(!result){result=document.createElement('section');result.className='mail-result';form.append(result);}result.replaceChildren();
   const notice=document.createElement('p');notice.textContent=labels.mail_ready;result.append(notice);
   const area=document.createElement('textarea');area.readOnly=true;area.setAttribute('aria-label',labels.copy_message);area.value='To: project@koreacentralasia.com\nSubject: '+subject+'\n\n'+body;result.append(area);
   const actions=document.createElement('div');actions.className='mail-actions';const open=document.createElement('a');open.className='action';open.href=mailto;open.textContent=labels.open_email;actions.append(open);
   const copy=document.createElement('button');copy.type='button';copy.className='text-link';copy.textContent=labels.copy_message;copy.addEventListener('click',async()=>{try{await navigator.clipboard.writeText(area.value);copy.textContent=labels.copied;}catch(_){area.focus();area.select();}});actions.append(copy);result.append(actions);
   const fallback=document.createElement('p');fallback.className='note';fallback.textContent=labels.email_unavailable;result.append(fallback);status.textContent=labels.mail_ready;
   // Preparing a draft never opens an external application automatically.
   // The visitor explicitly opens their email app, reviews the draft and sends it.
  });
  for(const b of form.querySelectorAll('[type=submit]'))b.disabled=false;
 }
})();
