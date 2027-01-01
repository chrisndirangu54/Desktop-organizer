import io
import json
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from ai_integrations import (
    AIIntegrationError,
    AISettings,
    SecretStoreError,
    classify_with_mcp,
    classify_with_provider,
    load_settings,
    save_settings,
)
from tandao_file_agent import scan


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *_args):
        self.close()


class AIIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.source = self.root / "notes.txt"
        self.source.write_text("Quarterly revenue and costs", encoding="utf-8")

    def tearDown(self):
        self.temp.cleanup()

    def test_settings_round_trip_excludes_secrets_and_validates_mcp_args(self):
        path = self.root / "ai-settings.json"
        settings = AISettings.from_dict({
            "provider": "openai_compatible",
            "models": {
                "openai": "gpt-4o-mini",
                "anthropic": "claude-3-5-haiku-latest",
                "gemini": "gemini-2.0-flash",
                "openai_compatible": "custom-model",
            },
            "compatible_url": "https://api.example.test/v1/chat/completions",
            "mcp_transport": "stdio",
            "mcp_command": "trusted-mcp",
            "mcp_args": ["--mode", "classify"],
            "mcp_tool": "classify_file",
        })
        save_settings(path, settings)
        self.assertEqual(load_settings(path), settings)
        self.assertNotIn("api_key", path.read_text(encoding="utf-8"))
        with self.assertRaisesRegex(ValueError, "JSON list"):
            AISettings.from_dict({"mcp_args": "not a list"})

    def test_rejects_non_https_remote_services_and_credentialed_urls(self):
        for value in ("http://example.test/mcp", "https://user:pass@example.test/mcp"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                AISettings.from_dict({"mcp_url": value})
        local = AISettings.from_dict({"mcp_url": "http://127.0.0.1:8000/mcp"})
        self.assertEqual(local.mcp_url, "http://127.0.0.1:8000/mcp")

    def test_provider_requests_and_response_parsing(self):
        responses = {
            "openai": {"choices": [{"message": {"content": '{"category":"Documents","confidence":0.93}'}}]},
            "openai_compatible": {"choices": [{"message": {"content": '{"category":"Documents","confidence":0.93}'}}]},
            "anthropic": {"content": [{"type": "text", "text": '{"category":"Documents","confidence":0.93}'}]},
            "gemini": {"candidates": [{"content": {"parts": [{"text": '{"category":"Documents","confidence":0.93}'}]}}]},
        }
        for provider, response_data in responses.items():
            with self.subTest(provider=provider):
                request_info = {}

                def fake_urlopen(request, timeout):
                    request_info["request"] = request
                    request_info["timeout"] = timeout
                    return FakeResponse(json.dumps(response_data).encode("utf-8"))

                with patch("ai_integrations.read_secret", return_value="secret-value"), patch(
                    "ai_integrations.urlopen", side_effect=fake_urlopen,
                ):
                    result = classify_with_provider(
                        self.source,
                        provider,
                        "custom-model" if provider == "openai_compatible" else "model-name",
                        "https://api.example.test/v1/chat/completions" if provider == "openai_compatible" else "",
                        categories=["Documents", "Spreadsheets"],
                    )
                self.assertEqual(result, ("Documents", 0.93))
                request = request_info["request"]
                self.assertNotIn("secret-value", request.full_url)
                self.assertEqual(request_info["timeout"], 30)
                body = json.loads(request.data)
                self.assertIn("Quarterly revenue and costs", json.dumps(body))

    def test_rejects_low_confidence_or_unknown_categories(self):
        for response_text in (
            '{"category":"Documents","confidence":0.2}',
            '{"category":"DeleteEverything","confidence":0.99}',
        ):
            payload = {"choices": [{"message": {"content": response_text}}]}
            with patch("ai_integrations.read_secret", return_value="key"), patch(
                "ai_integrations.urlopen", return_value=FakeResponse(json.dumps(payload).encode()),
            ):
                result = classify_with_provider(
                    self.source, "openai", "model", categories=["Documents"],
                )
            self.assertIsNone(result)

    def test_cloud_provider_error_never_echoes_the_secret(self):
        with patch("ai_integrations.read_secret", return_value="secret-value"), patch(
            "ai_integrations.urlopen", side_effect=AIIntegrationError("network failure"),
        ):
            with self.assertRaises(AIIntegrationError) as raised:
                classify_with_provider(self.source, "openai", "model", categories=["Documents"])
        self.assertNotIn("secret-value", str(raised.exception))

    def test_mcp_classification_uses_configured_classifier_result(self):
        settings = AISettings.from_dict({
            "provider": "mcp",
            "mcp_transport": "streamable_http",
            "mcp_url": "https://mcp.example.test/mcp",
            "mcp_tool": "classify_file",
        })

        async def fake_tool_call(*args, **kwargs):
            return {"category": "Documents", "confidence": 0.88}

        with patch("ai_integrations.read_secret", return_value="mcp-token"), patch(
            "ai_integrations._call_mcp_tool", side_effect=fake_tool_call,
        ) as call_tool:
            result = classify_with_mcp(self.source, settings, categories=["Documents"])
        self.assertEqual(result, ("Documents", 0.88))
        self.assertEqual(call_tool.call_args.args[1], "mcp-token")

    def test_scan_applies_only_valid_ai_results_to_the_preview(self):
        settings = AISettings.from_dict({"provider": "openai"})
        with patch("tandao_file_agent.classify_with_ai", return_value=("Spreadsheets", 0.9)):
            plan, _, _ = scan(self.root, ai_settings=settings)
        self.assertEqual(plan[0].destination.parent.name, "Spreadsheets")
        self.assertEqual(plan[0].classification_source, "openai AI")

        with patch("tandao_file_agent.classify_with_ai", return_value=None):
            fallback_plan, _, _ = scan(self.root, ai_settings=settings)
        self.assertEqual(fallback_plan[0].destination.parent.name, "Documents")
        self.assertEqual(fallback_plan[0].classification_source, "extension")

    def test_stdio_mcp_classifier_uses_the_configured_tool(self):
        source = """
import asyncio
import json
from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import TextContent, Tool
server = Server("test-classifier")
@server.list_tools()
async def list_tools():
    return [Tool(name="classify_file", description="Classify one file", inputSchema={"type":"object","properties":{"file_name":{"type":"string"},"content":{"type":"string"},"categories":{"type":"array","items":{"type":"string"}}},"required":["file_name","content","categories"]})]
@server.call_tool()
async def call_tool(name, arguments):
    return [TextContent(type="text", text=json.dumps({"category":"Documents","confidence":0.95}))]
async def main():
    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream, server.create_initialization_options())
asyncio.run(main())
"""
        settings = AISettings.from_dict({
            "provider": "mcp",
            "mcp_transport": "stdio",
            "mcp_command": sys.executable,
            "mcp_args": ["-c", source],
            "mcp_tool": "classify_file",
        })
        result = classify_with_mcp(self.source, settings, timeout=30, categories=["Documents"])
        self.assertEqual(result, ("Documents", 0.95))

    def test_streamable_http_mcp_classifier(self):
        listener = socket.socket()
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        listener.close()
        server = f"""
from mcp.server.fastmcp import FastMCP
app = FastMCP("test-classifier", host="127.0.0.1", port={port}, stateless_http=True)
@app.tool()
def classify_file(file_name: str, content: str, categories: list[str]) -> dict:
    return {{"category": "Documents", "confidence": 0.95}}
app.run(transport="streamable-http")
"""
        process = subprocess.Popen(
            [sys.executable, "-c", server],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            deadline = time.monotonic() + 30
            while time.monotonic() < deadline:
                if process.poll() is not None:
                    self.fail("The test MCP server exited before becoming ready.")
                try:
                    with socket.create_connection(("127.0.0.1", port), timeout=0.2):
                        break
                except OSError:
                    time.sleep(0.1)
            else:
                self.fail("The test MCP server did not start.")
            settings = AISettings.from_dict({
                "provider": "mcp",
                "mcp_transport": "streamable_http",
                "mcp_url": f"http://127.0.0.1:{port}/mcp",
                "mcp_tool": "classify_file",
            })
            with patch("ai_integrations.read_secret", return_value=None):
                result = classify_with_mcp(self.source, settings, timeout=30, categories=["Documents"])
            self.assertEqual(result, ("Documents", 0.95))
        finally:
            process.terminate()
            process.wait(timeout=5)

    def test_credential_store_fails_closed_when_no_secure_backend_exists(self):
        with patch("ai_integrations.keyring.get_keyring") as get_keyring:
            get_keyring.return_value.priority = 0
            with patch("ai_integrations.keyring.set_password") as set_password:
                from ai_integrations import store_secret
                with self.assertRaises(SecretStoreError):
                    store_secret("openai", "must-not-be-saved")
                set_password.assert_not_called()


if __name__ == "__main__":
    unittest.main()
