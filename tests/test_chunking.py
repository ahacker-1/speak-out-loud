import unittest

from text_reader.chunking import chunk_text, normalize_text


class ChunkingTests(unittest.TestCase):
    def test_normalize_text_collapses_whitespace_without_losing_words(self):
        raw = "Alpha\r\n\r\n   beta\tgamma\n delta"

        self.assertEqual(normalize_text(raw), "Alpha\n\nbeta gamma delta")

    def test_chunk_text_keeps_chunks_under_limit_and_preserves_content(self):
        text = "\n\n".join(
            f"Paragraph {index}. " + ("This sentence should stay readable. " * 12)
            for index in range(80)
        )

        chunks = list(chunk_text(text, max_chars=900))

        self.assertGreater(len(chunks), 10)
        self.assertTrue(all(0 < len(chunk) <= 900 for chunk in chunks))
        self.assertEqual(" ".join(chunks).split(), normalize_text(text).split())

    def test_chunk_text_splits_single_oversized_word(self):
        text = "A" * 2500

        chunks = list(chunk_text(text, max_chars=800))

        self.assertEqual([len(chunk) for chunk in chunks], [800, 800, 800, 100])
        self.assertEqual("".join(chunks), text)

    def test_chunk_text_rejects_non_positive_limits(self):
        with self.assertRaises(ValueError):
            list(chunk_text("hello", max_chars=0))


if __name__ == "__main__":
    unittest.main()
