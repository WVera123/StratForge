import base64
import json
import os

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

# Asymmetric encryption of Kraken keys (research document 6.3.6): the API
# encrypts with the public key, only the worker can decrypt with the private
# key. Hybrid: a random AES-256-GCM key encrypts the payload, RSA-OAEP wraps
# that AES key.
FORMAT_VERSION = b"\x01"
RSA_KEY_BITS = 3072
AES_NONCE_BYTES = 12

_OAEP = padding.OAEP(mgf=padding.MGF1(algorithm=hashes.SHA256()), algorithm=hashes.SHA256(), label=None)


def generate_keypair() -> tuple[bytes, bytes]:
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=RSA_KEY_BITS)
    private_pem = private_key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption(),
    )
    public_pem = private_key.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    return private_pem, public_pem


def encrypt_credentials(public_pem: bytes, api_key: str, api_secret: str) -> str:
    public_key = serialization.load_pem_public_key(public_pem)
    aes_key = AESGCM.generate_key(bit_length=256)
    nonce = os.urandom(AES_NONCE_BYTES)
    payload = json.dumps({"key": api_key, "secret": api_secret}).encode()

    ciphertext = AESGCM(aes_key).encrypt(nonce, payload, FORMAT_VERSION)
    wrapped_key = public_key.encrypt(aes_key, _OAEP)

    return base64.b64encode(FORMAT_VERSION + wrapped_key + nonce + ciphertext).decode()


def decrypt_credentials(private_pem: bytes, blob: str) -> tuple[str, str]:
    private_key = serialization.load_pem_private_key(private_pem, password=None)
    raw = base64.b64decode(blob)

    if raw[:1] != FORMAT_VERSION:
        raise ValueError("Unknown credential format.")

    wrapped_length = private_key.key_size // 8
    wrapped_key = raw[1:1 + wrapped_length]
    nonce = raw[1 + wrapped_length:1 + wrapped_length + AES_NONCE_BYTES]
    ciphertext = raw[1 + wrapped_length + AES_NONCE_BYTES:]

    aes_key = private_key.decrypt(wrapped_key, _OAEP)
    payload = json.loads(AESGCM(aes_key).decrypt(nonce, ciphertext, FORMAT_VERSION))

    return payload["key"], payload["secret"]
