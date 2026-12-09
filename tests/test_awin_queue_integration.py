import unittest
from unittest.mock import patch
from src.agent_queue import execute


class AwinQueueIntegrationTests(unittest.TestCase):
    def test_daily_discovery_redacts_private_candidates(self):
        summary = {'status': 'CANDIDATES_FOUND', 'offers_scanned': 123, 'candidate_count': 123, 'publishable': False}
        with patch('src.awin_promotions.collect', return_value=(summary, [{'private': 'not public'}])):
            result = execute({'agent_id': '05', 'origin': 'COO_DAILY_DISPATCH', 'description': 'Discover offers'})
        self.assertEqual(result['status'], 'COMPLETED')
        self.assertEqual(result['audit'], {'offers_scanned': 123, 'candidate_count': 123, 'publishable': False})
        self.assertNotIn('private', str(result))

    def test_missing_credentials_block(self):
        with patch('src.awin_promotions.collect', return_value=({'status': 'BLOCKED', 'reason': 'AWIN_API_CONFIGURATION_MISSING', 'publishable': False}, [])):
            result = execute({'agent_id': '05', 'origin': 'COO_DAILY_DISPATCH', 'description': 'Discover offers'})
        self.assertEqual(result['status'], 'BLOCKED')

    def test_manual_task_still_requires_explicit_path(self):
        self.assertEqual(execute({'agent_id': '05', 'description': 'Discover offers'}), ('BLOCKED', 'AWIN_FEED_PATH_REQUIRED'))
