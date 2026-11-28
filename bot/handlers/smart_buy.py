import yfinance as yf
import pandas as pd
from telegram import Update
from telegram.ext import ContextTypes, CommandHandler
from config import ETFS

# Almacenamiento en memoria de usuarios suscritos y estado de alertas
subscribed_users = set()
last_alert_level = {}  # {chat_id: {ticker_key: level}}

# Umbrales de drawdown desde máximos de 3 meses
THRESHOLDS = {
    "EUNL": {
        "leve": -5,      # -5% desde máximos
        "interesante": -10,
        "fuerte": -15,
        "excepcional": -20
    },
    "H4Z3": {
        "leve": -8,      # Emergentes son más volátiles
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
    current_price = data['Close'].iloc[-1]
    max_price = data['High'].max()
    drawdown = ((current_price - max_price) / max_price) * 100
    return float(drawdown)

def calculate_ma_deviation(data: pd.DataFrame, period: int = 50) -> float:
    """Calcula la desviación del precio actual respecto a la media móvil de 50 días."""
    current_price = data['Close'].iloc[-1]
    ma50 = data['Close'].rolling(window=period).mean().iloc[-1]
    deviation = ((current_price - ma50) / ma50) * 100
    return float(deviation)

def get_opportunity_level(ticker_key: str, drawdown: float, rsi: float) -> tuple:
    """Determina el nivel de oportunidad basado en drawdown y RSI."""
    thresholds = THRESHOLDS.get(ticker_key, THRESHOLDS["EUNL"])
    
    # Nivel por drawdown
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
    
    # Ajustar por RSI (si está en sobreventa, subir un nivel)
    if rsi < 25 and level != "excepcional":
        level = "excepcional"
        emoji = "🔴"
    elif rsi < 30 and level not in ["excepcional", "fuerte"]:
        level = "fuerte"
        emoji = "🟠"
    
    return level, emoji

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
            "Te avisaré cuando detecte:\n"
            "• 🟢 Leve: -5% desde máximos\n"
            "• 🟡 Interesante: -10% desde máximos\n"
            "• 🟠 Fuerte: -15% desde máximos\n"
            "• 🔴 Excepcional: -20%+ desde máximos\n\n"
            "⚠️ _Recibirás un aviso por nivel hasta que el precio se recupere._",
            parse_mode="Markdown"
        )

async def estado_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Muestra el estado actual de oportunidades sin esperar alertas."""
    await update.message.reply_text("📊 Analizando oportunidades de compra...")
    
    mensaje = "📊 *ESTADO DE OPORTUNIDADES*\n\n"
    
    for ticker_key, etf_info in ETFS.items():
        ticker = etf_info["ticker_yf"]
        nombre = etf_info["nombre"]
        
        try:
            data = yf.Ticker(ticker).history(period="3mo")
            if data.empty:
                mensaje += f"⚠️ {ticker_key}: Sin datos\n\n"
                continue
            
            current_price = float(data['Close'].iloc[-1])
            drawdown = calculate_drawdown(data)
            rsi = calculate_rsi(data)
            ma_dev = calculate_ma_deviation(data)
            
            level, emoji = get_opportunity_level(ticker_key, drawdown, rsi)
            
            mensaje += f"{emoji} *{ticker_key}*: {drawdown:.1f}% desde máximos | RSI {rsi:.0f}\n"
            mensaje += f"   Precio: {current_price:.2f} EUR\n"
            mensaje += f"   vs MA50: {ma_dev:.1f}%\n\n"
            
        except Exception as e:
            mensaje += f"❌ {ticker_key}: Error - {str(e)}\n\n"
    
    await update.message.reply_text(mensaje, parse_mode="Markdown")

async def check_smart_buy_signals(context: ContextTypes.DEFAULT_TYPE):
    """Trabajo en segundo plano: analiza oportunidades y envía alertas."""
    if not subscribed_users:
        return
    
    for ticker_key, etf_info in ETFS.items():
        ticker = etf_info["ticker_yf"]
        nombre = etf_info["nombre"]
        
        try:
            data = yf.Ticker(ticker).history(period="3mo")
            if data.empty:
                continue
            
            current_price = float(data['Close'].iloc[-1])
            drawdown = calculate_drawdown(data)
            rsi = calculate_rsi(data)
            
            level, emoji = get_opportunity_level(ticker_key, drawdown, rsi)
            
            # Solo enviar si el nivel es al menos "leve"
            if level == "normal":
                continue
            
            # Enviar solo si el nivel ha cambiado (evitar spam)
            for chat_id in list(subscribed_users):
                if chat_id not in last_alert_level:
                    last_alert_level[chat_id] = {}
                
                last_level = last_alert_level[chat_id].get(ticker_key, "normal")
                
                # Enviar si el nivel es igual o peor que el último
                level_order = ["normal", "leve", "interesante", "fuerte", "excepcional"]
                if level_order.index(level) >= level_order.index(last_level):
                    mensaje = (
                        f"{emoji} *OPORTUNIDAD DE COMPRA: {ticker_key}*\n"
                        f"_{nombre}_\n\n"
                        f"💰 Precio actual: {current_price:.2f} EUR\n"
                        f"📉 Caída desde máximos: {drawdown:.1f}%\n"
                        f"📊 RSI: {rsi:.0f}\n\n"
                        f"🎯 Nivel: *{level.upper()}*\n\n"
                        "⚠️ _Recuerda: Esto es análisis técnico, no consejo financiero._"
                    )
                    
                    try:
                        await context.bot.send_message(chat_id=chat_id, text=mensaje, parse_mode="Markdown")
                        last_alert_level[chat_id][ticker_key] = level
                    except Exception:
                        pass
        except Exception:
            pass
