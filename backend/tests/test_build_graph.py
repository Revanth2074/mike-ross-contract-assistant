import unittest
from unittest.mock import Mock, patch

from app.graph.build_graph import run_pipeline


class GraphExecutionTests(unittest.TestCase):
    def test_bounds_parallel_agent_calls_for_provider_rate_limits(self) -> None:
        graph = Mock()
        graph.invoke.return_value = {"contract_status": "ready"}

        with patch("app.graph.build_graph.get_graph", return_value=graph):
            run_pipeline("contract-1", "A sufficiently long sample contract text.")

        _, kwargs = graph.invoke.call_args
        self.assertEqual(kwargs["config"], {"max_concurrency": 2})
