from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives import serialization
from pathlib import Path

KEY_PATH = Path(__file__).parent.parent / "snowflake_key.p8"

key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

KEY_PATH.write_bytes(
    key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
)
print(f"Private key saved to: {KEY_PATH}")

pub_pem = key.public_key().public_bytes(
    encoding=serialization.Encoding.PEM,
    format=serialization.PublicFormat.SubjectPublicKeyInfo,
).decode()

inner = "".join(pub_pem.strip().splitlines()[1:-1])

print("\n--- Run this in your Snowflake worksheet ---")
print(f"ALTER USER SCHECTERM SET RSA_PUBLIC_KEY='{inner}';")
print("--------------------------------------------")
