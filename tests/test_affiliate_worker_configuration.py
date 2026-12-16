"""Contract tests for product-first and zero-extra-cost GitHub worker."""
from pathlib import Path
import unittest
from src.merchant_evidence_builder import _bounded_firecrawl_daily_limit

WORKFLOW = Path(__file__).resolve().parents[1] / ".github/workflows/agent-task-queue.yml"

class AffiliateWorkerConfigurationTests(unittest.TestCase):
    def test_quota_does_not_interpret_credentials_as_numbers(self):
        self.assertEqual(_bounded_firecrawl_daily_limit("0"), 0)
        self.assertEqual(_bounded_firecrawl_daily_limit("1"), 1)
        for invalid in ("", "2", "-1", " 1", "999", "abc-secret", None):
            self.assertEqual(_bounded_firecrawl_daily_limit(invalid), 0)

    def test_workflow_does_not_echo_unsafe_repo_variable(self):
        content = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("FIRECRAWL_DAILY_MAX: ${{ vars.FIRECRAWL_DAILY_MAX == '1' && '1' || '0' }}", content)
        self.assertEqual(content.count("vars.FIRECRAWL_DAILY_MAX"), 1)
        self.assertNotIn("FIRECRAWL_DAILY_MAX: ${{ vars.FIRECRAWL_DAILY_MAX }}", content)

    def test_product_first_scheduler_preserves_single_publisher(self):
        content = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("python -m src.verified_product_media", content)
        self.assertIn("python -m src.buffer_worker media-worktree", content)
        self.assertNotIn("python -m src.growth_handoff media-worktree", content)
        self.assertEqual(content.count("python -m src.buffer_worker media-worktree"), 1)

    def test_periodic_publication_audit(self):
        content = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("python -m src.production_health --audit-due", content)
        self.assertIn("python -m src.publication_verifier media-worktree", content)

if __name__ == "__main__":
    unittest.main()
