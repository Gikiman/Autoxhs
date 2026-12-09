import json
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

import httpx

from api.langchain_api import (
    LangChainClient,
    autoCategorize,
    autoImageCategorize,
    get_image_description,
)
from config.settings import OPENROUTER_M4, text_models
from content.content_generator import (
    get_content_from_title_langchain,
    get_title_image_langchain,
    get_title_langchain,
)


class TextRoutesTest(unittest.TestCase):
    def setUp(self):
        self.tools = json.loads(Path("data/tools.json").read_text(encoding="utf-8"))
        self.requests = []
        self.client = LangChainClient(
            "openai-test",
            text_model=OPENROUTER_M4,
            tools=self.tools,
            openrouter_api_key="router-test",
        )

    def reply(self, request, **kwargs):
        body = json.loads(request.content)
        self.requests.append((request, body))
        if request.url.path == "/v1/images/generations":
            data = {"created": 1, "data": [{"url": "https://example.org/picture.png"}]}
        else:
            function = body.get("tool_choice", {}).get("function", {}).get("name")
            message = {"role": "assistant", "content": "A photo"}
            if function:
                args = {
                    "titles": {"标题列表": ["A", "B"]},
                    "abstraction": {"故事概要": "A photo story"},
                    "xhs_creator": {"标题": "A", "正文": "A post", "Tags": "#A"},
                }
                message.update(
                    content=None,
                    tool_calls=[
                        {
                            "id": "call_1",
                            "type": "function",
                            "function": {"name": function, "arguments": json.dumps(args[function])},
                        }
                    ],
                )
            elif body["model"] == OPENROUTER_M4:
                message["content"] = '```json\n{"destination":"DEFAULT","next_inputs":"test"}\n```'
            data = {
                "id": "chat_1",
                "object": "chat.completion",
                "created": 1,
                "model": body["model"],
                "choices": [
                    {
                        "index": 0,
                        "finish_reason": "tool_calls" if function else "stop",
                        "message": message,
                    }
                ],
            }
        return httpx.Response(200, json=data, request=request)

    def test_named_text_tools_and_category_routers(self):
        with patch.object(httpx.Client, "send", side_effect=self.reply):
            self.assertEqual(get_title_langchain(self.client, "system", "theme"), ["A", "B"])
            self.assertEqual(
                get_title_image_langchain(self.client, "system", "a photo"), ["A", "B"]
            )
            self.assertEqual(
                get_content_from_title_langchain(self.client, "system", "A")["正文"], "A post"
            )
            autoCategorize("theme", OPENROUTER_M4, self.client.text_api_key)
            autoImageCategorize("a photo", OPENROUTER_M4, self.client.text_api_key)

        calls = []
        for request, body in self.requests:
            self.assertEqual(str(request.url), "https://openrouter.ai/api/v1/chat/completions")
            self.assertEqual(request.headers["authorization"], "Bearer router-test")
            self.assertEqual(body["model"], OPENROUTER_M4)
            self.assertTrue(body["provider"]["require_parameters"])
            if "tool_choice" in body:
                calls.append(body["tool_choice"]["function"]["name"])
                titles = next(
                    t["function"] for t in body["tools"] if t["function"]["name"] == "titles"
                )
                self.assertEqual(titles["parameters"]["properties"]["标题列表"]["type"], "array")
        self.assertEqual(calls, ["titles", "abstraction", "titles", "xhs_creator"])
        self.assertEqual(len(self.requests), 7)

    def test_openai_images_vision_and_original_text_model(self):
        with (
            patch.object(httpx.Client, "send", side_effect=self.reply),
            patch.object(httpx.AsyncClient, "send", side_effect=self.reply),
        ):
            self.assertEqual(self.client.get_image("picture"), "https://example.org/picture.png")
            self.assertIn("A photo", get_image_description([BytesIO(b"image")], "openai-test"))
            default = LangChainClient(
                "openai-test", tools=self.tools, openrouter_api_key="router-test"
            )
            self.assertEqual(get_title_langchain(default, "system", "theme"), ["A", "B"])
        self.assertEqual(
            [b["model"] for _, b in self.requests],
            ["dall-e-3", "gpt-4-vision-preview", text_models[0]],
        )
        for request, body in self.requests:
            self.assertEqual(request.url.host, "api.openai.com")
            self.assertEqual(request.headers["authorization"], "Bearer openai-test")
            self.assertNotIn("provider", body)

    def test_missing_openrouter_key_does_not_use_openai_key(self):
        client = LangChainClient("openai-test", text_model=OPENROUTER_M4, tools=self.tools)
        with (
            patch.object(httpx.Client, "send") as send,
            self.assertRaisesRegex(ValueError, "OpenRouter"),
        ):
            get_title_langchain(client, "system", "theme")
        send.assert_not_called()


if __name__ == "__main__":
    unittest.main()
