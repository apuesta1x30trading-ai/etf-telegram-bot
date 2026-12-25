import json
from pathlib import Path

SUBSCRIPTIONS_FILE = Path(__file__).parent.parent / "subscriptions.json"
ALERTS_FILE = Path(__file__).parent.parent / "alerts.json"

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

def load_alerts():
    """Carga las alertas manuales desde el archivo JSON."""
    if ALERTS_FILE.exists():
        try:
            with open(ALERTS_FILE, "r") as f:
                return json.load(f)
        except Exception:
            pass
    return {}

def save_alerts(active_alerts):
    """Guarda las alertas manuales en el archivo JSON."""
    try:
        with open(ALERTS_FILE, "w") as f:
            json.dump(active_alerts, f, indent=2)
    except Exception as e:
        print(f"Error guardando alertas: {e}")

# Cargar al importar el módulo
smartbuy_users, senales_users = load_subscriptions()
active_alerts = load_alerts()
print(f"✅ Datos cargados: {len(smartbuy_users)} smartbuy, {len(senales_users)} señales, {len(active_alerts)} alertas")
