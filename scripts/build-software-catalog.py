"""Freeze metadata from native definitions without invoking factories."""
import asyncio
import json
import os
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]



def append_link_checks(sources):
    for module, activity, activity_es in (
        ('babel', 'documentation', 'documentación'),
        ('theseus', 'inspection', 'inspección'),
    ):
        manifest = ROOT / 'compatibility' / module / 'faustus-plugin.json'
        family = json.loads(manifest.read_text(encoding='utf-8'))['x-family']
        name = family.get('link_check', {}).get('health_tool')
        if name is None:
            continue
        if name != f'{module}_link_health':
            raise ValueError(f'Invalid compatibility health tool for {module}')
        label = module.title()
        sources[module].append({
            'name': name,
            'description': (
                f'Read the {label} alias health and module state without enabling {activity} tools. '
                f'Consulta el estado del alias {label} sin activar las herramientas de {activity_es}.'
            ),
            'inputSchema': {'type': 'object', 'properties': {}, 'additionalProperties': False},
            'annotations': {'readOnlyHint': True, 'destructiveHint': False,
                            'idempotentHint': True, 'openWorldHint': False},
        })


async def main():
    sys.path.insert(0, str(ROOT))
    os.environ['HOARD_EVENTS'] = '0'
    from vitruvius_hoard.agent_tools import tool_catalog
    from babels_hoard.mcp_server import mcp
    from theseus.api import TOOLS

    sources={'design':tool_catalog(),'babel':[t.model_dump(exclude_none=True) for t in await mcp.list_tools()],'theseus':TOOLS}
    append_link_checks(sources)
    rows=[{**tool,'module':name} for name,tools in sources.items() for tool in tools]
    if len(rows)!=len({r['name'] for r in rows}):raise ValueError('Duplicate native tool names')
    (ROOT/'vitruvius_hoard/software/catalog.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print({name:len(tools) for name,tools in sources.items()})


if __name__ == '__main__':
    asyncio.run(main())
