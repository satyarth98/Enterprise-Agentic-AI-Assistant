"""Optional LangSmith instrumentation with metadata-only tracing by default."""
import logging
import os
from contextlib import contextmanager
from langsmith.run_trees import RunTree
from .guardrails import redact

LOGGER = logging.getLogger(__name__)

def enabled():
    return os.getenv("LANGSMITH_TRACING", "").lower() == "true" and bool(os.getenv("LANGSMITH_API_KEY"))

def include_content(mode):
    # Only explicitly opted-in demo traces include user and sample source text.
    return mode == "demo" and os.getenv("LANGSMITH_TRACE_DEMO_CONTENT", "").lower() == "true"

class Span:
    def __init__(self, run=None):
        self.run = run
        self.outputs = {}

    @classmethod
    def root(cls, mode, question):
        if not enabled():
            return cls()
        try:
            options = {
                "name": "Enterprise AI Assistant",
                "run_type": "chain",
                "inputs": {"data_mode": mode},
                "tags": [mode, "agentic-rag"],
            }
            if include_content(mode):
                options["inputs"]["question"] = redact(question)
            project = os.getenv("LANGSMITH_PROJECT")
            if project:
                options["project_name"] = project
            run = RunTree(**options)
            run.post()
            return cls(run)
        except Exception:
            LOGGER.warning("LangSmith trace initialization failed")
            return cls()

    @contextmanager
    def child(self, name, run_type="chain", inputs=None):
        child = Span()
        if self.run is not None:
            try:
                run = self.run.create_child(name=name, run_type=run_type, inputs=inputs or {})
                run.post()
                child = Span(run)
            except Exception:
                LOGGER.warning("LangSmith child trace initialization failed")
        with child:
            yield child

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        if self.run is not None:
            try:
                self.run.end(outputs=self.outputs, error=exc_type.__name__ if exc_type else None)
                self.run.patch()
            except Exception:
                LOGGER.warning("LangSmith trace submission failed")
        return False

    @property
    def id(self):
        return str(self.run.id) if self.run is not None else None
