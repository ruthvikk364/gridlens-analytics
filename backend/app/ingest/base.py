from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime


@dataclass
class RawReading:
    time: datetime
    meter_serial: str
    kwh_import: float | None = None
    kwh_export: float | None = None
    voltage_avg: float | None = None
    current_avg: float | None = None
    frequency: float | None = None
    power_factor: float | None = None


class IngestAdapter(ABC):
    @abstractmethod
    def parse(self, file_bytes: bytes) -> list[RawReading]:
        ...
