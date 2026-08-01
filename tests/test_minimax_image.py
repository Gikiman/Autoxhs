import base64
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from api.minimax_api import MiniMaxImageClient, MiniMaxImageError
from config.settings import (
    image_models,
    minimax_image_endpoints,
    minimax_image_models,
)
from image.image_generator import save_image_reference


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self.payload


class FakeSession:
    def __init__(self, payload):
        self.payload = payload
        self.calls = []

    def post(self, url, **kwargs):
        self.calls.append((url, kwargs))
        return FakeResponse(self.payload)


class MiniMaxImageClientTests(unittest.TestCase):
    def test_generate_sends_complete_request_and_parses_images(self):
        session = FakeSession(
            {
                "data": {"image_urls": ["aW1hZ2U=", "aW1hZ2Uy"]},
                "metadata": {"success_count": 2, "failed_count": 0},
                "base_resp": {"status_code": 0},
            }
        )
        client = MiniMaxImageClient(api_key="test-key", session=session)

        images = client.generate(
            model="image-01-live",
            prompt="A paper-cut city at sunrise",
            subject_reference=[{"type": "character", "image_file": "reference"}],
            aspect_ratio="16:9",
            width=1280,
            height=720,
            response_format="base64",
            seed=42,
            n=2,
            prompt_optimizer=True,
        )

        self.assertEqual(images, ["aW1hZ2U=", "aW1hZ2Uy"])
        url, request = session.calls[0]
        self.assertEqual(url, "https://api.minimax.io/v1/image_generation")
        self.assertEqual(request["headers"]["Authorization"], "Bearer test-key")
        self.assertEqual(
            request["json"],
            {
                "model": "image-01-live",
                "prompt": "A paper-cut city at sunrise",
                "subject_reference": [
                    {"type": "character", "image_file": "reference"}
                ],
                "aspect_ratio": "16:9",
                "width": 1280,
                "height": 720,
                "response_format": "base64",
                "seed": 42,
                "n": 2,
                "prompt_optimizer": True,
            },
        )

    def test_generate_uses_china_endpoint(self):
        session = FakeSession(
            {
                "data": {"image_urls": ["https://example.com/image.png"]},
                "metadata": {"success_count": 1, "failed_count": 0},
                "base_resp": {"status_code": 0},
            }
        )
        client = MiniMaxImageClient(
            api_key="test-key",
            endpoint=minimax_image_endpoints["China"],
            session=session,
        )

        client.generate(prompt="A watercolor mountain", model="image-01")

        self.assertEqual(
            session.calls[0][0],
            "https://api.minimaxi.com/v1/image_generation",
        )

    def test_generate_reports_api_error(self):
        session = FakeSession(
            {
                "data": {"image_urls": []},
                "base_resp": {"status_code": 1004, "status_msg": "invalid key"},
            }
        )
        client = MiniMaxImageClient(api_key="test-key", session=session)

        with self.assertRaisesRegex(MiniMaxImageError, "invalid key"):
            client.generate(prompt="A watercolor mountain", model="image-01")

    def test_model_and_endpoint_registry(self):
        self.assertEqual(minimax_image_models, ["image-01", "image-01-live"])
        self.assertTrue(set(minimax_image_models).issubset(image_models))
        self.assertEqual(
            minimax_image_endpoints,
            {
                "Global": "https://api.minimax.io/v1/image_generation",
                "China": "https://api.minimaxi.com/v1/image_generation",
            },
        )


class ImageReferenceTests(unittest.TestCase):
    def test_save_image_reference_decodes_base64(self):
        content = b"generated-image"
        encoded = base64.b64encode(content).decode("ascii")

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "image.png"
            self.assertEqual(save_image_reference(encoded, str(path)), str(path))
            self.assertEqual(path.read_bytes(), content)

    @patch("image.image_generator.requests.get")
    def test_save_image_reference_downloads_url(self, get):
        response = Mock()
        response.content = b"downloaded-image"
        get.return_value = response

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "image.png"
            save_image_reference("https://example.com/image.png", str(path))

            get.assert_called_once_with("https://example.com/image.png", timeout=60)
            response.raise_for_status.assert_called_once_with()
            self.assertEqual(path.read_bytes(), b"downloaded-image")


if __name__ == "__main__":
    unittest.main()
