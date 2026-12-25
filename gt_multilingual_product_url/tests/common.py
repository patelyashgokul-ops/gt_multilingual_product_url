from odoo.fields import Command
from odoo.tests.common import TransactionCase, new_test_user

MODULE = 'gt_multilingual_product_url'


class RegistryCase(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.site = cls.env['website'].search([('company_id', '=', cls.env.company.id)], limit=1)
        cls.en = cls.site.default_lang_id
        cls.fr = cls.env['res.lang']._activate_lang('fr_FR')
        cls.de = cls.env['res.lang']._activate_lang('de_DE')
        cls.languages = cls.en | cls.fr | cls.de
        cls.set_languages(cls.site, cls.languages)
        cls.other_site = cls.website('Second shop', cls.env.company)
        cls.product = cls.make_product('Office Chair')
        cls.other = cls.make_product('Other Chair')
        cls.category = cls.make_category('Office Supplies')
        cls.manager = cls.user('manager')
        cls.viewer = cls.user('viewer')
        cls.employee = cls.user('employee', 'base.group_user')
        cls.portal = cls.user('portal', 'base.group_portal')
        cls.urls = cls.env['gt.localized.url'].with_user(cls.manager)
        cls.paths = cls.env['gt.localized.url.path'].with_user(cls.manager)

    @classmethod
    def user(cls, name, group=None, companies=None):
        companies = companies or cls.env.company
        return new_test_user(cls.env, login='gt178_' + name,
                             context={'no_reset_password': True},
                             groups=group or MODULE + '.group_' + name,
                             company_id=companies[0].id, company_ids=[Command.set(companies.ids)])

    @staticmethod
    def set_languages(site, languages):
        site.write({'language_ids': [Command.set(languages.ids)]})

    @classmethod
    def website(cls, name, company):
        return cls.env['website'].create({
            'name': name, 'company_id': company.id, 'default_lang_id': cls.en.id,
            'language_ids': [Command.set(cls.languages.ids)],
        })

    @classmethod
    def make_product(cls, name, **vals):
        return cls.env['product.template'].create(dict(vals, name=name))

    @classmethod
    def make_category(cls, name, **vals):
        return cls.env['product.public.category'].create(dict(vals, name=name))

    def values(self, target=None, site=None, lang=None):
        target = target or self.product
        kind = 'product' if target._name == 'product.template' else 'category'
        return {'website_id': (site or self.site).id, 'lang_id': (lang or self.en).id,
                'target_type': kind, kind + '_id': target.id}

    def configure(self, slug='chair', **kw):
        url = self.urls.create(self.values(**kw))
        self.reserve(url, slug)
        return url

    @staticmethod
    def reserve(url, slug):
        url.action_set_slug(slug)

    def assertRegistry(self, url, slug, count):
        self.env.flush_all()
        url.invalidate_recordset()
        self.assertEqual(len(url.path_ids), count)
        self.assertEqual(url.current_slug, slug)
        self.assertEqual(url.path_ids.filtered(lambda p: p.state == 'current'), url.current_path_id)
        self.assertTrue(all(p.url_id == url and p.website_id == url.website_id and
                            p.lang_id == url.lang_id and bool(p.retired_at) == (p.state != 'current')
                            for p in url.path_ids))
