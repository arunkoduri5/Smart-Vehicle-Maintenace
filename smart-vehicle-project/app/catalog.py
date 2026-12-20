import json
from pathlib import Path

CATALOG = json.loads((Path(__file__).resolve().parent.parent / 'catalog.json').read_text(encoding='utf-8'))
BY_ID = {item['id']: item for item in CATALOG}


def matching_model(brand, model):
    name = (brand.strip().casefold(), model.strip().casefold())
    return next((item['id'] for item in CATALOG
                 if (item['brand'].casefold(), item['model'].casefold()) == name), None)
