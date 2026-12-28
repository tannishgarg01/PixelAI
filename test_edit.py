from dotenv import load_dotenv
load_dotenv(override=True)

from services.gemini_service import edit_image

with open("cat.png", "rb") as f:
    data = f.read()

print("Sending request...")
try:
    result = edit_image(data, "image/png", "Make the background white")
    with open("edited.png", "wb") as f:
        f.write(result)
    print("SUCCESS: open edited.png")
except Exception as e:
    print("ERROR:", type(e).__name__, e)