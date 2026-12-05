'use strict';
(() => {
 function enquiryAt(hash) {
  if(!hash || hash==='#main')return null;
  let target;try{target=document.getElementById(decodeURIComponent(hash.slice(1)));}catch(_){return null;}
  if(!target)return null;
  const form=target.matches('form')?target:target.querySelector('form');
  if(!form || (!form.dataset.intake && form.id!=='enquiry'))return null;
  return form;
 }
 function reveal(form) {
  requestAnimationFrame(()=>{
   const input=[...form.querySelectorAll('input:not([type=hidden]):not([type=checkbox]),select,textarea')].find(el=>el.getClientRects().length&&!el.disabled);
   if(!input)return;
   const target=input.closest('label')||input;
   const header=document.querySelector('.site-header');
   const offset=(header?header.getBoundingClientRect().height:0)+24;
   input.focus({preventScroll:true});
   window.scrollTo({top:Math.max(0,window.scrollY+target.getBoundingClientRect().top-offset),behavior:'instant'});
  });
 }
 document.addEventListener('click',event=>{
  const link=event.target.closest('a[href]');if(!link)return;
  const url=new URL(link.href,location.href);
  if(url.origin!==location.origin||url.pathname!==location.pathname||url.search!==location.search)return;
  const form=enquiryAt(url.hash);if(!form)return;
  event.preventDefault();reveal(form);
 },true);
 // Cross-page showroom enquiries retain their solution prefill and align after loading.
 window.addEventListener('load',()=>{const form=enquiryAt(location.hash);if(form)reveal(form);});
})();
