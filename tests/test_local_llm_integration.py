"""Automated E2E Integration Test for TITAN Local LLM Adapter."""

import unittest
import urllib.request
from titan.config import model_settings
from titan.narrate.backend import generate, probe, resolve_url, ModelUnavailable, NonLoopbackModel
from titan.narrate.guard import filter_text
from titan.narrate.prompt import build


class TestLocalLLMIntegration(unittest.TestCase):
    """Local LLM E2E Integration Tests."""

    def setUp(self):
        self.settings = model_settings()
        self.url = self.settings["url"]
        self.model = self.settings["model"]
        self.ollama_available = False
        try:
            res = probe(self.url, timeout=1.5)
            if self.model in res["models"] or f"{self.model}:latest" in res["models"]:
                self.ollama_available = True
        except Exception:
            self.ollama_available = False

    def test_loopback_url_security_boundary(self):
        """Verify that non-loopback URLs are strictly refused."""
        with self.assertRaises(NonLoopbackModel):
            resolve_url("http://api.openai.com/v1")

        with self.assertRaises(NonLoopbackModel):
            resolve_url("https://external-cloud.com")

        self.assertEqual(resolve_url("http://127.0.0.1:11434"), "http://127.0.0.1:11434")
        self.assertEqual(resolve_url("http://localhost:11434"), "http://localhost:11434")

    def test_unavailable_endpoint_handling(self):
        """Verify that an unavailable model server raises ModelUnavailable cleanly."""
        with self.assertRaises(ModelUnavailable):
            probe("http://127.0.0.1:59999", timeout=0.5)

    def test_local_llm_e2e_generation(self):
        """Test full TITAN -> Ollama -> qwen-lite -> response -> guard pipeline."""
        if not self.ollama_available:
            self.skipTest(f"Ollama server or model {self.model} not available on {self.url}")

        rows = [
            {
                "file": "src/titan/cli.py",
                "risk": 0.4372,
                "channels": ["static"],
                "facts": ["imports_module(src/titan/cli.py, src/titan/config.py)"],
            }
        ]
        prompt, facts = build("src/titan/config.py", rows)
        self.assertIn("src/titan/config.py", prompt)

        raw = generate(
            prompt,
            model=self.model,
            url=self.url,
            seed=self.settings["seed"],
            temperature=self.settings["temperature"],
            num_ctx=self.settings["num_ctx"],
            num_predict=self.settings["num_predict"],
            timeout=self.settings["timeout"],
        )
        self.assertIsInstance(raw, str)
        self.assertTrue(len(raw.strip()) > 0)

        checked = filter_text(raw, facts)
        self.assertIn("text", checked)
        self.assertIn("suppressed", checked)
        self.assertIn("dropped", checked)


if __name__ == "__main__":
    unittest.main()
