from enum import Enum


class Department(str, Enum):
    DERMATOLOGY = "Dermatology"
    RADIOLOGY = "Radiology"
    PRIMARY = "Primary"


class ItemStatus(str, Enum):
    OPEN = "Open"
    CLOSED = "Closed"


class RequestStatus(str, Enum):
    OPEN = "Open"
    CLOSED = "Closed"
