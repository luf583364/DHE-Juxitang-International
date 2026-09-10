"""Five local sessions only: measurements, not a production capacity claim."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
import platform
import sqlite3
import statistics
from threading import Barrier
from time import perf_counter

from django.db import connection, connections, OperationalError
from django.test import Client, TransactionTestCase
from tests.factories import account_case
from trading.models import Product
from trading.inquiry_models import Inquiry


class LocalFiveSessionSmokeTests(TransactionTestCase):
    def test_five_authenticated_connections_read_and_write_consistently(self):
        self.assertNotIn('mode=memory', str(connection.settings_dict['NAME']))
        self.assertNotEqual(str(connection.settings_dict['NAME']), ':memory:')
        case = account_case()
        product = Product.objects.create(model='LOAD-TEST-ONLY', family='pp', name_en='Trial', name_zh='测试', unit='kg')
        gate = Barrier(5)

        def worker(index):
            db = connections['default']
            try:
                client = Client(enforce_csrf_checks=True)
                client.force_login(case.customer)
                csrf = client.get('/app/api/session/').json()['csrf_token']
                db.ensure_connection()
                handle = id(db.connection)
                gate.wait(timeout=15)
                outcomes = []
                for turn in range(5):
                    for method in ('GET', 'POST'):
                        started = perf_counter()
                        try:
                            if method == 'GET':
                                response = client.get('/app/api/inquiries/')
                            else:
                                response = client.post('/app/api/inquiries/', {
                                    'product_id': product.pk, 'quantity': '10.000', 'unit': 'kg', 'currency': 'USD',
                                    'requirements': f'Synthetic local request {index}-{turn}'},
                                    content_type='application/json', HTTP_X_CSRFTOKEN=csrf)
                            status = response.status_code
                        except OperationalError:
                            status = 503
                        outcomes.append({'method': method, 'status': status, 'ms': (perf_counter() - started) * 1000})
                return handle, outcomes
            finally:
                db.close()

        started = perf_counter()
        with ThreadPoolExecutor(max_workers=5) as executor:
            results = list(executor.map(worker, range(5)))
        elapsed = perf_counter() - started
        rows = [row for _, results_for_worker in results for row in results_for_worker]
        self.assertEqual(len(set(handle for handle, _ in results)), 5)
        successful_writes = sum(row['method'] == 'POST' and row['status'] == 201 for row in rows)
        self.assertGreater(successful_writes, 0)
        self.assertEqual(Inquiry.objects.count(), successful_writes)
        errors = [row for row in rows if row['status'] not in (200, 201, 503)]
        self.assertEqual(errors, [])
        report = {'os': platform.platform(), 'python': platform.python_version(), 'sqlite': sqlite3.sqlite_version,
                  'logical_cpus': os.cpu_count(), 'concurrent_sessions': 5, 'requests': len(rows),
                  'persisted_inquiries': Inquiry.objects.count(), 'elapsed_seconds': round(elapsed, 3),
                  'conflicts': sum(row['status'] == 503 for row in rows), 'unexpected_errors': len(errors)}
        for method in ('GET', 'POST'):
            timings = sorted(row['ms'] for row in rows if row['method'] == method)
            report[method.lower() + '_median_ms'] = round(statistics.median(timings), 2)
            report[method.lower() + '_max_ms'] = round(max(timings), 2)
        print('LOCAL_SMOKE_RESULT ' + json.dumps(report))
