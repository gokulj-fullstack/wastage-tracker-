"""Adapter boundary. Export is NOT proof that a physical device applied changes."""
import csv, io, hashlib, json
from abc import ABC, abstractmethod

def digest(payload):
    return hashlib.sha256(json.dumps(payload,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()).hexdigest()

class DeviceAdapter(ABC):
    @abstractmethod
    def export(self,payload): ...
    def verify_acknowledgement(self,job,evidence):
        # Vendor adapters must override with actual trusted device readback.
        return False

class GenericCSV(DeviceAdapter):
    def export(self,payload):
        stream=io.StringIO()
        writer=csv.DictWriter(stream,fieldnames=["code","barcode","name","unit","price"])
        writer.writeheader()
        # Spreadsheet formula injection protection for human-facing generic import files.
        for row in payload:
            writer.writerow({k: ("'"+v if v.startswith(("=","+","-","@","\t","\r")) else v) for k,v in row.items()})
        return stream.getvalue()

ADAPTERS={"generic_csv":GenericCSV()}
