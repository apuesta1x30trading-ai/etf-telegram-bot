import json
import os
from pathlib import Path

SUBSCRIPTIONS_FILE = Path(__file__).parent.parent / "subscriptions.json"

def load_subscriptions():
    """Carga las suscripciones desde el archivo JSON."""
    if SUBSCRIPTIONS_FILE.exists():
        try:
            with open(SUBSCRIPTIONS_FILE, "r") as f:
                data = json.load(f)
                return set(data.get("smartbuy", [])), set(data.get("senales", []))
        except Exception:
            pass
    return set(), set()

def save_subscriptions(smartbuy_users, senales_users):
    """Guarda las suscripciones en el archivo JSON."""
    data = {
        "smartbuy": list(smartbuy_users),
        "senales": list(senales_users)
    }
    try:
        with open(SUBSCRIPTIONS_FILE, "w") as f:
            json.dump(data, f, indent=2)
    except Exception as e:
        print(f"Error guardando suscripciones: {e}")

# Cargar al importar
smartbuy_users, senales_users = load_subscriptions()
print(f"✅ Suscripciones cargadas: {len(smartbuy_users)} smartbuy, {len(senales_users)} señales")
