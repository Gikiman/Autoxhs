import requests

from config.settings import minimax_image_endpoints, minimax_image_models


class MiniMaxImageError(RuntimeError):
    """Raised when MiniMax cannot return generated images."""


class MiniMaxImageClient:
    def __init__(self, api_key, endpoint=None, timeout=120, session=None):
        self.api_key = api_key
        self.endpoint = endpoint or minimax_image_endpoints["Global"]
        self.timeout = timeout
        self.session = session or requests

    def generate(
        self,
        prompt,
        model="image-01",
        subject_reference=None,
        aspect_ratio=None,
        width=None,
        height=None,
        response_format="url",
        seed=None,
        n=1,
        prompt_optimizer=None,
    ):
        if not self.api_key:
            raise MiniMaxImageError("MiniMax API key is not configured")
        if model not in minimax_image_models:
            raise MiniMaxImageError("Unsupported MiniMax image model: {}".format(model))
        if response_format not in ("url", "base64"):
            raise MiniMaxImageError("response_format must be 'url' or 'base64'")

        payload = {
            "model": model,
            "prompt": prompt,
            "response_format": response_format,
            "n": n,
        }
        optional_fields = {
            "subject_reference": subject_reference,
            "aspect_ratio": aspect_ratio,
            "width": width,
            "height": height,
            "seed": seed,
            "prompt_optimizer": prompt_optimizer,
        }
        payload.update(
            {key: value for key, value in optional_fields.items() if value is not None}
        )

        try:
            response = self.session.post(
                self.endpoint,
                headers={"Authorization": "Bearer {}".format(self.api_key)},
                json=payload,
                timeout=self.timeout,
            )
            response.raise_for_status()
            body = response.json()
        except (requests.RequestException, ValueError) as exc:
            raise MiniMaxImageError("MiniMax image generation request failed") from exc

        base_response = body.get("base_resp") or {}
        status_code = base_response.get("status_code")
        if status_code not in (None, 0):
            message = base_response.get("status_msg") or "unknown API error"
            raise MiniMaxImageError("MiniMax image generation failed: {}".format(message))

        image_references = (body.get("data") or {}).get("image_urls")
        if not isinstance(image_references, list) or not image_references:
            raise MiniMaxImageError("MiniMax image generation returned no images")
        if not all(isinstance(item, str) and item for item in image_references):
            raise MiniMaxImageError("MiniMax image generation returned invalid image data")

        metadata = body.get("metadata") or {}
        if metadata.get("success_count") == 0:
            raise MiniMaxImageError("MiniMax image generation did not complete successfully")
        return image_references
