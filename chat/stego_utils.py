from PIL import Image


def _to_binary(data):
    return ''.join(format(ord(char), '08b') for char in data)


def _from_binary(binary_data):
    chars = [binary_data[i:i+8] for i in range(0, len(binary_data), 8)]
    return ''.join(chr(int(char, 2)) for char in chars)


def embed_message(image_path, secret_message, output_path):
    """
    Embed secret message into image using LSB
    """
    image = Image.open(image_path)
    image = image.convert("RGB")
    pixels = list(image.getdata())

    binary_message = _to_binary(secret_message) + '1111111111111110'  # EOF marker
    msg_index = 0

    new_pixels = []

    for pixel in pixels:
        r, g, b = pixel

        if msg_index < len(binary_message):
            r = (r & ~1) | int(binary_message[msg_index])
            msg_index += 1
        if msg_index < len(binary_message):
            g = (g & ~1) | int(binary_message[msg_index])
            msg_index += 1
        if msg_index < len(binary_message):
            b = (b & ~1) | int(binary_message[msg_index])
            msg_index += 1

        new_pixels.append((r, g, b))

    if msg_index < len(binary_message):
        raise ValueError("Image too small to hold message")

    image.putdata(new_pixels)
    image.save(output_path)


def extract_message(image_path):
    """
    Extract hidden message from image
    """
    image = Image.open(image_path)
    pixels = list(image.getdata())

    binary_data = ""

    for pixel in pixels:
        for color in pixel[:3]:
            binary_data += str(color & 1)

            if binary_data.endswith('1111111111111110'):
                binary_data = binary_data[:-16]
                return _from_binary(binary_data)

    raise ValueError("No hidden message found")
