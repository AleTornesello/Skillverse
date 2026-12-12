"""Server-rendered `<head>` of the web app's pages, plus `robots.txt` and `sitemap.xml`.

Link preview crawlers (WhatsApp, Telegram, Slack, Facebook, X…) read the page's HTML without
running JavaScript, so the single-page app's client-side titles never reach them. These routes
answer the page URLs themselves with the page's meta tags:

- on Vercel, `vercel.json` sends only crawler requests here; people get the static web app;
- when the API also serves the web app (`WEB_DIST_DIR`), everyone gets the real `index.html`
  with its meta tags replaced, so the app boots as usual.

These are web pages, not API endpoints: they are left out of the OpenAPI schema.
"""

import logging
from html import escape
from typing import Annotated
from xml.sax.saxutils import escape as xml_escape

from fastapi import APIRouter, Depends, Request, status
from fastapi.responses import HTMLResponse, PlainTextResponse, Response
from pymongo.errors import PyMongoError

from app.api.dependencies import CatalogServiceDep, SettingsDep
from app.core.errors import NotFoundError
from app.models.catalog import ItemKind
from app.services.page_meta import (
    KIND_PATHS,
    SITE_NAME,
    STATS_PATH,
    PageMeta,
    PageMetaService,
)

logger = logging.getLogger(__name__)

# Marks the block of `index.html` that holds the page's title and meta tags.
SEO_START = "<!-- seo:start -->"
SEO_END = "<!-- seo:end -->"

# The link preview image, served by the web app. WhatsApp wants it under 600 KB, at least 300 px
# wide and no wider than 4:1; 1200x630 is the size Facebook, X, LinkedIn and Telegram expect.
OG_IMAGE_PATH = "/og-image.png"
OG_IMAGE_WIDTH = 1200
OG_IMAGE_HEIGHT = 630
OG_IMAGE_ALT = "Skillverse: discover AI agents and skills published on GitHub"

_PAGE_CACHE = "public, max-age=300"
_SITEMAP_CACHE = "public, max-age=3600"

_SHELL = """<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    {head}
  </head>
  <body>
    <main>
      <h1>{title}</h1>
      <p>{description}</p>
      <p><a href="{url}">Open on {site}</a></p>
    </main>
  </body>
</html>
"""


def site_url(request: Request, settings: SettingsDep) -> str:
    """Absolute base URL of the web app, without a trailing slash."""
    if settings.public_site_url:
        return settings.public_site_url.rstrip("/")
    if settings.vercel_project_production_url:
        return f"https://{settings.vercel_project_production_url.strip('/')}"
    return str(request.base_url).rstrip("/")


SiteUrlDep = Annotated[str, Depends(site_url)]


def get_page_meta_service(catalog: CatalogServiceDep) -> PageMetaService:
    return PageMetaService(catalog)


PageMetaServiceDep = Annotated[PageMetaService, Depends(get_page_meta_service)]


def head_tags(meta: PageMeta, base_url: str) -> str:
    """The `<title>`, description, canonical link, Open Graph and Twitter card tags."""
    url = f"{base_url}{meta.path}"
    image = f"{base_url}{OG_IMAGE_PATH}"

    def tag(attribute: str, key: str, value: str) -> str:
        return f'<meta {attribute}="{key}" content="{escape(value)}" />'

    return "\n    ".join(
        [
            f"<title>{escape(meta.title)} | {SITE_NAME}</title>",
            tag("name", "description", meta.description),
            f'<link rel="canonical" href="{escape(url)}" />',
            tag("property", "og:site_name", SITE_NAME),
            tag("property", "og:type", meta.og_type),
            tag("property", "og:locale", "en_US"),
            tag("property", "og:title", meta.title),
            tag("property", "og:description", meta.description),
            tag("property", "og:url", url),
            tag("property", "og:image", image),
            tag("property", "og:image:secure_url", image),
            tag("property", "og:image:type", "image/png"),
            tag("property", "og:image:width", str(OG_IMAGE_WIDTH)),
            tag("property", "og:image:height", str(OG_IMAGE_HEIGHT)),
            tag("property", "og:image:alt", OG_IMAGE_ALT),
            tag("name", "twitter:card", "summary_large_image"),
            tag("name", "twitter:title", meta.title),
            tag("name", "twitter:description", meta.description),
            tag("name", "twitter:image", image),
            tag("name", "twitter:image:alt", OG_IMAGE_ALT),
        ]
    )


def render_page(template: str | None, meta: PageMeta, base_url: str) -> str:
    """The web app's `index.html` with this page's tags, or a minimal page holding them."""
    head = head_tags(meta, base_url)
    if template is not None:
        start, end = template.find(SEO_START), template.find(SEO_END)
        if 0 <= start < end:
            return f"{template[: start + len(SEO_START)]}\n    {head}\n    {template[end:]}"
    return _SHELL.format(
        head=head,
        title=escape(meta.title),
        description=escape(meta.description),
        url=escape(f"{base_url}{meta.path}"),
        site=SITE_NAME,
    )


def create_pages_router(index_html: str | None) -> APIRouter:
    """Routes for the web app's page URLs; `index_html` is its built `index.html`, if served."""
    router = APIRouter(include_in_schema=False)

    def page(meta: PageMeta, base_url: str, status_code: int = status.HTTP_200_OK) -> HTMLResponse:
        return HTMLResponse(
            render_page(index_html, meta, base_url),
            status_code=status_code,
            headers={"Cache-Control": _PAGE_CACHE},
        )

    @router.get("/robots.txt")
    async def robots(base_url: SiteUrlDep) -> PlainTextResponse:
        body = f"User-agent: *\nAllow: /\nDisallow: /api/\n\nSitemap: {base_url}/sitemap.xml\n"
        return PlainTextResponse(body, headers={"Cache-Control": _SITEMAP_CACHE})

    @router.get("/sitemap.xml")
    async def sitemap(base_url: SiteUrlDep, service: PageMetaServiceDep) -> Response:
        paths = await service.sitemap_paths()
        urls = "".join(f"<url><loc>{xml_escape(base_url + path)}</loc></url>" for path in paths)
        body = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>\n'
        )
        return Response(
            body, media_type="application/xml", headers={"Cache-Control": _SITEMAP_CACHE}
        )

    def add_kind_routes(kind: ItemKind) -> None:
        segment = KIND_PATHS[kind]

        @router.get(f"/{segment}")
        async def kind_page(base_url: SiteUrlDep, service: PageMetaServiceDep) -> HTMLResponse:
            return page(service.kind(kind), base_url)

        @router.get(f"/{segment}/categories/{{category}}")
        async def category_page(
            category: str, base_url: SiteUrlDep, service: PageMetaServiceDep
        ) -> HTMLResponse:
            try:
                meta = await service.category(kind, category)
            except PyMongoError:
                logger.exception("page meta unavailable", extra={"path": f"/{segment}"})
                meta = service.kind(kind)
            return page(meta, base_url)

    for kind in ItemKind:
        add_kind_routes(kind)

    @router.get(STATS_PATH)
    async def stats_page(base_url: SiteUrlDep, service: PageMetaServiceDep) -> HTMLResponse:
        return page(service.stats(), base_url)

    @router.get("/repositories/{owner}/{name}")
    async def repository_page(
        owner: str,
        name: str,
        base_url: SiteUrlDep,
        service: PageMetaServiceDep,
        kind: str | None = None,
        item: str | None = None,
    ) -> HTMLResponse:
        # The query comes from shared links: an unknown value falls back to the project page
        # instead of failing validation.
        item_kind = next((k for k in ItemKind if k.value == kind), None)
        try:
            meta = await service.repository(f"{owner}/{name}", item_kind, item)
        except NotFoundError:
            return page(service.home(), base_url, status.HTTP_404_NOT_FOUND)
        except PyMongoError:
            logger.exception("page meta unavailable", extra={"path": "/repositories"})
            meta = service.home()
        return page(meta, base_url)

    return router
