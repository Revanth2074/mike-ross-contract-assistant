import os
import unittest

from app.config import get_settings
from app.services.llm_client import _provider_for


class NvidiaProviderTests(unittest.TestCase):
    def setUp(self) -> None:
        self.original_key = os.environ.get("NVIDIA_API_KEY")
        os.environ["NVIDIA_API_KEY"] = "test-nvidia-key"
        get_settings.cache_clear()

    def tearDown(self) -> None:
        if self.original_key is None:
            os.environ.pop("NVIDIA_API_KEY", None)
        else:
            os.environ["NVIDIA_API_KEY"] = self.original_key
        get_settings.cache_clear()

    def test_routes_nvidia_model_to_nvidia_build_endpoint(self) -> None:
        provider, base_url, api_key = _provider_for("meta/llama-3.1-8b-instruct")

        self.assertEqual(provider, "NVIDIA")
        self.assertEqual(base_url, "https://integrate.api.nvidia.com/v1")
        self.assertEqual(api_key, "test-nvidia-key")

    def test_uses_local_sqlite_when_database_url_is_not_configured(self) -> None:
        original_database_url = os.environ.pop("DATABASE_URL", None)
        get_settings.cache_clear()
        try:
            self.assertEqual(get_settings().DATABASE_URL, "sqlite:///./mike_ross.db")
        finally:
            if original_database_url is not None:
                os.environ["DATABASE_URL"] = original_database_url
            get_settings.cache_clear()
