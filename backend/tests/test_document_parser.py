import unittest

from app.services.document_parser import split_into_sections


class DocumentParserTests(unittest.TestCase):
    def test_short_numbered_clause_keeps_its_own_section_reference(self) -> None:
        text = """1. Confidentiality
Each party will protect confidential information for three years after termination. This sentence makes the first section long enough to stand alone in the parser.

2. Liability
Vendor's liability is unlimited.

3. Termination
Vendor may terminate without notice.
"""

        sections = split_into_sections(text)

        self.assertEqual([section.ref for section in sections], ["1. Confidentiality", "2. Liability", "3. Termination"])
        self.assertIn("unlimited", sections[1].text)
        self.assertIn("without notice", sections[2].text)


if __name__ == "__main__":
    unittest.main()
