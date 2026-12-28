// Keep the report's select as the value model. All interactions use the listbox.
function attachPicker(select) {
  const box=document.createElement('div');
  box.className='picker';
  const trigger=document.createElement('button');
  const label=document.createElement('span');
  trigger.append(label);
  trigger.id=select.id+'-button';
  trigger.setAttribute('aria-haspopup','listbox');
  const menu=document.createElement('div');
  menu.className='options';
  menu.id=select.id+'-options';
  menu.setAttribute('role','listbox');
  menu.setAttribute('aria-label',select.getAttribute('aria-label'));
  trigger.setAttribute('aria-controls',menu.id);
  select.after(box);
  box.append(trigger,menu);
  select.style.display='none';
  function sync(){
    box.hidden=select.hidden;
    label.textContent=select.selectedOptions[0]?.textContent || '';
    trigger.setAttribute('aria-label',select.getAttribute('aria-label')+', '+label.textContent);
  }
  function close(){
    menu.hidden=true;
    trigger.setAttribute('aria-expanded','false');
  }
  function open(){
    menu.replaceChildren();
    for(const option of select.options){
      const item=document.createElement('div');
      item.setAttribute('role','option');
      item.setAttribute('aria-selected',String(option.selected));
      item.tabIndex=-1;
      item.textContent=option.textContent;
      item.onclick=()=>{
        select.value=option.value;
        select.dispatchEvent(new Event('change',{bubbles:true}));
        sync();
        close();
        trigger.focus();
      };
      menu.append(item);
    }
    const rect=trigger.getBoundingClientRect();
    menu.hidden=false;
    trigger.setAttribute('aria-expanded','true');
    menu.style.minWidth=rect.width+'px';
    menu.style.left=Math.max(8,Math.min(innerWidth-menu.offsetWidth-8,rect.left))+'px';
    menu.style.top=(rect.bottom+menu.offsetHeight+6<innerHeight ? rect.bottom+6 : Math.max(6,rect.top-menu.offsetHeight-6))+'px';
    const current=menu.children[select.selectedIndex];
    current?.focus({preventScroll:true});
    current?.scrollIntoView({block:'nearest'});
  }
  trigger.onclick=()=>menu.hidden?open():close();
  box.addEventListener('keydown',e=>{
    if(e.key==='Escape'){close();trigger.focus();return}
    if(e.key==='Tab'){close();return}
    if(e.key==='Enter'||e.key===' '){
      if(e.target!==trigger){e.preventDefault();e.target.click()}
      return;
    }
    if(!['ArrowDown','ArrowUp','Home','End'].includes(e.key))return;
    e.preventDefault();
    if(menu.hidden){open();return}
    const items=[...menu.children];
    const next=items.indexOf(document.activeElement)+(e.key==='ArrowDown'?1:-1);
    items[e.key==='Home'?0:e.key==='End'?items.length-1:(next+items.length)%items.length].focus();
  });
  document.addEventListener('pointerdown',e=>{if(!box.contains(e.target))close()});
  window.addEventListener('resize',close);
  window.addEventListener('scroll',()=>{
    if(menu.hidden)return;
    const rect=trigger.getBoundingClientRect();
    if(rect.top<0||rect.bottom>innerHeight)close();
    else menu.style.top=(rect.bottom+menu.offsetHeight+6<innerHeight ? rect.bottom+6 : Math.max(6,rect.top-menu.offsetHeight-6))+'px';
  });
  new MutationObserver(sync).observe(select,{childList:true,attributes:true});
  document.addEventListener('click',sync);
  select.addEventListener('change',sync);
  sync();
  close();
}
document.querySelectorAll('select').forEach(attachPicker);
for(const button of document.querySelectorAll('#export, #json, #patch')){
  const icon=document.createElementNS('http://www.w3.org/2000/svg','svg');
  icon.setAttribute('viewBox','0 0 20 20');
  icon.setAttribute('aria-hidden','true');
  icon.innerHTML='<path d="M10 2.5V12m-4-4 4 4 4-4M3 12.5V15a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-2.5" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>';
  button.prepend(icon);
}

function metrics(...items) {
  const box = document.querySelector('.metrics');
  box.replaceChildren();
  for (const [label, count, tone] of items) {
    const item = document.createElement('span');
    const number = document.createElement('b');
    number.textContent = count;
    if (tone && count) item.className = tone;
    item.append(number, label);
    box.append(item);
  }
}
