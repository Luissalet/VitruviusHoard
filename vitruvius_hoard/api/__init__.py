"""API routers."""

from .app_canvas import router as app_canvas_router
from .canvas_blocks import router as canvas_blocks_router
from .sites import router as sites_router
from .app_template_catalog import router as app_template_catalog_router
from .app_projects import router as app_projects_router
from .family_related import router as family_related_router
from .family_memory import router as family_memory_router
from .agent import make_router as make_agent_router
from .health import router as status_router
from .library import router as library_router
from .references import router as references_router
from .render import router as render_router
from .settings import router as settings_router
from .tokens import router as tokens_router
from .motion import router as motion_router
from .diagrams import router as diagrams_router
from .rules import router as rules_router
from .seo import router as seo_router
from .marks import router as marks_router
from .protocols import router as protocols_router
from .look import router as look_router
from .house import router as house_router
from .studio import router as studio_router
from .studies import router as studies_router
from .parity import router as parity_router
from .remake import router as remake_router
from ..benchmarks.routes import router as benchmark_router

ROUTERS = [family_related_router, family_memory_router, app_projects_router, app_template_catalog_router, app_canvas_router, canvas_blocks_router, sites_router, status_router, library_router, render_router, tokens_router, references_router, settings_router, motion_router, diagrams_router, rules_router, seo_router, marks_router, protocols_router, look_router, house_router, studio_router, studies_router, parity_router, remake_router, benchmark_router]
