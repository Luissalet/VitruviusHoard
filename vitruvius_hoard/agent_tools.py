"""Tools exposed to the assistant. One catalogue drives /api/agent/* and mcp_server.py."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Annotated, Literal, Any, Optional

from pydantic import BaseModel, Field, FiniteFloat, StrictBool, StrictInt, model_validator

from .hoard_link.agentkit import AppError, Empty, Tool, ann, call_tool as run_tool, cap_result, tool_catalog as catalog_of
from .hoard_link.copilot import copilot_data_space_id
from .services import Services
from .assay import DEFAULT_TIMEOUT_S as PAGE_CHECK_TIMEOUT_S
from .critique import DEFAULT_TIMEOUT_S as CRITIQUE_TIMEOUT_S, TIMEOUT_DESCRIPTION as CRITIQUE_TIMEOUT_DESCRIPTION
from .transfer_assistant import assistant_assets
from .app_canvas import project_tool_caller
from .canvas_blocks import BlockSource, browse as browse_blocks
from .canvas_operations import OperationsBody, Reference, copy_piece, operate
from .app_project_results import project_source, render_summary, source_summary
from .app_projects import templates as app_templates
from .app_creation import ProjectCreationError
from .illustrated_cover import CoverDraft, CoverOptions, cover_files, preview_cover
from .project_revisions import compare as compare_project_revisions, create_variant
from .family_memory import publish_project, search as search_family_memory
from .project_family import link_shared_workspace, shared_workspace
from .app_source_map import source_position
from .app_template_data import edit_project_template_data
from .preview_inspector import read_selection
from .preview_comments import acknowledge_comments, dismiss_comment, list_comments, reply_to_comment, resolve_comment, undo_comment
from .motion import Composition, MotionStore, page as motion_page, templates as motion_templates

AGENT_INSTRUCTIONS = """Design library, renders, critique, tokens and references. Cite `[vitruvius: ...]`.
Pass the full commission to design_brief. Before building, use its art_direction.create in Alternatives. Score the three library directions and record the choice. Avoid the typical direction unless requested. Pass the study ID to app_project_create for custom apps.
Draft from content_sections. Keep commission facts. Add a footer simulation notice only on request.
Render and critique to 8/10 or three rounds, then use page_assay.
For deterministic design_critique, set use_vision=false and clean_review=false. On partial=true, see missing for unfinished passes.
Use app_project_patch with the current revision. See retry_with on ambiguous matches.
Use diagram_types then diagram_render and fix their gates.
Run reference_add, source_add, source_ingest, tokens_delete and reference_delete only when asked."""


# ---------------- library ----------------

class SearchArgs(BaseModel):
    query: str = Field(..., min_length=1, max_length=300)
    kind: Optional[str] = Field(None, max_length=40, description="Document kind: skill, guide, rule, catalog, reference, readme, other.")
    source: Optional[str] = Field(None, max_length=80, description="Only this source id.")
    area: Optional[str] = Field(None, max_length=40, description="Rule area: typography, color, layout, motion, a11y, forms, performance, content.")
    limit: int = Field(8, ge=1, le=50)
    mode: str = Field("auto", pattern="^(auto|hybrid|bm25|dense)$", description="auto = keywords + multilingual meaning when the vectors exist; bm25 = keywords only; dense = meaning only.")


class BriefArgs(BaseModel):
    subject: str = Field(..., min_length=1, max_length=2000, description="The full commission, including required content and actions.")
    vibe: Optional[str] = Field(None, max_length=120)
    product_type: Optional[str] = Field(None, max_length=120)
    platform: Optional[str] = Field(None, max_length=60)
    mode: str = Field("marketing", pattern="^(marketing|product)$")
    knobs: Optional[dict[str, Any]] = None
    use_model: bool = False
    lang: Optional[Literal["es", "en"]] = None
    show_simulation_notice: Optional[bool] = Field(None, description="Set true when the commission explicitly requests a simulation notice.")
    allow_typical_direction: bool = Field(False, description="Set true when the commission explicitly requests the typical direction.")


class RulesArgs(BaseModel):
    area: Optional[str] = Field(None, max_length=40)
    severity: Optional[str] = Field(None, pattern="^(info|warn|error)$")
    source: Optional[str] = Field(None, max_length=80)
    limit: int = Field(30, ge=1, le=200)


class StylesSearchArgs(BaseModel):
    query: Optional[str] = Field(None, max_length=200)
    tags: Optional[list[str]] = None
    limit: int = Field(10, ge=1, le=100)


class PalettesSearchArgs(BaseModel):
    query: Optional[str] = Field(None, max_length=200)
    product_type: Optional[str] = Field(None, max_length=120)
    limit: int = Field(10, ge=1, le=100)


class FontsSearchArgs(BaseModel):
    query: Optional[str] = Field(None, max_length=200)
    mood: Optional[str] = Field(None, max_length=120)
    limit: int = Field(10, ge=1, le=100)


# ---------------- render / lint / critique ----------------

class RenderArgs(BaseModel):
    html: Optional[str] = Field(None, max_length=2_000_000)
    url: Optional[str] = Field(None, max_length=2000, description="Public or explicit loopback HTTP(S) preview URL.")
    path: Optional[str] = Field(None, max_length=1000, description="Local HTML file or folder with index.html. Relative assets load from the page folder.")
    widths: list[int] = Field(default_factory=lambda: [390, 1024, 1440])
    full_page: bool = True
    dark: bool = False
    wait_ms: int = Field(800, ge=0, le=20000)
    lint: bool = True
    include_images: bool = False
    title: str = Field("", max_length=200)
    tokens_id: Optional[str] = Field(None, max_length=40, description="A tokens_generate system: the page is also compared with it (ds/* rules).")


class LintArgs(BaseModel):
    html: Optional[str] = Field(None, max_length=2_000_000)
    url: Optional[str] = Field(None, max_length=2000)
    path: Optional[str] = Field(None, max_length=1000, description="A local .html file (or a folder holding index.html) already written to disk: use it instead of pasting the whole page into html.")
    render_id: Optional[str] = Field(None, max_length=40)
    tokens_id: Optional[str] = Field(None, max_length=40, description="A tokens_generate system: switches on the ds/* rules (fonts, colours, radii, type scale and spacing against the system).")
    packs: Optional[list[str]] = Field(None, description="Only these rule packs: core, slop, unslop, quality, craft, ds (design_rules_list shows them).")
    engines: Optional[list[str]] = Field(None, description="Only rules of these engines: static, browser, visual. [\"static\"] with html or path reads the source alone and starts no browser (fast; use it after each edit).")


class AssayArgs(BaseModel):
    html: Optional[str] = Field(None, max_length=2_000_000, description="The page to check (a complete HTML document).")
    url: Optional[str] = Field(None, max_length=2000, description="A URL whose HTML is downloaded and checked as a single page.")
    render_id: Optional[str] = Field(None, max_length=40, description="An app_project_render capture (checks its saved project revision) or an HTML render_preview (reuses its saved source). Captura de proyecto o de HTML.")
    path: Optional[str] = Field(None, max_length=1000, description="A local .html file or a folder holding index.html.")
    timeout_s: int = Field(PAGE_CHECK_TIMEOUT_S, ge=1, le=900, description="Page-check budget in seconds. Set below the calling transport's timeout when overriding either limit.")
    before: bool = Field(False, description="Before a redesign: also save the page's links, form fields, event handlers and titles; the result carries kept_saved.id.")
    kept: Optional[str] = Field(None, max_length=40, description="After a redesign: the id saved by an earlier `before`. The check fails when any saved link, field, handler or title is missing.")
    snapshot_only: bool = Field(False, description="With before: save the snapshot and skip driving the page.")
    label: str = Field("", max_length=200)
    criteria: list[dict[str, Any]] = Field(default_factory=list, description="Optional cases: id, what, acts (click/fill/press/hover/focus), expect (want/unchanged/painted/focused/no_overflow/no_motion), control. environment accepts viewport {width,height}, reduced_motion (reduce/no-preference), color_scheme (light/dark). Each case opens fresh and reports its measured state; local load/shift observations are not design certification.")


class CritiqueArgs(BaseModel):
    render_id: Optional[str] = Field(None, max_length=40)
    html: Optional[str] = Field(None, max_length=2_000_000)
    url: Optional[str] = Field(None, max_length=2000)
    path: Optional[str] = Field(None, max_length=1000, description="A local .html file (or a folder holding index.html) already written to disk: use it instead of pasting the whole page into html.")
    focus: Optional[str] = Field(None, max_length=200)
    use_vision: bool = Field(True, description="Set false for deterministic checks. With clean_review=false, no model is called.")
    timeout_s: float = Field(CRITIQUE_TIMEOUT_S, ge=1, le=900, description=CRITIQUE_TIMEOUT_DESCRIPTION)
    tokens_id: Optional[str] = Field(None, max_length=40, description="A tokens_generate system to compare the page with (ds/* rules).")
    waivers: list[dict[str, str]] = Field(default_factory=list, description="[{rule, reason}]: Reflex-tier (warning) rules left standing on purpose. The reason needs 24+ characters and may not repeat another waiver's; Floor (error) rules cannot be waived.")
    clean_review: bool = Field(False, description="Final review in a clean context: a fresh call to the global model with only the screenshots, the HTML and the findings. The verdict (recapture | rebuild | fix | ship) comes first; at most 8 findings.")


class CompareArgs(BaseModel):
    render_a: str = Field(..., max_length=40)
    render_b: str = Field(..., max_length=40)
    width: Optional[int] = Field(None, ge=100, le=4000)


# ---------------- tokens ----------------

class TokensGenerateArgs(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    base_color: Optional[str] = Field(None, max_length=10)
    hue: Optional[float] = Field(None, ge=0, le=360)
    style: Optional[str] = Field(None, max_length=120, description="Radius/shadow style (sharp, soft, pill, flat, hard-offset) or a catalog style name such as 'brutalism', 'glassmorphism', 'swiss'.")
    vibe: Optional[str] = Field(None, max_length=120)
    mode: str = Field("both", pattern="^(light|dark|both)$")
    knobs: Optional[dict[str, Any]] = None
    fonts: Optional[dict[str, str]] = Field(None, description="Font families or CSS stacks for heading, body and mono. With a preset, supplied roles override its fonts.")
    radius: Optional[str] = Field(None, max_length=20)
    density: Optional[str] = Field(None, pattern="^(compact|comfortable|spacious)$")
    theme: Optional[str] = Field(None, max_length=60, description="A theme slug (theme_list). Refused when it is one of the last three built or shares their paper/display/accent triple, unless force_theme.")
    deal: Optional[bool] = Field(None, description="Deal a theme from the memory of recent builds (reproducible: the result's theme.seed gives the same hand back) and fold its hue, fonts, radius style and density into whatever you left unsaid.")
    genre: Optional[str] = Field(None, pattern="^(editorial|modern-minimal|atmospheric|playful)$")
    seed: Optional[str] = Field(None, max_length=200)
    reroll: Optional[int] = Field(None, ge=0, le=20)
    force_theme: Optional[bool] = None
    preset: Optional[str] = Field(None, max_length=80, description="Build from a preset (design_preset_list), e.g. 'flexoki'. Accepts name and optional fonts overrides. Other generation fields are ignored.")


class TokensGetArgs(BaseModel):
    id: str = Field(..., max_length=40)
    format: str = Field("json", pattern="^(json|css|tailwind|w3c)$")

    @model_validator(mode="before")
    @classmethod
    def _accept_tokens_id(cls, data: Any) -> Any:
        """Other apps of the family say `tokens_id`; the catalogue keeps `id`."""
        if isinstance(data, dict) and "id" not in data and data.get("tokens_id"):
            return {**data, "id": data["tokens_id"]}
        return data


class TokensListArgs(BaseModel):
    limit: int = Field(30, ge=1, le=200)
    compact: bool = Field(False, description="Only id, name, created_ts and the colour/font/radius roles (no CSS or Tailwind text).")


class TokensPreviewArgs(BaseModel):
    id: str = Field(..., max_length=40)
    dark: bool = False


class TokensDeleteArgs(BaseModel):
    id: str = Field(..., max_length=40)


# ---------------- references ----------------

class ReferenceAddArgs(BaseModel):
    url: Optional[str] = Field(None, max_length=2000)
    html: Optional[str] = Field(None, max_length=2_000_000)
    tags: Optional[list[str]] = None
    note: str = Field("", max_length=2000)
    video: bool = True
    analyze: bool = True


class AppCreateArgs(BaseModel):
    name: str
    cover: CoverOptions | None = Field(None, description="For static-page, an editable illustrated field journal. Use app_cover_preview for sample copy.")
    template: str = "work-board"
    description: str = ""
    accent: Optional[str] = None
    fields: Optional[list[dict]] = None
    items: Optional[list[dict]] = Field(None, description="Booking entries with stable id, title, category and optional description. Text can be an es/en pair.")
    lang: Literal["es", "en"] = "en"
    description_es: Optional[str] = None
    files: Optional[dict[str, str]] = Field(None, description=(
        "Partial or complete UTF-8 source files. If project.json, layout.html or pages/index.html is missing, "
        "the selected starter fills in missing files (work-board for template 'custom'). "
        "Omit server.py to use the built-in runtime. Supplied files override starter files."
    ))
    art_direction_study_id: Optional[str] = Field(None, max_length=40, description="For a new custom design, pass the decided study from the brief.")


class AppCreateToolArgs(AppCreateArgs):
    include_files: StrictBool = Field(False, description="Include editable sources and history. Omitted files are listed with bytes and SHA-256.")
    include_all_files: StrictBool = Field(False, description="Return the complete package, including shared source files and history.")


class AppIdArgs(BaseModel):
    id: str = ""
    revision: Optional[str] = None


class AppProjectGetArgs(AppIdArgs):
    include_files: StrictBool = Field(False, description="Include editable sources and history. Omitted files are listed with bytes and SHA-256.")
    include_all_files: StrictBool = Field(False, description="Return the complete package with history when file_paths is absent.")
    file_paths: list[Annotated[str, Field(min_length=1, max_length=512)]] | None = Field(
        None, min_length=1, max_length=16, description="Exact paths from file_manifest. Return only those files, including shared files when requested."
    )


class CanvasActor(BaseModel):
    id: str = Field("agent", min_length=1, max_length=80)
    name: str | None = Field(None, max_length=80)
    color: str | None = Field(None, max_length=64)


class CanvasOperationArgs(OperationsBody):
    id: str = Field(description="Application project ID.")
    actor: CanvasActor | None = Field(None, description="Agent identity shown at the edited element.")


class CanvasBlocksArgs(BaseModel):
    q: str = Field("", max_length=200, description="Words such as pricing, pie de página, testimonios.")
    group: str | None = Field(None, max_length=40, description="A group ID from a previous result.")
    mine: bool = Field(False, description="List the person's saved pieces instead of the library.")
    limit: int = Field(12, ge=1, le=40)
    offset: int = Field(0, ge=0)


class CanvasPieceArgs(BaseModel):
    id: str = Field(description="Application project ID.")
    name: str | None = Field(None, max_length=120, description="Name shown in My pieces.")
    targets: list[Reference] = Field(default_factory=list, description="Omit to save the current selection.")


class CanvasBox(BaseModel):
    x: FiniteFloat
    y: FiniteFloat
    w: FiniteFloat = Field(gt=0)
    h: FiniteFloat = Field(gt=0)


class CanvasTarget(BaseModel):
    vsrc: str | None = Field(None, max_length=512, description="Source position in the displayed revision.")
    selector: str | None = Field(None, max_length=512, description="Stable CSS selector in the preview.")
    box: CanvasBox | None = Field(None, description="Optional document-relative selection box (x, y, w, h).")


class AppProjectLinkWorkspaceArgs(BaseModel):
    id: str
    link: bool = False


class AppProjectPublishArgs(BaseModel):
    id: str


class FamilyMemorySearchArgs(BaseModel):
    query: str


class AppProjectVariantArgs(BaseModel):
    id: str
    revision: str
    name: str


class AppProjectCompareArgs(BaseModel):
    id: str
    base_revision: str | None = None
    target_revision: str | None = None
    path: str | None = None


class AppProjectListArgs(BaseModel):
    archived: bool = Field(False, description="List archived projects. The default lists active projects.")


class AppArchiveArgs(BaseModel):
    id: str = ""
    expected_revision: str = Field(description="Current source revision from the project or archive list.")
    expected_updated_ts: FiniteFloat | None = Field(None, description="Also match the last update or archive state.")
    operation: Literal["archive", "restore"] = "archive"
    confirm: StrictBool = Field(False, description="Explicit confirmation of the archive or restore action.")
    lang: Literal["en", "es"] = "en"


class AppDeleteBody(BaseModel):
    expected_revision: str = Field(description="Current source revision from the archived project list.")
    expected_updated_ts: FiniteFloat = Field(description="Current updated_ts from the archived project list.")
    confirm: StrictBool = Field(False, description="Set true to confirm permanent deletion.")
    lang: Literal["en", "es"] = "en"


class AppDeleteArgs(AppDeleteBody):
    id: str = Field(description="Archived application project ID.")


class VoiceAssistantRevision(BaseModel):
    expected_revision: str = Field(min_length=1, max_length=64, description="Current project source revision.")


class FormControlRemoval(BaseModel):
    file: str | None = Field(None, min_length=1, max_length=512, description="Project-relative HTML file. Use it if a form or control could occur in several files.")
    form: str = Field(min_length=1, max_length=256, description="Unique form ID (with optional #) or name. For an unnamed form use @ and its one-based position in the source file.")
    control: str = Field(min_length=1, max_length=256, description=(
        "Unique control ID or name in that form. For a control without ID or name, use label: "
        "followed by its unique associated label text in the original form."))


REMOVE_CONTROLS_GUIDANCE = (
    "Only when the person explicitly asks to remove a form control, remove it from the source and list it in "
    "remove_controls. Use the ID or name, or label: with the original form's unique associated label "
    "for an unnamed control. Preserve all other controls. "
    "Solo si la persona pide quitar un control, retíralo del código y decláralo en remove_controls. "
    "Usa el ID o el nombre, o label: seguido de la etiqueta asociada única en el formulario original "
    "si el control no tiene ID ni nombre. Conserva los demás controles."
)


class ExplicitFormRemovalArgs(BaseModel):
    remove_controls: list[FormControlRemoval] | None = Field(None, max_length=32, description=REMOVE_CONTROLS_GUIDANCE)


class AppVoiceAssistantRefreshArgs(VoiceAssistantRevision, ExplicitFormRemovalArgs):
    id: str = Field(min_length=1, max_length=64, description="Application project ID.")


class AppUpdateArgs(BaseModel):
    id: str = ""
    files: dict[str, str]
    expected_revision: str
    actor: CanvasActor | None = Field(None, description="Agent identity for the preview cursor.")
    target: CanvasTarget | None = Field(None, description="Optional visible target for the edit.")
    examples: list[str] | None = Field(None, max_length=12, description="IDs of examples used in this edit.")
    tokens_id: str | None = Field(None, max_length=120, description="Design token system used in this edit.")


class AppUpdateToolArgs(AppUpdateArgs, ExplicitFormRemovalArgs):
    lang: Literal["en", "es"] | None = None


class AppLiteralReplacement(BaseModel):
    file: str = Field(min_length=1, description="Existing project-relative CSS, JS, HTML, JSON or Markdown file.")
    old: str = Field(min_length=1, description="Nonempty literal text that must occur exactly once, or set occurrence.")
    new: str = Field(description="Replacement text. An empty string removes the match.")
    occurrence: StrictInt | None = Field(None, ge=1, description=(
        "The one-based occurrence of old in the file after earlier replacements. With no occurrence, "
        "old must match once. For a repeated old, use matches to choose and retry_with to replace only "
        "the rejected entry, keeping the rest of the batch in order."))


class AppProjectPatchArgs(VoiceAssistantRevision, ExplicitFormRemovalArgs):
    id: str = Field(min_length=1, max_length=64, description="Application project ID.")
    file: str = Field(default=None, min_length=1, description="Existing relative file path for a single change.")
    old: str = Field(default=None, min_length=1, description="Exact original text for a single change.")
    new: str = Field(default=None, description="Replacement text for a single change. Empty text removes the match.")
    occurrence: StrictInt = Field(default=None, ge=1, description="One-based match to replace when old repeats.")
    replacements: list[AppLiteralReplacement] = Field(
        default=None, min_length=1, description="Ordered replacements for multiple changes. Omit file, old, new and occurrence.")
    actor: CanvasActor | None = Field(None, description="Agent identity for the preview cursor.")
    lang: Literal["en", "es"] = "en"

    @model_validator(mode="before")
    @classmethod
    def _null_means_absent(cls, data: Any) -> Any:
        """The catalogue publishes these fields with a null default, so an explicit null is an omitted field."""
        if isinstance(data, dict):
            return {key: value for key, value in data.items()
                    if not (value is None and key in ("file", "old", "new", "occurrence", "replacements"))}
        return data


class AppVoiceAssistantArgs(ExplicitFormRemovalArgs):
    id: str
    expected_revision: str
    page: str = Field(description="Existing HTML source, e.g. pages/index.html or public/index.html.")
    form_selector: str = Field("form", min_length=1, max_length=256, description="CSS selector matching one rendered form.")
    field_schema: dict = Field(alias="schema", description="JSON Schema object. Property names match form controls; title and aliases guide dictation.")
    allow_submit: StrictBool = Field(False, description="Allow a separate spoken confirmation to submit the form.")


class AppSourceTextChange(BaseModel):
    kind: Literal["text"]
    value: str


class AppSourceAttributeChange(BaseModel):
    kind: Literal["attribute"]
    name: str
    value: str | None = Field(description="New literal attribute value. Null removes the attribute.")


class AppSourceClassChange(BaseModel):
    kind: Literal["class"]
    operation: Literal["add", "remove"]
    value: str


class AppSourceEditArgs(BaseModel):
    id: str = ""
    vsrc: str = Field(description="The preview element's data-vsrc value (file:line:column).")
    tag: str = Field(description="The selected HTML tag, such as h2 or button.")
    expected_revision: str = Field(description="The revision displayed when the position was selected.")
    change: Annotated[AppSourceTextChange | AppSourceAttributeChange | AppSourceClassChange,
                      Field(discriminator="kind")]
    lang: Literal["en", "es"] = "en"
    actor: CanvasActor | None = Field(None, description="Agent identity for the preview cursor.")
    target: CanvasTarget | None = Field(None, description="Optional selector and box to disambiguate repeated source positions.")


class AppSourceEditToolArgs(AppSourceEditArgs, ExplicitFormRemovalArgs):
    include_files: StrictBool = Field(False, description="Return the full saved project, including all source files.")


class AppTemplateDataArgs(ExplicitFormRemovalArgs):
    start_settings: dict | None = Field(None, description="Pulso, Estancia or Platea settings from app_project_canvas_view scope=start. Pass {} to reset. Send separately from name and description.")
    lang: Literal["en", "es"] = "en"
    id: str
    expected_revision: str
    name: str | None = Field(None, min_length=1, max_length=160, description="Literal project name, used by {{name}}.")
    description: str | None = Field(None, max_length=2000, description="Literal project description, used by {{description}}.")
    actor: CanvasActor | None = Field(None, description="Agent identity for the preview cursor.")


class AppCanvasTextChange(BaseModel):
    kind: Literal["text"]
    value: str
    index: int = Field(ge=0, description="Zero-based position among this tag's direct nonblank text nodes.")
    original: str = Field(description="Original text of the node, excluding surrounding HTML whitespace.")


class AppCanvasStyleChange(BaseModel):
    kind: Literal["style"]
    property: Literal["width", "height", "margin-top", "margin-right", "margin-bottom", "margin-left",
                      "padding-top", "padding-right", "padding-bottom", "padding-left"]
    pixels: float = Field(ge=-100_000, le=100_000)


class AppCanvasEditArgs(BaseModel):
    id: str = ""
    vsrc: str = Field(description="Preview data-vsrc source position (file:line:column).")
    tag: str = Field(description="The selected element's HTML tag.")
    expected_revision: str = Field(description="Source revision served in the open preview.")
    change: Annotated[AppCanvasTextChange | AppCanvasStyleChange, Field(discriminator="kind")]
    path: str = Field("/", description="Path and query of the open preview page.")
    operation: Literal["plan", "apply"] = "apply"
    expected_count: int | None = Field(None, ge=1, description="Confirm the affected element count returned by plan.")
    root_font_px: float = Field(16, gt=0, le=1000, description="Computed root font size for matching rem tokens.")
    lang: Literal["en", "es"] = "en"
    actor: CanvasActor | None = Field(None, description="Agent identity for the preview cursor.")


class AppCanvasEditToolArgs(AppCanvasEditArgs, ExplicitFormRemovalArgs):
    pass


class AppSourceCountArgs(BaseModel):
    id: str = ""
    vsrc: str
    path: str = Field("/", description="Page path and optional query in the running preview.")


class AppCommentListArgs(BaseModel):
    id: str = ""
    status: Literal["open", "pending", "seen", "answered", "resolved", "dismissed", "lost", "all"] = "open"


class AppCommentAckArgs(BaseModel):
    id: str = ""
    comment_ids: list[str] = Field(max_length=50)


class AppCommentTextArgs(BaseModel):
    id: str = ""
    comment_id: str
    text: str = Field(min_length=1, max_length=1200)


class AppCommentResolveArgs(BaseModel):
    id: str = ""
    comment_id: str
    summary: str = Field(min_length=1, max_length=1200)
    revision: Optional[str] = None


class AppCommentDismissArgs(BaseModel):
    id: str = ""
    comment_id: str
    reason: str = Field(default="", max_length=1200)


class AppCommentUndoArgs(BaseModel):
    id: str = ""
    comment_id: str


class AppUndoArgs(AppIdArgs):
    expected_revision: str
    expected_updated_ts: float
    redo: StrictBool = Field(False, description="True when restoring the revision the last undo left (redo).")


class AppChangeUndoArgs(BaseModel):
    id: str = ""
    change_id: str
    expected_revision: str
    expected_updated_ts: float


class AppSelectionArgs(AppIdArgs):
    clips: bool = Field(False, description="Include each element's clip as a data URL (large); by default only its size.")


class AppPreviewArgs(AppIdArgs):
    operation: Literal["start", "stop"] = "start"


class AppExportArgs(AppIdArgs):
    include_data: bool = False
    compare_sha256: Optional[str] = Field(None, pattern=r"^[a-fA-F0-9]{64}$",
        description="Compare the ZIP bytes to this previous SHA-256 digest and return matches_sha256.")


class AppRenderArgs(AppIdArgs):
    path: str = Field("/", max_length=500, description="Page of the application to capture, such as /cuentas/cuenta-diaria or /records?q=search. Página que se captura.")
    dark: StrictBool = Field(False, description="Capture with prefers-color-scheme: dark. Captura en tema oscuro.")
    isolated: StrictBool = Field(False, description="Measure the saved page on a temporary database copy without switching the editor. Loads each width separately.")
    repeat: StrictBool = Field(False, description="Compare two isolated loads of the same revision using software rendering. Implies isolated=true.")
    widths: Optional[list[int]] = None


class AppProjectRenderToolArgs(AppRenderArgs):
    detail: StrictBool = Field(False, description="Return the full capture result, including lint, metrics and raw probe.")


class FontFamilyArgs(BaseModel):
    family: str = Field(..., min_length=1, max_length=80)
    weights: Optional[list[int]] = Field(None, max_length=9, description="Cuts for a family without a variable file. Defaults to 400 and 600.")
    styles: Optional[list[Literal["normal", "italic"]]] = None


class FontFileArgs(BaseModel):
    family: str = Field(..., min_length=1, max_length=80)
    path: str = Field(..., description="Absolute path of a WOFF2, WOFF, TTF or OTF file on this computer.")
    weight: str = Field("400", pattern=r"^[1-9]00( [1-9]00)?$")
    style: Literal["normal", "italic"] = "normal"
    licence: Optional[str] = Field(None, max_length=20000)


class AppProjectFontsBody(BaseModel):
    expected_revision: Optional[str] = Field(None, description="Current revision. Omit it to read which faces the project carries or still loads from a service.")
    families: list[FontFamilyArgs] = Field(default_factory=list, max_length=8, description="Families to add, for example [{\"family\":\"Newsreader\"}].")
    files: list[FontFileArgs] = Field(default_factory=list, max_length=12)
    localize: bool = Field(True, description="Also bring in every family the project loads from a font service and drop those links.")
    heading: Optional[str] = Field(None, max_length=80, description="Family for the project's heading variable.")
    body: Optional[str] = Field(None, max_length=80, description="Family for the project's text variable.")
    lang: Literal["es", "en"] = "en"


class AppProjectFontsArgs(AppProjectFontsBody):
    id: str
    actor: Optional[CanvasActor] = None


class AppCritiqueLoopArgs(BaseModel):
    id: str
    lang: Literal["en", "es"] = "en"


class AppCritiqueRoundBody(BaseModel):
    lang: Literal["en", "es"] = "en"
    expected_revision: str
    tokens_id: Optional[str] = Field(None, max_length=40, description="Design system to freeze on the first round.")


class AppCritiqueRoundArgs(AppCritiqueRoundBody):
    id: str


class AppCritiqueUndoBody(BaseModel):
    lang: Literal["en", "es"] = "en"
    expected_round_id: str
    expected_revision: str
    expected_updated_ts: float


class AppCritiqueUndoArgs(AppCritiqueUndoBody):
    id: str


class CanvasViewArgs(BaseModel):
    id: str = Field(..., description="Application project ID.")
    scope: Literal["screen", "page", "start"] = "screen"
    max_chars: int = Field(6000, ge=1, le=12000)
    actor: CanvasActor = Field(default_factory=CanvasActor, description="Agent identity used for the visible cursor.")


class CanvasActArgs(BaseModel):
    id: str = Field(..., description="Application project ID.")
    action: Literal["click", "fill", "select", "navigate", "scroll", "highlight", "wait"]
    args: dict = Field(default_factory=dict, description="App Dock arguments for the chosen action, e.g. ref, text or value.")
    actor: CanvasActor = Field(default_factory=CanvasActor, description="Agent identity used for the visible cursor.")
    target: CanvasTarget | None = Field(None, description="Optional selection to locate click, fill or select actions.")


class AppCallArgs(BaseModel):
    id: str = ""
    operation: Literal["list", "get", "create", "update", "delete", "schema", "invoke", "undo_action"]
    data: Optional[dict] = None
    record_id: Optional[str] = None
    query: str = ""
    collection: Optional[str] = Field(None, description="Collection for list or get in a v2 project.")
    action: Optional[str] = Field(None, description="Declared action name for invoke. Pass its typed input in data.")
    request_key: Optional[str] = Field(None, description="Reuse this key with the same input when retrying invoke.")
    undo_token: Optional[str] = Field(None, description="Receipt token for undo_action.")


class GalleriesArgs(BaseModel):
    query: Optional[str] = Field(None, max_length=200, description="Words in English or Spanish: footer, CTA, hero, scroll, shader, glass, 3D icons, styles... Empty lists them all.")
    area: Optional[Literal["layout", "motion", "color", "typography", "components", "effects", "imagery", "iconography", "content"]] = None
    limit: int = Field(8, ge=1, le=30)


class GalleriesIngestArgs(BaseModel):
    ids: Optional[list[str]] = Field(None, description="Gallery ids from design_galleries; omit to capture every curated gallery.")
    video: bool = Field(False, description="Also record the 6 s scroll video of each sample (slower).")


class CollectionImportArgs(BaseModel):
    path: str = Field(..., min_length=1, description="Local path to a portable reference collection JSON manifest.")


class DesignPatternsArgs(BaseModel):
    html: Optional[str] = Field(None, description="Page or fragment to suggest relevant form controls for.")


class DesignPatternArgs(BaseModel):
    id: str
    text: str = "FORM / FIELD"
    accent: str = Field("#e36a39", pattern="^#[0-9a-fA-F]{6}$")
    lang: Optional[str] = Field(None, max_length=40, description="Page language for the form recipe, e.g. es-ES.")


class ReferenceSearchArgs(BaseModel):
    collection: Optional[str] = None
    before: Optional[str] = None
    query: Optional[str] = Field(None, max_length=200)
    tags: Optional[list[str]] = None
    vibe: Optional[str] = Field(None, max_length=120)
    lib: Optional[str] = Field(None, max_length=60)
    limit: int = Field(12, ge=1, le=100)


class ReferenceIdArgs(BaseModel):
    id: str = Field(..., max_length=40)


# ---------------- sources ----------------

class SourceAddArgs(BaseModel):
    url: str = Field(..., min_length=1, max_length=2000, description="Git URL, local folder path, or a single page URL.")
    id: Optional[str] = Field(None, max_length=80)
    kind: str = Field("git", pattern="^(git|local|url)$")
    license: str = Field("", max_length=80)
    category: str = Field("", max_length=80)
    paths: Optional[list[str]] = None
    tags: Optional[list[str]] = None
    structured: bool = False


class SourceIngestArgs(BaseModel):
    id: Optional[str] = Field(None, max_length=80)
    all: bool = False
    embeddings: bool = Field(False, description="(Re)build the multilingual vectors (so Spanish questions find English criterion); alone = only that.")


class SourceStatusArgs(BaseModel):
    id: str = Field(..., max_length=80)


def _strip_html(row: dict) -> dict:
    return {k: v for k, v in row.items() if not k.startswith("_")}


def run_design_search(services: Services, args: SearchArgs) -> dict:
    items = services.library_search(args.query, kind=args.kind, source=args.source, area=args.area, limit=args.limit,
                                    mode=args.mode)
    return {"count": len(items), "items": items, "dense": services.dense.usable()}


def run_design_brief(services: Services, args: BriefArgs) -> dict:
    return services.library_brief(**args.model_dump())


def run_design_rules(services: Services, args: RulesArgs) -> dict:
    items = services.library_rules(area=args.area, severity=args.severity, source=args.source, limit=args.limit)
    return {"count": len(items), "rules": items}


def _filter_query(rows: list[dict], query: Optional[str], fields: list[str]) -> list[dict]:
    if not query:
        return rows
    needle = query.lower()
    from .library import _tokens, _rank
    tokens = _tokens(needle)
    if not tokens:
        return rows
    ranked = _rank(rows, tokens, fields, None, len(rows))
    return [r for r in ranked if any(t in " ".join(str(r.get(f, "")) for f in fields).lower() for t in tokens)]


def run_styles_search(services: Services, args: StylesSearchArgs) -> dict:
    rows = services.catalog_styles(limit=500)
    rows = _filter_query(rows, args.query, ["name", "description", "keywords"])
    if args.tags:
        wanted = set(t.lower() for t in args.tags)
        rows = [r for r in rows if wanted & set(k.lower() for k in r.get("keywords", []))]
    return {"count": len(rows[: args.limit]), "styles": rows[: args.limit]}


def run_palettes_search(services: Services, args: PalettesSearchArgs) -> dict:
    rows = services.catalog_palettes(limit=500)
    rows = _filter_query(rows, args.query, ["name", "notes"])
    if args.product_type:
        rows = [r for r in rows if args.product_type.lower() in (r.get("product_type") or "").lower()]
    return {"count": len(rows[: args.limit]), "palettes": rows[: args.limit]}


def run_fonts_search(services: Services, args: FontsSearchArgs) -> dict:
    rows = services.catalog_fonts(limit=500)
    rows = _filter_query(rows, args.query, ["heading", "body", "mood", "notes"])
    if args.mood:
        rows = [r for r in rows if args.mood.lower() in (r.get("mood") or "").lower()]
    return {"count": len(rows[: args.limit]), "fonts": rows[: args.limit]}


MAX_LOCAL_PAGE = 2_000_000


def _local_page_path(path: str) -> Path:
    target = Path(path).expanduser()
    if target.is_dir():
        target = target / "index.html"
    if not target.is_file():
        raise ValueError(f"No such page: {path}")
    if target.suffix.lower() not in (".html", ".htm"):
        raise ValueError(f"Not an HTML file: {target.name}")
    if target.stat().st_size > MAX_LOCAL_PAGE:
        raise ValueError(f"{target.name} is larger than {MAX_LOCAL_PAGE // 1_000_000} MB")
    return target.resolve()


def read_local_page(path: str) -> str:
    """Read a local HTML file or the index.html in a folder."""
    return _local_page_path(path).read_text(encoding="utf-8", errors="replace")


def _page_html(args) -> Optional[str]:
    if args.html:
        return args.html
    if getattr(args, "path", None):
        return read_local_page(args.path)
    return None


def run_render_preview(services: Services, args: RenderArgs) -> dict:
    page_path = _local_page_path(args.path) if args.path and not args.html else None
    html = page_path.read_text(encoding="utf-8", errors="replace") if page_path else args.html
    row = services.render(html=html, url=args.url, widths=args.widths, full_page=args.full_page, dark=args.dark,
                          wait_ms=args.wait_ms, lint=args.lint, title=args.title, tokens_id=args.tokens_id,
                          page_path=page_path, local_preview=not html and bool(args.url))
    out = _strip_html(row)
    if not args.include_images:
        out["files"] = [{k: v for k, v in f.items() if k != "bytes"} for f in out["files"]]
    return out


def run_design_lint(services: Services, args: LintArgs) -> dict:
    return services.lint_html(html=_page_html(args), url=args.url, render_id=args.render_id, tokens_id=args.tokens_id, packs=args.packs, engines=args.engines)


def run_page_assay(services: Services, args: AssayArgs) -> dict:
    if not (args.html or args.url or args.render_id or args.path):
        raise ValueError("page_assay needs html, url, render_id or path")
    result = services.assay_page(html=args.html, url=args.url, render_id=args.render_id, path=args.path,
                                 timeout_s=args.timeout_s, criteria=args.criteria, before=args.before,
                                 kept=args.kept, snapshot_only=args.snapshot_only, label=args.label)
    if result.get("error"):
        status = 504 if result["error"] == "assay timed out" else 503
        raise AppError("page_assay_unavailable", f'{result["error"]}. {result.get("hint") or ""}'.strip(), status=status)
    return result


def run_design_critique(services: Services, args: CritiqueArgs) -> dict:
    deadline = time.monotonic() + args.timeout_s
    render_id = args.render_id
    if render_id is None:
        page_path = _local_page_path(args.path) if args.path and not args.html and not args.url else None
        row = services.render(html=_page_html(args), url=args.url, widths=[390, 1024, 1440], full_page=True,
                              tokens_id=args.tokens_id, page_path=page_path, local_preview=bool(args.url))
        render_id = row["id"]
    return services.critique_render(render_id, focus=args.focus, use_vision=args.use_vision, tokens_id=args.tokens_id,
                                    waivers=args.waivers, clean_review=args.clean_review, deadline=deadline)


def run_render_compare(services: Services, args: CompareArgs) -> dict:
    return services.render_compare(args.render_a, args.render_b, width=args.width)


_STYLE_SHAPES = {"sharp", "soft", "pill", "flat", "hard-offset"}
_STYLE_HINTS = [  # catalog style words → radius/shadow shape, and optional knob nudges
    (("brutal", "swiss", "industrial", "terminal", "editorial", "typographic"), "sharp", {}),
    (("neubrutal", "memphis", "pop"), "hard-offset", {"design_variance": 8}),
    (("glass", "aurora", "mesh", "neumorph", "clay", "soft", "organic", "pastel"), "soft", {}),
    (("playful", "bubbly", "candy", "kids", "rounded", "pill"), "pill", {"motion_intensity": 7}),
    (("flat", "minimal", "mono"), "flat", {}),
]


def _resolve_style(services: Services, style: Optional[str], brief: dict) -> Optional[str]:
    if not style:
        return None
    low = style.lower().strip()
    if low in _STYLE_SHAPES:
        return low
    # A catalog style name: keep the reference and derive the shape from its words + keywords.
    words = low
    for row in services.catalog_styles(limit=500):
        if low in (row.get("name") or "").lower() or low in (row.get("slug") or "").lower():
            brief["catalog_style"] = {"id": row["id"], "name": row["name"], "source_id": row["source_id"]}
            words = " ".join([row.get("name") or "", " ".join(row.get("keywords") or [])]).lower()
            if not brief.get("fonts") and (row.get("typography") or {}).get("heading"):
                brief["fonts"] = {"heading": row["typography"].get("heading"), "body": row["typography"].get("body") or ""}
            break
    for keys, shape, nudges in _STYLE_HINTS:
        if any(k in words for k in keys):
            for k, v in nudges.items():
                brief.setdefault(k, v)
            return shape
    return "soft"


def run_tokens_generate(services: Services, args: TokensGenerateArgs) -> dict:
    if args.preset:
        from . import presets
        applied = presets.apply(services, args.preset, title=args.name, fonts=args.fonts)
        row = services.tokens_get(applied["tokens_id"])
        out = {**row, "preset": applied["preset"]}
        pairs = applied.get("contrast_pairs")
        if pairs:
            worst = min(pairs, key=lambda c: c["ratio"])
            # a dict survives the result cap even when the pair list is shortened
            out["contrast"] = {"pairs": len(pairs), "aa": sum(1 for c in pairs if c["level"] != "fail"), "lowest": worst}
            out["contrast_pairs"] = pairs
        return out
    brief = {"name": args.name, "base_color": args.base_color, "hue": args.hue, "vibe": args.vibe, "theme": args.theme, "deal": args.deal,
             "genre": args.genre, "seed": args.seed, "reroll": args.reroll, "force_theme": args.force_theme,
            "mode": args.mode, "fonts": args.fonts, "density": args.density}
    if args.knobs:
        brief.update(args.knobs)
    brief = {k: v for k, v in brief.items() if v is not None}
    shape = _resolve_style(services, args.style, brief)
    if shape:
        brief["style"] = shape
        brief["style_requested"] = args.style
    return services.tokens_generate(brief)


def run_tokens_get(services: Services, args: TokensGetArgs) -> dict:
    if args.format == "json":
        row = services.tokens_get(args.id)
        if row is None:
            raise LookupError(f"Unknown design system '{args.id}'.")
        return row
    return {"id": args.id, "format": args.format, "content": services.tokens_export(args.id, args.format)}


def run_tokens_list(services: Services, args: TokensListArgs) -> dict:
    rows = services.tokens_list(limit=args.limit)
    keep = ("id", "name", "created_ts", "roles")
    return {"count": len(rows),
            "design_systems": [{k: v for k, v in r.items() if (k in keep if args.compact else k != "tokens")} for r in rows]}


def run_tokens_preview(services: Services, args: TokensPreviewArgs) -> dict:
    row = services.tokens_preview(args.id, dark=args.dark)
    return _strip_html(row)


def run_tokens_delete(services: Services, args: TokensDeleteArgs) -> dict:
    ok = services.tokens_delete(args.id)
    if not ok:
        raise LookupError(f"Unknown design system '{args.id}'.")
    return {"ok": True}


def run_reference_add(services: Services, args: ReferenceAddArgs) -> dict:
    return services.reference_add(url=args.url, html=args.html, tags=args.tags, note=args.note, video=args.video,
                                  analyze=args.analyze)


def run_reference_search(services: Services, args: ReferenceSearchArgs) -> dict:
    return services.reference_page(**args.model_dump())


def run_reference_get(services: Services, args: ReferenceIdArgs) -> dict:
    row = services.reference_get(args.id)
    if row is None:
        raise LookupError(f"Unknown reference '{args.id}'.")
    return row


def run_reference_delete(services: Services, args: ReferenceIdArgs) -> dict:
    ok = services.reference_delete(args.id)
    if not ok:
        raise LookupError(f"Unknown reference '{args.id}'.")
    return {"ok": True}


def run_sources_list(services: Services, args: Empty) -> dict:
    rows = services.sources_list()
    return {"count": len(rows), "sources": rows}


def run_source_add(services: Services, args: SourceAddArgs) -> dict:
    source_id = args.id or args.url.rstrip("/").rsplit("/", 1)[-1].lower().replace(".git", "")
    return services.source_add(id=source_id, url=args.url, kind=args.kind, license=args.license,
                               category=args.category, paths=args.paths, tags=args.tags, structured=args.structured)


def run_source_ingest(services: Services, args: SourceIngestArgs) -> dict:
    if args.embeddings and not args.id and not args.all:
        return {"embeddings": services.embeddings_build()}
    result = services.source_ingest(args.id, all=args.all)
    if args.embeddings:
        result = {**result, "embeddings": "rebuilt after the ingest finishes (when the model is on disk)"}
    return result


def run_source_status(services: Services, args: SourceStatusArgs) -> dict:
    return services.source_status(args.id)


def run_vitruvius_status(services: Services, args: Empty) -> dict:
    return services.status()


def run_app_project_create(services: Services, args: AppCreateArgs, *, author=None) -> dict:
    receipt = None
    if args.art_direction_study_id:
        receipt = services.alternatives.art_direction_receipt(args.art_direction_study_id)
    params = args.model_dump(exclude={"art_direction_study_id", "include_files", "include_all_files", "cover"})
    if args.cover is not None:
        if args.template != "static-page" or any(value is not None for value in (args.files, args.fields, args.items, args.accent)):
            raise ProjectCreationError("Use cover with static-page and no files, fields, items or accent.",
                                       "Usa cover con static-page sin files, fields, items ni accent.")
        params["files"] = cover_files(args.cover, args.lang)
    return services.app_projects.create(**params, art_direction=receipt, author=author or {"kind": "agent"})


def project_tool_author(actor: CanvasActor | None = None) -> dict:
    caller = project_tool_caller.get()
    if caller is None:
        return {"kind": "person"}
    author = {"kind": "agent"}
    agent_id = caller or (actor.id if actor else "")
    if agent_id:
        author["id"] = agent_id
    if actor and actor.name:
        author["name"] = actor.name
    return author


def run_app_project_create_tool(services: Services, args: AppCreateToolArgs) -> dict:
    project = run_app_project_create(services, args, author=project_tool_author())
    return project_source(project, include_files=args.include_files, include_all_files=args.include_all_files)


def run_app_project_get(services: Services, args: AppProjectGetArgs) -> dict:
    projects = services.app_projects
    project = projects.get(args.id, args.revision)
    result = project_source(project, include_files=args.include_files, include_all_files=args.include_all_files,
                            file_paths=args.file_paths)
    proposals = getattr(services, "proposals", None)
    said = proposals.discarded_before(args.id) if proposals is not None else []
    return {**result, "preview_open": projects.canvas.has_preview(args.id), **({"discarded_before": said} if said else {})}


def run_app_project_workspace(services: Services, args: AppProjectLinkWorkspaceArgs) -> dict:
    operation = link_shared_workspace if args.link else shared_workspace
    return operation(services.app_projects, args.id)


def run_app_project_publish(services: Services, args: AppProjectPublishArgs) -> dict:
    return publish_project(services.app_projects, args.id)


def run_family_memory_search(_services: Services, args: FamilyMemorySearchArgs) -> dict:
    return search_family_memory(args.query)


def run_app_project_variant(services: Services, args: AppProjectVariantArgs) -> dict:
    project = create_variant(services.app_projects, **args.model_dump(), author=project_tool_author())
    return project_source(project)


def run_app_project_compare(services: Services, args: AppProjectCompareArgs) -> dict:
    return compare_project_revisions(services.app_projects, **args.model_dump())


def run_app_project_update(services: Services, args: AppUpdateToolArgs) -> dict:
    projects = services.app_projects
    projects.canvas.wait_for_revision(args.id, args.expected_revision)
    return projects.update(**args.model_dump(exclude_none=True, exclude={"actor"}),
                           actor=(args.actor or CanvasActor()).model_dump(exclude_none=True),
                           author=project_tool_author(args.actor))


def run_app_project_patch(services: Services, args: AppProjectPatchArgs) -> dict:
    simple = args.replacements is None
    fields = ("file", "old", "new")
    if simple:
        missing = [key for key in fields if key not in args.model_fields_set]
        if missing:
            absent = ", ".join(missing)
            raise AppError("invalid_arguments", (
                f"Usa file, old y new para un cambio (faltan {absent}), o envía replacements."
                if args.lang == "es" else f"Use file, old and new for one change (missing {absent}), or send replacements."
            ))
        replacements = [args.model_dump(include={*fields, "occurrence"}, exclude_none=True)]
    else:
        if args.model_fields_set.intersection((*fields, "occurrence")):
            raise AppError("invalid_arguments", (
                "Envía file, old, new y el occurrence opcional, o replacements. No mezcles las dos formas."
                if args.lang == "es" else "Send file, old, new and optional occurrence, or replacements, not both."
            ))
        replacements = [item.model_dump() for item in args.replacements]
    projects = services.app_projects
    projects.canvas.wait_for_revision(args.id, args.expected_revision)
    try:
        saved, paths = projects.patch(
            args.id, args.expected_revision, replacements, lang=args.lang,
            remove_controls=[control.model_dump() for control in args.remove_controls] if args.remove_controls else None,
            actor=(args.actor or CanvasActor()).model_dump(exclude_none=True),
            author=project_tool_author(args.actor),
        )
    except AppError as error:
        if simple and "retry_with" in error.details:
            common = args.model_dump(include={"id", "expected_revision", "lang", "remove_controls"},
                                     exclude_none=True, exclude_unset=True)
            error.details["retry_with"] = {**common, **error.details["retry_with"]}
        raise
    summary = source_summary(saved, changed_paths=paths)
    return {**summary, "bytes": sum(file["bytes"] for file in summary["changed_files"])}


def run_app_project_edit_source(services: Services, args: AppSourceEditToolArgs) -> dict:
    projects = services.app_projects
    projects.canvas.wait_for_revision(args.id, args.expected_revision)
    project = projects.edit_source(
        **args.model_dump(exclude={"actor", "target", "include_files"}),
        actor=(args.actor or CanvasActor()).model_dump(exclude_none=True),
        author=project_tool_author(args.actor),
        target=args.target.model_dump(exclude_none=True) if args.target else None,
        reject_unchanged=True,
    )
    if args.include_files:
        return project
    paths = [source_position(args.vsrc)[0]] if project["revision"] != args.expected_revision else []
    return source_summary(project, changed_paths=paths)


def run_app_project_edit_template_data(services: Services, args: AppTemplateDataArgs) -> dict:
    if args.remove_controls:
        raise AppError("invalid_remove_controls",
                       "Para quitar un control, edita el HTML con app_project_patch."
                       if args.lang == "es" else "To remove a control, edit its HTML with app_project_patch.")
    fields = args.model_dump(include={"name", "description"}, exclude_none=True)
    if args.start_settings is not None:
        from .app_start_settings import save_start
        if fields:
            raise AppError("invalid_input", "Send start_settings separately. / Envía start_settings por separado.", status=400)
        projects = services.app_projects
        projects.canvas.wait_for_revision(args.id, args.expected_revision)
        return save_start(projects, args.id, args.expected_revision, args.start_settings,
                          actor=(args.actor or CanvasActor()).model_dump(exclude_none=True),
                          author=project_tool_author(args.actor))
    if not fields or ("name" in fields and not fields["name"].strip()):
        raise AppError("invalid_input", "Supply a name or description. / Indica un nombre o una descripción.", status=400)
    projects = services.app_projects
    projects.canvas.wait_for_revision(args.id, args.expected_revision)
    return edit_project_template_data(
        projects, args.id, args.expected_revision, fields,
        actor=(args.actor or CanvasActor()).model_dump(exclude_none=True),
        author=project_tool_author(args.actor),
    )


def run_app_project_render(services: Services, args: AppProjectRenderToolArgs) -> dict:
    options = {key: True for key in ("isolated", "repeat", "dark") if getattr(args, key)}
    if args.path != "/":
        options["path"] = args.path
    render = services.app_project_render(args.id, args.revision, args.widths, **options)
    return render if args.detail else render_summary(render)


def app_project_fonts(services: Services, id: str, body: AppProjectFontsBody, *, actor=None, author=None) -> dict:
    from . import app_fonts

    if body.expected_revision is None:
        if body.families or body.files or body.heading or body.body:
            raise AppError("invalid_arguments", "Pass expected_revision to change the project. Indica expected_revision para cambiar el proyecto.")
        return app_fonts.status(services.app_projects.get(id))
    return app_fonts.include(services, id, body.expected_revision, [row.model_dump(exclude_none=True) for row in body.families],
                             localize=body.localize, font_files=[row.model_dump() for row in body.files], heading=body.heading, body=body.body,
                             lang=body.lang, actor=actor, author=author)


def run_app_project_fonts(services: Services, args: AppProjectFontsArgs) -> dict:
    return app_project_fonts(services, args.id, args, actor=(args.actor or CanvasActor()).model_dump(exclude_none=True),
                             author=project_tool_author(args.actor))


def run_app_copilot_space_get(services: Services, _args: Empty) -> dict:
    try:
        space = copilot_data_space_id(services.config.data_dir)
    except FileNotFoundError:
        space = ""
    if not space:
        raise AppError("unavailable", "The editor has no data space ID. El editor no tiene identificador de espacio de datos.")
    return {"data_space_id": space}


def run_app_project_canvas_operate(services: Services, args: CanvasOperationArgs) -> dict:
    from .canvas_intents import agent_verification, pieces_before

    before = pieces_before(services, args.id, args.targets)
    result = operate(services, args.id, args,
                     actor=(args.actor or CanvasActor()).model_dump(exclude_none=True),
                     author=project_tool_author(args.actor))
    return {**result, "verified": agent_verification(services, args.id, args.operations, result, before)}


def run_app_canvas_blocks(services: Services, args: CanvasBlocksArgs) -> dict:
    source = BlockSource(services.config.data_dir)
    if args.mine:
        rows = [{"block": "mine:" + row["id"], "name": row["name"], "from": row["project_name"]}
                for row in source.pieces.list() if args.q.lower() in row["name"].lower()]
        return {"blocks": rows[args.offset:args.offset + args.limit], "total": len(rows)}
    found = browse_blocks(source.catalog, args.q, args.group, args.limit, args.offset)
    return {"blocks": [{"block": row["id"], **{k: row[k] for k in ("name", "name_en", "group", "description")}} for row in found["blocks"]],
            "total": found["total"], "groups": found["groups"]}


def run_app_canvas_piece_save(services: Services, args: CanvasPieceArgs) -> dict:
    piece = copy_piece(services, args.id, args.targets, name=args.name, author=project_tool_author())
    return {"block": "mine:" + piece["id"], "name": piece["name"]}


def run_app_project_canvas_edit(services: Services, args: AppCanvasEditToolArgs) -> dict:
    projects = services.app_projects
    if args.operation == "apply":
        projects.canvas.wait_for_revision(args.id, args.expected_revision)
    return projects.canvas_edit(**args.model_dump(exclude={"actor"}),
                                actor=(args.actor or CanvasActor()).model_dump(exclude_none=True),
                                author=project_tool_author(args.actor))


def run_app_project_canvas_view(services: Services, args: CanvasViewArgs) -> dict:
    if args.scope == "start":
        from .app_start_settings import live_start
        return live_start(services.app_projects, args.id)
    return services.app_projects.canvas.call(
        args.id, "app_read", {"scope": args.scope, "max_chars": args.max_chars}, args.actor.model_dump(exclude_none=True))


def run_app_project_canvas_act(services: Services, args: CanvasActArgs) -> dict:
    presence = None
    if args.action in {"click", "fill", "select"}:
        presence = {"box": None, **(args.target.model_dump(exclude_none=True) if args.target else {})}
        for key in ("ref", "text", "label"):
            if key in args.args:
                presence[key] = args.args[key]
    return services.app_projects.canvas.call(args.id, "app_" + args.action, args.args,
                                             args.actor.model_dump(exclude_none=True), target=presence)


TOOLS: list[Tool] = [
    Tool("design_search",
        "Search the design library: rules, skills, styles, motion recipes with citations. Busca criterio de diseño.\n"
        "Keywords (bm25) fused with multilingual meaning (a Spanish question finds English criterion) over the ingested\n"
        "design-skill repos; every hit carries a `[vitruvius: source/path § heading]` cite and how it matched.\n"
        "Sinónimos: buscar, criterio, reglas de diseño, motion, tipografía, contraste, biblioteca.",
        SearchArgs, ann(True), run_design_search),
    Tool("design_brief",
        "Design brief for a page/app: style, palette, fonts, rules, motion, anti-patterns. Brief de diseño.\n"
        "Domain copy, library references and the mandatory three-direction Alternatives study to complete before building.\n"
        "Sinónimos: brief, dirección de arte, vibe, paleta, tipografía, para una landing, para una app.",
        BriefArgs, ann(True), run_design_brief),
    Tool("design_rules",
        "List design rules by area (typography, color, layout, motion, a11y, forms). Reglas de diseño.\n"
        "Filter by area/severity/source; rules with a check_id are enforced deterministically by design_lint.\n"
        "Sinónimos: reglas, buenas prácticas, do and don't, checklist.",
        RulesArgs, ann(True), run_design_rules),
    Tool("styles_search",
        "Find UI styles (glass, brutalist, swiss, aurora...) with tokens and when to use them. Estilos de UI.\n"
        "Catalog lookup over the ingested style library (colors, typography, effects, best_for, avoid).\n"
        "Sinónimos: estilo visual, brutalist, glassmorphism, swiss, aurora, retro-futurista.",
        StylesSearchArgs, ann(True), run_styles_search),
    Tool("palettes_search",
        "Find catalogued colour palettes by name or product type. Buscar paletas de color.\n"
        "Reads the palettes table (role/hex pairs) ingested from the catalog source.\n"
        "Sinónimos: paleta, colores, esquema de color.",
        PalettesSearchArgs, ann(True), run_palettes_search),
    Tool("fonts_search",
        "Find catalogued font pairings by mood or query. Buscar combinaciones de tipografías.\n"
        "Reads the font_pairings table (heading/body/mono, mood, Google Fonts URL).\n"
        "Sinónimos: tipografía, fuente, pareja de fuentes, mood tipográfico.",
        FontsSearchArgs, ann(True), run_fonts_search),
    Tool("render_preview",
        "Capture each requested width in Chromium and run lint. Captura cada anchura y revisa el diseño.\n"
        "Use url for a public or loopback preview, or path for HTML with relative assets. Returns the render ID, "
        "capture paths, dimensions, lint and metrics. Full-page screenshots report truncated, page_height and captured_height. Image bytes are optional.\n"
        "Sinónimos: renderizar, capturar, screenshot, previsualizar.",
        RenderArgs, ann(False, False, False), run_render_preview),
    Tool("design_lint",
        "Deterministic design checks on HTML/URL (fonts, contrast, motion, a11y, generic-AI patterns). Lint de diseño.\n"
        "Every rule is a row of data with a stable id (design_rules_list): core, slop, quality, craft and, with tokens_id, ds/* against a design system. Each finding has area, severity, tier (floor/reflex/finish), evidence and a concrete fix.\n"
        "Sinónimos: lint, revisar diseño, patrones genéricos de IA, contraste, accesibilidad.",
        LintArgs, ann(True), run_design_lint),
    Tool("design_critique",
        "Critique a rendered page: score 0-10, findings with fixes, using lint + local vision model. Crítica de diseño.\n"
        "Merges deterministic lint with an optional vision-model rubric (hierarchy, typography, colour, motion, a11y, copy). Tiers: Floor errors always block, Reflex warnings block unless waived on the record (waivers=[{rule, reason}], reason 24+ characters, never repeated), Finish advisories never block. gate.state is pass or fix. clean_review=true adds a fresh-context verdict: recapture, rebuild, fix or ship.\n"
        "If model work does not finish before timeout_s, the report returns deterministic findings and names what is missing. Para una crítica determinista, usa use_vision=false y clean_review=false.\n"
        "Sinónimos: criticar, evaluar diseño, puntuación, feedback visual.",
        CritiqueArgs, ann(False, False, False), run_design_critique),
    Tool("page_assay",
        "Check observable page behavior in a real browser. Comprobar controles de una página.\n"
        "Uses Vitruvius's incorporated page checker: measures controls, derives a test plan, drives it and reports contradictions\n"
        "Explicit criteria verify requested effects; generic coverage cannot infer every intended effect. Takes ~15-60 s.\n"
        "Sinónimos: probar la página, comprobar botones, test funcional, assay, ¿funciona?, smoke test de UI.",
        AssayArgs, ann(True, False, False), run_page_assay),
    Tool("render_compare",
        "Pixel-diff two renders at a given width: percent changed + a diff image. Comparar dos renders.\n"
        "Sinónimos: comparar, diff visual, antes y después.",
        CompareArgs, ann(True), run_render_compare),
    Tool("tokens_generate",
        "Generate a design system: OKLCH palettes, type scale, spacing, motion tokens. Genera design system.\n"
        "Pure-Python OKLCH ramps (50-950), fluid type scale, spacing/radius/shadow/motion tokens, four export formats.\n"
        "preset='flexoki' (or another design_preset_list name) builds the system from that preset with its exact palette and contrast report.\n"
        "Sinónimos: sistema de diseño, tokens, paleta OKLCH, tailwind theme, flexoki.",
        TokensGenerateArgs, ann(False, False, False), run_tokens_generate),
    Tool("tokens_get",
        "Get a generated design system in json, css, tailwind or w3c format. Obtener design system.\n"
        "The json format also carries `roles`: colours per mode, font families and radii (other apps read these). "
        "Sinónimos: exportar tokens, css variables, tailwind theme, w3c tokens.",
        TokensGetArgs, ann(True), run_tokens_get),
    Tool("tokens_list",
        "List generated design systems. Listar design systems.\n"
        "Each carries its `roles` (colours, fonts, radii); compact=true returns only that. Sinónimos: listar tokens, sistemas guardados.",
        TokensListArgs, ann(True), run_tokens_list),
    Tool("tokens_preview",
        "Render the design system's live playground and lint it. Previsualizar design system.\n"
        "Sinónimos: preview, playground, ver el sistema de diseño.",
        TokensPreviewArgs, ann(False, False, False), run_tokens_preview),
    Tool("tokens_delete",
        "Delete a generated design system (only when the user asks). Eliminar design system.\n"
        "Sinónimos: borrar tokens, eliminar sistema de diseño.",
        TokensDeleteArgs, ann(False, True, True), run_tokens_delete),
    Tool("app_transfer_assistant_assets", "Read transfer assistant assets with streamed voice. Leer recursos del asistente con voz por bloques.",
        Empty, ann(True), lambda services, args: assistant_assets(), capped=False),
    Tool("app_templates", "List original full application starters. Plantillas de aplicaciones completas.",
        Empty, ann(True), lambda services, args: {"templates": app_templates()}),
    Tool("app_cover_preview", "Preview a reproducible illustrated cover. Previsualizar una portada ilustrada.\n"
        "Choose cover.scene (coast or peaks), cover.seed (1–9999) and lang. Optional name and description. "
        "Pass create to app_project_create to keep it. No project is saved. No guarda el proyecto.",
        CoverDraft, ann(True), lambda services, args: preview_cover(args), capped=False),
    Tool("app_project_create", "Create an editable application project. Crear aplicación.\n"
        "Use template='static-page' for a standalone page without a records interface. Supply files to save authored source in one call.\n"
        "For an illustrated static-page use cover from app_cover_preview. Portada ilustrada con cover.\n"
        "Para una página suelta usa static-page. Si ya tienes el código fuente, pásalo en files al crear el proyecto.\n"
        "For a new custom design, pass the decided art-direction study from the brief.\n"
        "include_files=true sends editable sources. include_all_files=true sends the complete package. "
        "omitted_files lists paths, byte sizes and SHA-256 hashes of sources left out. Usa include_all_files=true para el paquete completo.",
        AppCreateToolArgs, ann(False, False, True), run_app_project_create_tool, capped=False),
    Tool("app_project_list", "List active or archived projects and their revisions. Listar aplicaciones activas o archivadas.",
        AppProjectListArgs, ann(True), lambda services, args: {"projects": services.app_projects.list(args.archived)}, capped=False),
    Tool("app_project_get", "Read an application revision and file manifest. Leer revisión y lista de archivos.\n"
        "For a local edit, request only the current preview source via file_paths (e.g. ['pages/index.html']). "
        "Pide solo el archivo actual con file_paths. include_files=true sends editable sources. "
        "include_all_files=true sends the complete package if file_paths is absent. "
        "omitted_files lists paths, byte sizes and SHA-256 hashes of sources left out. "
        "preview_open reports whether the project has a live Canvas tab. Indica si el Lienzo está abierto.",
        AppProjectGetArgs, ann(True), run_app_project_get, capped=False),
    Tool("family_memory_search", "Find saved items in central memory with openable addresses. Buscar en la memoria central.",
        FamilyMemorySearchArgs, ann(True), run_family_memory_search),
    Tool("app_project_workspace", "Read the shared workspace link or create and link it with link=true. Consultar o crear proyecto compartido.",
        AppProjectLinkWorkspaceArgs, ann(False, False, True, True), run_app_project_workspace),
    Tool("app_project_publish", "Publish a saved project card to central memory. Publicar ficha del proyecto.",
        AppProjectPublishArgs, ann(idempotent=True, open_world=True), run_app_project_publish),
    Tool("app_project_variant", "Create an independent application from a saved source revision. Crear variante.",
        AppProjectVariantArgs, ann(), run_app_project_variant, capped=False),
    Tool("app_project_compare", "Compare saved application revisions and read a file diff. Comparar versiones guardadas.",
        AppProjectCompareArgs, ann(True), run_app_project_compare, capped=False),
    Tool("app_project_refresh_voice_assistant",
         "Update embedded voice assistant assets with undo. Actualizar el asistente de voz incrustado con deshacer.",
         AppVoiceAssistantRefreshArgs, ann(False, False, True),
         lambda s, a: s.app_projects.refresh_voice_assistant(a.id, a.expected_revision,
                                                             author=project_tool_author(),
                                                             remove_controls=[row.model_dump() for row in a.remove_controls or ()])),
    Tool("app_project_update", "Save selected source files as a retained project revision. Editar archivos de aplicación.\n"
        + REMOVE_CONTROLS_GUIDANCE, AppUpdateToolArgs, ann(False, False, True), run_app_project_update, capped=False),
    Tool("app_project_patch", "Patch project text using literal replacements. Edita texto por coincidencias literales.\n"
        "For one change, send file, old and new as top-level strings; use replacements only for multiple changes. "
        "Do not combine the forms.\n"
        "Apply ordered replacements to existing CSS, JS, HTML, JSON or Markdown in one undoable revision. "
        "Pass the current revision. When old repeats, set occurrence (counting from 1 in the staged file). "
        "If rejected as ambiguous, use matches to choose an occurrence. Resend retry_with for a single change "
        "or use retry_with to replace that entry in a batch. "
        "Keep the rest of the batch in order. The receipt lists changed paths and UTF-8 byte sizes without full source.\n"
        "Para un cambio, usa file, old y new como cadenas de primer nivel. Reserva replacements para varios cambios. "
        "No mezcles las dos formas. Si old se repite, indica occurrence (desde 1 en el fichero tras los reemplazos anteriores). "
        "Si se rechaza por ambigüedad, elige una aparición con matches y reenvía retry_with para un cambio, "
        "o sustituye esa entrada del lote por retry_with "
        "con el número elegido. Conserva el resto del lote en orden.\n"
        + REMOVE_CONTROLS_GUIDANCE, AppProjectPatchArgs, ann(False, False, True), run_app_project_patch, capped=False),
    Tool("app_project_add_voice_assistant", "Add voice input to a form, with spoken replies, trace and undo. Añadir asistente de voz a un formulario.",
        AppVoiceAssistantArgs, ann(False, False, True),
        lambda services, args: services.app_projects.add_voice_assistant(
            args.id, args.expected_revision, args.page, args.form_selector, args.field_schema, args.allow_submit,
            author=project_tool_author(),
            remove_controls=[row.model_dump() for row in args.remove_controls or ()],
        ), capped=False),
    Tool("app_project_edit_source", "Edit literal HTML by source position with undo. Editar un elemento por su posición.\n"
        "Use the current file's vsrc, tag and expected_revision for text, attribute or class edits. "
        "Usa app_project_patch para insertar o eliminar etiquetas. Returns changed file metadata.\n"
        + REMOVE_CONTROLS_GUIDANCE, AppSourceEditToolArgs, ann(False, False, True), run_app_project_edit_source, capped=False),
    Tool("app_project_edit_template_data", "Edit project template text or starting state with undo. Editar textos o inicio con deshacer.\n"
        "To make a Pulso pattern or Estancia room the default for reloads and exports, send start_settings from "
        "app_project_canvas_view scope=start with its revision as expected_revision. Send {} to restore the example.\n"
        "Platea accepts prices (three whole euro amounts from 0 to 9999) and performances (1–8 entries with "
        "a unique label up to 48 characters and taken, a space-separated list of occupied seats A1 to H10).\n"
        "Pass name and/or description to change {{name}} and {{description}} as literal project data.\n"
        "Usa name o description y la revisión vigente; conserva el marcado de la plantilla.",
        AppTemplateDataArgs, ann(False, False, True), run_app_project_edit_template_data, capped=False),
    Tool("app_project_canvas_operate", "Edit selected elements or stable selectors. Cambia las piezas del lienzo con deshacer.\n"
         "Omit targets for the current selection (during a Conversation turn, what was selected when it was sent). Each operation uses the preceding result in one undoable change. "
         "Responsive: {op:'responsive',value:'fit',max_width:480}. Use fit, wrap (text), grow (height), "
         "stack or flow (wrapping row), up to 480, 768 or 1024 px. enabled:false removes that preset. "
         "Set expected_revision from app_project_render and render again with isolated:true to check. "
         "For one img use {op:'image',image:{alt:'Coast',fit:'cover',x:75,y:50,ratio:'4/3'}}. "
         "Pass image.data_url plus alt to embed a PNG, JPEG or WebP. For a new image first insert component:'image'. "
         "Flat fills only: {op:'texture',value:'blueprint',variant:'light',params:{opacity:12}}. "
         "Choose blueprint, waves, contour, graphite or none. Ink dark (default) or light, opacity 1-25. "
         "Check selection.texture.active and text contrast. Avoid existing background images and gradients. "
         "Shapes: square, rounded, pill, circle (op:shape, value). "
         "Materials: glass, matte, metal, paper, neon, soft, outline, aurora (animated background). "
         "Use value:'none' to remove the preset. Glass takes variant: frosted, clear, lens, glare or tinted, and "
         "params: blur 0-40, opacity 0-95, refraction 0-100, glare 0-100, angle, tint (colour); a string like '+8' "
         "moves the current value. Glass keeps the piece's own colour and 'none' restores it exactly. "
         "{op:'light',value:'pointer'|'none'} toggles a highlight that follows the pointer. "
         "Motion, one effect per family: {op:'motion',value:'rise'}. Entrances fade, rise, from-left, from-right, zoom, focus, wipe "
         "(value:'cascade' on a container makes its children enter in turn). Hover lift, tilt, shine, press, underline. Loops float, "
         "pulse, marquee, drift (moving gradient). Scroll parallax, grow, progress (bar). params: duration, delay, stagger in ms, "
         "intensity 0-100, or '+35%' to adjust what is there without value. value:'none' removes all, or one family with "
         "variant:'enter'|'hover'|'loop'|'scroll'. It respects reduced motion: do not write animation CSS for these. "
         "Example: operations=[{op:'material',value:'glass'},{op:'resize',width:'flexible'}]. "
         "Insert or relocate with to and placement=inside, before or after. "
         "Whole sections: find one with app_canvas_blocks, then {op:'insert',block:'<id>',placement:'section'} adds it "
         "after the selected section (or last) in the project's colours; colors:'original' keeps its own. Anchor to an edge or another element. "
         "Use {op:'scroll'} for internal scrolling, {op:'position',value:'sticky',edge:'top'} to pin while scrolling, "
         "or value:'fixed' to pin to the viewport. Use style for custom radii, colour and typography. "
         "Full width in a grid: [{op:'resize',width:'fill'},{op:'style',styles:{'grid-column':'1 / -1'}}]. "
         "Prefer this tool over HTML patches for any layout or appearance change on the canvas. "
         "The result's `verified` is measured in the open preview: if it says nothing changed on screen, report that "
         "reason instead of saying it is done. Usa esta herramienta y no parches de HTML; lee `verified` antes de "
         "decir «hecho».",
         CanvasOperationArgs, ann(False, False, False), run_app_project_canvas_operate),
    Tool("app_canvas_blocks", "Find ready-made blocks for the canvas. Bloques para insertar: precios, pie, formularios, tablas, tarjetas…\n"
         "Search the library, or the person's own pieces with mine:true. Pass a result's block to app_project_canvas_operate as "
         "{op:'insert',block:'…',placement:'section'}. Colours, fonts and width follow the project.",
         CanvasBlocksArgs, ann(True), run_app_canvas_blocks),
    Tool("app_canvas_piece_save", "Save selected canvas pieces for reuse in any application. Guardar la selección en Mis piezas.",
         CanvasPieceArgs, ann(draft_safe=True), run_app_canvas_piece_save),
    Tool("app_project_canvas_edit", "Edit preview size, spacing or text with undo. Editar tamaño, espaciado o texto.",
        AppCanvasEditToolArgs, ann(False, False, True), run_app_project_canvas_edit),
    Tool("app_project_source_count", "Count elements at a source position in a running preview page. Contar elementos que comparten origen.",
        AppSourceCountArgs, ann(True), lambda services, args: services.app_projects.source_count(**args.model_dump())),
    Tool("app_project_archive", "Archive or restore a project with its history. Archivar o restaurar una aplicación.",
        AppArchiveArgs, ann(False, False, True), lambda services, args: services.app_projects.archive(**args.model_dump())),
    Tool("app_project_delete", "Permanently delete an archived project. Borrar definitivamente un proyecto archivado.\n"
        "Read app_project_list with archived=true first. Use its revision and updated_ts and confirm=true. "
        "Returns the project path, deleted file count and bytes, and remaining_path if cleanup was incomplete. No undo.",
        AppDeleteArgs, ann(False, True, False), lambda services, args: services.app_projects.delete(**args.model_dump())),
    Tool("app_project_change_undo", "Undo one recorded project edit. Deshacer un cambio del historial.",
        AppChangeUndoArgs, ann(False, False, True),
        lambda services, args: services.app_projects.undo_change(**args.model_dump(), author=project_tool_author()),
        capped=False),
    Tool("app_project_undo", "Undo a source edit or untouched creation. Deshacer una edición o un alta sin cambios.",
        AppUndoArgs, ann(False, False, True), lambda services, args: services.app_projects.undo(**args.model_dump(), author=project_tool_author()),
        capped=False),
    Tool("app_project_preview", "Start or stop the local preview. Start returns its stable open_path. Previsualizar aplicación.",
        AppPreviewArgs, ann(False, False, True), lambda services, args: services.app_projects.stop(args.id) if args.operation == "stop" else services.app_projects.preview(args.id, args.revision)),
    Tool("app_project_selection",
        "Read the elements the person selected on the application preview. Leer la selección de la vista previa.\n"
        "Each item has its source position (file, line), generated-by marker, text, HTML, box, styles, revision and a clip of the element: it is what \"this\" means. "
        "For a style brush, merge desired style_groups (colors, edges, type, padding) from a source item into "
        "{op:'style',styles:...} for app_project_canvas_operate on other targets with expected_revision. "
        "Read each target's style_locks first. Omit those groups, skip targets with all or unknown. "
        "These are measured values. Type and padding can freeze responsive sizes. "
        "`expired` lists chosen elements the served revision no longer has: do not act on them. "
        "Sinónimos: elemento seleccionado, esto, lienzo.",
        AppSelectionArgs, ann(True), lambda services, args: read_selection(services, args.id, args.revision, args.clips), capped=False),
    Tool("app_copilot_space_get", "Read the connected editor's data space ID. Leer el identificador del espacio de datos conectado.",
        Empty, ann(True), run_app_copilot_space_get),
    Tool("app_project_canvas_view",
        "Read live preview controls. Leer los controles de la vista previa.\n"
        "Use scope=start on Pulso or Estancia to compare live start_settings with saved_settings before "
        "app_project_edit_template_data. Lee el patrón o la distribución actual antes de fijar el inicio.\n"
        "For Platea, scope=start reads saved prices and performances in start_settings even without an open preview. "
        "Lee la programación guardada sin las selecciones de los visitantes.\n"
        "Other calls require preview_open=true in app_project_get. For saved HTML, use app_project_get "
        "with file_paths. Lee los controles si el Lienzo está abierto. Para el HTML, usa app_project_get con file_paths.",
        CanvasViewArgs, ann(True), run_app_project_canvas_view),
    Tool("app_project_canvas_act", "Act on the open preview with a named cursor. Actuar en el lienzo abierto.",
        CanvasActArgs, ann(False, True, False), run_app_project_canvas_act),
    Tool("app_project_comments",
        "List the comments the person pinned on the application preview. Listar comentarios de la vista previa.\n"
        "Default status \"open\" is what waits for you (pending and seen). Each comment has its note, the element it is pinned to (source position, "
        "selector, box), the original revision and `anchor.state` (\"lost\" when the current preview cannot find the element, \"unchecked\" before it reports). `stale` marks a confirmed lost anchor. "
        "Sinónimos: comentarios anclados, pendientes del lienzo, notas.",
        AppCommentListArgs, ann(True), lambda services, args: list_comments(services, args.id, args.status), capped=False),
    Tool("app_project_comment_ack",
        "Mark pending comments as seen by you. Reconocer comentarios de la vista previa.\n"
        "Acknowledge before replying or dismissing. Resolving a pending comment already acknowledges it. A batch is all or nothing. Undo with app_project_comment_undo.",
        AppCommentAckArgs, ann(False, False, True), lambda services, args: acknowledge_comments(services, args.id, args.comment_ids), capped=False),
    Tool("app_project_comment_resolve",
        "Resolve a comment with a summary of what you changed. Resolver comentario de la vista previa.\n"
        "Accepts pending or seen comments. A pending comment is acknowledged in the same operation. The summary is shown next to the pin and the comment records the revision with the fix. Undo with app_project_comment_undo.",
        AppCommentResolveArgs, ann(False, False, True), lambda services, args: resolve_comment(services, args.id, args.comment_id, args.summary, args.revision), capped=False),
    Tool("app_project_comment_reply",
        "Answer a comment with a question instead of a change. Contestar comentario de la vista previa.\n"
        "Needs the comment seen. The person replies and it becomes pending again. Undo with app_project_comment_undo.",
        AppCommentTextArgs, ann(False, False, True), lambda services, args: reply_to_comment(services, args.id, args.comment_id, args.text), capped=False),
    Tool("app_project_comment_dismiss",
        "Dismiss a comment that needs no change, with the reason. Descartar comentario de la vista previa.\n"
        "Needs the comment seen. Nothing is deleted: it stays listed as dismissed and can be reopened. Undo with app_project_comment_undo.",
        AppCommentDismissArgs, ann(False, False, True), lambda services, args: dismiss_comment(services, args.id, args.comment_id, args.reason), capped=False),
    Tool("app_project_comment_undo",
        "Undo the last step of a comment. Deshacer el último paso de un comentario de la vista previa.",
        AppCommentUndoArgs, ann(False, False, False), lambda services, args: undo_comment(services, args.id, args.comment_id), capped=False),
    Tool("app_project_export", "Export a verified, reproducible standalone ZIP, optionally with SQLite data. Exportar aplicación autónoma.\n"
        "Check includes_data and verified. For the same project and revision, compare_sha256 checks the exact ZIP bytes. "
        "A changed data snapshot can change the ZIP without changing source_sha256.",
        AppExportArgs, ann(False, False, True), lambda services, args: services.app_projects.export(**args.model_dump())),
    Tool("app_project_critique_loop", "Read the application critique rounds, best revision and reasons. Consultar el bucle de crítica.",
        AppCritiqueLoopArgs, ann(True), lambda services, args: services.app_projects.critique_loop(args.id, args.lang), capped=False),
    Tool("app_project_critique_round", "Assess an application revision. Evaluar una revisión de la aplicación.\n"
        "Capture the current revision at 390, 834 and 1440 px for deterministic critique.\n"
        "Retain the best revision and restore it after a lower score, with reasons and undo.",
        AppCritiqueRoundArgs, ann(False, False, False), lambda services, args: services.app_project_critique_round(**args.model_dump()),
        timeout_s=120, capped=False),
    Tool("app_project_critique_round_undo", "Undo the latest critique round and its source selection. Deshacer una ronda de crítica.",
        AppCritiqueUndoArgs, ann(False, False, False), lambda services, args: services.app_projects.undo_critique_round(**args.model_dump()),
        capped=False),
    Tool("app_project_render", "Capture an application preview for critique. Capturar la vista previa de una aplicación.\n"
        "Set path for another page and dark=true for the dark scheme. Returns screenshots, lint and layout issues by width. Use isolated=true for 320, 390, 768 and 1440 px by default. "
        "Use repeat=true to compare two isolated loads in fresh browser contexts. Check repeatability.checks by width "
        "for identical pixels, changes below threshold, changed regions or incomplete captures. "
        "Pass an issue target to app_project_canvas_operate with expected_revision, then remeasure. "
        "For isolated layout[].headings[], line_px and ratio_pct measure the shortest vs longest lines. "
        "When balance is present, preview its line_px and ratio_pct, then apply balance.styles as a style "
        "operation to that heading target to improve wrapping without shrinking type. "
        "Full-page screenshots report truncated, page_height and captured_height. Pass detail=true for full metrics and probe.",
        AppProjectRenderToolArgs, ann(False, False, True), run_app_project_render, capped=False),
    Tool("app_project_fonts", "Put typefaces inside an application project. Incluir tipografías en la aplicación.\n"
        "Without expected_revision it lists the faces the project carries and the ones it loads from a font service. "
        "With it, families (open catalogue, kept locally after the first time), files from this computer and every family found in a "
        "service link are written as @font-face data in assets/project-fonts.css with their licences, and the links are removed, so the ZIP "
        "needs no network. heading and body point the project's own font variables at a family. Returns an undo action.",
        AppProjectFontsArgs, ann(False, False, False), run_app_project_fonts, timeout_s=120, capped=False),
    Tool("app_project_call", "Read project records or run a typed action. Leer registros o ejecutar una acción tipada.",
        AppCallArgs, ann(False, True, False), lambda services, args: services.app_project_call(**args.model_dump())),
    Tool("reference_collections", "List imported local reference collections and their counts. Colecciones de referencias.",
        Empty, ann(True), lambda services, args: {"collections": services.reference_collections()}),
    Tool("reference_import_collection", "Import a local snapshot collection into the gallery. Importar colección local.\nRetains provenance and reuses identical versions; no source HTML is executed.",
        CollectionImportArgs, ann(False, False, True), lambda services, args: services.reference_import_collection(args.path), capped=False),
    Tool("design_patterns", "List HTML patterns and suggest controls for a form. Patrones y controles de formulario.",
        DesignPatternsArgs, ann(True), lambda services, args: services.design_pattern_list(args.html)),
    Tool("design_pattern", "Generate editable standalone HTML from an original pattern. Generar patrón propio.\nLiteral text and accent colour; use render_preview, page_assay and design_critique to check the source.",
        DesignPatternArgs, ann(True), lambda services, args: services.design_pattern(**args.model_dump()), capped=False),
    Tool("reference_add",
        "Capture a website into the reference gallery: screenshots, video, fonts, palette. Guardar referencia.\n"
        "Desktop+mobile capture, optional 6s scroll video, Pillow palette, detected libs/motion, optional vision vibe tagging.\n"
        "Sinónimos: guardar web, referencia visual, galería, inspiración.",
        ReferenceAddArgs, ann(False, False, False), run_reference_add),
    Tool("reference_search",
        "Search the reference gallery by text, tags, vibe or library. Buscar referencias.\n"
        "Sinónimos: buscar referencias, galería, por tag, por vibe, por librería.",
        ReferenceSearchArgs, ann(True), run_reference_search, capped=False),
    Tool("reference_get",
        "Get one reference's full detail (files, palette, fonts, motion, analysis). Ver referencia.\n"
        "Sinónimos: detalle de referencia, ver captura.",
        ReferenceIdArgs, ann(True), run_reference_get),
    Tool("reference_delete",
        "Delete a reference from the gallery (only when the user asks). Eliminar referencia.\n"
        "Sinónimos: borrar referencia, quitar de la galería.",
        ReferenceIdArgs, ann(False, True, True), run_reference_delete),
    Tool("design_galleries",
        "Find design galleries as references (footers, CTAs, heroes, scroll, glass...). Galerías de referencia.\n"
        "Covers scroll templates, scroll shaders, footers, CTAs, product styles, heroes, 3D icons and glass UI. "
        "Search by word (English or Spanish) or area (layout, motion, color, typography, components, effects, imagery, iconography, content). "
        "Each gallery gives its URL, what it provides, when to use it, its licence note and its captured sample pages (screenshots, palette and "
        "fragments: headings, CTA texts, footer links, glass/scroll/sticky signals) with a `[vitruvius: gallery/<id>]` cite.\n"
        "Sinónimos: referencias de footers, ejemplos de CTA, pies de página, llamadas a la acción, botones, heros, portadas, iconos 3D, "
        "glassmorphism, cristal, shaders, animación con scroll, estilos de producto, inspiración.",
        GalleriesArgs, ann(True), lambda services, args: {"galleries": services.galleries(query=args.query, area=args.area, limit=args.limit)}, capped=False),
    Tool("design_gallery_ingest",
        "Capture each design gallery's sample page into the reference gallery. Capturar muestras de galerías.\n"
        "Opens the sample page in Chromium (desktop and mobile), keeps screenshots, palette and fonts, and stores fragments (headings, hero text, "
        "CTA texts, nav and footer links, an excerpt of the footer HTML, glass/scroll/sticky/WebGL signals). Capturing again replaces that "
        "gallery's previous sample. About 10-30 s per gallery.\n"
        "Sinónimos: ingerir galerías, capturar referencias, actualizar muestras.",
        GalleriesIngestArgs, ann(False, False, True), lambda services, args: services.galleries_ingest(args.ids, video=args.video), capped=False, timeout_s=900),
    Tool("sources_list",
        "List every ingested design-criterion source and its status. Listar fuentes.\n"
        "Sinónimos: fuentes, repos ingeridos, estado de ingesta.",
        Empty, ann(True), run_sources_list),
    Tool("source_add",
        "Add a new source to ingest: a git repo, a local folder or a single page URL. Añadir fuente.\n"
        "Only when the user asks to add a new source; call source_ingest afterwards to actually ingest it.\n"
        "Sinónimos: añadir repositorio, nueva fuente, importar skill.",
        SourceAddArgs, ann(False, False, True), run_source_add),
    Tool("source_ingest",
        "Ingest (or re-ingest) one source or every source; runs in the background. Ingerir fuente.\n"
        "embeddings=true (re)builds the multilingual vectors (CPU, about a minute for the whole library).\n"
        "Sinónimos: ingerir, actualizar fuente, reindexar, clonar de nuevo.",
        SourceIngestArgs, ann(False, False, True), run_source_ingest),
    Tool("source_status",
        "Status of one source's ingest (idle, cloning, ingesting, ready, error). Estado de una fuente.\n"
        "Sinónimos: estado de ingesta, progreso, error de clonado.",
        SourceStatusArgs, ann(True), run_source_status),
    Tool("vitruvius_status",
        "Health: browser, ffmpeg, git, library counts, model resolution for vision/chat/embeddings. Estado del sistema.\n"
        "Sinónimos: estado, salud, ¿funciona el navegador?, modelos disponibles.",
        Empty, ann(True), run_vitruvius_status),
]

class MotionSaveArgs(BaseModel):
    composition: Composition
    id: Optional[str] = Field(None, pattern=r"^[0-9a-f]{32}$")
    expected_revision: Optional[int] = Field(None, ge=1)


class MotionGetArgs(BaseModel):
    id: str = Field(..., pattern=r"^[0-9a-f]{32}$")
    revision: Optional[int] = Field(None, ge=1)
    format: str = Field("json", pattern="^(json|html)$")
    at: float = Field(0, ge=0, le=60, allow_inf_nan=False)


class MotionRenderArgs(BaseModel):
    id: str = Field(..., pattern=r"^[0-9a-f]{32}$")
    revision: Optional[int] = Field(None, ge=1)
    at: float = Field(1, ge=0, le=60, allow_inf_nan=False)
    video: bool = False
    audio: Optional[bool] = Field(None, description="Sound in the MP4 (mixed to -14 LUFS). Default: whatever the composition's sound.enabled says.")


def run_motion_save(services: Services, args: MotionSaveArgs):
    return MotionStore(services.config.data_dir).save(args.composition, args.id, args.expected_revision)


def run_motion_get(services: Services, args: MotionGetArgs):
    row = MotionStore(services.config.data_dir).get(args.id, args.revision)
    if args.format == "html":
        row["html"] = motion_page(Composition.model_validate(row["composition"]), at=args.at)
    return row


def run_motion_render(services: Services, args: MotionRenderArgs):
    import uuid
    row = MotionStore(services.config.data_dir).get(args.id, args.revision)
    composition = Composition.model_validate(row["composition"])
    if not args.video:
        return services.render(html=motion_page(composition, at=args.at), title=composition.title, lint=False)
    export_id = uuid.uuid4().hex
    output = services.config.renders_dir / export_id
    payload: dict = {"composition": composition.model_dump(), "out_dir": str(output)}
    sound = None
    if args.audio if args.audio is not None else composition.sound.enabled:
        from . import sound as sound_mod
        try:
            sound = sound_mod.mix(composition, services.config.data_dir, output / "soundtrack.wav")
        except sound_mod.SoundUnavailable as error:
            return {"error": "sound engine unavailable", "hint": str(error), "composition_id": row["id"], "revision": row["revision"]}
        if sound.get("file"):
            payload["audio"] = sound["file"]
    result = services.browser._submit("motion", payload)
    out = {"export_id": export_id, "composition_id": row["id"], "revision": row["revision"], **result,
           "download": f"/api/renders/{export_id}/files/motion.mp4" if "error" not in result else None}
    if sound is not None:
        out["sound"] = {k: sound.get(k) for k in ("preset", "events", "skipped", "loudness", "max_error_ms", "silent", "reason") if k in sound}
        out["soundtrack"] = f"/api/renders/{export_id}/files/soundtrack.wav" if sound.get("file") else None
    return out


class MotionSoundArgs(BaseModel):
    id: Optional[str] = Field(None, pattern=r"^[0-9a-f]{32}$", description="A saved composition (with revision) ...")
    revision: Optional[int] = Field(None, ge=1)
    composition: Optional[Composition] = Field(None, description="... or the composition itself, not saved.")
    preset: Optional[str] = Field(None, pattern="^(calm|crisp|minimal|launch)$", description="Override the composition's sound preset.")


def _sound_composition(services: Services, args: MotionSoundArgs) -> tuple[Composition, Optional[dict]]:
    if args.composition is not None:
        composition, row = args.composition, None
    elif args.id:
        row = MotionStore(services.config.data_dir).get(args.id, args.revision)
        composition = Composition.model_validate(row["composition"])
    else:
        raise ValueError("Give id (a saved composition) or composition")
    if args.preset:
        composition = composition.model_copy(update={"sound": composition.sound.model_copy(update={"preset": args.preset})})
    return composition, row


def run_motion_sound_plan(services: Services, args: MotionSoundArgs):
    """What would be sounded, with no rendering: the engine status, the roles of the preset and the cues in time order."""
    from . import sound as sound_mod
    composition, row = _sound_composition(services, args)
    state = sound_mod.status()
    out = {"engine": state, "preset": composition.sound.preset, "enabled": composition.sound.enabled, "auto": composition.sound.auto,
           "duration_s": round(sum(s.duration for s in composition.scenes), 3), "events": sound_mod.plan(composition)}
    if row:
        out.update(id=row["id"], revision=row["revision"])
    if state["available"]:
        out["roles"] = sound_mod.roles(composition.sound.preset)
    return out


def run_motion_sound_render(services: Services, args: MotionSoundArgs):
    """Render the mix to a WAV at -14 LUFS and measure where each sound landed (no video, no browser)."""
    import uuid
    from . import sound as sound_mod
    composition, row = _sound_composition(services, args)
    export_id = uuid.uuid4().hex
    try:
        result = sound_mod.mix(composition, services.config.data_dir, services.config.renders_dir / export_id / "soundtrack.wav")
    except sound_mod.SoundUnavailable as error:
        return {"available": False, "error": "sound engine unavailable", "hint": str(error)}
    result["export_id"] = export_id
    result["download"] = f"/api/renders/{export_id}/files/soundtrack.wav" if result.get("file") else None
    if row:
        result.update(composition_id=row["id"], revision=row["revision"])
    return result


TOOLS.extend([
    Tool("motion_templates", "Editable motion templates. Plantillas de movimiento.\nKeywords: launch, portrait caption, comparison, anuncios, escenas.", Empty, ann(True), lambda svc, args: {"templates": motion_templates()}),
    Tool("motion_save", "Save a versioned composition. Guardar composición animada.\nUpdates require expected_revision. Keywords: animación, montaje, motion graphics.", MotionSaveArgs, ann(False, False, False), run_motion_save),
    Tool("motion_list", "List saved editable motion compositions. Keywords: proyectos, animaciones, motion.", Empty, ann(True), lambda svc, args: {"compositions": MotionStore(svc.config.data_dir).list()}),
    Tool("motion_get", "Read a composition or export HTML. Leer o exportar animación.\nKeywords: timeline, previsualización, motion, frame seeking.", MotionGetArgs, ann(True), run_motion_get),
    Tool("motion_render", "Capture motion frames or export MP4 (sound if enabled). Renderizar vídeo.\nChromium and ffmpeg; may take minutes. With sound.enabled the MP4 carries a -14 LUFS mix of code-made effects placed on the cues. Keywords: render, vídeo, fotogramas, motion, audio, sonido.", MotionRenderArgs, ann(False, False, False), run_motion_render),
    Tool("motion_sound_plan", "Plan the sound of a composition. Planificar sonido.\nWhich cues get which effect (scene changes, text, shapes and your {t, rol} events), the preset's roles and the engine status; renders nothing. Keywords: sonido, efectos, audio, motion, eventos.", MotionSoundArgs, ann(True), run_motion_sound_plan),
    Tool("motion_sound_render", "Mix the sound of a composition to a WAV. Mezclar sonido.\nPlaces each effect by its measured onset or peak, masters to -14 LUFS (-1 dBTP) and reports where every sound landed and the error in ms. Keywords: sonido, mezcla, LUFS, audio, motion.", MotionSoundArgs, ann(False, False, False), run_motion_sound_render),
])
class SiteAuditArgs(BaseModel):
    url: str = Field(..., min_length=3, max_length=2000, description="The site to audit (its home page); https:// is assumed when missing.")
    max_pages: int = Field(10, ge=1, le=40, description="Pages to read: the home page, then those of the sitemap and of its links.")
    check_links: bool = Field(True, description="Also request the internal and external links found (up to 40 and 15) to find broken ones.")
    vitals: bool = Field(True, description="Measure LCP, CLS, INP, FCP, TTFB and TBT in a real Chromium load (lab data). Off: that category is left unmeasured.")
    fresh: bool = Field(False, description="Audit again even when a report of this url younger than 10 minutes exists.")


class SiteAuditReportsArgs(BaseModel):
    id: Optional[str] = Field(None, max_length=60, pattern=r"^[0-9a-z-]{8,40}$", description="A report id: returns that whole report. Omit it to list the latest ones.")
    url: Optional[str] = Field(None, max_length=2000, description="Only the reports of this url (list).")
    limit: int = Field(20, ge=1, le=100)


def run_site_audit(services: Services, args: SiteAuditArgs):
    from . import seo_audit
    try:
        return seo_audit.run(services, args.url, max_pages=args.max_pages, check_links=args.check_links, vitals=args.vitals, fresh=args.fresh)
    except seo_audit.AuditError as error:
        raise ValueError(str(error)) from error


def run_site_audit_reports(services: Services, args: SiteAuditReportsArgs):
    from . import seo_audit
    store = seo_audit.ReportStore(services.config.data_dir)
    if args.id:
        report = store.get(args.id)
        if report is None:
            raise AppError("not_found", f"No hay informe {args.id}.", hint="Lista los informes con site_audit_reports sin id.")
        return report
    url = seo_audit.normalize_url(args.url) if args.url else None
    return {"reports": store.list(url, args.limit)}


TOOLS.extend([
    Tool("site_audit", "Audit a site for SEO and AI search. Auditoría SEO/GEO determinista.\nIndexability, robots, sitemap, canonicals, security headers, broken links, JSON-LD, Core Web Vitals in a real browser, AI crawlers (training vs citing), images. Returns score, categories with findings, action plan; judgement items are flagged and not scored. Takes 30-90 s. Keywords: SEO, GEO, posicionamiento, rastreadores IA, sitemap, robots, vitals.",
         SiteAuditArgs, ann(False, False, True, True), run_site_audit, timeout_s=240),
    Tool("site_audit_reports", "List or read saved site audits. Informes de auditoría SEO.\nWithout id: the latest reports (url, date, score). With id: the whole report, to compare runs. Keywords: auditoría, informe, deriva, vigilancia.",
         SiteAuditReportsArgs, ann(True), run_site_audit_reports),
])


# ---------------- marks (logos) ----------------

_HEX = r"^#?[0-9a-fA-F]{6}$"


class MarkAuditArgs(BaseModel):
    path: Optional[str] = Field(None, max_length=2000, description="A local image file: PNG, JPG, WebP, GIF, BMP, ICO or SVG.")
    data: Optional[str] = Field(None, max_length=22_000_000, description="The image as base64 or a data: URL (what the screen uploads).")
    svg: Optional[str] = Field(None, max_length=2_000_000, description="SVG markup, drawn at 512 px on white by the local browser.")
    name: str = Field("", max_length=120, description="A label for the history (defaults to the file name).")
    backgrounds: list[Annotated[str, Field(pattern=_HEX)]] = Field(default_factory=list, max_length=6, description="Extra grounds for the test sheet, #rrggbb (brand colours).")


class MarkSheetArgs(BaseModel):
    id: Optional[str] = Field(None, pattern=r"^[0-9a-f]{12}$", description="An audited mark: redraw its sheet with these grounds.")
    path: Optional[str] = Field(None, max_length=2000)
    data: Optional[str] = Field(None, max_length=22_000_000)
    svg: Optional[str] = Field(None, max_length=2_000_000)
    backgrounds: list[Annotated[str, Field(pattern=_HEX)]] = Field(default_factory=list, max_length=6, description="Extra grounds, #rrggbb.")


class MarkReportsArgs(BaseModel):
    id: Optional[str] = Field(None, pattern=r"^[0-9a-f]{12}$", description="A mark audit id: the whole report. Omit to list the latest.")
    limit: int = Field(20, ge=1, le=100)


def run_mark_audit(services: Services, args: MarkAuditArgs):
    from . import mark_audit
    return mark_audit.audit(services.config.data_dir, getattr(services, "browser", None), path=args.path, data=args.data,
                            svg=args.svg, name=args.name, backgrounds=args.backgrounds)


def run_mark_test_sheet(services: Services, args: MarkSheetArgs):
    from . import mark_audit
    return mark_audit.test_sheet(services.config.data_dir, getattr(services, "browser", None), mark_id=args.id, path=args.path,
                                 data=args.data, svg=args.svg, backgrounds=args.backgrounds)


def run_mark_reports(services: Services, args: MarkReportsArgs):
    from . import mark_audit
    if args.id:
        return mark_audit.get_report(services.config.data_dir, args.id)
    return {"reports": mark_audit.list_reports(services.config.data_dir, args.limit)}


TOOLS.extend([
    Tool("mark_audit", "Audit a logo or brand mark. Auditoría de logotipo.\nScores 0-100 (100 - 25 per fail, 8 per warning, 1 per note): works in one colour, contrast on light and dark grounds, legible at 32 and 16 px (favicon), number of colours, aspect ratio, margin and centring, transparent background, excess detail. Saves a test sheet PNG (sheet_path). Pass path, data (base64) or svg. Keywords: logo, marca, favicon, monocromo, invertido, identidad.",
         MarkAuditArgs, ann(False, False, False), run_mark_audit, timeout_s=90),
    Tool("mark_test_sheet", "Draw a logo test sheet. Hoja de prueba de logotipo.\nThe mark on light, dark and grey grounds, in one colour, inverted, at 128/64/32/16 px and magnified; add brand grounds with backgrounds. With id it redraws an audited mark. Keywords: hoja de prueba, fondos, tamaños, favicon.",
         MarkSheetArgs, ann(False, False, True), run_mark_test_sheet, timeout_s=90),
    Tool("mark_reports", "List or read logo audits. Auditorías de logotipo guardadas.\nWithout id: latest audits (name, score, verdict). With id: the whole report. Keywords: historial, logos, marcas.",
         MarkReportsArgs, ann(True), run_mark_reports),
])

from .diagrams.tools import tools as _diagram_tools  # noqa: E402

TOOLS.extend(_diagram_tools(Empty))
TOOLS.append(Tool("page_check", "Measure and test a page using Vitruvius's incorporated browser checker. Comprobar controles de una página.\nAccepts HTML, URL, a captured render or a local path. Reports actual cases, measurements and failures without a model or external application.",
                  AssayArgs, ann(True, False, False), run_page_assay))
# ---------------- rules as data, themes with memory, what a redesign keeps ----------------

class RulesListArgs(BaseModel):
    id: Optional[str] = Field(None, max_length=80, description="One rule by id (or alias): returns its full row.")
    engine: Optional[str] = Field(None, pattern="^(static|browser|visual)$")
    scope: Optional[str] = Field(None, max_length=20)
    severity: Optional[str] = Field(None, pattern="^(error|warning|advisory)$")
    tier: Optional[str] = Field(None, pattern="^(floor|reflex|finish)$")
    pack: Optional[str] = Field(None, max_length=24, description="core, slop, unslop, quality, craft, visual or ds.")
    source: Optional[str] = Field(None, max_length=24, description="Where the idea comes from: vitruvius, impeccable, hallmark or unslop.")
    query: Optional[str] = Field(None, max_length=120)
    runnable: Optional[bool] = Field(None, description="false = the judged (visual) rules the vision model decides.")
    limit: int = Field(300, ge=1, le=400)
    compact: bool = Field(False, description="Only id, engine, scope, severity, tier and name.")
    lang: Optional[Literal["es", "en"]] = Field(None, description="es = names, descriptions and fixes in Spanish (Spain); en or omitted = English.")


def run_design_rules_list(services: Services, args: RulesListArgs) -> dict:
    if args.id:
        return {"rule": services.rule_get(args.id, args.lang)}
    out = services.rules_list(engine=args.engine, scope=args.scope, severity=args.severity, tier=args.tier, pack=args.pack, source=args.source,
                              query=args.query, runnable=args.runnable, lang=args.lang)
    rows = out["rules"][: args.limit]
    if args.compact:
        rows = [{k: r[k] for k in ("id", "engine", "scope", "severity", "tier", "name")} for r in rows]
    return {"count": out["count"], "shown": len(rows), "summary": out["summary"], "rules": rows}


class ThemeListArgs(BaseModel):
    genre: Optional[str] = Field(None, pattern="^(editorial|modern-minimal|atmospheric|playful)$")
    query: Optional[str] = Field(None, max_length=120)


def run_theme_list(services: Services, args: ThemeListArgs) -> dict:
    from . import themes
    q = (args.query or "").lower()
    rows = [themes.public(t) for t in themes.load() if (not args.genre or t["genre"] == args.genre)
            and (not q or q in (t["slug"] + " " + t["name"] + " " + " ".join(t["keywords"]) + " " + t["material"]).lower())]
    return {"count": len(rows), "themes": rows}


class ThemeDealArgs(BaseModel):
    prompt: str = Field("", max_length=600, description="What the page is for, in the user's words.")
    genre: Optional[str] = Field(None, pattern="^(editorial|modern-minimal|atmospheric|playful)$")
    n: int = Field(3, ge=1, le=6)
    reroll: int = Field(0, ge=0, le=20, description="1 = the next hand, 2 = the one after...")
    seed: Optional[str] = Field(None, max_length=200, description="A seed a previous deal printed: the same hand comes back.")


class ThemeCheckArgs(BaseModel):
    axes: Optional[str] = Field(None, max_length=120, description="paper/display/accent, e.g. light/roman-serif/warm. paper: light|mid|dark.")
    face: Optional[str] = Field(None, max_length=80, description="The display face you plan to use.")
    hue: Optional[float] = Field(None, ge=0, le=360, description="The accent hue.")


class ThemeMemoryArgs(BaseModel):
    limit: int = Field(10, ge=1, le=50)


class KeptArgs(BaseModel):
    id: Optional[str] = Field(None, max_length=40, description="One saved snapshot (with its links, fields, handlers and titles); omit to list.")
    limit: int = Field(30, ge=1, le=200)


def run_kept(services: Services, args: KeptArgs) -> dict:
    if args.id:
        return services.kept_get(args.id)
    rows = services.kept_list(args.limit)
    return {"count": len(rows), "kept": rows}


TOOLS.extend([
    Tool("design_rules_list",
        "Design rules as data (id, engine, severity, tier). Reglas de diseño como datos.\n"
        "Each row: id, engine, scope, severity, tier, name, description, reference.\n"
        "Engines: static (HTML/CSS text), browser (what Chromium measured), visual (judged from screenshots). Severity maps to a tier: "
        "error = Floor, warning = Reflex, advisory = Finish. Packs: core, slop, quality, craft, visual, ds (against a design system). "
        "Each row says where the idea comes from (source, source_id).\nSinónimos: catálogo de reglas, lint rules, qué comprueba el lint, packs.",
        RulesListArgs, ann(True), run_design_rules_list, capped=False),
    Tool("theme_list", "List art-direction themes. Temas de dirección de arte.\nPaper, display face, accent, posture and material per theme.\nSinónimos: temas, estilos de página, catálogo de temas.",
        ThemeListArgs, ann(True), run_theme_list, capped=False),
    Tool("theme_deal",
        "Deal themes clear of the last three builds. Repartir temas.\n"
        "Blocks the last 3 themes and any sharing their paper/display/accent triple; reproducible by seed; reroll for another hand.\n"
        "Sinónimos: elegir tema, dirección de arte, evitar repetir, semilla.",
        ThemeDealArgs, ann(True), lambda services, args: services.theme_deal(**args.model_dump())),
    Tool("theme_check",
        "Check a plan against catalogue themes and recent builds. Comprobar un tema.\nAxes, display face and accent hue; says what it lands on.\nSinónimos: colisión de tipografía, parecido con otro tema, ¿es original?",
        ThemeCheckArgs, ann(True), lambda services, args: services.theme_check(**args.model_dump())),
    Tool("theme_memory", "Themes built recently, which theme_deal avoids. Memoria de temas.\nSinónimos: historial de temas, qué se usó, últimos temas.",
        ThemeMemoryArgs, ann(True), lambda services, args: {"memory": services.theme_memory(args.limit)}),
    Tool("page_kept",
        "Snapshots of what a redesign must keep. Lo que un rediseño debe conservar.\n"
        "Links, form fields, event handlers and titles.\n"
        "Create one with page_check/page_assay before=true; compare after the redesign with kept=<id>.\nSinónimos: antes y después, conservar enlaces, no perder campos.",
        KeptArgs, ann(True), run_kept, capped=False),
])

# ---------------- slop audit, direction brief, presets, Figma import ----------------

class SlopAuditArgs(BaseModel):
    render_id: Optional[str] = Field(None, max_length=40, description="Audit a stored render (re-rendered at 8 widths when it has fewer than 5 and its source is kept).")
    html: Optional[str] = Field(None, max_length=2_000_000)
    url: Optional[str] = Field(None, max_length=2000)
    path: Optional[str] = Field(None, max_length=1000, description="A local .html file or a folder holding index.html.")
    widths: Optional[list[int]] = Field(None, description="Default 320, 375, 414, 768, 1024, 1280, 1440, 1920.")
    rerender: Optional[bool] = Field(None, description="With render_id: force (true) or skip (false) the 8-width re-render.")
    full: bool = Field(False, description="Return every finding with its boxes (large); default is the compact plan.")
    lang: Optional[Literal["es", "en"]] = Field(None, description="Language of titles, details, fixes, pass names and summaries: es (Spanish, Spain; default) or en.")


def run_design_slop_audit(services: Services, args: SlopAuditArgs) -> dict:
    from . import slop_audit
    if not (args.render_id or args.html or args.url or args.path):
        raise ValueError("design_slop_audit needs render_id, html, url or path")
    out = slop_audit.run(services, render_id=args.render_id, html=_page_html(args), url=args.url, widths=args.widths, rerender=args.rerender,
                         lang=args.lang)
    if args.full:
        return out
    shots = {s["width"]: str(services.config.renders_dir / out["render_id"] / s["file"]) for s in out["screenshots"]}
    findings = [{"rule": f["check_id"], "title": f["title"], "pass": f["pass"], "tier": f.get("tier"), "slop": f["slop"],
                 "widths": (f.get("evidence") or {}).get("widths") if isinstance(f.get("evidence"), dict) else None} for f in out["findings"]]
    return {k: out[k] for k in ("render_id", "slop_score", "mode", "signs", "sign_ids", "by_pass", "plan", "rules_run", "ms", "credit", "lang")} | {
        "findings": findings, "screenshots": shots, "ui": f"/design/#/critique/{out['render_id']}"}


class LookCheckArgs(BaseModel):
    url: Optional[str] = Field(None, max_length=2000, description="Page to open; the family's own apps on this computer included.")
    path: Optional[str] = Field(None, max_length=1000, description="Local HTML file, or a capture (png, jpg, webp) when there is no page to open.")
    html: Optional[str] = Field(None, max_length=4_000_000)
    render_id: Optional[str] = Field(None, max_length=40)
    project_id: Optional[str] = Field(None, max_length=80, description="An application project made here: its current revision.")
    page: str = Field("/", max_length=300, description="Page of that project.")
    widths: Optional[list[int]] = Field(None, max_length=6, description="Viewport widths; 1440 and 390 by default.")
    schemes: Optional[list[Literal["dark", "light"]]] = Field(None, description="dark by default.")
    click: Optional[list[str]] = Field(None, max_length=8, description="Selectors or exact texts to click, in order, to reach the screen.")
    root: Optional[str] = Field(None, max_length=300, description="Measure only inside this selector.")
    ignore: str = Field("", max_length=600, description="Leave these selectors out.")
    skip: Optional[list[str]] = Field(None, max_length=60, description="Rule ids to leave out.")
    press: bool = Field(False, description="Also press every button and report the ones that do nothing. Requests that write are cut.")
    profile: Optional[Literal["hoard", "app", "page"]] = Field(None, description="hoard = a family app against the family theme (default for local addresses); app = any application; page = a web page.")
    wait_ms: int = Field(900, ge=0, le=15000)
    lang: Optional[Literal["es", "en"]] = None


def run_design_look_check(services: Services, args: LookCheckArgs) -> dict:
    from .look import as_text, service
    out = service.run(services, **args.model_dump())
    findings = [{k: f[k] for k in ("rule", "level", "title", "fix", "count", "screens")} | {
        "sites": [{k: s[k] for k in ("sel", "text", "box", "screen", "measured", "n")} for s in f["sites"][:8]]} for f in out["findings"]]
    return {k: out[k] for k in ("id", "title", "source", "verdict", "verdict_text", "score", "faults", "checks", "only_picture", "ms", "ui", "lang")} | {
        "findings": findings, "fixes": [{"file": e.get("file"), "media": e.get("media"), "selector": e.get("selector") or e.get("sel"), "was": e.get("was"), "set": e.get("set"), "text": e.get("text"), "new": e.get("new"),
                                         "why": [f"{w['title']}: {w['measured']}" for w in e["why"][:3]]} for e in (out.get("fixes") or [])[:60]], "text": as_text(out, out["lang"], 3),
        "captures": [{"width": s["width"], "scheme": s.get("scheme"), **{k: v["path"] for k, v in s["files"].items()}} for s in out["screens"]]}


class LookReportsArgs(BaseModel):
    id: Optional[str] = Field(None, max_length=12, description="One report in full.")
    source: Optional[str] = Field(None, max_length=2000, description="Only the reports of this address or file, newest first.")
    limit: int = Field(20, ge=1, le=60)
    lang: Optional[Literal["es", "en"]] = None


def run_design_look_reports(services: Services, args: LookReportsArgs) -> dict:
    from .look import service
    if args.id:
        out = service.get(services, args.id, args.lang)
        if out is None:
            raise LookupError(f"No look check '{args.id}'.")
        return out
    return {"looks": service.latest(services, args.limit, args.source)}


class LookFamilyArgs(BaseModel):
    action: Literal["read", "start", "stop"] = Field("read", description="read = the last review of each application and how the running one goes; start = review now, in the background; stop = after the page being measured.")
    apps: Optional[list[str]] = Field(None, max_length=80, description="Only these applications, by id; one that is closed is opened first through the Hub. Empty = every open one.")
    sections: int = Field(0, ge=0, le=20, description="Also this many of the pages each menu leads to.")
    schemes: Optional[list[Literal["dark", "light"]]] = Field(None, description="Default dark.")
    lang: Optional[Literal["es", "en"]] = None


def run_design_look_family(services: Services, args: LookFamilyArgs) -> dict:
    from .look import family
    if args.action == "start":
        return family.start(services, args.apps, sections=args.sections, schemes=args.schemes, lang=args.lang)
    return family.stop(services, args.lang) if args.action == "stop" else family.status(services, args.lang)


class LookFixArgs(BaseModel):
    id: str = Field(..., max_length=40, description="Application project.")
    page: str = Field("/", max_length=300)
    look_id: Optional[str] = Field(None, max_length=12, description="Use this look check of the project instead of measuring again.")
    rules: list[str] = Field(default_factory=list, max_length=40, description="Only these kinds of fault, such as pill, contrast or gradient. Empty = all that a line can fix.")
    widths: Optional[list[int]] = Field(None, max_length=4)
    schemes: Optional[list[Literal["dark", "light"]]] = None
    mode: Literal["propose", "apply"] = Field("apply", description="apply = write them now, one undoable revision each; propose = every fix waits to be kept or discarded with proposal_decide.")
    lang: Optional[Literal["es", "en"]] = None


def run_design_look_fix(services: Services, args: LookFixArgs) -> dict:
    from .look.mend import mend
    return mend(services, services.proposals, args.id, page=args.page, widths=args.widths, schemes=args.schemes, rules=args.rules, look_id=args.look_id, apply=args.mode == "apply", lang=args.lang or "es")


class HouseSystemArgs(BaseModel):
    part: Literal["summary", "pieces", "screens", "css"] = Field("summary", description="summary = values, rules, tones and names; pieces = ready HTML; screens = the four starting screens; css = the theme file.")
    piece: Optional[str] = Field(None, max_length=40, description="Only this piece, such as button, table, row, field, dialog or menu.")
    screen: Optional[Literal["list", "editor", "board", "viewer"]] = Field(None, description="The full HTML, CSS and script of one starting screen.")
    lang: Optional[Literal["es", "en"]] = None


def run_design_house_system(services: Services, args: HouseSystemArgs) -> dict:
    from . import house, house_screens
    lang = args.lang or "es"
    if args.screen:
        return {"screen": args.screen, "html": house_screens.body(args.screen, lang), "css": house_screens.CSS, "js": house_screens.JS,
                "head": f'<link rel="stylesheet" href="/{house.THEME_FILE}">', "body_class": "h", "start": {"tool": "design_house_apply", "arguments": {"name": "…", "screen": args.screen}}}
    if args.piece:
        p = house.piece(args.piece)
        return {"id": p["id"], "name": p[lang], "html": p["html"]}
    if args.part == "css":
        return {"path": str(house.THEME), "css": house.THEME.read_text(encoding="utf-8")}
    out = house.summary(lang)
    if args.part == "pieces":
        return {"pieces": out["pieces"]}
    screens = house_screens.listing(lang)
    if args.part == "screens":
        return {"screens": screens}
    return {**out, "pieces": [p["id"] for p in out["pieces"]], "screens": screens, "apply": "design_house_apply"}


class HouseApplyArgs(BaseModel):
    id: Optional[str] = Field(None, max_length=40, description="Application project that puts the theme on. Without it a new application is created.")
    expected_revision: Optional[str] = Field(None, max_length=80)
    name: Optional[str] = Field(None, max_length=120, description="Name of the new application.")
    screen: Literal["list", "editor", "board", "viewer"] = Field("list", description="First screen of the new application: list and detail, editor with proposals, board of things or viewer.")
    app: str = Field("", max_length=40, description="Family app whose tone goes on the mark (kafka, vulcan…). Empty = none.")
    scheme: Literal["dark", "light"] = "dark"
    description: str = Field("", max_length=2000)
    lang: Optional[Literal["es", "en"]] = None


def run_design_house_apply(services: Services, args: HouseApplyArgs) -> dict:
    from . import house
    lang = args.lang or "es"
    if args.id:
        return house.apply(services, args.id, args.expected_revision, app=args.app, scheme=args.scheme, lang=lang)
    if not args.name:
        raise ValueError("Pass id to dress an application, or name to start a new one." if lang == "en" else "Pasa id para vestir una aplicación o name para empezar otra.")
    made = house.create(services, name=args.name, screen=args.screen, lang=lang, app=args.app, scheme=args.scheme, description=args.description)
    return {"id": made["id"], "name": made["name"], "revision": made["revision"], "created": True, "files": sorted(made["files"]), "ui": f"#/canvas/{made['id']}", "undo": made.get("undo")}


class DirectionBriefArgs(BaseModel):
    render_id: Optional[str] = Field(None, max_length=40)
    html: Optional[str] = Field(None, max_length=2_000_000)
    url: Optional[str] = Field(None, max_length=2000)
    path: Optional[str] = Field(None, max_length=1000)
    text: Optional[str] = Field(None, max_length=20000, description="The page's text, when you already have it.")
    use_model: bool = Field(True, description="false = the deterministic brief from the theme catalogue, no model call.")
    lang: Optional[Literal["es", "en"]] = Field(None, description="Language the brief is written in: es (Spanish, Spain; default) or en.")
    product_type: Optional[str] = Field(None, max_length=120)
    show_simulation_notice: Optional[bool] = Field(None, description="Set true when the commission explicitly requests a simulation notice.")
    allow_typical_direction: bool = Field(False, description="Set true when the commission explicitly requests the typical direction.")


def run_design_direction_brief(services: Services, args: DirectionBriefArgs) -> dict:
    from . import slop_audit
    return slop_audit.direction_brief(services, **args.model_dump(exclude={"path", "html"}), html=_page_html(args))


class PresetListArgs(BaseModel):
    name: Optional[str] = Field(None, max_length=80, description="One preset in full (tokens light/dark, radius, fonts, spacing, motion) plus its shadcn registry item.")
    source: Optional[Literal["vitruvius", "flexoki", "hallmark", "hoard"]] = None
    query: Optional[str] = Field(None, max_length=120)
    limit: int = Field(60, ge=1, le=200)


def run_design_preset_list(services: Services, args: PresetListArgs) -> dict:
    from . import presets
    if args.name:
        p = presets.get(args.name)
        if p is None:
            raise LookupError(f"Unknown preset '{args.name}'.")
        return {"preset": p, "registry_item": presets.registry_item(p), "registry_url": f"/api/design/registry/{p['name']}.json"}
    rows = presets.listing(source=args.source, query=args.query, limit=args.limit)
    return {"count": len(rows), "total": len(presets.catalogue()), "presets": rows}


class PickThemesArgs(BaseModel):
    brief: str = Field(..., min_length=3, max_length=2000, description="What the design is for, in the user's words.")
    n: int = Field(3, ge=1, le=6)
    use_model: bool = Field(True, description="false = keyword ranking only.")


def run_design_pick_themes(services: Services, args: PickThemesArgs) -> dict:
    from . import presets
    return presets.pick(services, args.brief, n=args.n, use_model=args.use_model)


class PresetApplyArgs(BaseModel):
    preset: str = Field(..., max_length=80, description="A preset name from design_preset_list or design_pick_themes.")
    tokens_id: Optional[str] = Field(None, max_length=40, description="The design system to change; omit to create a new one from the whole preset.")
    parts: Optional[list[Literal["colors", "radius", "type", "spacing", "motion"]]] = Field(None, description="Which parts to apply (default colors, radius, type).")
    name: Optional[str] = Field(None, max_length=120, description="Name of the new design system (when tokens_id is omitted).")


def run_design_preset_apply(services: Services, args: PresetApplyArgs) -> dict:
    from . import presets
    return presets.apply(services, args.preset, tokens_id=args.tokens_id, parts=list(args.parts) if args.parts else None, title=args.name)


class FigmaImportArgs(BaseModel):
    link: Optional[str] = Field(None, max_length=2000, description="Link to a Figma frame (https://www.figma.com/design/<key>/...?node-id=12-34). Needs the token saved in Settings.")
    nodes_json: Optional[dict[str, Any]] = Field(None, description="Instead of fetching: the JSON answer of GET /v1/files/:key/nodes (works without a token).")
    image_base64: Optional[str] = Field(None, max_length=20_000_000, description="With nodes_json: Figma's PNG of the frame, to compare.")
    make_tokens: bool = Field(True, description="Also create a design system from the frame's colours, fonts and radii.")
    critique: bool = Field(True, description="Run the critique on the rendered import.")


def run_design_figma_import(services: Services, args: FigmaImportArgs) -> dict:
    import base64
    from . import figma
    if not (args.link or args.nodes_json):
        raise ValueError("design_figma_import needs link or nodes_json")
    png = base64.b64decode(args.image_base64) if args.image_base64 else None
    try:
        return figma.import_frame(services, link=args.link, nodes_json=args.nodes_json, image_png=png, make_tokens=args.make_tokens, critique=args.critique)
    except PermissionError as error:
        raise AppError("not_configured", str(error), hint=figma.TOKEN_HELP) from error


TOOLS.extend([
    Tool("design_slop_audit",
        "Audit a page for the generated look and plan the fix. Auditoría de slop.\n"
        "Renders at 8 widths (320-1920), runs the slop, unslop, craft, quality and core rules, scores the slop 0-100 (0 = clean) and decides "
        "the mode: heavy = ordered fix passes (spacing, color, icons, copy, type, layout, details, visuals, motion), light = a short polish list, "
        "none = leave it. Each finding names its pass, tier and the widths where it fired. Sign list: unslop by Damir Sokolovsky (CC BY 4.0).\n"
        "Sinónimos: slop, parece hecho por IA, genérico, plantilla, unslop, desgenerizar, plan de arreglo.",
        SlopAuditArgs, ann(False, False, False), run_design_slop_audit, timeout_s=240),
    Tool("design_look_check",
        "Check whether a screen looks generated, fault by fault. Revisar si una pantalla parece generada.\n"
        "No model. Opens a URL, HTML, project or capture at 1440 and 390 px and measures it in the DOM and in the picture: gradients, glows, pills, equal cards, figures in "
        "boxes, boxes inside boxes, oversized type, decorative capitals, subtitles that explain, brochure phrases, emoji, extra accents, endless motion, "
        "hover lifts, contrast over what is really painted, cut or overlapping text, sideways scroll, small targets, untranslated or leaked text. "
        "Each fault names the selector, the text, the box, the measured value and the fix, and the captures come back with the faults framed. "
        "Mark a person's own content with data-look=\"content\" and colours that are data with data-look=\"data\".\n"
        "Sinónimos: revisar aspecto, vibecodeado, parece hecho por IA, fallos de diseño, director de arte, captura.",
        LookCheckArgs, ann(False, False, False), run_design_look_check, timeout_s=300),
    Tool("design_look_reports",
        "List the kept look checks, or read one in full. Revisiones de aspecto guardadas.\n"
        "Use source to compare the same screen before and after a change.\n"
        "Sinónimos: historial de revisiones de aspecto, comparar antes y después.",
        LookReportsArgs, ann(True), run_design_look_reports, capped=False),
    Tool("design_look_family",
        "Check the look of every open application of the family at once. Revisar el aspecto de toda la familia.\n"
        "No model. Opens each application the Hub lists, and the pages its menu leads to if you ask for sections, measures them like design_look_check and keeps the picture, the score, "
        "what it was before, and in `repeated` the faults that several applications have on the same piece: those belong to the shared package, and one change mends them all. "
        "Start it, then read until running is false.\n"
        "Sinónimos: revisar todas las apps, coherencia de la familia, fallos que se repiten, puntuación de aspecto, paquete común.",
        LookFamilyArgs, ann(False, False, False), run_design_look_family),
    Tool("design_look_fix",
        "Fix the measured faults of an application's look, one change each. Arreglar el aspecto con medidas.\n"
        "No model. Checks the page, finds the stylesheet line that writes each measured value and changes only that: flat colour for a gradient, the system radius for a pill, "
        "ink dark enough to read, no glow, no lift on hover, normal case, still motion, targets a finger can hit. Each change is a revision of its own with the "
        "measure that asks for it, and can be undone. What needs judgement (equal cards, brochure phrases) comes back in by_hand.\n"
        "Sinónimos: corregir aspecto, quitar lo generado, arreglar contraste, quitar degradados, pulir interfaz.",
        LookFixArgs, ann(False, False, False), run_design_look_fix, timeout_s=300),
    Tool("design_house_system",
        "Read the family's design system: values, rules, pieces, screens. Sistema de diseño de la familia.\n"
        "The look every app of the family shares, taken from its own theme file: surfaces, inks, signals and type in dark and light, radii, heights, motion, glass, "
        "the tone of each app, the rules, 18 ready pieces (HTML with h-* classes) and four starting screens. Read it before building or restyling an interface for the family, "
        "then check the result with design_look_check.\n"
        "Sinónimos: tema hoard, estilo de la familia, guía de estilo, tokens de la casa, componentes, clases h-, plantilla de pantalla.",
        HouseSystemArgs, ann(True), run_design_house_system, capped=False),
    Tool("design_house_apply",
        "Put the family's look on an application, or start one from a screen. Poner el tema de la familia.\n"
        "With id: adds the theme with its fonts inside and says its stylesheets with it: surfaces, ink, lines, type, corners, shadows and controls, each by its job. Pages, texts and layout stay. "
        "Without id: a new application that opens on a working list and detail, editor, board or viewer.\n"
        "Sinónimos: aplicar estilo hoard, vestir aplicación, tema de la casa, nueva aplicación con el estilo de la familia.",
        HouseApplyArgs, ann(False, False, True), run_design_house_apply),
    Tool("design_direction_brief",
        "Write the five-line design direction of a page from its own text. Dirección de diseño.\n"
        "Product / Character / Bright moment / Signature / Avoid, by the family model; falls back to the theme catalogue when no model answers. "
        "Includes domain copy and the required library Alternatives workflow before building.\n"
        "Sinónimos: dirección de arte, carácter, brief de rediseño, qué evitar.",
        DirectionBriefArgs, ann(True, False, False), run_design_direction_brief, timeout_s=180),
    Tool("design_preset_list",
        "List design presets, or read one in full. Presets de diseño.\n"
        "120+ presets: authored ones, Flexoki (ink on paper, MIT: exact palette, one preset per accent, every text pair AA), one per hallmark theme "
        "and the Hoard family palettes; each with light/dark colour roles (shadcn names), "
        "radius, fonts, spacing, motion and character. name=... returns the preset and its shadcn registry-item.json.\n"
        "Sinónimos: temas, paletas, presets, registry, shadcn, estilo base, flexoki, tinta sobre papel.",
        PresetListArgs, ann(True), run_design_preset_list, capped=False),
    Tool("design_pick_themes",
        "Pick three presets for a brief, one recommended. Elegir tema para un brief.\n"
        "Keyword ranking over the catalogue, re-ranked with reasons by the family model when it answers.\n"
        "Sinónimos: qué estilo usar, elegir paleta, propuesta de temas, tres opciones.",
        PickThemesArgs, ann(True, False, False), run_design_pick_themes, timeout_s=120),
    Tool("design_preset_apply",
        "Apply a preset (all, or only colours / radius / type / spacing / motion) to a design system. Aplicar preset.\n"
        "Without tokens_id a new design system is created from the whole preset; CSS and Tailwind exports are rebuilt.\n"
        "Sinónimos: aplicar tema, cambiar colores, cambiar tipografía, cambiar radios.",
        PresetApplyArgs, ann(False, False, True), run_design_preset_apply),
    Tool("design_figma_import",
        "Import a Figma frame as spec, HTML/CSS and design project, compared with Figma. Importar de Figma.\n"
        "Auto-layout becomes flex, repeated styles become named style ids; the page is rendered, a design system is extracted, the "
        "critique runs and the pixel difference with Figma's PNG is measured. Needs the Figma token in Settings, or pass nodes_json.\n"
        "compare.diff_pct covers the canvas of both images: rows only one has (truncated render, extra footer) count as different. "
        "compare.scope is full, normalized (render scaled to the frame width: render_scale; flat padding of the 900px capture "
        "viewport below a shorter frame dropped: viewport_fill_rows) or partial (heights differ: coverage, "
        "missing_rows, extra_rows, overlap_diff_pct); both sizes are given. A pixel measure, not semantic equivalence.\n"
        "Sinónimos: figma, importar diseño, frame, de diseño a código.",
        FigmaImportArgs, ann(False, False, True, True), run_design_figma_import, timeout_s=240),
])

TOOLS_BY_NAME = {t.name: t for t in TOOLS}


def tool_catalog() -> list[dict]:
    return catalog_of(TOOLS)


# Results that are the payload itself (a stylesheet, a page, image bytes) and must never be cut to the shared 20 KB cap.
UNCAPPED_TOOLS = frozenset({"tokens_get", "tokens_preview", "motion_get", "diagram_render", "diagram_get",
                            "diagram_document_get", "diagram_document_save", "diagram_document_edit", "diagram_document_undo", "diagram_document_import", "diagram_document_compare",
                            "site_audit", "site_audit_reports", "benchmark_catalog", "benchmark_start", "benchmark_get",
                            "benchmark_list", "benchmark_compare", "benchmark_stop", "benchmark_resume"})


SOURCE_EDIT_TOOLS = {"app_project_patch", "app_project_edit_source", "app_project_update",
                     "app_project_canvas_edit", "app_project_canvas_operate", "app_project_edit_template_data"}


def _record_source_rejection(projects, id, name, arguments, error, turn, lang):
    if projects is None:
        return
    try:
        row = projects.record_edit_rejection(id, name, arguments, error, turn)
    except OSError:
        row = None
    if not row:
        error.details["diagnostic_unavailable"] = True
        return
    error.details["rejection_id"] = row["id"]
    if row["consecutive"] >= 3:
        error.details["retry_limit_reached"] = True
        error.hint = (
            "Deja de editar en este turno. Explica a la persona qué intentaste cambiar y por qué se rechazó."
            if lang == "es" else
            "Stop editing in this turn. Explain what you tried to change and why the edit was rejected."
        )


def call_tool(services: Services, name: str, arguments: dict | None, *, cap: bool = True) -> Any:
    """Run one tool through the shared agent kit (argument validation, result cap). An expected "not found"
    (`LookupError`) keeps the 404 it always had; a bare `ValueError` is a 400 `invalid`."""
    if name in UNCAPPED_TOOLS or (name == "render_preview" and (arguments or {}).get("include_images")):
        cap = False
    args = arguments or {}
    write = name in SOURCE_EDIT_TOOLS and isinstance(args, dict) and args.get("operation") != "plan"
    projects = services.app_projects if write else None
    id = args.get("id") if write else ""
    id = id if isinstance(id, str) else ""
    turn, lang = projects.edit_turn(id) if projects is not None else (None, None)
    language = lang or (args.get("lang") if isinstance(args, dict) else None)
    if lang is not None:
        args = {**args, "lang": lang}
    try:
        manifest_keys = {
            "render_preview": ("files", "widths"),
            "page_check": ("unchecked_cases", "blocked_cases"),
            "page_assay": ("unchecked_cases", "blocked_cases"),
        }.get(name, ())
        result = run_tool(TOOLS_BY_NAME, services, name, args, cap=cap and not manifest_keys)
        if turn is not None:
            projects.reset_edit_rejections(turn)
        if cap and manifest_keys:
            # Keep the complete lists of captured files, unchecked cases and blocked cases.
            manifest = {key: result[key] for key in manifest_keys if key in result}
            protected = {key: tuple(value) for key, value in manifest.items()}
            result = {**cap_result({**result, **protected}), **manifest}
        return result
    except AppError as error:
        _record_source_rejection(projects, id, name, args, error, turn, language)
        raise
    except LookupError as error:
        if isinstance(error, KeyError):  # an unknown tool: the router answers 404 unknown_tool itself
            raise
        failure = AppError("not_found", str(error), status=404)
        _record_source_rejection(projects, id, name, args, failure, turn, language)
        raise failure from error
    except ValueError as error:
        if projects is None:
            raise
        code = "invalid_project_id" if str(error) == "Invalid project id" else "invalid"
        message = "Identificador de proyecto no válido." if code == "invalid_project_id" and args.get("lang") == "es" else str(error)
        failure = AppError(code, message)
        _record_source_rejection(projects, id, name, args, failure, turn, language)
        raise failure from error


# ---------------- protocols ----------------

class ProtocolArgs(BaseModel):
    action: Literal["examples", "example", "check", "replay", "test"] = Field(
        "check", description="examples: list bundled protocols; example: get one (example=id); check: explore every interleaving "
        "of spec (bounded) and return the shortest counterexample; replay: run a schedule step by step; test: pytest file that "
        "replays the counterexample against the real system (hooks to fill in).")
    spec: Optional[dict[str, Any]] = Field(None, description="Protocol: vars (shared state), const, processes [{name, count, locals, "
        "steps [{label, when, set {var: expr}, goto | choose [...]}], crash {max, restart, keep_locals}}], invariants "
        "[{name, check}], at_end [{name, check}], deadlock, max_states. Expressions: Python-like subset (and/or/not, "
        "comparisons, in, + - * // %, x if c else y, literals, len/min/max/abs/sorted/append/put/without/set_add/set_remove).")
    example: Optional[str] = Field(None, max_length=60)
    schedule: Optional[list[list[Any]]] = Field(None, description="replay: [[process, label, 'step'|'crash', branch?], ...] as returned by check; branch is zero-based")
    time_limit: float = Field(60, gt=0, le=3600, description="check/test: seconds of exploration")


def run_protocol_check(services: Services, args: ProtocolArgs):
    from .protocols import SpecError, counterexample_test, explore, load_spec, replay
    from .protocols.examples import EXAMPLES
    if args.action == "examples":
        return {"examples": [{"id": k, "name": f()["name"], "doc": (f.__doc__ or "").strip()} for k, f in EXAMPLES.items()]}
    if args.action == "example":
        if args.example not in EXAMPLES:
            raise ValueError(f"no existe el ejemplo {args.example!r}; disponibles: {', '.join(EXAMPLES)}")
        return {"id": args.example, "spec": EXAMPLES[args.example]()}
    if not args.spec:
        raise ValueError("falta spec")
    try:
        spec = load_spec(args.spec)
        if args.action == "check":
            return explore(spec, time_limit=args.time_limit)
        if args.action == "replay":
            if args.schedule is None:
                raise ValueError("falta schedule")
            return replay(spec, args.schedule)
        result = explore(spec, time_limit=args.time_limit)
        if not result["violation"]:
            raise ValueError("no hay contraejemplo que convertir en test: " + result["status"])
        return {"code": counterexample_test(spec, result["violation"]), "violation": result["violation"]}
    except SpecError as error:
        raise ValueError(str(error)) from error


TOOLS.append(Tool(
    "protocol_check",
    "Explore every interleaving of a bounded protocol and find the shortest counterexample. Comprobar un protocolo.\n"
    "Shared state, processes of atomic labelled steps, nondeterministic choices, bounded crashes with restart, invariants, "
    "end conditions and deadlock. Breadth-first: a violation comes with the shortest schedule, a replay and a pytest file to "
    "reproduce it on the real system; 'holds' means every reachable state within the bounds was checked, under the listed "
    "assumptions (the model, not the code).\n"
    "Sinónimos: verificar protocolo, condición de carrera, doble cobro, idempotencia, reintentos, interbloqueo, deadlock, "
    "intercalaciones, contraejemplo, model checking, comprobar concurrencia.",
    ProtocolArgs, ann(True), run_protocol_check))
TOOLS_BY_NAME[TOOLS[-1].name] = TOOLS[-1]

from .study_tools import tools as _study_tools  # noqa: E402

TOOLS.extend(_study_tools())

from .parity_tools import tools as _parity_tools  # noqa: E402

TOOLS.extend(_parity_tools())

from .remake_tools import tools as _remake_tools  # noqa: E402

TOOLS.extend(_remake_tools())
from .benchmarks.tools import tools as _benchmark_tools  # noqa: E402

TOOLS.extend(_benchmark_tools())

from .template_catalog.tools import tools as _template_catalog_tools  # noqa: E402

TOOLS.extend(_template_catalog_tools(Tool, ann, project_tool_author))

from .sites.tools import tools as _site_tools  # noqa: E402

TOOLS.extend(_site_tools(Tool, ann, project_tool_author))
TOOLS_BY_NAME.update({t.name: t for t in TOOLS})
