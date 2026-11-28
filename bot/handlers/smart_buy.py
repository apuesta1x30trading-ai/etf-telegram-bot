import yfinance as yf
import pandas as pd
import requests
import os
import time
from telegram import Update
from telegram.ext import ContextTypes, CommandHandler
from config import ETFS

# Almacenamiento en memoria
subscribed_users = set()
last_alert_level = {}

THRESHOLDS = {
    "EUNL": {"leve": -5, "interesante": -10, "fuerte": -15, "excepcional": -20},
    "H4Z3": {"leve": -8, "interesante": -15, "fuerte": -20, "excepcional": -25}
}

EODHD_API_KEY = os.getenv("EODHD_API_KEY", "")

def calculate_rsi(data, period=14):
    delta = data['Close'].diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
    rs = gain / loss
    rsi = 100 - (100 / (1 + rs))
    return float(rsi.iloc[-1])

def calculate_drawdown(data):
    current_price = float(data['Close'].iloc[-1])
    max_price = float(data['High'].max())
    drawdown = ((current_price - max_price) / max_price) * 100
    return float(drawdown)

def calculate_ma_deviation(data, period=50):
    current_price = float(data['Close'].iloc[-1])
    ma50 = float(data['Close'].rolling(window=period).mean().iloc[-1])
    deviation = ((current_price - ma50) / ma50) * 100
    return float(deviation)

def get_opportunity_level(ticker_key, drawdown, rsi):
    thresholds = THRESHOLDS.get(ticker_key, THRESHOLDS["EUNL"])
    
    if drawdown <= thresholds["excepcional"]:
        level, emoji = "excepcional", "🔴"
    elif drawdown <= thresholds["fuerte"]:
        level, emoji = "fuerte", "🟠"
    elif drawdown <= thresholds["interesante"]:
        level, emoji = "interesante", "🟡"
    elif drawdown <= thresholds["leve"]:
        level, emoji = "leve", "🟢"
    else:
        level, emoji = "normal", "⚪"
    
    if rsi < 25 and level != "excepcional":
        level, emoji = "excepcional", "🔴"
    elif rsi < 30 and level not in ["excepcional", "fuerte"]:
        level, emoji = "fuerte", "🟠"
    
    return level, emoji

def get_etf_data_yfinance(ticker, max_retries=3):
    """Intenta obtener datos de Yahoo Finance con múltiples reintentos."""
    for attempt in range(max_retries):
        try:
            # Método 1: yf.download()
            data = yf.download(ticker, period="3mo", progress=False, timeout=15)
            if data is not None and not data.empty:
                if isinstance(data.columns, pd.MultiIndex):
                    data.columns = data.columns.get_level_values(0)
                return data, "yfinance"
            
            # Método 2: Ticker().history()
            if attempt == 0:
                t = yf.Ticker(ticker)
                data2 = t.history(period="3mo")
                if data2 is not None and not data2.empty:
                    return data2, "yfinance_ticker"
            
            if attempt < max_retries - 1:
                time.sleep(3)
        except Exception as e:
            if attempt < max_retries - 1:
                time.sleep(3)
            else:
                raise e
    return None, None

def get_etf_data_eodhd(ticker):
    """Fallback: obtener datos de EOD Historical Data."""
    if not EODHD_API_KEY:
        return None
    
    try:
        # Probar diferentes formatos
        symbols_to_try = [f"{ticker}.XETRA", f"{ticker}.L", ticker]
        
        for symbol in symbols_to_try:
            url = f"https://eodhd.com/api/eod/{symbol}"
            params = {
                "api_token": EODHD_API_KEY,
                "period": "d",
                "fmt": "json"
            }
            
            response = requests.get(url, params=params, timeout=15)
            
            if response.status_code == 200:
                data = response.json()
                if isinstance(data, list) and len(data) > 0:
                    # Convertir a DataFrame
                    df = pd.DataFrame(data)
                    df['date'] = pd.to_datetime(df['date'])
                    df.set_index('date', inplace=True)
                    df = df.rename(columns={'close': 'Close', 'high': 'High', 'low': 'Low', 'open': 'Open'})
                    return df, "eodhd"
    except Exception:
        pass
    
    return None, None

def get_etf_data(ticker):
    """Obtiene datos intentando primero yfinance, luego EODHD."""
    # Intentar yfinance
    data, source = get_etf_data_yfinance(ticker)
    if data is not None and not data.empty:
        return data, source
    
    # Fallback a EODHD
    # Limpiar ticker para EODHD
    clean_ticker = ticker.replace(".DE", "").replace(".L", "")
    data, source = get_etf_data_eodhd(clean_ticker)
    if data is not None and not data.empty:
        return data, source
    
    return None, None

async def smartbuy_cmd(update, context):
    chat_id = update.effective_chat.id
    if chat_id in subscribed_users:
        subscribed_users.remove(chat_id)
        await update.message.reply_text("🔕 *Alertas de compra inteligente DESACTIVADAS.*", parse_mode="Markdown")
    else:
        subscribed_users.add(chat_id)
        await update.message.reply_text(
            "🔔 *Alertas de compra inteligente ACTIVADAS.*\n\n"
            "Te avisaré cada 12 horas cuando detecte:\n"
            "• 🟢 Leve: -5% desde máximos\n"
            "• 🟡 Interesante: -10%\n"
            "• 🟠 Fuerte: -15%\n"
            "• 🔴 Excepcional: -20%+\n\n"
            "⚠️ _Solo un aviso por nivel hasta que el precio se recupere._",
            parse_mode="Markdown"
        )

async def estado_cmd(update, context):
    await update.message.reply_text("📊 Analizando oportunidades de compra...")
    mensaje = "📊 *ESTADO DE OPORTUNIDADES*\n\n"
    
    for ticker_key, etf_info in ETFS.items():
        ticker = etf_info["ticker_yf"]
        try:
            data, source = get_etf_data(ticker)
            
            if data is None or data.empty:
                mensaje += f"❌ *{ticker_key}*: Sin datos\n"
                mensaje += f"   _Ni Yahoo Finance ni EODHD pudieron obtener datos._\n\n"
                continue
            
            current_price = float(data['Close'].iloc[-1])
            drawdown = calculate_drawdown(data)
            rsi = calculate_rsi(data)
            ma_dev = calculate_ma_deviation(data)
            level, emoji = get_opportunity_level(ticker_key, drawdown, rsi)
            
            descs = {
                "normal": "Zona normal. Sigue tu DCA habitual.",
                "leve": "Corrección leve. Mantén tu plan.",
                "interesante": "El mercado está 'de oferta'. Considera un extra.",
                "fuerte": "Sobreventa clara. Buen momento para reforzar.",
                "excepcional": "¡Oportunidad excepcional! Pánico en el mercado."
            }
            
            fuente = f"(fuente: {source})"
            mensaje += f"{emoji} *{ticker_key}* {fuente}\n"
            mensaje += f"   {drawdown:.1f}% desde máximos | RSI {rsi:.0f}\n"
            mensaje += f"   Precio: {current_price:.2f} EUR | vs MA50: {ma_dev:.1f}%\n"
            mensaje += f"   _{descs.get(level, '')}_\n\n"
            time.sleep(1)
        except Exception as e:
            mensaje += f"❌ *{ticker_key}*: Error\n"
            mensaje += f"   _{str(e)}_\n\n"
    
    await update.message.reply_text(mensaje, parse_mode="Markdown")

async def check_smart_buy_signals(context):
    if not subscribed_users:
        return
    
    for ticker_key, etf_info in ETFS.items():
        ticker = etf_info["ticker_yf"]
        nombre = etf_info["nombre"]
        try:
            data, source = get_etf_data(ticker)
            if data is None or data.empty:
                continue
            
            current_price = float(data['Close'].iloc[-1])
            drawdown = calculate_drawdown(data)
            rsi = calculate_rsi(data)
            level, emoji = get_opportunity_level(ticker_key, drawdown, rsi)
            
            if level == "normal":
                continue
            
            for chat_id in list(subscribed_users):
                if chat_id not in last_alert_level:
                    last_alert_level[chat_id] = {}
                
                last_level = last_alert_level[chat_id].get(ticker_key, "normal")
                level_order = ["normal", "leve", "interesante", "fuerte", "excepcional"]
                
                if level_order.index(level) >= level_order.index(last_level):
                    mensaje = (
                        f"{emoji} *OPORTUNIDAD DE COMPRA: {ticker_key}*\n"
                        f"_{nombre}_\n\n"
                        f"💰 Precio actual: {current_price:.2f} EUR\n"
                        f"📉 Caída desde máximos: {drawdown:.1f}%\n"
                        f"📊 RSI: {rsi:.0f}\n"
                        f"📡 Fuente: {source}\n\n"
                        f"🎯 Nivel: *{level.upper()}*\n\n"
                        "⚠️ _Análisis técnico, no consejo financiero._"
                    )
                    try:
                        await context.bot.send_message(chat_id=chat_id, text=mensaje, parse_mode="Markdown")
                        last_alert_level[chat_id][ticker_key] = level
                    except Exception:
                        pass
            time.sleep(1)
        except Exception:
            pass
