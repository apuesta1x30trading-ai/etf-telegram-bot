import yfinance as yf
import pandas as pd
import requests
import os
import time
import json
from datetime import datetime, timezone
from pathlib import Path
from telegram import Update
from telegram.ext import ContextTypes, CommandHandler
from config import ETFS
from services.subscriptions import smartbuy_users, save_subscriptions, senales_users

EODHD_API_KEY = os.getenv("EODHD_API_KEY", "")

THRESHOLDS = {
    "EUNL": {"leve": -5, "interesante": -10, "fuerte": -15, "excepcional": -20},
    "H4Z3": {"leve": -8, "interesante": -15, "fuerte": -20, "excepcional": -25}
}

# --- Helpers para persistencia del estado diario ---
DAILY_STATE_FILE = Path(__file__).parent.parent.parent / "daily_state.json"

def _load_daily_state():
    if DAILY_STATE_FILE.exists():
        try:
            with open(DAILY_STATE_FILE, "r") as f:
                return json.load(f)
        except Exception:
            pass
    return {}

def _save_daily_state(state):
    try:
        with open(DAILY_STATE_FILE, "w") as f:
            json.dump(state, f)
    except Exception as e:
        print(f"Error guardando daily_state: {e}")

# --- Cálculos técnicos ---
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

def get_opportunity_level(ticker_key, drawdown, rsi):
    thresholds = THRESHOLDS.get(ticker_key, THRESHOLDS["EUNL"])
    
    if drawdown <= thresholds["excepcional"]:
        level, emoji = "EXCEPCIONAL 🔴", "🔴"
    elif drawdown <= thresholds["fuerte"]:
        level, emoji = "FUERTE 🟠", "🟠"
    elif drawdown <= thresholds["interesante"]:
        level, emoji = "INTERESANTE 🟡", "🟡"
    elif drawdown <= thresholds["leve"]:
        level, emoji = "LEVE 🟢", "🟢"
    else:
        level, emoji = "NORMAL ⚪", "⚪"
    
    if rsi < 25 and "EXCEPCIONAL" not in level:
        level, emoji = "EXCEPCIONAL 🔴", "🔴"
    elif rsi < 30 and level not in ["EXCEPCIONAL 🔴", "FUERTE 🟠"]:
        level, emoji = "FUERTE 🟠", "🟠"
    
    return level, emoji

# --- Obtención de datos ---
def get_etf_data(ticker):
    try:
        data = yf.download(ticker, period="3mo", progress=False, timeout=15)
        if data is not None and not data.empty:
            if isinstance(data.columns, pd.MultiIndex):
                data.columns = data.columns.get_level_values(0)
            return data
    except:
        pass
    
    if EODHD_API_KEY:
        clean_ticker = ticker.replace(".DE", "").replace(".L", "")
        symbols_to_try = [f"{clean_ticker}.XETRA", f"{clean_ticker}.L", clean_ticker]
        
        for symbol in symbols_to_try:
            try:
                url = f"https://eodhd.com/api/eod/{symbol}"
                params = {"api_token": EODHD_API_KEY, "period": "d", "fmt": "json"}
                response = requests.get(url, params=params, timeout=15)
                
                if response.status_code == 200:
                    data_json = response.json()
                    if isinstance(data_json, list) and len(data_json) > 0:
                        df = pd.DataFrame(data_json)
                        df['date'] = pd.to_datetime(df['date'])
                        df.set_index('date', inplace=True)
                        df = df.rename(columns={'close': 'Close', 'high': 'High', 'low': 'Low', 'open': 'Open'})
                        return df
            except:
                pass
    
    return None

def get_news(ticker):
    try:
        data = yf.Ticker(ticker)
        news_list = data.news
        
        if not news_list:
            return []
        
        relevant_news = []
        for news in news_list[:5]:
            title = news.get('title', '')
            link = news.get('link', '')
            
            if title and link:
                relevant_news.append({'title': title, 'link': link})
        
        return relevant_news[:2]
    except:
        return []

# --- Construcción del mensaje ---
def build_summary_message():
    mensaje = "📊 *RESUMEN DIARIO SMART BUY*\n"
    mensaje += f"_{datetime.now().strftime('%d/%m/%Y %H:%M')}_\n\n"
    
    for ticker_key, etf_info in ETFS.items():
        ticker = etf_info["ticker_yf"]
        nombre = etf_info["nombre"]
        
        mensaje += "━━━━━━━━━━━━━━━━━━━━\n"
        mensaje += f"*{ticker_key}* - {nombre}\n\n"
        
        data = get_etf_data(ticker)
        
        if data is None or data.empty:
            mensaje += "⚠️ Sin datos disponibles\n\n"
            continue
        
        current_price = float(data['Close'].iloc[-1])
        prev_close = float(data['Close'].iloc[-2]) if len(data) > 1 else current_price
        daily_change = ((current_price - prev_close) / prev_close) * 100
        drawdown = calculate_drawdown(data)
        rsi = calculate_rsi(data)
        level, emoji = get_opportunity_level(ticker_key, drawdown, rsi)
        
        emoji_change = "📈" if daily_change > 0 else "📉" if daily_change < 0 else "➖"
        
        mensaje += f"💰 Precio: {current_price:.2f} EUR\n"
        mensaje += f"{emoji_change} Hoy: {daily_change:+.2f}%\n"
        mensaje += f"📉 Desde máx. 3M: {drawdown:.1f}%\n"
        mensaje += f"📊 RSI: {rsi:.0f}\n\n"
        mensaje += f"🎯 Nivel: *{level}*\n\n"
        
        news = get_news(ticker)
        if news:
            mensaje += "📰 *Noticias:*\n"
            for i, n in enumerate(news, 1):
                titulo_corto = n['title'][:70] + "..." if len(n['title']) > 70 else n['title']
                mensaje += f"{i}. {titulo_corto}\n"
                mensaje += f"   🔗 [Leer]({n['link']})\n"
            mensaje += "\n"
        else:
            mensaje += "📰 Sin noticias destacadas\n\n"
    
    mensaje += "━━━━━━━━━━━━━━━━━━━━\n"
    mensaje += "⚠️ _Análisis técnico, no consejo financiero._"
    
    return mensaje

# --- Función de envío (reutilizada) ---
async def _send_to_targets(context, mensaje):
    """Envía el mensaje a todos los destinatarios configurados."""
    targets = set(smartbuy_users)
    env_chat_id = os.getenv("SMARTBUY_CHAT_ID", "")
    if env_chat_id:
        try:
            targets.add(int(env_chat_id))
        except ValueError:
            pass

    print(f"📤 _send_to_targets: targets={targets}, smartbuy_users={smartbuy_users}, env={env_chat_id}")

    if not targets:
        print("⚠️ _send_to_targets: sin destinatarios")
        return 0

    print(f"📤 Enviando a {len(targets)} destinatarios")
    enviados = 0
    for chat_id in list(targets):
        try:
            await context.bot.send_message(
                chat_id=chat_id,
                text=mensaje,
                parse_mode="Markdown",
                disable_web_page_preview=True
            )
            print(f"✅ Enviado a {chat_id}")
            enviados += 1
        except Exception as e:
            print(f"❌ Error enviando a {chat_id}: {e}")
    return enviados

# --- Comandos ---
async def smartbuy_cmd(update, context):
    chat_id = update.effective_chat.id
    
    if chat_id in smartbuy_users:
        smartbuy_users.remove(chat_id)
        save_subscriptions(smartbuy_users, senales_users)
        await update.message.reply_text("🔕 *Alertas de compra inteligente DESACTIVADAS.*", parse_mode="Markdown")
    else:
        smartbuy_users.add(chat_id)
        save_subscriptions(smartbuy_users, senales_users)
        await update.message.reply_text(
            "🔔 *Alertas de compra inteligente ACTIVADAS.*\n\n"
            "Recibirás un resumen diario a las 19:00 CET con:\n"
            "• Precio y variación de EUNL y H4Z3\n"
            "• Drawdown desde máximos de 3 meses\n"
            "• RSI y nivel de oportunidad\n"
            "• Noticias relevantes\n\n"
            "⚠️ _Análisis técnico, no consejo financiero._",
            parse_mode="Markdown"
        )

async def send_daily_summary(context: ContextTypes.DEFAULT_TYPE):
    """Versión directa (para /testauto)."""
    print("🧪 send_daily_summary: llamado manualmente")
    mensaje = build_summary_message()
    await _send_to_targets(context, mensaje)

async def daily_summary_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Comando manual /resumen."""
    await update.message.reply_text("📊 Generando resumen...")
    
    mensaje = build_summary_message()
    
    await update.message.reply_text(
        mensaje, 
        parse_mode="Markdown", 
        disable_web_page_preview=True
    )

async def estado_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Comando manual /estado."""
    await update.message.reply_text("📊 Analizando oportunidades...")
    
    mensaje = "📊 *ESTADO DE OPORTUNIDADES*\n\n"
    
    for ticker_key, etf_info in ETFS.items():
        ticker = etf_info["ticker_yf"]
        
        try:
            data = get_etf_data(ticker)
            
            if data is None or data.empty:
                mensaje += f"⚠️ *{ticker_key}*: Sin datos\n\n"
                continue
            
            current_price = float(data['Close'].iloc[-1])
            drawdown = calculate_drawdown(data)
            rsi = calculate_rsi(data)
            level, emoji = get_opportunity_level(ticker_key, drawdown, rsi)
            
            mensaje += f"{emoji} *{ticker_key}*: {drawdown:.1f}% desde máximos | RSI {rsi:.0f}\n"
            mensaje += f"   Precio: {current_price:.2f} EUR\n"
            mensaje += f"   Nivel: *{level}*\n\n"
            time.sleep(1)
        except Exception as e:
            mensaje += f"❌ *{ticker_key}*: Error - {str(e)}\n\n"
    
    await update.message.reply_text(mensaje, parse_mode="Markdown")

async def test_auto_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Simula el envío automático para verificar que funciona."""
    await update.message.reply_text(
        "🧪 *Simulando envío automático...*\n\n"
        "_Espera unos segundos, estoy generando el resumen como si fueran las 19:00._",
        parse_mode="Markdown"
    )
    
    await send_daily_summary(context)
    
    await update.message.reply_text(
        "✅ *Simulación completada.*\n\n"
        "_Si te ha llegado el resumen arriba, el envío automático funcionará perfectamente._",
        parse_mode="Markdown"
    )

async def myid_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Muestra el chat_id para configurar SMARTBUY_CHAT_ID en Render."""
    chat_id = update.effective_chat.id
    await update.message.reply_text(
        f"🔑 *Tu chat_id es:* `{chat_id}`\n\n"
        f"Guárdalo. Puedes usarlo como variable de entorno `SMARTBUY_CHAT_ID` en Render para que tu suscripción sobreviva a los deploys.",
        parse_mode="Markdown"
    )

# --- Job robusto: se ejecuta cada 5 min y decide si toca enviar ---
async def check_daily_schedule(context: ContextTypes.DEFAULT_TYPE):
    """
    Job robusto: se ejecuta cada 5 min. Envía si es la hora y no se ha enviado hoy.
    """
    now = datetime.now(timezone.utc)
    target_hour = 18  # 18:00 UTC = 19:00 CET
    today_str = now.strftime("%Y-%m-%d")

    # TRAZA: siempre imprime que el job se ejecutó
    print(f"⏱️ check_daily_schedule EJECUTADO: now_utc={now.strftime('%H:%M')}, target={target_hour}, smartbuy_users={len(smartbuy_users)}, env={os.getenv('SMARTBUY_CHAT_ID','NO')}")

    if now.hour != target_hour:
        print(f"⏭️ check_daily_schedule: hora {now.hour} != {target_hour}, salto")
        return

    state = _load_daily_state()
    if state.get("last_sent_date") == today_str:
        print(f"⏭️ check_daily_schedule: ya enviado hoy ({today_str}), salto")
        return

    print(f"📤 check_daily_schedule: hora OK, preparando envío")
    mensaje = build_summary_message()
    enviados = await _send_to_targets(context, mensaje)
    print(f"📊 Resultado envío: {enviados} mensajes enviados")

    if enviados > 0:
        state["last_sent_date"] = today_str
        _save_daily_state(state)
        print(f"✅ daily_state actualizado: {today_str}")
