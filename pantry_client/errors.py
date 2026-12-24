"""Errors thrown by the Pantry client."""


class PantryError(Exception):
    def __init__(self, message, status=0, code=None, request_id=None):
        super().__init__(message)
        self.message = message
        self.status = status
        self.code = code
        self.request_id = request_id

    def __repr__(self):
        return f"PantryError(status={self.status}, code={self.code!r}, message={self.message!r})"
