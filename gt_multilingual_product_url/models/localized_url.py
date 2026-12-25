import re

from psycopg2.errors import UniqueViolation

from odoo import api, fields, models
from odoo.exceptions import AccessError, ValidationError
from odoo.fields import Domain

from .slug import check_storefront, normalize, suggest

IDENTITY = {'website_id', 'lang_id', 'target_type', 'product_id', 'category_id'}
MANAGER = 'gt_multilingual_product_url.group_manager'


class LocalizedUrl(models.Model):
    _name = 'gt.localized.url'
    _description = 'Localized Shop URL'
    _rec_name = 'current_slug'
    _order = 'write_date desc, id desc'

    website_id = fields.Many2one('website', required=True, ondelete='restrict')
    company_id = fields.Many2one(related='website_id.company_id', store=True, index=True)
    language_ids = fields.Many2many(related='website_id.language_ids')
    lang_id = fields.Many2one('res.lang', string='Language', required=True, ondelete='restrict')
    target_type = fields.Selection([('product', 'Product'), ('category', 'Category')],
                                   required=True, default='product')
    product_id = fields.Many2one('product.template', ondelete='restrict', index=True)
    category_id = fields.Many2one('product.public.category', ondelete='restrict', index=True)
    candidate = fields.Char(string='Proposed slug', copy=False, trim=False)
    current_path_id = fields.Many2one('gt.localized.url.path', readonly=True, copy=False,
                                      ondelete='restrict')
    current_slug = fields.Char(related='current_path_id.slug')
    path_ids = fields.One2many('gt.localized.url.path', 'url_id', readonly=True, copy=False)
    state = fields.Selection([('draft', 'Draft'), ('configured', 'Configured'),
                              ('retired', 'Retired')], default='draft', required=True,
                             readonly=True, copy=False)
    preview = fields.Char(compute='_compute_preview', string='Managed preview')
    native_url = fields.Char(compute='_compute_native', string='Native preview')

    _product_unique = models.Constraint(
        'UNIQUE(website_id, lang_id, product_id)', 'Product already configured for this site and language.')
    _category_unique = models.Constraint(
        'UNIQUE(website_id, lang_id, category_id)', 'Category already configured for this site and language.')
    _target = models.Constraint(
        """CHECK ((target_type='product' AND product_id IS NOT NULL AND category_id IS NULL)
               OR (target_type='category' AND category_id IS NOT NULL AND product_id IS NULL))""",
        'Select exactly one matching target.')
    _pointer = models.Constraint(
        "CHECK ((state='configured') = (current_path_id IS NOT NULL))",
        'Only configured URLs can have a current path.')

    def _access_domain(self, operation):
        domain = super()._access_domain(operation)
        if domain.is_false():
            return domain
        def readable(field):
            model = self.env[self._fields[field].comodel_name]
            return Domain(field, 'any!', model._access_domain('read'))
        return domain & readable('website_id') & (
            (Domain('target_type', '=', 'product') & readable('product_id')) |
            (Domain('target_type', '=', 'category') & readable('category_id')))

    @api.depends('product_id', 'category_id', 'lang_id')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = '%s · %s' % ((rec.product_id or rec.category_id).display_name or '',
                                           rec.lang_id.code or '')

    def _prefix(self):
        return '' if self.lang_id == self.website_id.default_lang_id else '/' + self.lang_id.url_code

    @api.depends('current_path_id.route_path', 'lang_id.url_code', 'website_id.default_lang_id')
    def _compute_preview(self):
        for rec in self:
            rec.preview = rec._prefix() + rec.current_path_id.route_path if rec.current_path_id else False

    @api.depends('product_id', 'category_id', 'website_id.default_lang_id', 'lang_id.url_code',
                 'lang_id.active', 'website_id.language_ids')
    def _compute_native(self):
        for rec in self:
            target = rec.product_id or rec.category_id
            rec.native_url = False
            if target and rec.lang_id.active and rec.lang_id in rec.website_id.language_ids:
                url = target.with_context(lang=rec.lang_id.code, website_id=rec.website_id.id).website_url
                if url:
                    rec.native_url = rec._prefix() + url

    @api.onchange('target_type')
    def _reset_target(self):
        if self.target_type == 'product':
            self.category_id = False
        else:
            self.product_id = False

    def _authorize(self, operation='write'):
        if not self.env.su and not (self.env.user._is_internal() and self.env.user.has_group(MANAGER)):
            raise AccessError(self.env._("Only URL managers can change reservations."))
        self.check_access(operation)

    def _validate_identity(self):
        self.ensure_one()
        site = self.website_id
        site.check_access('read')
        if not site or site.company_id not in self.env.companies:
            raise AccessError(self.env._("Select a website in an active company."))
        lang = self.lang_id
        lang.check_access('read')
        if not lang.active or lang not in site.language_ids:
            raise ValidationError(self.env._("Select an active language enabled on this website."))
        if any(not re.fullmatch('[a-zA-Z0-9_-]+', code) or code.lower() == 'shop'
               for code in site.language_ids.mapped('url_code')):
            raise ValidationError(self.env._("Resolve the website language prefix conflict first."))
        product = self.product_id
        category = self.category_id
        if (bool(product) == bool(category) or
                self.target_type != ('product' if product else 'category')):
            raise ValidationError(self.env._("Select one target matching the target type."))
        target = product or category
        target.check_access('read')
        if not target.exists() or (product and not product.active):
            raise ValidationError(self.env._("Select an existing, active target."))
        if (target.website_id and target.website_id != site or
                product and product.company_id and product.company_id != site.company_id):
            raise ValidationError(self.env._("The target is restricted to another website or company."))
        return target

    @api.constrains('current_path_id')
    def _check_owner(self):
        for rec in self:
            if rec.current_path_id and rec.current_path_id.url_id != rec:
                raise ValidationError(self.env._("The current path must belong to this configuration."))

    def _clean_values(self, values):
        if values.keys() - IDENTITY - {'candidate'}:
            raise AccessError(self.env._("Only the target, website, language and proposed slug are editable."))
        values = dict(values)
        for field in (IDENTITY - {'target_type'}) & values.keys():
            value = values[field]
            if value is not False and (type(value) is not int or value <= 0):
                raise ValidationError(self.env._("Select an existing record for each reference."))
        if 'candidate' in values and values['candidate'] is not False:
            values['candidate'] = normalize(self.env, values['candidate'])
        return values

    @api.model_create_multi
    def create(self, vals_list):
        self._authorize('create')
        defaults = self.default_get(list(IDENTITY))
        prepared = []
        for vals in vals_list:
            data = self._clean_values(defaults | vals)
            self.new(data)._validate_identity()
            prepared.append(dict(data, state='draft', current_path_id=False))
        # Strip context defaults, including x2many commands and computed fields.
        clean = self.with_context({k: v for k, v in self.env.context.items() if not k.startswith('default_')})
        try:
            with self.env.cr.savepoint():
                records = super(LocalizedUrl, clean).create(prepared)
                for rec in records:
                    rec._validate_identity()
                return records.with_env(self.env)
        except UniqueViolation as exc:
            raise ValidationError(self.env._("Target already configured for this site and language.")) from exc

    def write(self, vals):
        self._authorize()
        values = self._clean_values(vals)
        if values.keys() & IDENTITY and any(rec.state != 'draft' for rec in self):
            raise ValidationError(self.env._("Reserved identities cannot be changed."))
        try:
            with self.env.cr.savepoint():
                result = super().write(values)
                for rec in self:
                    rec._validate_identity()
                return result
        except UniqueViolation as exc:
            raise ValidationError(self.env._("Target already configured for this site and language.")) from exc

    def unlink(self):
        raise AccessError(self.env._("Retire the configuration to preserve its history."))

    def _candidate_path(self, value):
        self._authorize()
        self._validate_identity()
        slug = normalize(self.env, value)
        route = ('/shop/' if self.product_id else '/shop/category/') + slug
        check_storefront(self.website_id, {route, self._prefix() + route})
        existing = self.env['gt.localized.url.path'].search([
            ('website_id', '=', self.website_id.id), ('lang_id', '=', self.lang_id.id),
            ('route_path', '=', route)], limit=1)
        if existing and existing.url_id != self:
            if existing.state == 'current':
                raise ValidationError(self.env._("Another configuration currently uses %s.", route))
            raise ValidationError(self.env._("Another configuration reserves %s in its history.", route))
        return slug, route, existing

    def action_suggest(self):
        self._authorize()
        target = self._validate_identity()
        name = target.with_context(lang=self.lang_id.code).name
        slug, _, _existing = self._candidate_path(suggest(self.env, name))
        self.write({'candidate': slug})
        return True

    def action_validate(self):
        self.ensure_one()
        self._authorize()
        self._candidate_path(self.candidate)
        return {'type': 'ir.actions.client', 'tag': 'display_notification',
                'params': {'message': self.env._("Valid for reservation. No storefront change."),
                           'type': 'success'}}

    def action_activate(self):
        self.ensure_one()
        self._authorize()
        try:
            with self.env.cr.savepoint():
                slug, route, path = self._candidate_path(self.candidate)
                if not path:
                    path = path._reserve(self, slug, route)
                if path != self.current_path_id:
                    if self.current_path_id:
                        self.current_path_id._mark_retired(fields.Datetime.now())
                    if path.retired_at:
                        path._mark_retired(False)
                    super().write({'current_path_id': path.id, 'state': 'configured'})
                return True
        except UniqueViolation as exc:
            raise ValidationError(self.env._("This path was reserved concurrently. Refresh and retry.")) from exc

    def action_set_slug(self, value):
        """Atomic single-call interface for managers and integrations."""
        self.ensure_one()
        self._authorize()
        with self.env.cr.savepoint():
            self.write({'candidate': value})
            return self.action_activate()

    def action_retire(self):
        self.ensure_one()
        self._authorize()
        if not self.current_path_id:
            raise ValidationError(self.env._("Only configured paths can be retired."))
        with self.env.cr.savepoint():
            self.current_path_id._mark_retired(fields.Datetime.now())
            super().write({'current_path_id': False, 'state': 'retired'})
        return True
