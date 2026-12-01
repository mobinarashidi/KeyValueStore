from hashlib import sha256


def digest_key(secret: str) -> str:
    return sha256(secret.encode("utf-8")).hexdigest()
