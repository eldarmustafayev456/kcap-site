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
  let busy=false,accepted=false,attempt=null;
  form.addEventListener('submit',async event=>{
   event.preventDefault();if(busy||accepted)return;clear();
   for(const el of form.querySelectorAll('input[required]:not([type=checkbox]),textarea[required]'))if(!el.value.trim()){el.setCustomValidity(el.closest('label')?.textContent.trim()||'Required');form.reportValidity();return;}
   for(const el of form.querySelectorAll('input[maxlength],textarea[maxlength]'))if(el.value.length>el.maxLength){el.setCustomValidity(errors.length.replace('{max}',String(el.maxLength)));form.reportValidity();return;}
   for(const name of ['company_website','offer_url']){const el=form.elements.namedItem(name);if(el&&!validHttp(el.value.trim())){el.setCustomValidity(errors.url);form.reportValidity();return;}}
   const buyer=form.elements.namedItem('buyer_email'),permission=form.elements.namedItem('buyer_contact_publication_consent');
   if(buyer&&permission&&Boolean(buyer.value.trim())!==permission.checked){(buyer.value.trim()?permission:buyer).setCustomValidity(buyer.value.trim()?errors.permission:errors.buyer);form.reportValidity();return;}
   if(form.elements.namedItem('website')?.value)return;
   if(!form.reportValidity())return;

   const kind=form.dataset.intake||'contact',lang=form.dataset.language||document.documentElement.lang;
   const value=n=>String(form.elements.namedItem(n)?.value||'').trim();
   const checked=n=>Boolean(form.elements.namedItem(n)?.checked);
   if(!checked('privacy_consent'))return;
   let projectMessage=value('message');
   if(kind==='project_interest'){
    // The intended role travels inside the existing message field; the intake contract is unchanged.
    const role=value('intended_role');
    if(role)projectMessage=({en:'Role',ru:'Роль',ko:'참여 역할'}[lang]||'Role')+': '+role+'\n\n'+projectMessage;
    if(projectMessage.length>2000){const el=form.elements.namedItem('message');el.setCustomValidity(errors.length.replace('{max}',String(Math.max(0,2000-(projectMessage.length-value('message').length)))));form.reportValidity();return;}
   }
   const data={schema_version:'0.1',request_type:kind,language:lang,
    company_name:value(kind==='contact'?'organisation':'company_name'),company_country:value('company_country'),
    contact_name:value(kind==='contact'?'name':'contact_name'),contact_email:value(kind==='contact'?'email':'contact_email'),
    company_website:value('company_website'),website:value('website'),consent:{accepted:true,version:form.dataset.consentVersion}};
   if(kind==='project_interest')Object.assign(data,{project_id:value('project_id'),project_title:value('project_title'),message:projectMessage});
   if(kind==='business_landing')Object.assign(data,{service_mode:value('service_mode'),message:value('message')});
   if(kind==='contact')Object.assign(data,{topic:value('topic'),message:value('message')});
   if(kind==='showroom_offer')Object.assign(data,{offer_type:value('offer_type'),category:value('category'),offer_name:value('offer_name'),offer_description:value('offer_description'),offer_url:value('offer_url'),buyer_email:value('buyer_email'),buyer_contact_publication_consent:checked('buyer_contact_publication_consent')});
   const buttons=Array.from(form.querySelectorAll('[type=submit]'));
   busy=true;buttons.forEach(b=>b.disabled=true);form.setAttribute('aria-busy','true');status.textContent=labels.sending;
   const controller=new AbortController();let timer;
   try{
    if(!crypto.randomUUID||!crypto.subtle)throw Error('secure_browser_required');
    const fp=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(JSON.stringify(data))))).map(v=>v.toString(16).padStart(2,'0')).join('');
    if(!attempt||attempt.fingerprint!==fp){
     let saved;try{saved=JSON.parse(sessionStorage.getItem('kcap-request-key')||'null');}catch(_){}
     attempt=saved?.fingerprint===fp&&Date.now()-saved.created<86400000&&/^[0-9a-f-]{36}$/.test(saved.key)?saved:{fingerprint:fp,key:crypto.randomUUID(),created:Date.now()};
     try{sessionStorage.setItem('kcap-request-key',JSON.stringify(attempt));}catch(_){}
    }
    if(form.dataset.endpoint!=='https://forms.koreacentralasia.com/website-enquiry.php')throw Error('endpoint');
    timer=setTimeout(()=>controller.abort(),15000);
    const response=await fetch(form.dataset.endpoint,{method:'POST',credentials:'omit',headers:{'Content-Type':'application/json'},body:JSON.stringify({...data,idempotency_key:attempt.key}),signal:controller.signal});
    const result=await response.json().catch(()=>null);
    if([200,202].includes(response.status)&&result?.ok===true&&result.schema_version==='0.1'&&result.status==='accepted'&&result.idempotency_key===attempt.key&&/^KCAP-R-[0-9]{4}-[0-9]{4,12}$/.test(result.request_id)){
     accepted=true;status.textContent=labels.mail_ready+result.request_id;status.dataset.state='accepted';
     for(const el of form.elements)el.disabled=true;
    }else{status.textContent=response.status===429?labels.rate:response.status===422?labels.invalid:response.status===409?labels.conflict:labels.failed;status.dataset.state='error';}
   }catch(_){status.textContent=labels.failed;status.dataset.state='error';}
   finally{clearTimeout(timer);busy=false;form.removeAttribute('aria-busy');if(!accepted)buttons.forEach(b=>b.disabled=false);}
  });
  for(const b of form.querySelectorAll('[type=submit]'))b.disabled=false;
 }
})();
