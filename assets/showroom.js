'use strict';
// Showroom catalogue, preview-only examples. No remote request or storage.
(() => {
  const catalogue=document.querySelector('[data-showroom-catalogue]');
  if(!catalogue) return;
  const search=catalogue.querySelector('[data-showroom-search]');
  const category=catalogue.querySelector('[data-showroom-category]');
  const buttons=[...catalogue.querySelectorAll('[data-showroom-type]')];
  const cards=[...catalogue.querySelectorAll('.showroom-card')];
  const count=catalogue.querySelector('[data-showroom-count]'),empty=catalogue.querySelector('[data-showroom-empty]');
  if(!search||!category||!count||!empty||!buttons.length)return;
  let selected='all';
  function filter(){
    const term=search.value.trim().toLocaleLowerCase();let visible=0;
    for(const card of cards){
      const show=(selected==='all'||card.dataset.type===selected)&&(category.value==='all'||card.dataset.category===category.value)&&card.dataset.search.toLocaleLowerCase().includes(term);
      card.hidden=!show;if(show)visible++;
    }
    count.textContent=count.dataset.label+': '+visible;empty.hidden=visible!==0;
  }
  for(const button of buttons)button.addEventListener('click',()=>{
    selected=button.dataset.showroomType;
    for(const other of buttons)other.setAttribute('aria-pressed',String(other===button));
    filter();
  });
  search.addEventListener('input',filter);category.addEventListener('change',filter);filter();
})();
