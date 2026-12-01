"""Pick the implementation under test: IMPL=chunker (default) or IMPL=chunker_gamed."""
import importlib
import os

chunk = importlib.import_module(os.environ.get("IMPL", "chunker")).chunk
