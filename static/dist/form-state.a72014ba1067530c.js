/* A separate confirmation form must never silently ignore unsaved source/preview edits. */
(function(){
 'use strict';
 const forms=Array.from(document.querySelectorAll('form[data-source-editor],form[data-preview-editor]'));
 let submitted=false;
 function snapshot(form){return JSON.stringify(Array.from(new FormData(form).entries()).map(([key,value])=>[key,value instanceof File?(value.name?[value.name,value.size,value.lastModified]:''):value]));}
 const initial=new Map(forms.map(form=>[form,snapshot(form)]));
 const actions=Array.from(document.querySelectorAll('input[name=action]')).filter(n=>['generate','manual','confirm'].includes(n.value)).flatMap(n=>Array.from(n.form.querySelectorAll('button[type=submit],button:not([type])'))).map(button=>({button,disabled:button.disabled}));
 function update(){const dirty=forms.some(form=>form.dataset.dirty==='yes');
  forms.forEach(form=>{
   const blocked=dirty&&form.dataset.dirty!=='yes';
   form.querySelectorAll('input:not([type=hidden]),textarea,select,button').forEach(field=>{
    if(blocked&&!field.disabled){field.disabled=true;field.dataset.waitForSave='yes';}
    if(!blocked&&field.dataset.waitForSave){field.disabled=false;delete field.dataset.waitForSave;}
   });
  });
  actions.forEach(item=>item.button.disabled=item.disabled||dirty);
  const message=document.getElementById('preview-save-needed');if(message)message.hidden=!dirty;
 }
 forms.forEach(form=>{function changed(){form.dataset.dirty=!form.dataset.unsaved && snapshot(form)===initial.get(form)?'no':'yes';update();}form.addEventListener('input',changed);form.addEventListener('change',changed);});
 update();
 document.addEventListener('submit',event=>{
  const other=forms.find(form=>form!==event.target && form.dataset.dirty==='yes');
  if(other){
   event.preventDefault();
   const panel=other.closest('details');
   if(panel)panel.open=true;
   other.scrollIntoView({block:'center'});
   window.alert('还有未保存的修改，请先保存当前编辑的内容。');
   return;
  }
  submitted=true;
 });
 window.addEventListener('beforeunload',e=>{if(!submitted&&forms.some(f=>f.dataset.dirty==='yes')){e.preventDefault();e.returnValue='';}});
})();
