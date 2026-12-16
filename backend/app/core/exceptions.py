class AppError(Exception):
    def __init__(self, status_code: int, code: str, message: str):
        self.status_code = status_code
        self.code = code
        self.message = message
        super().__init__(self.message)


class AuthenticationError(AppError):
    def __init__(self, message: str = "Authentication failed"):
        super().__init__(401, "AUTHENTICATION_ERROR", message)


class UnauthorizedError(AppError):
    def __init__(self, message: str = "Insufficient permissions"):
        super().__init__(403, "UNAUTHORIZED", message)


class RateLimitError(AppError):
    def __init__(self):
        super().__init__(429, "RATE_LIMIT_EXCEEDED", "Too many requests")


class NotFoundError(AppError):
    def __init__(self, resource: str):
        super().__init__(404, "NOT_FOUND", f"{resource} not found")