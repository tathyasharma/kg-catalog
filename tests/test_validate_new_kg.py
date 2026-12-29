import io
import os
from pathlib import Path
import runpy
import textwrap
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "validate_new_kg.py"

VALID_ARTIFACTS = """\
- artifact: core
  title: Main RDF dataset
  versions:
    - version: 2026.10.01
      license: https://creativecommons.org/licenses/by/4.0/
      distributions:
        - file: https://example.org/data/core.ttl.gz
          format: ttl
"""


def issue_body(artifacts):
    fields = {
        "KG ID": "example-kg",
        "KG Title": "Example KG",
        "KG Short Abstract": "An example RDF knowledge graph.",
        "KG Full Description": "Example metadata for tests.",
        "License": "https://creativecommons.org/licenses/by/4.0/",
        "KG Homepage": "https://example.org/",
        "KG Primary Domain": "Cross-domain",
        "Keywords": "rdf, linked data, example",
        "SPARQL Endpoint URL": "_No response_",
        "KG Content (Artifacts, Versions and Distributions)":
            "```yaml\n" + artifacts + "```",
    }
    return "\n\n".join(f"### {name}\n\n{value}" for name, value in fields.items())


def run_validator(artifacts):
    env = {k: v for k, v in os.environ.items() if k != "GITHUB_OUTPUT"}
    env["ISSUE_BODY"] = issue_body(textwrap.dedent(artifacts))
    with patch.dict(os.environ, env, clear=True), redirect_stdout(io.StringIO()):
        return runpy.run_path(str(SCRIPT))


class MalformedArtifactStructure(unittest.TestCase):
    def assert_fails_with(self, artifacts, message):
        result = run_validator(artifacts)
        self.assertEqual(result["status"], "failure")
        self.assertIn(message, result["errors"])

    def test_valid_submission_still_passes(self):
        result = run_validator(VALID_ARTIFACTS)
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["status"], "success")

    def test_scalar_versions(self):
        self.assert_fails_with("""\
            - artifact: example
              title: Example KG
              versions: "1.0"
            """, "Artifact #1: versions must be a list.")

    def test_mapping_versions(self):
        self.assert_fails_with("""\
            - artifact: example
              title: Example KG
              versions:
                version: 1.0
            """, "Artifact #1: versions must be a list.")

    def test_non_mapping_version_entry(self):
        self.assert_fails_with("""\
            - artifact: example
              title: Example KG
              versions:
                - "1.0"
            """, "Artifact #1, version #1: invalid YAML object.")

    def test_scalar_distributions(self):
        self.assert_fails_with("""\
            - artifact: example
              title: Example KG
              versions:
                - version: 1.0
                  license: https://creativecommons.org/licenses/by/4.0/
                  distributions: https://example.org/data/core.ttl.gz
            """, "Artifact #1, version #1: distributions must be a list.")

    def test_non_mapping_distribution_entry(self):
        self.assert_fails_with("""\
            - artifact: example
              title: Example KG
              versions:
                - version: 1.0
                  license: https://creativecommons.org/licenses/by/4.0/
                  distributions:
                    - https://example.org/data/core.ttl.gz
            """, "Artifact #1, version #1, distribution #1: invalid YAML object.")

    def test_keeps_collecting_errors_after_bad_entry(self):
        result = run_validator("""\
            - artifact: example
              title: Example KG
              versions:
                - "1.0"
                - license: https://creativecommons.org/licenses/by/4.0/
                  distributions:
                    - file: https://example.org/data/core.ttl.gz
                      format: ttl
            - title: Second artifact
              versions: "2.0"
            """)
        self.assertEqual(result["status"], "failure")
        self.assertEqual(result["errors"], [
            "Artifact #1, version #1: invalid YAML object.",
            "Artifact #1, version #2: missing version.",
            "Artifact #2: missing artifact id.",
            "Artifact #2: versions must be a list.",
        ])


if __name__ == "__main__":
    unittest.main()
