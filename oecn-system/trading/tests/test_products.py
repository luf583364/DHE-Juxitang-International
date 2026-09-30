from django.core.exceptions import PermissionDenied, ValidationError
from django.core.management import call_command
from django.test import TestCase
from accounts.models import User
from trading.models import Product
from trading.services import save_product
from documents.services import store_document
from documents.tests.test_storage import image_upload
from accounts.models import Company
from tempfile import TemporaryDirectory
from django.test import override_settings


class ProductTests(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        settings = override_settings(MEDIA_ROOT=temp.name)
        settings.enable()
        self.addCleanup(settings.disable)

    def test_seed_is_idempotent_and_does_not_invent_specifications(self):
        call_command('seed_products')
        call_command('seed_products')
        self.assertEqual(set(Product.objects.values_list('model', flat=True)),
                         {'PPH Y40', 'PPH Y26', 'PPH Y16', 'OEGQ800', 'OEGQ1000'})
        self.assertFalse(Product.objects.exclude(description_en='').exists())

    def test_only_admin_can_manage_and_unlist_product(self):
        admin = User.objects.create_user('catalog-admin@example.test', role='admin')
        sales = User.objects.create_user('catalog-sales@example.test', role='sales')
        payload = dict(model='TEST PP', family='pp', name_en='Test resin', name_zh='测试树脂',
                       description_en='', description_zh='', unit='kg', is_active=True)
        with self.assertRaises(PermissionDenied):
            save_product(actor=sales, data=payload)
        product = save_product(actor=admin, data=payload)
        payload['is_active'] = False
        save_product(actor=admin, product_id=product.pk, data=payload, expected_revision=product.revision)
        product.refresh_from_db()
        self.assertFalse(product.is_active)

    def test_seed_preserves_local_edits(self):
        call_command('seed_products')
        Product.objects.filter(model='PPH Y40').update(description_en='Administrator test description', is_active=False)
        call_command('seed_products')
        product = Product.objects.get(model='PPH Y40')
        self.assertFalse(product.is_active)
        self.assertEqual(product.description_en, 'Administrator test description')

    def test_bilingual_updates_version_check_and_technical_file_type(self):
        admin = User.objects.create_user('admin-product-doc@example.test', role='admin')
        document = store_document(actor=admin, company_id=None, kind='product', uploaded_file=image_upload())
        payload = {'model': 'TEST CF', 'family': 'cf', 'name_en': 'Test fiber', 'name_zh': '测试碳纤维',
                   'description_en': 'Only test material', 'description_zh': '仅测试材料',
                   'unit': 'kg', 'is_active': True, 'technical_document': document.pk}
        product = save_product(actor=admin, data=payload)
        product = save_product(actor=admin, product_id=product.pk, expected_revision=1,
                               data={'unit': 't', 'description_en': 'Updated test description'})
        self.assertEqual(product.unit, 't')
        self.assertEqual(product.name_zh, '测试碳纤维')
        self.assertEqual(product.technical_document_id, document.pk)
        with self.assertRaisesMessage(ValidationError, 'version_conflict'):
            save_product(actor=admin, product_id=product.pk, expected_revision=1, data={'unit': 'kg'})
        company = Company.objects.create(name='Private test company')
        private = store_document(actor=admin, company_id=company.pk, kind='license', uploaded_file=image_upload())
        with self.assertRaisesMessage(ValidationError, 'documents_invalid'):
            save_product(actor=admin, product_id=product.pk, expected_revision=2,
                         data={'technical_document': private.pk})

    def test_api_only_lists_active_products_and_rejects_unauthorized_writes(self):
        call_command('seed_products')
        Product.objects.filter(model='PPH Y40').update(is_active=False)
        response = self.client.get('/app/api/products/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()['products']), 4)
        self.assertNotIn('contract_hs_code', response.json()['products'][0])
        response = self.client.post('/app/api/products/', {'model': 'Forbidden'}, content_type='application/json')
        self.assertEqual(response.status_code, 403)
        admin = User.objects.create_user('product-api-admin@example.test', role='admin')
        self.client.force_login(admin)
        self.assertEqual(len(self.client.get('/app/api/products/').json()['products']), 5)
        self.assertIn('contract_hs_code', self.client.get('/app/api/products/').json()['products'][0])
        product = Product.objects.get(model='PPH Y40')
        response = self.client.post(f'/app/api/products/{product.pk}/',
            {'expected_revision': product.revision, 'is_active': True}, content_type='application/json')
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()['is_active'])


    def test_admin_can_move_products_and_public_catalog_uses_saved_order(self):
        call_command('seed_products', verbosity=0)
        admin = User.objects.create_user('sort-admin@example.test', role='admin')
        sales = User.objects.create_user('sort-sales@example.test', role='sales')
        url = '/app/api/products/'
        original = self.client.get(url).json()['products']
        moving, neighbor = original[1], original[0]
        move_url = f"{url}{moving['id']}/move/"
        body = {'direction': 'up', 'neighbor_id': neighbor['id']}
        self.assertEqual(self.client.post(move_url, body, content_type='application/json').status_code, 401)
        self.client.force_login(sales)
        self.assertEqual(self.client.post(move_url, body, content_type='application/json').status_code, 403)
        self.client.force_login(admin)
        self.assertEqual(self.client.post(move_url, body, content_type='application/json').status_code, 200)
        reordered = self.client.get(url).json()['products']
        self.assertEqual([item['model'] for item in reordered[:2]], [moving['model'], neighbor['model']])
        self.assertEqual(Product.objects.get(pk=moving['id']).revision, moving['revision'])
        self.assertEqual(self.client.post(move_url, body, content_type='application/json').status_code, 400)
        self.assertEqual(self.client.post(move_url, {'direction': 'down', 'neighbor_id': original[2]['id']},
                                          content_type='application/json').status_code, 409)
        self.assertEqual(self.client.post(move_url, {'direction': 'left', 'neighbor_id': neighbor['id']},
                                          content_type='application/json').status_code, 400)
        self.client.logout()
        self.assertEqual([item['id'] for item in self.client.get(url).json()['products']],
                         [item['id'] for item in reordered])

    def test_new_product_appends_after_reorder_and_unlisted_product_keeps_its_place(self):
        call_command('seed_products', verbosity=0)
        admin = User.objects.create_user('sort-create@example.test', role='admin')
        self.client.force_login(admin)
        original = self.client.get('/app/api/products/').json()['products']
        self.client.post(f"/app/api/products/{original[0]['id']}/move/",
                         {'direction': 'down', 'neighbor_id': original[1]['id']},
                         content_type='application/json')
        product = save_product(actor=admin, data=dict(model='SORT TEST', family='pp',
            name_en='Sort test', name_zh='排序测试', unit='kg', is_active=True))
        ordered = self.client.get('/app/api/products/').json()['products']
        self.assertEqual(ordered[-1]['id'], product.pk)
        Product.objects.filter(pk=ordered[0]['id']).update(is_active=False)
        self.client.logout()
        public = self.client.get('/app/api/products/').json()['products']
        self.assertEqual([item['id'] for item in public],
                         [item['id'] for item in ordered[1:]])
