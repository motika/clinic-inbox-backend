class ClinicInboxError(Exception):
    """Base exception for all domain errors."""


class RequestNotFoundError(ClinicInboxError):
    def __init__(self, request_id: str) -> None:
        super().__init__(f"Patient request '{request_id}' not found.")
        self.request_id = request_id


class PatientRequestItemNotFoundError(ClinicInboxError):
    def __init__(self, item_id: str) -> None:
        super().__init__(f"Patient request item '{item_id}' not found.")
        self.item_id = item_id
