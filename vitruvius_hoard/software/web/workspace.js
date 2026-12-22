import { initialLanguage, storeLanguage } from "./language.js";
import { navigation } from "./frame.js";
const $=id=>document.getElementById(id);
const text={
  es:{skip:'Ir al contenido',modules:'Módulos',project:'Código',projects:'Aplicación',revision:'Revisión',reload:'Actualizar',editor:'Abrir editor',name:'Nombre',create:'Nuevo',make:'Crear',file:'Archivo',all:'Todos los archivos',source:'Fuente',save:'Guardar revisión',export:'Exportar',environment:'Comprobar',env:'Entorno',envpath:'Intérprete o carpeta',link:'Usar en esta revisión',register:'Registrar y usar',check:'Comprobar archivo',inspection:'Ingeniería inversa',native:'Proyecto de Theseus, si ya existe',inspect:'Llevar archivo a Theseus',artifact:'Artefacto',operation:'Análisis',parameters:'Parámetros en JSON',analyze:'Analizar',job:'Trabajo',retain:'Guardar resultado',inspectionEditor:'Abrir en Theseus',history:'Resultados guardados',library:'Biblioteca',more:'Más',limits:'Capacidades y límites de Theseus',references:'Referencias',showcase:'Recetas de escaparate',open:'Abrir',automatic:'Al arrancar',empty:'Enciende Diseño y elige una aplicación.',retry:'Reintentar apagado',dark:'Tema oscuro',light:'Tema claro',sections:'Secciones',
    names:{design:'Diseño',babel:'Documentación',theseus:'Ingeniería inversa'},states:{on:'encendido',off:'apagado',starting:'arrancando',stopping:'apagándose',error:'en error'}},
  en:{skip:'Skip to content',modules:'Modules',project:'Code',projects:'Application',revision:'Revision',reload:'Refresh',editor:'Open editor',name:'Name',create:'New',make:'Create',file:'File',all:'Every file',source:'Source',save:'Save revision',export:'Export',environment:'Check',env:'Environment',envpath:'Interpreter or folder',link:'Use in this revision',register:'Register and use',check:'Check file',inspection:'Reverse engineering',native:'Theseus project, if there is one',inspect:'Take file to Theseus',artifact:'Artifact',operation:'Analysis',parameters:'JSON parameters',analyze:'Analyse',job:'Job',retain:'Keep result',inspectionEditor:'Open in Theseus',history:'Kept results',library:'Library',more:'More',limits:'Theseus capabilities and limits',references:'References',showcase:'Showcase recipes',open:'Open',automatic:'At start',empty:'Turn Design on and choose an application.',retry:'Retry turning off',dark:'Dark theme',light:'Light theme',sections:'Sections',
    names:{design:'Design',babel:'Documentation',theseus:'Reverse engineering'},states:{on:'on',off:'off',starting:'starting',stopping:'stopping',error:'in error'}},
};
let lang=initialLanguage('vitruvius.software.lang'), selected=null, references=[];
const drafts=new Map();
const libraryText={
  es:{prepare:'Preparar',busy:'Preparando biblioteca…',
      error:'No se pudo completar la preparación.',updated:'Biblioteca preparada.',presets:'preajustes',
      references:'referencias incluidas',motion:'ejemplos de movimiento',chunks:'fragmentos buscables',
      emptyProject:'Crea o elige una aplicación.'},
  en:{prepare:'Prepare',busy:'Preparing library…',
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
  $('open-library').textContent=text[lang].open;
  const counts=libraryReport?.available;
  const status=$('library-status');
  if(libraryBusy){status.textContent=labels.busy;return;}
  if(libraryError||libraryReport?.ok===false){
    status.textContent=labels.error+' '+(libraryReport?.errors||[]).map(({message})=>message).join(' ');
    return;
  }
  status.textContent=counts
    ? `${counts.presets} ${labels.presets}, ${counts.references} ${labels.references}, ${counts.motion_examples} ${labels.motion}, ${counts.chunks} ${labels.chunks}`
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
function translate(){
  document.documentElement.lang=lang;
  for(const e of document.querySelectorAll('[data-t]'))e.textContent=text[lang][e.dataset.t];
  for(const e of document.querySelectorAll('[data-label]'))e.setAttribute('aria-label',text[lang][e.dataset.label]);
  for(const e of document.querySelectorAll('[data-lang]'))e.setAttribute('aria-pressed',String(e.dataset.lang===lang));
  $('menu').setAttribute('aria-label',text[lang].sections);
  $('sections').setAttribute('aria-label',text[lang].sections);
  $('sections').replaceChildren(...navigation(lang,'/modules'));
  themeName();renderLibrary();
}
function themeName(){const light=document.documentElement.dataset.theme==='light',name=text[lang][light?'dark':'light'];$('theme').setAttribute('aria-label',name);$('theme').title=name;}
$('theme').onclick=()=>{const light=document.documentElement.dataset.theme!=='light';if(light)document.documentElement.dataset.theme='light';else delete document.documentElement.dataset.theme;try{localStorage.setItem('vitruvius-theme',light?'light':'dark');}catch{}themeName();};
$('menu').onclick=()=>{const open=$('side').toggleAttribute('data-open');$('menu').setAttribute('aria-expanded',String(open));};
for(const e of document.querySelectorAll('[data-lang]'))e.onclick=()=>{lang=e.dataset.lang;storeLanguage(lang);translate();action(refresh);};
function tab(name){const code=name==='code';for(const e of document.querySelectorAll('[data-tab]')){e.setAttribute('aria-selected',String(e.dataset.tab===name));e.tabIndex=e.dataset.tab===name?0:-1;}$('panel-modules').hidden=code;$('project').hidden=!code;document.querySelector('[data-for=code]').hidden=!code;}
for(const e of document.querySelectorAll('[data-tab]')){e.onclick=()=>{tab(e.dataset.tab);history_.replaceState(null,'',e.dataset.tab==='code'?'#code':'#modules');};e.onkeydown=k=>{if(k.key==='ArrowRight'||k.key==='ArrowLeft'){const other=$(e.id==='tab-code'?'tab-modules':'tab-code');other.click();other.focus();}};}
const history_=window.history;
window.addEventListener('hashchange',()=>tab(location.hash==='#code'?'code':'modules'));
tab(location.hash==='#code'||new URLSearchParams(location.search).get('project')?'code':'modules');translate();
async function call(name,arguments_={}){const r=await fetch('/api/ui/call',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name,arguments:arguments_})});const v=await r.json();if(!r.ok)throw Error(v.error||v.detail||JSON.stringify(v));return v;}
function show(v){$('result').hidden=!v;$('result').textContent=v?JSON.stringify(v,null,2):'';}
async function action(fn){const status=$('status'),slow=setTimeout(()=>{status.dataset.busy='';status.textContent='…';},400);try{const v=await fn();if(v)show(v);status.textContent='';return v;}catch(e){delete status.dataset.busy;status.textContent=e.message;}finally{clearTimeout(slow);}}
function options(id,rows,label,chosen){$(id).replaceChildren(...rows.map(r=>new Option(label(r),r.id)));if(chosen&&rows.some(r=>r.id===chosen))$(id).value=chosen;}
function args(){if(!selected)throw Error(text[lang].empty);return {project_id:selected.id,source_revision:$('revisions').value||selected.selected_revision};}
function fileArgs(){return {...args(),file:$('files').value};}
function showSource(){const tree=$('files').value==='.';$('source').readOnly=tree;$('save-source').disabled=$('check').disabled=tree;$('source').value=tree?Object.keys(selected.files).join('\n'):drafts.get(draftKey())??selected?.files[$('files').value]??'';}
async function history(){const v=await call('software_references',selected?{project_id:selected.id}:{});references=v.references;$('history').replaceChildren(...references.map(r=>{const row=document.createElement('div');row.className='history-row';const b=document.createElement('button');b.type='button';b.className='h-fila';const what=document.createElement('span');what.className='h-crece';what.textContent=[r.kind,r.file||r.environment_id].filter(Boolean).join(', ');const which=document.createElement('small');which.textContent=`${String(r.source_revision).slice(0,8)} r${r.revision}`;which.title=r.native_sha256||'';b.append(what,which);b.onclick=()=>{show(r);if(r.native_project_id)$('native-project').value=r.native_project_id;if(r.artifact_id)$('artifacts').value=r.artifact_id;if(r.native?.id&&r.kind.startsWith('analysis'))$('job').value=r.native.id;};row.append(b);const a=document.createElement('a');a.className='h-btn h-btn-0';a.textContent=text[lang].open;a.href=r.native_project_id?'/theseus/?software_project='+r.project_id+'#/projects/'+r.native_project_id+'/artifacts/'+r.artifact_id:r.environment_id?'/babel/?environment_id='+encodeURIComponent(r.environment_id)+'#/check':'/design/?source_revision='+r.source_revision+'#/projects/'+r.project_id;row.append(a);return row;}));}
async function read(){if(!$('projects').value){selected=null;$('identity').textContent=designEnabled?libraryText[lang].emptyProject:text[lang].empty;await history();return;}const v=await call('software_project_read',{project_id:$('projects').value,source_revision:$('revisions').value||''});selected=v.project;localStorage.setItem('vitruvius.software.project',selected.id);options('revisions',selected.revisions.map(id=>({id})),r=>r.id,selected.selected_revision);options('files',['.',...Object.keys(selected.files)].map(id=>({id})),r=>r.id==='.'?text[lang].all:r.id,$('files').value);showSource();$('identity').textContent=`SHA256 ${selected.source_sha256}`;$('editor').href='/design/?source_revision='+selected.selected_revision+'#/projects/'+selected.id;await history();options('artifacts',references.filter(r=>r.kind==='artifact'&&r.source_revision===selected.selected_revision).map(r=>({...r,id:r.artifact_id})),r=>`${r.file} (${String(r.artifact_id).slice(0,8)})`);if($('artifacts').value){const ref=references.find(r=>r.artifact_id===$('artifacts').value);$('native-project').value=ref.native_project_id;}else{$('native-project').value='';}}
async function refresh(){const state=await call('software_modules');libraryReport=state.library;designEnabled=state.modules.some(m=>m.module==='design'&&m.enabled);renderLibrary();$('modules').replaceChildren(...state.modules.map(m=>{const row=document.createElement('div');row.className='module';row.dataset.module=m.module;const words=text[lang];const name=document.createElement('b');name.textContent=words.names[m.module]||m.module;const retrying=m.state==='error'||m.state==='stopping';const sw=(on,label)=>{const i=document.createElement('input');i.type='checkbox';i.className='h-int';i.checked=on;i.disabled=retrying;const l=document.createElement('label');l.append(i,document.createTextNode(label));return [i,l];};const [enabled,enabledLabel]=sw(m.enabled,words.states[m.state]||m.state);if(m.state==='error')enabledLabel.className='error';const [auto,autoLabel]=sw(m.automatic,words.automatic);const toggle=()=>action(async()=>{enabled.disabled=auto.disabled=true;try{await call('software_module_set',{module:m.module,enabled:enabled.checked,automatic:auto.checked});}finally{await refresh();}});enabled.onchange=auto.onchange=toggle;const gap=document.createElement('span');gap.className='grow';const a=document.createElement('a');a.className='h-btn';a.href='/'+m.module+'/';a.textContent=words.open;row.append(name,enabledLabel,autoLabel,gap,a);if(retrying){const retry=document.createElement('button');retry.type='button';retry.className='h-btn';retry.textContent=words.retry;retry.onclick=()=>action(async()=>{retry.disabled=true;try{await call('software_module_set',{module:m.module,enabled:false});}finally{await refresh();}});row.append(retry);}return row;}));if(state.modules.find(m=>m.module==='design').enabled){const rows=(await call('software_projects')).projects;options('projects',rows,r=>r.name,$('projects').value||new URLSearchParams(location.search).get('project')||localStorage.getItem('vitruvius.software.project'));await read();}else{selected=null;$('identity').textContent=text[lang].empty;await history();}if(state.modules.find(m=>m.module==='babel').enabled){const v=await call('docs_libraries');options('environments',v.environments,r=>r.label||r.id,$('environments').value);}if(state.modules.find(m=>m.module==='theseus').enabled){const v=(await call('theseus_analysis_catalog')).result;const rows=Array.isArray(v)?v:(v.operations||[]);options('operations',rows.map(r=>({...r,id:r.operation||r.id||r.name})),r=>r.title||r.name||r.id);}}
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
