from odoo import api, fields, models
from odoo.exceptions import AccessError
from odoo.fields import Domain


class LocalizedUrlPath(models.Model):
    _name = 'gt.localized.url.path'
    _description = 'Reserved Shop Path'
    _rec_name = 'route_path'
    _order = 'id desc'

    url_id = fields.Many2one('gt.localized.url', required=True, index=True, ondelete='restrict')
    website_id = fields.Many2one(related='url_id.website_id', store=True, required=True)
    lang_id = fields.Many2one(related='url_id.lang_id', store=True, required=True)
    company_id = fields.Many2one(related='url_id.company_id', store=True, index=True)
    target_type = fields.Selection(related='url_id.target_type')
    slug = fields.Char(required=True)
    route_path = fields.Char(required=True)
    state = fields.Selection([('current', 'Current'), ('history', 'Historical'),
                              ('retired', 'Retired')], compute='_compute_state')
    retired_at = fields.Datetime(readonly=True)

    _namespace = models.Constraint(
        'UNIQUE(website_id, lang_id, route_path)', 'This shop path is already reserved.')
    _format = models.Constraint(
        """CHECK (length(slug) <= 120 AND slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$'
           AND slug !~ '(^|-)[0-9]+$'
           AND route_path IN ('/shop/' || slug, '/shop/category/' || slug))""",
        'Invalid normalized shop path.')

    def _access_domain(self, operation):
        return super()._access_domain(operation) & Domain(
            'url_id', 'any!', self.env['gt.localized.url']._access_domain('read'))

    @api.depends('url_id.current_path_id', 'url_id.state')
    def _compute_state(self):
        for path in self:
            if path.url_id.current_path_id == path:
                path.state = 'current'
            else:
                path.state = 'retired' if path.url_id.state == 'retired' else 'history'

    @api.model_create_multi
    def create(self, vals_list):
        raise AccessError(self.env._("Use the URL configuration to reserve paths."))

    def write(self, vals):
        raise AccessError(self.env._("Path history is protected."))

    def unlink(self):
        raise AccessError(self.env._("Path reservations cannot be deleted."))

    def _reserve(self, url, slug, route):
        registry = self.with_context({}).sudo()
        return super(LocalizedUrlPath, registry).create({
            'url_id': url.id, 'slug': slug, 'route_path': route,
            'website_id': url.website_id.id, 'lang_id': url.lang_id.id,
            'company_id': url.company_id.id,
        }).with_env(self.env)

    def _mark_retired(self, date):
        super(LocalizedUrlPath, self.sudo()).write({'retired_at': date})
