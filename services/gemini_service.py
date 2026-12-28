
import os
import base64

from io import BytesIO
from PIL import Image
from google import genai
from google.genai import types

VISION_MODEL = os.getenv(
    "GEMINI_VISION_MODEL", "gemini-2.5-flash"
)

IMAGE_MODEL = os.getenv(
    "GEMINI_IMAGE_MODEL", "gemini-3.1-flash-image"
)

EMBEDDING_MODEL = os.getenv(
    "GEMINI_EMBEDDING_MODEL", "gemini-embedding-001"
)

_client = None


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
                    "data": base64.b64encode(
                        image_bytes
                    ).decode("utf-8")
                }
            },
            "Describe visible contents in 2-4 factual sentences."
        ]
    )

    text = (getattr(response, "text", None) or "").strip()

    if not text:
        raise RuntimeError("Gemini returned an empty caption.")

    return text


def edit_image(image_bytes, mime_type, instruction, mask_image=None):

    if not instruction or not instruction.strip():
        raise ValueError("Editing instruction cannot be empty.")

    original = Image.open(
        BytesIO(image_bytes)
    ).convert("RGB")

    contents = [
        types.Part.from_bytes(
            data=image_bytes,
            mime_type=mime_type
        )
    ]

    prompt = (
        "Edit the provided image according to these instructions: "
        + instruction.strip()
        + ". Preserve the original composition, identity, and details "
          "unless the requested edit requires changing them. "
          "Return the edited image."
    )

    if mask_image is not None:
        mask = mask_image.convert("L").resize(
            original.size,
            Image.Resampling.NEAREST
        )

        mask_buffer = BytesIO()
        mask.save(mask_buffer, format="PNG")

        contents.append(
            types.Part.from_bytes(
                data=mask_buffer.getvalue(),
                mime_type="image/png"
            )
        )

        prompt += (
            " The second image is a black-and-white editing mask. "
            "White areas indicate the requested editable region; "
            "black areas should be preserved as much as possible."
        )

    contents.append(prompt)

    response = client().models.generate_content(
        model=IMAGE_MODEL,
        contents=contents,
        config=types.GenerateContentConfig(
            response_modalities=["TEXT", "IMAGE"]
        )
    )

    if not response.candidates:
        raise RuntimeError("Gemini returned no image candidates.")

    for candidate in response.candidates:
        for part in candidate.content.parts:
            if part.inline_data and part.inline_data.data:
                edited = Image.open(
                    BytesIO(part.inline_data.data)
                ).convert("RGB")

                output = BytesIO()
                edited.save(output, format="PNG")

                return output.getvalue()

    raise RuntimeError(
        "Gemini did not return an edited image. "
        "Try another instruction or check model availability."
    )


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
