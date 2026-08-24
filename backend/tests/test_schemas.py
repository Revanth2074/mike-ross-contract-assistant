import importlib
import sys
import unittest
import warnings


class SchemaTests(unittest.TestCase):
    def test_importing_schemas_emits_no_protected_namespace_warning(self) -> None:
        sys.modules.pop("app.schemas", None)

        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            importlib.import_module("app.schemas")

        messages = [str(warning.message) for warning in caught]
        self.assertFalse(any("protected namespace" in message for message in messages), messages)
