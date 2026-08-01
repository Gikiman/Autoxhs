import base64
import binascii
import requests
import os 


def save_image_reference(image_reference, path):
    if image_reference.startswith(("http://", "https://")):
        response = requests.get(image_reference, timeout=60)
        response.raise_for_status()
        image_content = response.content
    else:
        encoded = image_reference.split(",", 1)[-1] if image_reference.startswith("data:") else image_reference
        try:
            image_content = base64.b64decode("".join(encoded.split()), validate=True)
        except (binascii.Error, ValueError) as exc:
            raise ValueError("Invalid base64 image response") from exc

    with open(path, "wb") as file:
        file.write(image_content)
    return path


def get_image_openai(client,image_model,prompt,path):

    path = os.path.join(path,'dalle3.png')
    
    response = client.images.generate(
        model=image_model,
        prompt=prompt,
        n=1,
        size="1024x1024"
        )
    image_url = response.data[0].url

    saved_path = save_image_reference(image_url, path)
    print("图片内容生成成功")
    return saved_path

def get_image_langchain(client,prompt,path):

    path = os.path.join(path,'generated_image.png')
    
    image_url = client.get_image(prompt)

    return save_image_reference(image_url, path)
