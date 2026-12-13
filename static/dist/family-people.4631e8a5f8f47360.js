/* A family tree is another view of the same authorized people. */
(function(){
 const params=new URLSearchParams(location.search),body=document.body;
 const key='memoir.people-view.v1.'+body.dataset.userId+'.'+body.dataset.familyId;
 try {
  if(params.has('view'))localStorage.setItem(key,params.get('view'));
  else if(!params.has('q') && localStorage.getItem(key)==='tree'){
   const target=new URL(location.href);target.searchParams.set('view','tree');location.replace(target.href);return;
  }
 }catch(e){}
 const holder=document.getElementById('tree'),data=document.getElementById('family-tree-data');
 if(!holder||!data)return;
 const status=document.getElementById('tree-status'),reset=document.getElementById('tree-reset'),expand=document.getElementById('tree-expand');
 const tools=document.getElementById('tree-view-tools'),zoomIn=tools.querySelector('[data-tree-action=zoom-in]'),zoomOut=tools.querySelector('[data-tree-action=zoom-out]'),move=tools.querySelector('[data-tree-action=move]');
 const zoomLabel=document.getElementById('tree-zoom');
 const header=document.querySelector('.topbar'),section=document.getElementById('family-tree'),fullscreen=tools.querySelector('[data-tree-action=fullscreen]');
 let chart,cardRenderer,collapsed,moving=false,full=false,fullscreenBusy=false,returnScroll=null;
 let view=null,manual=false;
 function fullState(active){
  if(active===full)return;
  full=active;if(active)returnScroll=[window.scrollX,window.scrollY];
  section.classList.toggle('tree-fullscreen',active);body.classList.toggle('tree-fullscreen-open',active);
  fullscreen.setAttribute('aria-pressed',String(active));fullscreen.setAttribute('aria-label',active?'退出家族树全屏':'全屏查看家族树');fullscreen.querySelector('span').textContent=active?'退出全屏':'全屏';fullscreen.title=fullscreen.getAttribute('aria-label');
  if(active){section.setAttribute('role','dialog');section.setAttribute('aria-modal','true');section.setAttribute('aria-label','家族树全屏查看');}
  else{section.removeAttribute('role');section.removeAttribute('aria-modal');section.removeAttribute('aria-label');}
  requestAnimationFrame(()=>{draw();fullscreen.focus({preventScroll:true});if(!active&&returnScroll)window.scrollTo(...returnScroll);});
 }
 async function toggleFullscreen(){
  if(fullscreenBusy)return;fullscreenBusy=true;fullscreen.disabled=true;
  try{
   if(full){if(document.fullscreenElement===section)await document.exitFullscreen();fullState(false);}
   else{fullState(true);if(section.requestFullscreen){try{await section.requestFullscreen();}catch(e){/* Keep the page-filling fallback. */}}}
  }catch(e){status.textContent='请使用退出全屏按钮，或按 Esc 返回。';}
  finally{fullscreenBusy=false;fullscreen.disabled=false;}
 }
 document.addEventListener('fullscreenchange',()=>{if(document.fullscreenElement===section)fullState(true);else if(full)fullState(false);});
 document.addEventListener('keydown',event=>{
  if(!full)return;
  if(event.key==='Escape'&&document.fullscreenElement!==section){event.preventDefault();fullState(false);return;}
  if(event.key==='Tab'){
   const nodes=[...section.querySelectorAll('button,a[href],select,input,textarea,[tabindex]')].filter(n=>!n.disabled&&n.tabIndex>=0&&n.getClientRects().length);
   const first=nodes[0],last=nodes[nodes.length-1];
   if(!section.contains(document.activeElement)||(event.shiftKey&&document.activeElement===first)){event.preventDefault();last?.focus();}
   else if(!event.shiftKey&&document.activeElement===last){event.preventDefault();first?.focus();}
  }
 });
 function toolState(){
  const zoom=chart?f3.handlers.getCurrentZoom(chart.svg).k:1;
  zoomIn.disabled=zoom>=4-.001;zoomOut.disabled=zoom<=(chart?chart.zoom.scaleExtent()[0]:.25)+.00001;
  zoomLabel.textContent=(zoom<.1?(zoom*100).toFixed(1):Math.round(zoom*100))+'%';
  move.querySelector('[data-tree-move-label]').textContent=moving?'停止移动':'移动';move.title=moving?'停止移动，恢复查看人物':'移动家族树';
  move.setAttribute('aria-pressed',String(moving));move.className=moving?'btn-primary':'btn-secondary';holder.classList.toggle('tree-moving',moving);
 }
 function fallback(){
  holder.hidden=true;reset.hidden=true;expand.hidden=true;tools.hidden=true;
  status.textContent='家族树暂时无法显示，请使用下方人物名单。';
 }
 const escapeHtml=value=>String(value).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 function label(text){
  // Keep a relation, calendar and each known date part together on narrow cards.
  return escapeHtml(text).replace(/\[[^\]\n]*\]|\d+年|闰?\d+月|\d+日/gu,'<span class="tree-label-part">$&</span>');
 }
 function activate(event,d){
  if(moving||event.defaultPrevented)return;
  const node=d.data.person;
  if(node.toggle){
   if(collapsed.has(node.toggle))collapsed.delete(node.toggle);else collapsed.add(node.toggle);
   manual=false;draw(true);[...holder.querySelectorAll('[data-branch-id]')].find(card=>card.dataset.branchId===node.toggle)?.focus({preventScroll:true});return;
  }
  if(!node.person_id)return;
  const target=new URL('/f/'+encodeURIComponent(body.dataset.familyId)+'/person/'+encodeURIComponent(node.person_id),location.origin);
  target.searchParams.set('return_to',location.pathname+location.search);location.assign(target.href);
 }
 function initialize(){
  chart=f3.htmlHandlers.default(holder);
  const listener=chart.svg.__zoomObj?chart.svg:chart.svg.parentNode;
  chart.listener=listener;chart.zoom=listener.__zoomObj;
  chart.zoom.scaleExtent([.25,4]).filter(event=>{
   if(event.type==='dblclick')return false;
   if(event.touches)return moving||event.touches.length>1;
   return !event.button;
  }).on('zoom.memoir',event=>{
   if(event.sourceEvent)manual=true;
   toolState();
  });
  cardRenderer=f3.elements.CardHtml({mini_tree:false,card_dim:{},onCardClick:activate,
   cardInnerHtmlCreator:d=>{
    const node=d.data.person;
    if(node.toggle)return '<span class="tree-branch-label">'+escapeHtml(node.name)+'</span>';
    const lines=node.name.split('\n');
    return '<span class="tree-person-icon" aria-hidden="true"><svg viewBox="0 0 32 34"><path d="M16 2a6 6 0 1 0 0 12a6 6 0 0 0 0-12ZM4 32v-4a12 12 0 0 1 24 0v4Z"/></svg></span><strong class="tree-person-name">'+label(lines[0])+'</strong><span class="tree-person-dates">'+lines.slice(1).map(label).join('<br>')+'</span>';
   },onCardUpdate:function(d){
    const node=d.data.person,card=this.querySelector('.card');
    card.classList.add(node.toggle?'tree-branch-card':'tree-person-card');
    card.setAttribute('role','button');card.tabIndex=0;card.setAttribute('aria-label',node.name.replaceAll('\n','，'));
    if(node.toggle){card.dataset.branchId=node.toggle;card.setAttribute('aria-expanded',String(!collapsed.has(node.toggle)));}
    else{card.dataset.personId=node.person_id;const color=node.itemStyle?.color;if(/^#[0-9a-f]{6}$/i.test(color))card.style.setProperty('--tree-person-color',color);}
    card.onkeydown=event=>{if(event.key==='Enter'||event.key===' '){event.preventDefault();activate({defaultPrevented:false},d);}};
   }
  });
 }
 // Manual navigation follows the closest person to the viewport centre. Using
 // a person as the anchor also handles changes in card width and line wrapping.
 function manualView(){
  if(!manual||!view)return null;
  const zoom=f3.handlers.getCurrentZoom(chart.svg);
  const [x,y]=zoom.invert([view.width/2,view.height/2]);
  let anchor,distance=Infinity;
  for(const node of view.tree.data){
   if(node.data.person.toggle)continue;
   const delta=(node.x-x)**2+(node.y-y)**2;
   if(delta<distance){anchor=node;distance=delta;}
  }
  return anchor&&{tid:anchor.tid,k:zoom.k,dx:anchor.x-x,dy:anchor.y-y};
 }
 function position(width,height,tree,previous){
  const {dim}=tree;
  const fit=Math.min(1.35,Math.max(1,width-24)/dim.width,Math.max(1,height-24)/dim.height);
  const anchor=previous&&tree.data.find(node=>node.tid===previous.tid);
  const k=anchor?previous.k:fit;
  const x=anchor?anchor.x-previous.dx:dim.width/2-dim.x_off;
  const y=anchor?anchor.y-previous.dy:dim.height/2-dim.y_off;
  chart.zoom.scaleExtent([Math.min(.25,fit,k),4]);
  d3.select(chart.listener).call(chart.zoom.transform,d3.zoomIdentity.translate(width/2-x*k,height/2-y*k).scale(k));
 }
 function draw(force=false){
  try{
   if(!window.f3||!window.d3||!window.familyTreeLayout||!window.familyChartTree){fallback();return;}
   holder.hidden=false;reset.hidden=false;expand.hidden=false;tools.hidden=false;
   if(!chart)initialize();
   if(!full){
    // Reserve the tabs and toolbar, independent of the page's scroll position.
    const inset=section.getBoundingClientRect().top+window.scrollY-header.offsetHeight;
    section.style.setProperty('--tree-overhead',Math.ceil(inset+tools.offsetHeight+12)+'px');
   }
   const width=holder.clientWidth,height=holder.clientHeight;
   if(!width||!height)return;
   const fontSize=Math.max(18,Number(document.documentElement.dataset.size)||18);
   const landscape=width>=600&&height<430;
   const rebuild=force||!view||width!==view.width||fontSize!==view.fontSize||landscape!==view.landscape;
   if(!rebuild&&height===view.height)return;
   const previous=manualView();
   if(rebuild){
    const layout=familyTreeLayout(JSON.parse(data.textContent),fontSize,collapsed,width,{cards:true,landscape});
    collapsed=layout.collapsed;
    holder.classList.toggle('tree-wide-cards',layout.wide);
    holder.style.setProperty('--tree-card-width',layout.cardWidth+'px');
    holder.style.setProperty('--tree-card-height',layout.cardHeight+'px');
    holder.style.setProperty('--tree-font-size',fontSize+'px');
    const tree=familyChartTree(layout);
    f3.view(tree,chart.svg,cardRenderer,{cardHtml:true,initial:false,tree_position:'inherit',transition_time:0});
    d3.timerFlush();
    d3.select(chart.svg).selectAll('path.link').each(function(link){
     this.dataset.relation=link.spouse?'spouse':'parent';
     this.style.strokeDasharray=!link.spouse&&link.source.unresolvedParent?'6 4':'';
    });
    view={width,height,fontSize,landscape,tree,unresolved:layout.unresolved};
   }else view.height=height;
   position(width,height,view.tree,previous);
   toolState();
   status.textContent=view.unresolved?'部分上级关系存在循环，请核对；人物均已保留，可使用下方名单查找。':moving?'移动中：拖动查看，点“停止移动”后可查看人物。':manual?'已保留缩放位置。点“查看全图”可重新适配。':'点击人物看详情。字太小时可放大，点“查看全图”展开所有分支。';
  }catch(e){fallback();}
 }
 function fit(branches){
  manual=false;collapsed=branches;moving=false;draw(true);
 }
 tools.addEventListener('click',event=>{
  const button=event.target.closest('[data-tree-action]');if(!chart||!button||!tools.contains(button))return;
  if(button.dataset.treeAction==='fullscreen'){toggleFullscreen();return;}
  if(button.dataset.treeAction==='fit'){fit(new Set());return;}
  if(button.dataset.treeAction==='move'){
   moving=!moving;toolState();
   status.textContent=moving?'移动中：按住鼠标或用一根手指拖动；点“停止移动”后可查看人物。':'点击人物查看详情；可用放大、缩小和移动按钮调整视图。';return;
  }
  const zoom=f3.handlers.getCurrentZoom(chart.svg).k;
  const target=button.dataset.treeAction==='zoom-in'?Math.min(4,zoom*1.25):Math.max(chart.zoom.scaleExtent()[0],zoom*.8);
  manual=true;d3.select(chart.listener).call(chart.zoom.scaleTo,target);toolState();
 });
 reset.addEventListener('click',()=>fit(undefined));
 expand.addEventListener('click',()=>fit(new Set()));
 let frame;
 function schedule(){
  if(frame)return;
  frame=requestAnimationFrame(()=>{frame=null;draw();});
 }
 draw();
 if(chart){
  if(window.ResizeObserver){
   const observer=new ResizeObserver(schedule);
   for(const element of [holder,tools,section.previousElementSibling,header])observer.observe(element);
  }
  window.addEventListener('resize',schedule);
  document.addEventListener('memoir:display-change',schedule);
 }
})();
