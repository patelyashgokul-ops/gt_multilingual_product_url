from unittest.mock import patch

from psycopg2.errors import UniqueViolation

from odoo.exceptions import AccessError, ValidationError
from odoo.service.model import call_kw
from odoo.tests import tagged
from odoo.tools import mute_logger

from .common import MODULE, RegistryCase
from ..models.slug import normalize, suggest


@tagged('post_install', '-at_install')
class TestRegistry(RegistryCase):
    def test_01_install(self):
        for name in ('website_sale', MODULE):
            self.assertEqual(self.env['ir.module.module'].search([('name', '=', name)]).state, 'installed')

    def test_02_product(self):
        url = self.configure()
        self.assertEqual(url.preview, '/shop/chair')
        self.assertRegistry(url, 'chair', 1)

    def test_03_category(self):
        url = self.configure('supplies', target=self.category)
        self.assertEqual(url.preview, '/shop/category/supplies')
        self.assertEqual(url.native_url, self.category.website_url)
        self.assertRegistry(url, 'supplies', 1)

    def test_04_languages(self):
        default = self.configure()
        french = self.configure(lang=self.fr)
        self.assertEqual(french.preview, '/' + self.fr.url_code + default.preview)
        self.site.default_lang_id = self.fr
        self.assertEqual(french.preview, '/shop/chair')
        self.assertEqual(default.preview, '/' + self.en.url_code + '/shop/chair')

    def test_05_three_languages(self):
        for lang, slug in zip(self.languages, ('chair', 'chaise', 'stuhl')):
            self.assertRegistry(self.configure(slug, lang=lang), slug, 1)
        self.assertEqual(self.urls.search_count([('product_id', '=', self.product.id)]), 3)

    def test_06_name_preservation(self):
        self.product.with_context(lang='fr_FR').name = 'Siège de bureau'
        before = [self.product.with_context(lang=lang.code).name for lang in self.languages]
        url = self.configure('chaise', lang=self.fr)
        url.action_suggest()
        self.assertEqual(url.candidate, 'siege-de-bureau')
        self.assertEqual([self.product.with_context(lang=lang.code).name for lang in self.languages], before)

    def test_07_suggestion(self):
        url = self.configure('Office-CHAIR')
        self.assertRegistry(url, 'office-chair', 1)
        self.assertEqual(suggest(self.env, 'Büro & Café'), 'buro-cafe')
        self.assertEqual(normalize(self.env, 'a' * 120), 'a' * 120)
        with self.assertRaises(ValidationError):
            suggest(self.env, '百')

    def test_08_invalid(self):
        for value in ('', ' ', ' chair', '/', 'a/b', 'a\\b', 'a?b', 'a#b', 'a.b', '..',
                      '%2F', '%5C', '%', '%zz', 'a\n', 'a\tb', '<tag>', 'https://a.org',
                      'foo.com', 'büro', 'a--b', 'a-', '-a', 'a_b', 'a' * 121):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                normalize(self.env, value)

    def test_09_reserved(self):
        for value in ('CART', 'checkout', 'category', 'page', 'product'):
            with self.assertRaises(ValidationError):
                normalize(self.env, value)
        url = self.configure()
        with self.assertRaisesRegex(ValidationError, 'installed route'):
            self.reserve(url, 'reload')
        self.env['website.rewrite'].create({'name': 'Old seat', 'url_from': '/shop/old-seat', 'url_to': '/shop',
                                             'website_id': self.site.id})
        with self.assertRaises(ValidationError):
            self.reserve(url, 'old-seat')
        page = self.env['website.page'].create({
            'url': '/shop/new-seat', 'website_id': self.site.id, 'name': 'New Seat',
            'type': 'qweb', 'key': 'gt178.new_seat', 'arch': '<t t-name="gt178.new_seat"/>',
        })
        with self.assertRaises(ValidationError):
            self.reserve(url, 'new-seat')
        page.with_context(lang='fr_FR').write({'url': '/shop/french-seat'})
        with self.assertRaisesRegex(ValidationError, 'website page'):
            self.reserve(url, 'french-seat')
        self.assertEqual(url.candidate, 'chair')

    def test_10_numeric(self):
        for value in ('123', 'chair-123', 'a-1', '01', 'chair-0000'):
            with self.assertRaises(ValidationError):
                normalize(self.env, value)

    def test_11_current(self):
        self.configure()
        with self.assertRaisesRegex(ValidationError, 'currently'):
            self.configure(target=self.other)

    def test_12_historical(self):
        url = self.configure()
        self.reserve(url, 'seat')
        with self.assertRaisesRegex(ValidationError, 'history'):
            self.configure(target=self.other)

    def test_13_case(self):
        self.configure()
        with self.assertRaises(ValidationError):
            self.configure('CHAIR', target=self.other)

    @mute_logger('odoo.sql_db')
    def test_14_duplicate_target(self):
        for target in (self.product, self.category):
            vals = self.values(target)
            self.urls.create(vals)
            with self.assertRaises(ValidationError):
                self.urls.create(vals)

    @mute_logger('odoo.sql_db')
    def test_15_database_uniqueness(self):
        url = self.configure()
        other = self.configure('seat', target=self.other)
        with self.assertRaises(UniqueViolation), self.env.cr.savepoint():
            self.env.cr.execute("""
                INSERT INTO gt_localized_url_path (url_id, website_id, lang_id, slug, route_path)
                SELECT %s, website_id, lang_id, slug, route_path
                FROM gt_localized_url_path WHERE id=%s
            """, (other.id, url.current_path_id.id))
        self.assertRegistry(url, 'chair', 1)

    def test_16_history(self):
        url = self.configure()
        self.reserve(url, 'seat')
        self.assertRegistry(url, 'seat', 2)

    def test_17_rollback(self):
        url = self.configure()
        url.write({'candidate': 'seat'})
        with patch.object(type(url.current_path_id), '_mark_retired', side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                url.action_activate()
        self.assertRegistry(url, 'chair', 1)
        self.assertFalse(self.paths.search([('slug', '=', 'seat'), ('url_id', '=', url.id)]))

    def test_18_reactivation(self):
        url = self.configure()
        first = url.current_path_id
        self.reserve(url, 'seat')
        self.reserve(url, 'chair')
        self.assertEqual(first, url.current_path_id)
        url.action_retire()
        self.assertRegistry(url, False, 2)
        url.action_activate()
        self.assertRegistry(url, 'chair', 2)

    def test_19_reassignment(self):
        url = self.configure()
        url.action_retire()
        with self.assertRaises(ValidationError):
            url.write({'product_id': self.other.id})
        with self.assertRaises(ValidationError):
            self.configure(target=self.other)

    def test_20_sites(self):
        first = self.configure()
        second = self.configure(site=self.other_site)
        self.assertNotEqual(first.current_path_id, second.current_path_id)
        for target in (self.make_product('Only', website_id=self.site.id),
                       self.make_category('Only', website_id=self.site.id)):
            with self.assertRaises(ValidationError):
                self.urls.create(self.values(target, self.other_site))

    def test_21_companies(self):
        company = self.env['res.company'].create({'name': 'GT other'})
        site = self.website('Other company', company)
        user = self.user('multi', MODULE + '.group_manager', self.env.company | company)
        urls = self.urls.with_user(user).with_context(allowed_company_ids=[company.id])
        vals = self.values(site=site)
        url = urls.create(dict(vals, candidate='foreign'))
        url.action_activate()
        self.assertFalse(self.urls.search([('id', '=', url.id)]))
        self.assertFalse(self.paths.search([('url_id', '=', url.id)]))
        with self.assertRaises(AccessError):
            self.urls.browse(url.id).action_retire()
        with self.assertRaises(AccessError):
            self.urls.create(vals)
        restricted = self.make_product('Private', company_id=self.env.company.id)
        with self.assertRaises(ValidationError):
            urls.with_context(allowed_company_ids=[company.id, self.env.company.id]).create(
                self.values(restricted, site))

    def test_22_removed_language(self):
        url = self.configure(lang=self.fr)
        self.set_languages(self.site, self.en)
        with self.assertRaises(ValidationError):
            url.action_activate()
        with self.assertRaises(ValidationError):
            self.urls.create(self.values(lang=self.de))
        url.action_retire()
        self.assertRegistry(url, False, 1)

    def test_23_invalid_target(self):
        for vals in ({'product_id': False}, {'target_type': 'category'},
                     {'category_id': self.category.id}):
            with self.assertRaises(ValidationError):
                self.urls.create(self.values() | vals)

    def test_24_archived(self):
        url = self.configure()
        self.product.active = False
        with self.assertRaises(ValidationError):
            url.action_activate()
        url.action_retire()
        self.assertRegistry(url, False, 1)

    def test_25_viewer(self):
        url = self.configure().with_user(self.viewer)
        self.assertTrue(url.read(['current_slug']))
        self.assertTrue(url.path_ids.read(['slug']))
        for operation in (lambda: url.create(self.values(self.other)), lambda: url.write({'candidate': 'x'}),
                          url.unlink, url.action_activate, url.action_retire, url.action_suggest):
            with self.assertRaises(AccessError):
                operation()

    def test_26_manager(self):
        url = self.configure()
        self.assertEqual(url.create_uid, self.manager)
        self.assertEqual(url.current_path_id.create_uid, self.manager)
        self.assertEqual(url.action_validate()['tag'], 'display_notification')
        url.action_retire()
        self.assertEqual(url.state, 'retired')

    def test_27_unauthorized(self):
        url = self.configure().with_user(self.employee)
        for action in ('action_activate', 'action_validate', 'action_retire', 'action_suggest'):
            with self.assertRaises(AccessError):
                call_kw(url, action, [[url.id]], {'context': {'allow_registry_write': True}})
        with self.assertRaises(AccessError):
            url.search([])
        with self.assertRaises(AccessError):
            url.create(self.values(self.other))

    def test_28_external(self):
        url = self.configure()
        for user in (self.portal, self.env.ref('base.public_user')):
            for model in (self.urls, self.paths):
                with self.assertRaises(AccessError):
                    model.with_user(user).search([])
                with self.assertRaises(AccessError):
                    model.with_user(user).create({})
            with self.assertRaises(AccessError):
                url.with_user(user).action_activate()

    def test_29_bypass(self):
        url = self.configure()
        path = url.current_path_id.with_context(allow_registry_write=True)
        for operation in (lambda: path.create({}), lambda: path.write({'slug': 'other'}),
                          path.unlink, url.unlink, lambda: url.write({'current_path_id': False}),
                          lambda: url.write({'state': 'retired'}),
                          lambda: url.write({'path_ids': [(5, 0, 0)]})):
            with self.assertRaises(AccessError):
                operation()
        draft = self.urls.with_context(default_current_path_id=path.id, default_state='configured',
                                       default_path_ids=[(4, path.id)]).create(self.values(self.other))
        self.assertRegistry(draft, False, 0)
        result = url.load(['.id', 'state'], [[str(url.id), 'retired']])
        self.assertFalse(result['ids'])
        self.assertTrue(any(message['type'] == 'error' for message in result['messages']))
        self.assertRegistry(url, 'chair', 1)

    def test_30_views(self):
        for kind in ('list', 'form', 'search'):
            self.assertTrue(self.urls.get_view(view_type=kind)['arch'])
        for target in (self.product, self.category):
            self.configure(target=target)
            obj = target.with_user(self.viewer)
            self.assertIn('action_localized_urls', obj.get_view(view_type='form')['arch'])
            self.assertEqual(obj.localized_url_count, 1)
            action = obj.action_localized_urls()
            self.assertEqual(self.urls.search_count(action['domain']), 1)
            self.assertEqual(action['context']['default_' + obj._url_field()], obj.id)

    def test_31_native(self):
        before = self.product.website_url
        self.configure()
        self.product.invalidate_recordset()
        self.assertEqual(self.product.website_url, before)
        self.assertTrue(before.endswith('-%s' % self.product.id))

    def test_32_schema(self):
        self.env.cr.execute("""
            SELECT conname FROM pg_constraint WHERE conrelid IN
            ('gt_localized_url'::regclass, 'gt_localized_url_path'::regclass) AND contype='u'
        """)
        self.assertTrue({'gt_localized_url_product_unique', 'gt_localized_url_category_unique',
                         'gt_localized_url_path_namespace'} <= {r[0] for r in self.env.cr.fetchall()})
