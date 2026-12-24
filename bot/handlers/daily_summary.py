import yfinance as yf
import pandas as pd
import requests
import os
from datetime import datetime
from telegram import Update
from telegram.ext import ContextTypes, CommandHandler
from config import ETFS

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

def get_etf_data(ticker):
    """Obtiene datos de yfinance con fallback a EODHD."""
    try:
        data = yf.download(ticker, period="3mo", progress=False, timeout=15)
        if data is not None and not data.empty:
            if isinstance(data.columns, pd.MultiIndex):
                data.columns = data.columns.get_level_values(0)
            return data
    except:
        pass
    
    # Fallback a EODHD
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
    """Obtiene noticias del ETF."""
    try:
        data = yf.Ticker(ticker)
        news_list = data.news
        
        if not news_list:
            return []
        
        relevant_news = []
        for news in news_list[:5]:
            title = news.get('title', '')
            publisher = news.get('publisher', '')
            link = news.get('link', '')
            pub_date = news.get('providerPublishTime', 0)
            
            if title and link:
                relevant_news.append({
                    'title': title,
                    'publisher': publisher,
                    'link': link,
                    'date': datetime.fromtimestamp(pub_date).strftime('%d/%m %H:%M') if pub_date else ''
                })
        
        return relevant_news[:3]
    except:
        return []

def build_summary_message():
    """Construye el mensaje de resumen diario."""
    mensaje = "📊 *RESUMEN DIARIO - ETFs*\n"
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
        
        emoji_change = "📈" if daily_change > 0 else "📉" if daily_change < 0 else "➖"
        
        mensaje += f"💰 Precio: {current_price:.2f} EUR\n"
        mensaje += f"{emoji_change} Variación hoy: {daily_change:+.2f}%\n"
        mensaje += f"📉 Drawdown 3M: {drawdown:.1f}%\n"
        mensaje += f"📊 RSI: {rsi:.0f}\n\n"
        
        # Noticias
        news = get_news(ticker)
        if news:
            mensaje += "📰 *Noticias recientes:*\n"
            for i, n in enumerate(news, 1):
                titulo_corto = n['title'][:80] + "..." if len(n['title']) > 80 else n['title']
                mensaje += f"{i}. {titulo_corto}\n"
                mensaje += f"   🔗 [Leer más]({n['link']})\n"
            mensaje += "\n"
        else:
            mensaje += "📰 Sin noticias destacadas\n\n"
    
    mensaje += "━━━━━━━━━━━━━━━━━━━━\n"
    mensaje += "⚠️ _Esto es análisis técnico, no consejo financiero._"
    
    return mensaje

async def send_daily_summary(context: ContextTypes.DEFAULT_TYPE):
    """Job automático: envía el resumen diario a usuarios con /smartbuy activado."""
    from bot.handlers.smart_buy import subscribed_users
    
    if not subscribed_users:
        return
    
    mensaje = build_summary_message()
    
    for chat_id in list(subscribed_users):
        try:
            await context.bot.send_message(
                chat_id=chat_id, 
                text=mensaje, 
                parse_mode="Markdown", 
                disable_web_page_preview=True
            )
        except Exception as e:
            print(f"Error enviando resumen a {chat_id}: {e}")

async def daily_summary_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Comando manual /resumen: envía el resumen directamente al usuario."""
    chat_id = update.effective_chat.id
    
    await update.message.reply_text("📊 Generando resumen diario...")
    
    mensaje = build_summary_message()
    
    await update.message.reply_text(
        mensaje, 
        parse_mode="Markdown", 
        disable_web_page_preview=True
    )
