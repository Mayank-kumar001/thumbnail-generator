import base64

from cloudflare import Cloudflare
from config import CLOUDFLARE_API_TOKEN, CLOUDFLARE_ACCOUNT_ID

client = Cloudflare(
    api_token=CLOUDFLARE_API_TOKEN
)


def generate_thumbnail(prompt: str, style_prompt: str, headshot_url: str) -> bytes:
    """
    Generates a thumbnail using the Cloudflare API.
    Pass the headshot URL directly as an input_image.
    Return raw PNG bytes
    """

    full_prompt =( 
        f"{style_prompt} \n\n"
        f"User request: {prompt}\n\n"
        "IMPORTANT: The generated thumbnail MUST prominently feature the person."
        " shown in the provided refrence headshot photo.keep their likeness accurate."
        )

    response = client.post(
        f"/accounts/{CLOUDFLARE_ACCOUNT_ID}/ai/run/@cf/black-forest-labs/flux-1-schnell",
        cast_to=object,
        body={"prompt": full_prompt},
    )
    if not isinstance(response, dict):
        raise RuntimeError("Cloudflare returned an unexpected response.")

    result = response.get("result")
    if not isinstance(result, dict) or not isinstance(result.get("image"), str):
        raise RuntimeError("Cloudflare response did not contain a generated image.")

    image_bytes = base64.b64decode(result["image"], validate=True)
    if not image_bytes:
        raise RuntimeError("Cloudflare returned an empty thumbnail.")

    return image_bytes