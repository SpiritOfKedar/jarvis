from io import BytesIO
from typing import Tuple

from PIL import Image, ImageDraw, ImageFont


def overlay_grid(
    image_bytes: bytes,
    grid_size: int = 100,
    line_color: Tuple[int, int, int, int] = (255, 0, 0, 128),
    label_color: Tuple[int, int, int] = (255, 0, 0),
    line_width: int = 1,
) -> bytes:
    image = Image.open(BytesIO(image_bytes)).convert("RGBA")
    width, height = image.size
    
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 12)
    except (OSError, IOError):
        try:
            font = ImageFont.truetype("arial.ttf", 12)
        except (OSError, IOError):
            font = ImageFont.load_default()
    
    for x in range(0, width, grid_size):
        draw.line([(x, 0), (x, height)], fill=line_color, width=line_width)
    
    for y in range(0, height, grid_size):
        draw.line([(0, y), (width, y)], fill=line_color, width=line_width)
    
    for x in range(0, width, grid_size):
        for y in range(0, height, grid_size):
            if x == 0 and y == 0:
                continue
            
            label = f"{x},{y}"
            label_x = x + 3
            label_y = y + 2
            
            bbox = draw.textbbox((label_x, label_y), label, font=font)
            draw.rectangle(
                [bbox[0] - 1, bbox[1] - 1, bbox[2] + 1, bbox[3] + 1],
                fill=(255, 255, 255, 180)
            )
            draw.text((label_x, label_y), label, fill=label_color, font=font)
    
    result = Image.alpha_composite(image, overlay)
    
    result_rgb = result.convert("RGB")
    output = BytesIO()
    result_rgb.save(output, format="PNG")
    return output.getvalue()


def resize_for_llm(
    image_bytes: bytes,
    max_dimension: int = 1920
) -> bytes:
    image = Image.open(BytesIO(image_bytes))
    width, height = image.size
    
    if width <= max_dimension and height <= max_dimension:
        return image_bytes
    
    ratio = min(max_dimension / width, max_dimension / height)
    new_width = int(width * ratio)
    new_height = int(height * ratio)
    
    resized = image.resize((new_width, new_height), Image.Resampling.LANCZOS)
    
    output = BytesIO()
    resized.save(output, format="PNG")
    return output.getvalue()


if __name__ == "__main__":
    test_image = Image.new("RGB", (500, 400), color=(240, 240, 240))
    draw = ImageDraw.Draw(test_image)
    draw.rectangle([50, 50, 200, 150], fill=(100, 150, 200))
    draw.text((100, 100), "Test Button", fill=(0, 0, 0))
    
    buf = BytesIO()
    test_image.save(buf, format="PNG")
    
    result = overlay_grid(buf.getvalue())
    
    with open("test_grid_output.png", "wb") as f:
        f.write(result)
    print("✓ Grid overlay test complete. Check 'test_grid_output.png'")
