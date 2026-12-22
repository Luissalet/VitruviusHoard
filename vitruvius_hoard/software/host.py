"""Cold software-workspace host; all native lifetimes are explicitly owned."""
import asyncio
from contextlib import asynccontextmanager
import json
from pathlib import Path
from fastapi import Depends, FastAPI,Request,HTTPException
from fastapi.responses import FileResponse,JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from jsonschema import validate, ValidationError
from ..app_canvas import CALLER_TOOLS, PROJECT_HISTORY_TOOLS, project_tool_caller
from .runtime import Runtime,profile,token_path,ROOT,NativeError
from .cancellation import owned

HERE=Path(__file__).parent
S={'type':'string'}
PROJECT={'project_id':S,'source_revision':S}
VERSION={'reference_id':S,'expected_revision':{'type':'integer','minimum':0}}
ARTIFACT={**PROJECT,**VERSION,'file':S,'native_project_id':S,'artifact_id':S}


def control(name,description,props,required=(),read=False,*,idempotent=False):
    return {'name':name,'description':description,'inputSchema':{'type':'object','properties':props,'required':list(required),'additionalProperties':False},'annotations':{'readOnlyHint':read,'destructiveHint':False,'idempotentHint':read or idempotent,'openWorldHint':False}}


CONTROLS=[
 control('app_palette_sample','Build light and dark palettes for an edited project. Paleta desde HEX o imagen. Supply color (hex, including any reference_get palette entry) or data_url (still PNG, JPEG or WebP up to 2 MiB). Each option includes a patch for app_project_patch. Sample images stay out of the project.',{'id':S,'color':S,'data_url':S},('id',),True),
 control('app_typefaces','List heading and body font pairs for an edited catalogue project. Tipografía de títulos y texto. Use the revision and an option id or mix:<heading key>:<body key> from faces with app_typefaces_apply. Keys heading and body reuse the saved stacks. current_mix identifies the current pair.',{'id':S},('id',),True),
 control('app_typefaces_apply','Apply a typeface pair to a saved project. Cambiar tipografía. Set choice to an option id or mix:<heading key>:<body key> from app_typefaces, e.g. mix:georgia:barlow or mix:body:heading to swap. Preserves colour and local overrides. Includes any bundled fonts and licences in the ZIP. Use the returned undo action to restore.',{'id':S,'choice':S,'expected_revision':S},('id','choice','expected_revision')),
 control('software_modules','Read independent module states and Theseus incomplete/in-progress status without loading engines.',{},read=True),
 control('software_module_set','Set and save a native module. Reuse the previous settings to undo.',{'module':{'enum':['design','babel','theseus']},'enabled':{'type':'boolean'},'automatic':{'type':'boolean'}},('module','enabled')),
 control('design_library_prepare','Prepare the offline design library. Preparar la biblioteca local de diseño.',{},idempotent=True),
 control('design_library_undo','Undo a library preparation. Deshacer una preparación de la biblioteca.',{'token':{'type':'string','pattern':'^[0-9a-f]{32}$'}},('token',)),
 control('software_projects','List native source projects.',{},read=True),
 control('software_project_read','Read selected project revision, files and retained linked results.',PROJECT,('project_id',),True),
 control('software_references','Read retained historical source/environment/results while engines are OFF.',{'project_id':S,'reference_id':S},read=True),
 control('software_environment_link','Bind an explicit existing or newly registered Babel environment to a project source revision.',{**PROJECT,**VERSION,'environment_id':S,'path':S},('project_id',)),
 control('software_check','Check a retained source file against its explicitly linked Babel environment and retain exact findings.',{**PROJECT,**VERSION,'environment_id':S,'file':S,'language':{'enum':['python','typescript']}},('project_id','file','environment_id')),
 control('software_inspect','Associate a retained source file with a native Theseus project/artifact, preserving exact SHA and revision.',{**PROJECT,**VERSION,'file':S,'native_project_id':S},('project_id','file')),
 control('software_analysis_start','Request an existing Theseus operation for an associated source artifact; development remains incomplete.',{**ARTIFACT,'operation':S,'parameters':{'type':'object'}},('project_id','file','native_project_id','artifact_id','operation')),
 control('software_result_retain','Retain a native analysis job/result under its original project/source revision and artifact hash.',{**ARTIFACT,'job_id':S},('project_id','file','native_project_id','artifact_id','job_id')),
]


def catalog():
    from ..showcase.tools import catalog as showcase_catalog
    from ..webguide.tools import catalog as webguide_catalog
    from ..craft.tools import catalog as craft_catalog
    return [{k:v for k,v in row.items() if k!='module'} for row in json.loads((HERE/'catalog.json').read_text(encoding='utf8'))]+CONTROLS+proposal_catalog()+showcase_catalog(control)+webguide_catalog(control)+craft_catalog(control)


def proposal_catalog():
    """The family's proposal tools, answered by the design module that owns the projects."""
    from ..app_proposals import KIND
    from ..hoard_link.fam_proposals import COMMON_TOOLS
    return [{'name': name, 'description': text.replace('{kinds}', f'hoard://vitruvius/{KIND}/<id>'), 'inputSchema': schema, 'x-common': 'proposals',
             'annotations': {'readOnlyHint': read, 'destructiveHint': False, 'idempotentHint': read, 'openWorldHint': False}}
            for name, (text, read, schema) in COMMON_TOOLS.items()]


def create_app(runtime=None):
    runtime=runtime or Runtime()
    @asynccontextmanager
    async def lifespan(app):
        from hoard_link.tokens import read_or_create_token
        read_or_create_token(token_path())
        try:
            await runtime.restore()
            await runtime.prepare_first_start()
            yield
        finally:
            await runtime.close()
    app=FastAPI(title="Vitruvius's Hoard",lifespan=lifespan)
    from ..compat_mcp import OWNER, SERVICE, caller_id, install
    install(app)
    app.state.runtime=runtime
    def conversation(request:Request):
        # The pages with the conversation button install it; every other request stays cold, and so do the libraries before Design has data.
        page=request.url.path in ('/','/modules') or request.url.path in ('/craft/','/showcase/') and (profile()/'design').exists()
        if page and not getattr(app.state,'copilot_installed',False):
            from hoard_link.copilot import install_copilot
            # Endpoints probed together, the preferred one first; the workspace keeps the shared launcher.
            install_copilot(app,'vitruvius',str(profile()/'design'),app_name="Vitruvius's Hoard",inject=False,probe_head_start=0.15)
            app.state.copilot_installed=True
    from ..showcase.routes import router as showcase_router
    app.include_router(showcase_router,dependencies=[Depends(conversation)])
    from ..craft.routes import router as craft_router
    app.include_router(craft_router,dependencies=[Depends(conversation)])
    from hoard_link.guard import install_guard
    from .native import port
    install_guard(app,port_getter=port,allowed_env='VITRUVIUS_ALLOWED_HOSTS')

    async def execute(name,args, *, agent='', envelope=None):
        entry=next((t for t in catalog() if t['name']==name),None)
        if not entry:
            raise ValueError('Unknown tool')
        validate(args,entry['inputSchema'])
        if entry.get('x-common') == 'proposals':
            return await runtime.call(name, args, agent=agent, module='design', envelope=envelope)
        module = name.removesuffix('_link_health')
        if module != name and module in runtime.modules:
            return {'ok': True, 'service': SERVICE, 'owner': OWNER, 'module': module,
                    'state': runtime.modules[module].state}
        if name.startswith('showcase_'):
            from ..showcase.tools import execute as showcase_execute
            return await showcase_execute(runtime,name,args)
        from ..webguide.tools import NAMES as WEBGUIDE_NAMES, execute as webguide_execute
        from ..craft.tools import NAMES as CRAFT_NAMES, execute as craft_execute
        if name in WEBGUIDE_NAMES:
            return await webguide_execute(runtime,name,args)
        if name in CRAFT_NAMES:
            return await craft_execute(runtime,name,args)
        if name == 'app_palette_sample':
            from ..canvas_palette import host_sample_palette
            return await host_sample_palette(runtime, args)
        if name in ('app_typefaces', 'app_typefaces_apply'):
            from ..canvas_typefaces import host_typefaces
            return await host_typefaces(runtime, name, args, agent)
        if name=='software_modules':
            return {**runtime.status(),'theseus_status':'Existing capabilities; development incomplete and in progress, resumed on 20 October 2026.'}
        if name=='software_module_set':
            return await runtime.set_module(args['module'],args['enabled'],args.get('automatic',False))
        if name=='design_library_prepare':
            return await runtime.prepare_library()
        if name=='design_library_undo':
            return await runtime.undo_library(args['token'])
        if name=='software_references':
            from .projects import retained
            return await owned(asyncio.to_thread(retained,**args))
        if name=='software_projects':
            owner=runtime.modules['design']
            if owner.state!='on':
                raise ValueError('Enable design explicitly first')
            owner.active+=1;owner.idle.clear()
            try:
                return {'projects':await owned(asyncio.to_thread(owner.app.state.services.app_projects.list))}
            finally:
                owner.active-=1
                if not owner.active: owner.idle.set()
        if name in {t['name'] for t in CONTROLS}:
            from .projects import Projects
            owners=[m for m in runtime.modules.values() if m.state=='on']
            for owner in owners:
                owner.active+=1;owner.idle.clear()
            try:
                return await owned(Projects(runtime,admitted=[m.name for m in owners]).execute(name,args))
            finally:
                for owner in owners:
                    owner.active-=1
                    if not owner.active: owner.idle.set()
        if agent or envelope:
            return await runtime.call(name, args, agent=agent, envelope=envelope)
        return await runtime.call(name,args)
    app.state.execute=execute

    @app.get('/api/software/theseus-limits')
    async def limits():
        return FileResponse(ROOT/'software_native/theseus-limits.md',media_type='text/plain')
    @app.get('/api/health')
    async def health():
        return {'ok':True,'service':'vitruvius-hoard',**runtime.status()}
    @app.get('/api/agent/tools')
    async def tools(): return {'tools':catalog()}
    @app.post('/api/ui/call')
    @app.post('/api/agent/call')
    async def call(request:Request):
        if request.url.path=='/api/agent/call':
            import secrets
            paths=[token_path(),profile()/'mcp-token']+[profile()/name/'mcp-token' for name in runtime.modules]
            tokens=[p.read_text(encoding='utf8').strip() for p in paths if p.is_file()]
            if not any(secrets.compare_digest(request.headers.get('authorization',''),'Bearer '+token) for token in tokens):
                raise HTTPException(401,'Invalid bridge token')
        body = await request.json()
        name, arguments = body['name'], dict(body.get('arguments') or {})
        # Whether the call is made as a proposal travels beside its arguments (docs/commons/proposals.md of the family).
        said = {'mode': arguments.pop('_mode', None) or body.get('mode') or request.headers.get('x-hoard-mode'),
                'proposal': arguments.pop('_proposal', None) or body.get('proposal') or request.headers.get('x-hoard-proposal'),
                'session': body.get('_session') or body.get('session') or request.headers.get('x-agent-session'),
                'reason': body.get('reason')}
        envelope = {key: str(value) for key, value in said.items() if value}
        if request.url.path == '/api/agent/call':
            agent = caller_id(request.headers, body) if name in CALLER_TOOLS or envelope or name.startswith('proposal_') else ''
            return await execute(name, arguments, agent=agent, envelope=envelope)
        if name not in PROJECT_HISTORY_TOOLS:
            return await execute(name, arguments)
        context = project_tool_caller.set(None)
        try:
            return await execute(name, arguments)
        finally:
            project_tool_caller.reset(context)
    @app.exception_handler(ValueError)
    @app.exception_handler(LookupError)
    @app.exception_handler(ValidationError)
    @app.exception_handler(NativeError)
    async def error(request,error):
        if callable(getattr(error,'to_dict',None)):
            return JSONResponse(error.to_dict(),status_code=error.status)
        return JSONResponse({'error':str(error)},status_code=400)
    @app.get('/')
    @app.get('/modules')
    async def home(request:Request):
        conversation(request)
        # The address of the app opens the applications; the modules keep their own page, and it is the first one while Design is off.
        if request.url.path=='/' and not request.url.query and runtime.modules['design'].state=='on':
            return RedirectResponse('/design/',status_code=307,headers={'Cache-Control':'no-store'})
        return FileResponse(HERE/'web/index.html',headers={'Cache-Control':'no-cache'})
    app.mount('/workbench',StaticFiles(directory=HERE/'web'))
    app.mount('/theme',StaticFiles(directory=ROOT/'hoard_link/ui'))
    @app.get('/icon.png')
    @app.get('/icon-192.png')
    async def icon(): return FileResponse(ROOT/'vitruvius_hoard/static/icon-192.png')
    # The shared conversation panel uses root-relative family routes on a mounted module.
    # So do the gestures of every page, and the Hub and the other apps ask the root for proposals and materials: what the
    # design module installs from the shared package answers here too, without a list to keep up to date.
    app.add_route('/api/family/{rest:path}', runtime.modules['design'], methods=['GET', 'POST'])
    app.add_route('/api/app-projects/{id}/preview/open', runtime.modules['design'], methods=['GET'])
    for name,module in runtime.modules.items(): app.mount('/'+name,module)
    from ..hoard_link.fast import install as install_shrink
    install_shrink(app)      # text goes compressed to a phone
    return app


app=create_app()
