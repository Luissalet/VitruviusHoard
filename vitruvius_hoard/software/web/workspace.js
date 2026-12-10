import { initialLanguage, storeLanguage } from "./language.js";
const $=id=>document.getElementById(id);
const text={es:{modules:'Módulos',project:'Proyecto y revisión',revision:'Revisión',reload:'Actualizar',editor:'Abrir editor',name:'Nombre del proyecto',create:'Crear proyecto',file:'Archivo',source:'Fuente editable',save:'Guardar nueva revisión',export:'Exportar fuente independiente',environment:'Entorno de comprobación',env:'Entorno nativo',envpath:'Registrar intérprete o carpeta de proyecto',link:'Asociar a esta revisión',register:'Registrar y asociar',check:'Comprobar archivo',inspection:'Inspección existente',native:'Proyecto Theseus existente (opcional)',inspect:'Asociar archivo a Theseus',artifact:'Artefacto nativo',operation:'Operación existente',parameters:'Parámetros JSON',analyze:'Solicitar análisis',job:'Trabajo nativo',retain:'Consultar y conservar resultado',inspectionEditor:'Abrir taller nativo',history:'Resultados y procedencia conservados',limits:'Capacidades y límites de Theseus',pause:'Ingeniería inversa: capacidades existentes de Theseus. El desarrollo de Theseus está incompleto y en curso. El trabajo se reanudó el 20 de octubre de 2026. Esta integración conserva las funciones disponibles y no completa el alcance pendiente.',open:'Abrir',automatic:'Automatismos',empty:'Activa Diseño y crea o elige un proyecto. El historial guardado sigue disponible con los motores apagados.'},en:{modules:'Modules',project:'Project and revision',revision:'Revision',reload:'Refresh',editor:'Open editor',name:'Project name',create:'Create project',file:'File',source:'Editable source',save:'Save new revision',export:'Export standalone source',environment:'Checking environment',env:'Native environment',envpath:'Register interpreter or project folder',link:'Associate with this revision',register:'Register and associate',check:'Check file',inspection:'Existing inspection',native:'Existing Theseus project (optional)',inspect:'Associate file with Theseus',artifact:'Native artifact',operation:'Existing operation',parameters:'JSON parameters',analyze:'Request analysis',job:'Native job',retain:'Read and retain result',inspectionEditor:'Open native workshop',history:'Retained results and provenance',limits:'Theseus capabilities and limits',pause:'Reverse engineering: existing Theseus capabilities. Theseus development is incomplete and in progress. Work resumed on 20 October 2026. This integration retains available functions and does not complete the pending scope.',open:'Open',automatic:'Automatic work',empty:'Enable Design and create or select a project. Saved history remains available while engines are OFF.'}};
let lang=initialLanguage('vitruvius.software.lang'), selected=null, references=[];
const drafts=new Map();
const libraryText={
  es:{prepare:'Preparar biblioteca',busy:'Preparando biblioteca…',open:'Abrir biblioteca',
      error:'No se pudo completar la preparación.',updated:'Biblioteca preparada.',presets:'preajustes',
      references:'referencias incluidas',motion:'ejemplos de movimiento',chunks:'fragmentos buscables',
      emptyProject:'Crea o elige una aplicación.'},
  en:{prepare:'Prepare library',busy:'Preparing library…',open:'Open library',
      error:'Library preparation could not finish.',updated:'Library prepared.',presets:'presets',
      references:'bundled references',motion:'motion examples',chunks:'searchable excerpts',
      emptyProject:'Create or choose an application.'},
};
let libraryReport,libraryBusy=false,libraryError=false,designEnabled=false;

function renderLibrary(){
  const labels=libraryText[lang];
  $('prepare-library').textContent=libraryBusy?labels.busy:labels.prepare;
  $('prepare-library').setAttribute('aria-disabled',String(libraryBusy));
  $('open-library').hidden=!designEnabled;
  $('open-library').textContent=labels.open;
  const counts=libraryReport?.available;
  const status=$('library-status');
  if(libraryBusy){status.textContent=labels.busy;return;}
  if(libraryError||libraryReport?.ok===false){
    status.textContent=labels.error+' '+(libraryReport?.errors||[]).map(({message})=>message).join(' ');
    return;
  }
  status.textContent=counts
    ? `${labels.updated} ${counts.presets} ${labels.presets} · ${counts.references} ${labels.references} · ${counts.motion_examples} ${labels.motion} · ${counts.chunks} ${labels.chunks}`
    : '';
}
$('prepare-library').onclick=async()=>{
  if(libraryBusy)return;
  libraryBusy=true;libraryError=false;renderLibrary();
  try{
    libraryReport=await call('design_library_prepare');
    designEnabled=libraryReport.module.enabled;
    await refresh();
  }catch{
    libraryError=true;
  }finally{
    libraryBusy=false;renderLibrary();
  }
};
function draftKey(){return selected?selected.id+':'+selected.selected_revision+':'+$('files').value:'';}
$('source').oninput=()=>drafts.set(draftKey(),$('source').value);
$('lang').value=lang;
function translate(){document.documentElement.lang=lang;for(const e of document.querySelectorAll('[data-t]'))e.textContent=text[lang][e.dataset.t];$('theseus-note').textContent=text[lang].pause;renderLibrary();}
$('lang').onchange=()=>{lang=$('lang').value;storeLanguage(lang);translate();refresh();};translate();
async function call(name,arguments_={}){const r=await fetch('/api/ui/call',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name,arguments:arguments_})});const v=await r.json();if(!r.ok)throw Error(v.error||v.detail||JSON.stringify(v));return v;}
async function action(fn){try{$('status').textContent='…';const v=await fn();if(v)$('result').textContent=JSON.stringify(v,null,2);$('status').textContent='OK';return v;}catch(e){$('status').textContent=e.message;}}
function options(id,rows,label,chosen){$(id).replaceChildren(...rows.map(r=>new Option(label(r),r.id)));if(chosen&&rows.some(r=>r.id===chosen))$(id).value=chosen;}
function args(){if(!selected)throw Error(text[lang].empty);return {project_id:selected.id,source_revision:$('revisions').value||selected.selected_revision};}
function fileArgs(){return {...args(),file:$('files').value};}
function showSource(){const tree=$('files').value==='.';$('source').readOnly=tree;$('save-source').disabled=$('check').disabled=tree;$('source').value=tree?Object.keys(selected.files).join('\n'):drafts.get(draftKey())??selected?.files[$('files').value]??'';}
async function history(){const v=await call('software_references',selected?{project_id:selected.id}:{});references=v.references;$('history').replaceChildren(...references.map(r=>{const row=document.createElement('div');row.className='history-row';const b=document.createElement('button');b.textContent=`${r.kind} · ${r.source_revision} · r${r.revision}`;b.onclick=()=>{$('result').textContent=JSON.stringify(r,null,2);if(r.native_project_id)$('native-project').value=r.native_project_id;if(r.artifact_id)$('artifacts').value=r.artifact_id;if(r.native?.id&&r.kind.startsWith('analysis'))$('job').value=r.native.id;};row.append(b,document.createTextNode(` ${r.file||r.environment_id||''} · ${r.native_sha256}`));const a=document.createElement('a');a.textContent=text[lang].open;a.href=r.native_project_id?'/theseus/?software_project='+r.project_id+'#/projects/'+r.native_project_id+'/artifacts/'+r.artifact_id:r.environment_id?'/babel/?environment_id='+encodeURIComponent(r.environment_id)+'#/check':'/design/?source_revision='+r.source_revision+'#/projects/'+r.project_id;row.append(a);return row;}));}
async function read(){if(!$('projects').value){selected=null;$('identity').textContent=designEnabled?libraryText[lang].emptyProject:text[lang].empty;await history();return;}const v=await call('software_project_read',{project_id:$('projects').value,source_revision:$('revisions').value||''});selected=v.project;localStorage.setItem('vitruvius.software.project',selected.id);options('revisions',selected.revisions.map(id=>({id})),r=>r.id,selected.selected_revision);options('files',['.',...Object.keys(selected.files)].map(id=>({id})),r=>r.id,$('files').value);showSource();$('identity').textContent=`${selected.id} · ${selected.selected_revision} · SHA256 ${selected.source_sha256}`;$('editor').href='/design/?source_revision='+selected.selected_revision+'#/projects/'+selected.id;await history();options('artifacts',references.filter(r=>r.kind==='artifact'&&r.source_revision===selected.selected_revision).map(r=>({...r,id:r.artifact_id})),r=>`${r.file} · ${r.artifact_id}`);if($('artifacts').value){const ref=references.find(r=>r.artifact_id===$('artifacts').value);$('native-project').value=ref.native_project_id;}else{$('native-project').value='';}}
async function refresh(){const state=await call('software_modules');libraryReport=state.library;designEnabled=state.modules.some(m=>m.module==='design'&&m.enabled);renderLibrary();$('modules').replaceChildren(...state.modules.map(m=>{const row=document.createElement('div');row.className='module';const name=document.createElement('strong');name.textContent=m.module;const enabled=document.createElement('input');enabled.type='checkbox';enabled.checked=m.enabled;const retrying=m.state==='error'||m.state==='stopping';enabled.disabled=retrying;const enabledLabel=document.createElement('label');enabledLabel.append(enabled,document.createTextNode(m.state));const auto=document.createElement('input');auto.type='checkbox';auto.checked=m.automatic;auto.disabled=retrying;const autoLabel=document.createElement('label');autoLabel.append(auto,document.createTextNode(text[lang].automatic));const toggle=()=>action(async()=>{enabled.disabled=auto.disabled=true;try{await call('software_module_set',{module:m.module,enabled:enabled.checked,automatic:auto.checked});}finally{await refresh();}});enabled.onchange=auto.onchange=toggle;const a=document.createElement('a');a.href='/'+m.module+'/';a.textContent=text[lang].open;row.append(name,enabledLabel,autoLabel,a);if(retrying){const retry=document.createElement('button');retry.textContent=lang==='es'?'Reintentar cierre':'Retry OFF';retry.onclick=()=>action(async()=>{retry.disabled=true;try{await call('software_module_set',{module:m.module,enabled:false});}finally{await refresh();}});row.append(retry);}return row;}));if(state.modules.find(m=>m.module==='design').enabled){const rows=(await call('software_projects')).projects;options('projects',rows,r=>r.name,$('projects').value||new URLSearchParams(location.search).get('project')||localStorage.getItem('vitruvius.software.project'));await read();}else{selected=null;$('identity').textContent=text[lang].empty;await history();}if(state.modules.find(m=>m.module==='babel').enabled){const v=await call('docs_libraries');options('environments',v.environments,r=>`${r.label||r.id} · ${r.id}`,$('environments').value);}if(state.modules.find(m=>m.module==='theseus').enabled){const v=(await call('theseus_analysis_catalog')).result;const rows=Array.isArray(v)?v:(v.operations||[]);options('operations',rows.map(r=>({...r,id:r.operation||r.id||r.name})),r=>r.title||r.name||r.id);}}
$('reload').onclick=()=>action(refresh);$('projects').onchange=()=>{if(selected&&$('files').value!=='.'&&$('source').value!==selected.files[$('files').value]){ $('status').textContent=lang==='es'?'Guarda el borrador antes de cambiar de proyecto.':'Save the draft before switching projects.';$('projects').value=selected.id;return;}$('revisions').value='';action(read);};$('revisions').onchange=()=>action(read);$('files').onchange=showSource;
$('create').onsubmit=e=>{e.preventDefault();action(async()=>{const p=await call('app_project_create',{name:$('name').value});await refresh();$('projects').value=p.id;$('revisions').value='';await read();return p;});};
$('save-source').onclick=()=>action(async()=>{const p=await call('app_project_update',{id:selected.id,files:{[$('files').value]:$('source').value},expected_revision:selected.selected_revision});$('revisions').value='';await read();return p;});
$('export').onclick=e=>{e.preventDefault();action(async()=>{const v=await call('app_project_export',{id:args().project_id,revision:args().source_revision});const name=v.path.replaceAll('\\','/').split('/').pop();const a=document.createElement('a');a.href='/design/api/app-projects/'+selected.id+'/exports/'+encodeURIComponent(name);a.download=name;a.click();return v;});};
$('link-env').onclick=()=>action(async()=>{const v=await call('software_environment_link',{...args(),environment_id:$('environments').value});await history();return v;});
$('register').onclick=()=>action(async()=>{const v=await call('software_environment_link',{...args(),path:$('envpath').value});await refresh();return v;});
$('check').onclick=()=>action(async()=>{const v=await call('software_check',{...fileArgs(),environment_id:$('environments').value,language:/\.[tj]sx?$/.test($('files').value)?'typescript':'python'});await history();return v;});
$('inspect').onclick=()=>action(async()=>{const v=await call('software_inspect',{...fileArgs(),native_project_id:$('native-project').value});$('native-project').value=v.native_project_id;await read();$('artifacts').value=v.artifact_id;$('inspection-editor').href='/theseus/?software_project='+selected.id+'#/projects/'+v.native_project_id+'/artifacts/'+v.artifact_id;return v;});
function artifactArgs(){return {...fileArgs(),native_project_id:$('native-project').value,artifact_id:$('artifacts').value};}
$('analyze').onclick=()=>action(async()=>{const v=await call('software_analysis_start',{...artifactArgs(),operation:$('operations').value,parameters:JSON.parse($('parameters').value)});$('job').value=v.native.id;await history();return v;});
$('retain').onclick=()=>action(async()=>{const v=await call('software_result_retain',{...artifactArgs(),job_id:$('job').value});await history();return v;});
window.addEventListener('hoard:copilot-turn-end',()=>action(async()=>{await history();}));
window.hoardCopilot={context:()=>({project:selected?{id:selected.id,name:selected.name}:null,active_objects:selected?[{kind:'app_project',id:selected.id,revision:selected.selected_revision}]:[],view:{page:'software-workspace',source_revision:selected?.selected_revision,editor:{file:$('files').value,source:$('source').value}}}),onTurnEnd:()=>action(history)};
action(refresh);
