import yfinance as yf
import pandas as pd
import time
from telegram import Update
from telegram.ext import ContextTypes, CommandHandler
from config import ETFS

# Almacenamiento en memoria
subscribed_users = set()
last_alert_level = {}

# Umbrales de drawdown desde máximos de 3 meses
THRESHOLDS = {
    "EUNL": {
        "leve": -5,
        "interesante": -10,
        "fuerte": -15,
        "excepcional": -20
    },
    "H4Z3": {
        "leve": -8,
        "interesante": -15,
        "fuerte": -20,
        "excepcional": -25
    }
}

def calculate_rsi(data: pd.DataFrame, period: int = 14) -> float:
    """Calcula el RSI de 14 periodos."""
    delta = data['Close'].diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
    rs = gain / loss
    rsi = 100 - (100 / (1 + rs))
    return float(rsi.iloc[-1])

def calculate_drawdown(data: pd.DataFrame) -> float:
    """Calcula el drawdown desde el máximo de los últimos 3 meses."""
    current_price = float(data['Close'].iloc[-1])
    max_price = float(data['High'].max())
    drawdown = ((current_price - max_price) / max_price) * 100
    return float(drawdown)

def calculate_ma_deviation(data: pd.DataFrame, period: int = 50) -> float:
    """Calcula la desviación del precio actual respecto a la MA50."""
    current_price = float(data['Close'].iloc[-1])
    ma50 = float(data['Close'].rolling(window=period).mean().iloc[-1])
    deviation = ((current_price - ma50) / ma50) * 100
    return float(deviation)

def get_opportunity_level(ticker_key: str, drawdown: float, rsi: float) -> tuple:
    """Determina el nivel de oportunidad."""
    thresholds = THRESHOLDS.get(ticker_key, THRESHOLDS["EUNL"])
    
    if drawdown <= thresholds["excepcional"]:
        level = "excepcional"
        emoji = "🔴"
    elif drawdown <= thresholds["fuerte"]:
        level = "fuerte"
        emoji = "🟠"
    elif drawdown <= thresholds["interesante"]:
        level = "interesante"
        emoji = "🟡"
    elif drawdown <= thresholds["leve"]:
        level = "leve"
        emoji = "🟢"
    else:
        level = "normal"
        emoji = "⚪"
    
    # Ajustar por RSI
    if rsi < 25 and level not in ["excepcional"]:
        level = "excepcional"
        emoji = "🔴"
    elif rsi < 30 and level not in ["excepcional", "fuerte"]:
        level = "fuerte"
        emoji = "🟠"
    
    return level, emoji

def get_etf_data(ticker: str, max_retries: int = 2) -> pd.DataFrame:
    """Obtiene datos históricos con reintentos y usando download() que es más estable."""
    for attempt in range(max_retries):
        try:
            # yf.download es más estable que Ticker().history()
            data = yf.download(ticker, period="3mo", progress=False, timeout=10)
            
            if data is not None and not data.empty:
                # Normalizar columnas (a veces vienen como MultiIndex)
                if isinstance(data.columns, pd.MultiIndex):
                    data.columns = data.columns.get_level_values(0)
                return data
            
            # Si está vacío, esperar y reintentar
            if attempt < max_retries - 1:
                time.sleep(2)
                
        except Exception as e:
            if attempt < max_retries - 1:
                time.sleep(2)
            else:
                raise e
    
    return pd.DataFrame()

async def smartbuy_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Activa o desactiva las alertas de compra inteligente."""
    chat_id = update.effective_chat.id
    
    if chat_id in subscribed_users:
        subscribed_users.remove(chat_id)
        await update.message.reply_text(
            "🔕 *Alertas de compra inteligente DESACTIVADAS.*\n"
            "Ya no recibirás avisos de oportunidades.",
            parse_mode="Markdown"
        )
    else:
        subscribed_users.add(chat_id)
        await update.message.reply_text(
            "🔔 *Alertas de compra inteligente ACTIVADAS.*\n\n"
            "Te avisaré cada 12 horas cuando detecte:\n"
            "• 🟢 Leve: -5% desde máximos\n"
            "• 🟡 Interesante: -10% desde máximos\n"
            "• 🟠 Fuerte: -15% desde máximos\n"
            "• 🔴 Excepcional: -20%+ desde máximos\n\n"
            "⚠️ _Solo un aviso por nivel hasta que el precio se recupere._",
            parse_mode="Markdown"
        )

async def estado_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Muestra el estado actual de oportunidades."""
    await update.message.reply_text("📊 Analizando oportunidades de compra...")
    
    mensaje = "📊 *ESTADO DE OPORTUNIDADES*\n\n"
    
    for ticker_key, etf_info in ETFS.items():
        ticker = etf_info["ticker_yf"]
        nombre = etf_info["nombre"]
        
        try:
            data = get_etf_data(ticker)
            
            if data.empty:
                mensaje += f"⚠️ *{ticker_key}*: Sin datos disponibles\n"
                mensaje += f"   _Posible rate limit de Yahoo Finance. Intenta en unos minutos._\n\n"
                continue
            
            current_price = float(data['Close'].iloc[-1])
            drawdown = calculate_drawdown(data)
            rsi = calculate_rsi(data)
            ma_dev = calculate_ma_deviation(data)
            
            level, emoji = get_opportunity_level(ticker_key, drawdown, rsi)
            
            # Texto descriptivo del nivel
            if level == "normal":
                desc = "Zona normal. Sigue tu DCA habitual."
            elif level == "leve":
                desc = "Corrección leve. Mantén tu plan."
            elif level == "interesante":
                desc = "El mercado está 'de oferta'. Considera un extra."
            elif level == "fuerte":
                desc = "Sobreventa clara. Buen momento para reforzar."
            else:
                desc = "¡Oportunidad excepcional! Pánico en el mercado."
            
            mensaje += f"{emoji} *{ticker_key}*: {drawdown:.1f}% desde máximos | RSI {rsi:.0f}\n"
            mensaje += f"   Precio: {current_price:.2f} EUR | vs MA50: {ma_dev:.1f}%\n"
            mensaje += f"   _{desc}_\n\n"
            
            # Pequeño delay para evitar rate limiting
            time.sleep(1)
            
        except Exception as e:
            mensaje += f"❌ *{ticker_key}*: Error\n"
            mensaje += f"   _{str(e)}_\n\n"
    
    await update.message.reply_text(mensaje, parse_mode="Markdown")

async def check_smart_buy_signals(context: ContextTypes.DEFAULT_TYPE):
    """Trabajo en segundo plano: analiza oportunidades y envía alertas."""
    if not subscribed_users:
        return
    
    for ticker_key, etf_info in ETFS.items():
        ticker = etf_info["ticker_yf"]
        nombre = etf_info["nombre"]
        
        try:
            data = get_etf_data(ticker)
            if data.empty:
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
                        f"📊 RSI: {rsi:.0f}\n\n"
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
