const fs=require('fs'),vm=require('vm'),assert=require('assert');
const script=fs.readFileSync(__dirname+'/../website/assets/release.js','utf8');
class Element{
 constructor(tag='div'){this.tagName=tag.toUpperCase();this.children=[];this.attributes={};this.handlers={};this.value='';this.type='text';this.name='';this.checked=false;this.required=false;this.error='';}
 append(...xs){this.children.push(...xs);for(const x of xs)x.parentNode=this;}
 replaceChildren(){this.children=[];}
 setAttribute(k,v){this.attributes[k]=v;}
 addEventListener(k,f){this.handlers[k]=f;}
 setCustomValidity(x){this.error=x;}
 closest(){return {querySelector:()=>({textContent:this.label||this.name}),childNodes:[]};}
 click(){this.clicked=true;}
 focus(){}select(){}
}
function run(kind,values){
 const form=new Element('form');form.dataset={intake:kind};form.elements=[];form.status=new Element('p');form.status.parentNode=form;form.querySelector=s=>s==='[role=status]'?form.status:s==='.mail-result'?form.children.find(x=>x.className==='mail-result')||null:null;
 for(const [name,value]of Object.entries(values)){
  const el=new Element(name==='message'?'textarea':'input');el.name=name;el.value=typeof value==='boolean'?'on':value;el.type=typeof value==='boolean'?'checkbox':['project_id','project_title'].includes(name)?'hidden':name.includes('email')?'email':'text';el.checked=value===true;
  if(name==='message')el.maxLength=2000;
  form.elements.push(el);form.elements[name]=el;
 }
 form.elements.namedItem=n=>form.elements.find(x=>x.name===n)||null;
 form.querySelectorAll=s=>s==='[type=submit]'?[]:s.startsWith('input[required]')?form.elements.filter(x=>x.required&&x.type!=='checkbox'):s==='input[maxlength],textarea[maxlength]'?form.elements.filter(x=>x.maxLength):[];
 form.reportValidity=()=>form.elements.every(x=>!x.error&&(!x.required||x.type==='checkbox'?(!x.required||x.checked):!!x.value.trim()));
 const labels={theme:'Theme',light:'Light',dark:'Dark',mail_ready:'Draft ready; send it in your email app.',open_email:'Open email',copy_message:'Copy',copied:'Copied',email_unavailable:'Copy and email project@koreacentralasia.com'};
 const document={documentElement:{lang:'en',dataset:{theme:'light'}},title:'KCAP',querySelector:s=>s==='#ui-labels'?{textContent:JSON.stringify(labels)}:null,querySelectorAll:s=>s==='form[data-mailto]'?[form]:[],addEventListener(){},createElement:t=>new Element(t)};
 vm.runInNewContext(script,{document,location:{search:'',pathname:'/en/projects/kcap-kg-001/',origin:'https://koreacentralasia.com'},URL,URLSearchParams,localStorage:{setItem(){}},navigator:{clipboard:{async writeText(){}}}});
 form.handlers.submit({preventDefault(){}});
 const result=form.children.find(x=>x.className==='mail-result');
 return {form,result,anchor:result?.children.find(x=>x.className==='mail-actions')?.children.find(x=>x.tagName==='A')};
}
const p=run('project_interest',{project_id:'KCAP-KG-001',project_title:'Agroplast',company_name:'Test & 회사',message:'Synthetic enquiry: pumps & filters',privacy_consent:true});
assert(p.anchor && !p.anchor.clicked);assert(p.anchor.href.startsWith('mailto:project@koreacentralasia.com?'));
const mail=new URL(p.anchor.href);assert.equal(mail.searchParams.get('subject'),'KCAP | project interest | Agroplast');assert(mail.searchParams.get('body').includes('Test & 회사'));assert(mail.searchParams.get('body').includes('pumps & filters'));assert(!/accepted|successfully sent/i.test(p.form.status.textContent));
assert(!run('showroom_offer',{offer_name:'Test offer',buyer_email:'synthetic@example.invalid',buyer_contact_publication_consent:false}).result);
assert(run('showroom_offer',{offer_name:'Test offer',buyer_email:'synthetic@example.invalid',buyer_contact_publication_consent:true}).anchor);
assert(!run('showroom_offer',{offer_name:'Test offer',buyer_email:'',buyer_contact_publication_consent:true}).result);
assert(!run('business_landing',{company_website:'javascript:alert(1)',message:'Synthetic'}).result);
assert(run('business_landing',{company_website:'https://example.invalid/',message:'Market Intelligence — synthetic'}).anchor);
assert(!run('business_landing',{message:'x'.repeat(2001)}).result);
console.log('Prepared-email encoding, destination and validation checks passed; no message was sent.');
