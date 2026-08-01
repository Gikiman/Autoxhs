text_models = ["gpt-4-0125-preview","gpt-3.5-turbo-0125"]
minimax_image_models = ["image-01", "image-01-live"]
image_models = ["dall-e-3", "dall-e-2"] + minimax_image_models

minimax_image_endpoints = {
    "Global": "https://api.minimax.io/v1/image_generation",
    "China": "https://api.minimaxi.com/v1/image_generation",
}
