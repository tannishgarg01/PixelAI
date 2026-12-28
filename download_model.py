
import torch
from diffusers import StableDiffusionInpaintPipeline

MODEL_ID = "stable-diffusion-v1-5/stable-diffusion-inpainting"

print("Loading downloaded model from Hugging Face cache...")

pipe = StableDiffusionInpaintPipeline.from_pretrained(
    MODEL_ID,
    torch_dtype=torch.float16,
    variant="fp16",
    safety_checker=None
)

print("Model loaded successfully!")

print("Moving model to GPU...")
pipe = pipe.to("cuda")

print("GPU:", torch.cuda.get_device_name(0))
print("Model ready for image editing!")
