"""
pytest configuration — adds project root to sys.path so all modules
can be imported without installing the package.
"""
import sys
import os

# Insert the project root (the directory containing this file) at the front of
# sys.path so that bare imports like "from config.settings import …" work
# regardless of where pytest is invoked from.
sys.path.insert(0, os.path.dirname(__file__))
