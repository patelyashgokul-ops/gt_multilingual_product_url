"""Manual input and translated-name suggestions have distinct trust boundaries."""
import re
import unicodedata

from werkzeug.exceptions import HTTPException, NotFound
from werkzeug.routing import Map, Rule

from odoo.exceptions import ValidationError
from odoo.http import request
from odoo.tools import SQL

LIMIT = 120
RESERVED = frozenset("""
    shop cart checkout category page product payment address confirm confirmation
    order orders delivery wishlist compare search login signup pricelist update
    express shipping validate payment-confirmation customer account
""".split())


def normalize(env, value):
    if not isinstance(value, str) or not re.fullmatch('[a-zA-Z0-9]+(-[a-zA-Z0-9]+)*', value):
        raise ValidationError(env._("Use ASCII letters and digits separated by single hyphens."))
    if len(value) > LIMIT:
        raise ValidationError(env._("Slugs cannot exceed 120 characters."))
    slug = value.lower()
    if slug.rsplit('-', 1)[-1].isdigit():
        raise ValidationError(env._("A numeric final token would overlap Odoo record URLs."))
    if slug in RESERVED:
        raise ValidationError(env._("The shop reserves '%s'. Choose a different slug.", slug))
    return slug


def suggest(env, name):
    latin = unicodedata.normalize('NFKD', name.casefold())
    ascii_name = ''.join(c if c.isascii() else ' ' for c in latin if not unicodedata.combining(c))
    value = env['ir.http']._slugify(ascii_name, max_length=LIMIT).rstrip('-')
    if not value:
        raise ValidationError(env._("Enter a manual ASCII slug for this translation."))
    return normalize(env, value)


def _check_routes(env, routing_map, paths):
    adapter = routing_map.bind('localhost')
    for path in paths:
        try:
            adapter.match(path, method='GET')
        except NotFound:
            continue
        except HTTPException:
            # Includes method-only routes and automatic slash redirects.
            pass
        raise ValidationError(env._("An installed route already handles %s.", path))


def check_storefront(site, paths):
    """Only called after manager, company and target checks. Return no page contents."""
    env = site.env
    # Keep offline maps without request-specific rewrites out of the site's HTTP cache.
    http = env['ir.http'].with_context(website_id=site.id if request else False, host_id=False)
    _check_routes(env, http.routing_map(), paths)
    variants = [v for path in paths for v in (path, path + '/')]
    scope = [('website_id', 'in', [False, site.id])]
    # Mirror website.page._get_page_info, including its other-language fallback.
    env['website.page'].flush_model(['url', 'website_id'])
    if env.execute_query(SQL("""
        SELECT 1 FROM website_page p
        WHERE (p.website_id IS NULL OR p.website_id = %s)
          AND EXISTS (SELECT FROM jsonb_each_text(p.url) AS t(lang, value)
                      WHERE lower(t.value) IN %s)
        LIMIT 1
    """, site.id, tuple(v.lower() for v in variants))):
        raise ValidationError(env._("A website page already occupies this path."))
    if env['ir.attachment'].sudo().search_count(
        scope + [('type', '=', 'binary'), ('url', 'in', variants)], limit=1
    ):
        raise ValidationError(env._("A website attachment already occupies this path."))
    rewrites = env['website.rewrite'].sudo().with_context(active_test=False)
    if rewrites.search_count(scope + ['|', ('url_from', 'in', variants),
                                       ('url_to', 'in', variants)], limit=1):
        raise ValidationError(env._("A website redirect or rewrite uses this path."))
    # Outside HTTP Odoo omits dynamic rewrites when building the routing map.
    dynamic = rewrites.search(scope + [('redirect_type', '=', '308'),
                                       ('url_to', 'like', '<')], limit=501)
    if len(dynamic) > 500:
        raise ValidationError(env._("Too many dynamic rewrites to verify safely."))
    if dynamic:
        rules = [Rule(r.url_to, endpoint=r.id) for r in dynamic]
        _check_routes(env, Map(rules, converters=http._get_converters()), paths)
