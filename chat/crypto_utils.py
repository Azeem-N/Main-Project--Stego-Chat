import base64
import os
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.backends import default_backend

backend = default_backend()


def derive_key(password: str, salt: bytes):
    """
    Derive a 256-bit AES key from password using PBKDF2
    """
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,  # 256-bit key
        salt=salt,
        iterations=100000,
        backend=backend
    )
    return kdf.derive(password.encode())


def encrypt_message(plain_text: str, password: str):
    """
    Encrypt message using AES-256-CBC
    """
    salt = os.urandom(16)
    iv = os.urandom(16)

    key = derive_key(password, salt)

    cipher = Cipher(
        algorithms.AES(key),
        modes.CBC(iv),
        backend=backend
    )
    encryptor = cipher.encryptor()

    # Padding (PKCS7)
    padding_length = 16 - (len(plain_text.encode()) % 16)
    padded_text = plain_text + chr(padding_length) * padding_length

    cipher_text = encryptor.update(padded_text.encode()) + encryptor.finalize()

    encrypted_data = base64.b64encode(
        salt + iv + cipher_text
    ).decode()

    return encrypted_data


def decrypt_message(encrypted_text: str, password: str):
    """
    Decrypt AES-256-CBC encrypted message with padding validation
    """
    encrypted_data = base64.b64decode(encrypted_text.encode())

    salt = encrypted_data[:16]
    iv = encrypted_data[16:32]
    cipher_text = encrypted_data[32:]

    key = derive_key(password, salt)

    cipher = Cipher(
        algorithms.AES(key),
        modes.CBC(iv),
        backend=backend
    )
    decryptor = cipher.decryptor()

    padded_plain_text = decryptor.update(cipher_text) + decryptor.finalize()

    # ----- IMPORTANT PADDING VALIDATION -----
    padding_length = padded_plain_text[-1]

    # Padding length must be between 1 and 16
    if padding_length < 1 or padding_length > 16:
        raise ValueError("Invalid padding")

    # All padding bytes must have same value
    if padded_plain_text[-padding_length:] != bytes([padding_length]) * padding_length:
        raise ValueError("Invalid padding")

    plain_text = padded_plain_text[:-padding_length].decode()
    return plain_text

