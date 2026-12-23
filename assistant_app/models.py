from dataclasses import asdict, dataclass

@dataclass
class Evidence:
    id: str
    source: str
    title: str
    text: str
    url: str
    updated: str = ""

    def serialize(self):
        return asdict(self)
