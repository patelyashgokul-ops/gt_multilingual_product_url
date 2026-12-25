from odoo import api, fields, models
from odoo.exceptions import ValidationError


class LocalizedUrlTarget(models.AbstractModel):
    _name = 'gt.localized.url.target'
    _description = 'Localized URL Smart Button'

    localized_url_count = fields.Integer(compute='_compute_localized_url_count',
                                         groups='gt_multilingual_product_url.group_viewer')

    def _url_field(self):
        return 'product_id' if self._name == 'product.template' else 'category_id'

    @api.depends_context('uid', 'company')
    def _compute_localized_url_count(self):
        field = self._url_field()
        counts = dict(self.env['gt.localized.url']._read_group(
            [(field, 'in', self.ids)], [field], ['__count']))
        for target in self:
            target.localized_url_count = counts.get(target, 0)

    def action_localized_urls(self):
        self.ensure_one()
        self.check_access('read')
        self.env['gt.localized.url'].check_access('read')
        field = self._url_field()
        action = self.env['ir.actions.actions']._for_xml_id(
            'gt_multilingual_product_url.action_localized_url')
        action['domain'] = [(field, '=', self.id)]
        action['context'] = {'default_' + field: self.id, 'default_target_type': field[:-3]}
        if self.website_id:
            action['context']['default_website_id'] = self.website_id.id
        return action

    def _check_url_scope(self):
        # Integrity check across companies. Never return restricted record details.
        registry = self.env['gt.localized.url'].sudo()
        for target in self:
            scope = [(self._url_field(), '=', target.id)]
            if target.website_id and registry.search_count(
                    scope + [('website_id', '!=', target.website_id.id)], limit=1):
                raise ValidationError(self.env._("This website restriction conflicts with URL history."))
            if self._name == 'product.template' and target.company_id and registry.search_count(
                    scope + [('company_id', '!=', target.company_id.id)], limit=1):
                raise ValidationError(self.env._("This company restriction conflicts with URL history."))


class ProductTemplate(models.Model):
    _name = 'product.template'
    _inherit = ['product.template', 'gt.localized.url.target']

    @api.constrains('website_id', 'company_id')
    def _check_product_url_scope(self):
        self._check_url_scope()


class PublicCategory(models.Model):
    _name = 'product.public.category'
    _inherit = ['product.public.category', 'gt.localized.url.target']

    @api.constrains('website_id')
    def _check_category_url_scope(self):
        self._check_url_scope()


class Website(models.Model):
    _inherit = 'website'

    def write(self, vals):
        if 'company_id' in vals:
            self.check_access('write')
            changed = self.filtered(lambda s: s.company_id.id != vals['company_id'])
            if changed and self.env['gt.localized.url'].sudo().search_count(
                    [('website_id', 'in', changed.ids)], limit=1):
                raise ValidationError(self.env._("Cannot transfer a website with URL records."))
        return super().write(vals)
