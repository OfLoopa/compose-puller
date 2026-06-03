from cryptography.fernet import Fernet, InvalidToken


class SecretBox:
    def __init__(self, key: str | None):
        if not key:
            raise RuntimeError("UPDATE_CENTER_SECRET_KEY is required")
        self.fernet = Fernet(key.encode())

    def encrypt(self, value: str) -> str:
        return self.fernet.encrypt(value.encode()).decode()

    def decrypt(self, value: str) -> str:
        try:
            return self.fernet.decrypt(value.encode()).decode()
        except InvalidToken as exc:
            raise RuntimeError("Cannot decrypt secret with current UPDATE_CENTER_SECRET_KEY") from exc
