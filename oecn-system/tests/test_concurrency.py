from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import sqlite3

from django.core.exceptions import ValidationError
from django.db import connection, connections, OperationalError
from django.test import TransactionTestCase

from accounts.models import User
from events.models import AuditEvent
from trading.quote_models import Order, QuoteRevision
from trading.quotes import accept_quote, withdraw_quote
from trading.tests.test_quotes import quote_case, publish_case


class ConcurrentAcceptanceTests(TransactionTestCase):
    def setUp(self):
        self.assertNotIn('mode=memory', str(connection.settings_dict['NAME']))
        self.assertNotEqual(str(connection.settings_dict['NAME']), ':memory:')
        self.assertEqual(connection.settings_dict['OPTIONS']['transaction_mode'], 'IMMEDIATE')
        self.case = quote_case()
        self.quote = publish_case(self.case)

    def run_together(self, operations):
        gate = Barrier(2)

        def run(operation):
            db = connections['default']
            db.ensure_connection()
            handle = id(db.connection)
            gate.wait(timeout=10)
            try:
                return handle, 'ok', operation()
            except OperationalError:
                return handle, 'retry', None
            except ValidationError:
                return handle, 'conflict', None
            finally:
                db.close()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(run, operations))
        self.assertNotEqual(results[0][0], results[1][0])
        return results

    def test_two_real_connections_accept_once_and_retry_returns_same_order(self):
        results = self.run_together([
            lambda: accept_quote(actor=User.objects.get(pk=self.case.customer.pk), quote_id=self.quote.pk).pk,
            lambda: accept_quote(actor=User.objects.get(pk=self.case.colleague.pk), quote_id=self.quote.pk).pk,
        ])
        self.assertEqual(Order.objects.count(), 1, results)
        self.assertTrue(any(status == 'ok' for _, status, _ in results), results)
        again = accept_quote(actor=self.case.customer, quote_id=self.quote.pk)
        self.assertEqual(again.pk, Order.objects.get().pk)
        self.assertEqual(AuditEvent.objects.filter(action='quote.accepted').count(), 1)

    def test_withdrawal_racing_acceptance_has_one_coherent_outcome(self):
        results = self.run_together([
            lambda: accept_quote(actor=User.objects.get(pk=self.case.customer.pk), quote_id=self.quote.pk).pk,
            lambda: withdraw_quote(actor=User.objects.get(pk=self.case.sales.pk), quote_id=self.quote.pk, reason='Race test').pk,
        ])
        self.quote.refresh_from_db()
        if self.quote.status == 'accepted':
            self.assertEqual(Order.objects.count(), 1, results)
            self.assertEqual(AuditEvent.objects.filter(action='quote.accepted').count(), 1)
            self.assertFalse(AuditEvent.objects.filter(action='quote.withdrawn').exists())
        else:
            self.assertEqual(self.quote.status, 'withdrawn', results)
            self.assertFalse(Order.objects.exists())
            self.assertFalse(AuditEvent.objects.filter(action='quote.accepted').exists())

    def test_writer_lock_returns_retry_without_partial_order_then_retry_succeeds(self):
        lock = sqlite3.connect(str(connection.settings_dict['NAME']), isolation_level=None)
        lock.execute('BEGIN IMMEDIATE')

        def attempt():
            db = connections['default']
            try:
                return accept_quote(actor=self.case.customer, quote_id=self.quote.pk).pk
            except OperationalError:
                return 'retry'
            finally:
                db.close()

        try:
            with ThreadPoolExecutor(max_workers=1) as pool:
                self.assertEqual(pool.submit(attempt).result(timeout=8), 'retry')
        finally:
            lock.execute('ROLLBACK')
            lock.close()
        self.assertFalse(Order.objects.exists())
        self.assertFalse(AuditEvent.objects.filter(action='quote.accepted').exists())
        order = accept_quote(actor=self.case.customer, quote_id=self.quote.pk)
        self.assertEqual(Order.objects.count(), 1)
        self.assertEqual(accept_quote(actor=self.case.customer, quote_id=self.quote.pk).pk, order.pk)
