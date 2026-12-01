import importlib


def test_package_imports():
    module = importlib.import_module("job_helper")

    assert module.__name__ == "job_helper"
