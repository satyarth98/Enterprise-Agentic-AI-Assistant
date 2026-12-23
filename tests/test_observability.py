import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from assistant_app.agent import Agent
from assistant_app.memory import Memory
from assistant_app.observability import Span


class ObservabilityTests(unittest.TestCase):
    def test_disabled_without_key(self):
        with patch.dict(os.environ, {"LANGSMITH_TRACING": "true", "LANGSMITH_API_KEY": ""}):
            with patch("assistant_app.observability.RunTree") as constructor:
                self.assertIsNone(Span.root("demo", "example").id)
                constructor.assert_not_called()

    def test_enabled_traces_complete_pipeline_with_metadata(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {
            "LANGSMITH_TRACING": "true", "LANGSMITH_API_KEY": "test-key",
            "LANGSMITH_TRACE_DEMO_CONTENT": "false",
        }), patch("assistant_app.observability.RunTree") as constructor, patch("assistant_app.llm.available", return_value=False):
            run = constructor.return_value
            run.id = "test-trace"
            run.create_child.side_effect = lambda **kwargs: MagicMock()
            agent = Agent(Memory(str(Path(folder) / "test.sqlite")), "demo")
            result = agent.ask("test-session", "Summarize Project X and risks")
            self.assertTrue(result["metrics"]["citation_valid"])
            self.assertEqual(result["langsmith_trace_id"], "test-trace")
            self.assertEqual(constructor.call_args.kwargs["inputs"], {"data_mode": "demo"})
            names = [call.kwargs["name"] for call in run.create_child.call_args_list]
            self.assertIn("Query planner", names)
            self.assertIn("MCP source search", names)
            self.assertIn("Output and citation validation", names)
            self.assertNotIn("answer", run.end.call_args.kwargs["outputs"])
            run.patch.assert_called_once()

    def test_live_content_cannot_be_enabled_by_demo_option(self):
        with patch.dict(os.environ, {"LANGSMITH_TRACING": "true", "LANGSMITH_API_KEY": "test",
                                     "LANGSMITH_TRACE_DEMO_CONTENT": "true"}):
            with patch("assistant_app.observability.RunTree") as constructor:
                Span.root("live", "private project")
                self.assertEqual(constructor.call_args.kwargs["inputs"], {"data_mode": "live"})

if __name__ == "__main__":
    unittest.main()
