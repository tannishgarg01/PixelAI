
import os
import base64
import torch

from io import BytesIO
from PIL import Image
from google import genai
from diffusers import StableDiffusionInpaintPipeline

VISION_MODEL = os.getenv("GEMINI_VISION_MODEL", "gemini-2.5-flash")
EMBEDDING_MODEL = os.getenv("GEMINI_EMBEDDING_MODEL", "gemini-embedding-001")

LOCAL_IMAGE_MODEL = "stable-diffusion-v1-5/stable-diffusion-inpainting"

_client = None
_inpaint_pipe = None


def client():
    global _client

    if _client is None:
        key = os.getenv("GEMINI_API_KEY")

        if not key:
            try:
                import streamlit as st
                key = st.secrets.get("GEMINI_API_KEY")
            except Exception:
                pass

        if not key:
            raise RuntimeError("GEMINI_API_KEY is missing.")

        _client = genai.Client(api_key=key)

    return _client


def caption_image(image_bytes, mime_type):
    response = client().models.generate_content(
        model=VISION_MODEL,
        contents=[
            {
                "inline_data": {
                    "mime_type": mime_type,
                    "data": base64.b64encode(image_bytes).decode("utf-8")
                }
            },
            "Describe visible contents in 2-4 factual sentences."
        ]
    )

    text = (getattr(response, "text", None) or "").strip()

    if not text:
        raise RuntimeError("Gemini returned an empty caption.")

    return text



def get_inpaint_pipeline():
    global _inpaint_pipe

    if _inpaint_pipe is None:
        print("Loading local Stable Diffusion Inpainting model...")

        _inpaint_pipe = StableDiffusionInpaintPipeline.from_pretrained(
            LOCAL_IMAGE_MODEL,
            torch_dtype=torch.float16,
            variant="fp16",
            safety_checker=None
        )

        _inpaint_pipe.enable_attention_slicing()
        _inpaint_pipe.enable_model_cpu_offload()

        print("Local image editing model ready.")

    return _inpaint_pipe




def edit_image(image_bytes, mime_type, instruction, mask_image=None):
    if not instruction or not instruction.strip():
        raise ValueError("Editing instruction cannot be empty.")

    original = Image.open(BytesIO(image_bytes)).convert("RGB")
    original_size = original.size

    # No manual mask required: make the entire image editable.
    if mask_image is None:
        mask_image = Image.new("L", original.size, 255)

    image = original.resize((512, 512), Image.Resampling.LANCZOS)

    mask = mask_image.convert("L").resize(
        (512, 512), Image.Resampling.NEAREST
    )

    # White = edit, Black = preserve
    mask = mask.point(lambda pixel: 255 if pixel > 127 else 0)

    pipe = get_inpaint_pipeline()

    result = pipe(
        prompt=instruction.strip(),
        image=image,
        mask_image=mask,
        num_inference_steps=20,
        guidance_scale=7.0,
        height=512,
        width=512
    ).images[0]

    result = result.resize(original_size, Image.Resampling.LANCZOS)

    output = BytesIO()
    result.save(output, format="PNG")

    return output.getvalue()



def embed_text(text, task_type="RETRIEVAL_DOCUMENT"):
    if not (text or "").strip():
        raise ValueError("Cannot create an embedding for empty text.")

    response = client().models.embed_content(
        model=EMBEDDING_MODEL,
        contents=text.strip(),
        config={
            "task_type": task_type,
            "output_dimensionality": 768
        }
    )

    embedding = getattr(response, "embeddings", None)

    if not embedding:
        raise RuntimeError("Gemini returned no embedding.")

    values = getattr(embedding[0], "values", None)

    if not values:
        raise RuntimeError("Gemini returned an empty embedding vector.")

    return [float(x) for x in values]
