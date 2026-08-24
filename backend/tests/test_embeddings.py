from concurrent.futures import ThreadPoolExecutor
import unittest

from app.services.embeddings import _model, embed_one


class EmbeddingTests(unittest.TestCase):
    def tearDown(self) -> None:
        _model.cache_clear()

    def test_embed_one_loads_the_cpu_model_and_returns_a_vector(self) -> None:
        vector = embed_one("Vendor must notify Customer of a data breach within 24 hours.")

        self.assertEqual(len(vector), 384)

    def test_concurrent_embedding_requests_share_one_initialized_model(self) -> None:
        with ThreadPoolExecutor(max_workers=6) as executor:
            vectors = list(executor.map(embed_one, ["A sample clause."] * 6))

        self.assertEqual([len(vector) for vector in vectors], [384] * 6)
