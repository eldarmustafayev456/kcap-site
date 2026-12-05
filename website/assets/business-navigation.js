'use strict';
(() => {
 const form=document.querySelector('form[data-intake="business_landing"]');
 if(!form)return;
 document.addEventListener('click',event=>{
  const trigger=event.target.closest('[data-business-start],[data-business-mode],[data-enquire-service]');
  if(!trigger)return;
  // Cancel the native anchor jump; the existing handlers still open and prefill the form.
  event.preventDefault();
  requestAnimationFrame(()=>{
   const input=form.elements.namedItem('company_name');
   const target=input.closest('label')||input;
   const header=document.querySelector('.site-header');
   const offset=(header?header.getBoundingClientRect().height:0)+24;
   input.focus({preventScroll:true});
   window.scrollTo({top:Math.max(0,window.scrollY+target.getBoundingClientRect().top-offset),behavior:'instant'});
  });
 },true);
})();
