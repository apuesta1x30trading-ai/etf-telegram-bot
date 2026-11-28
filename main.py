import os
from fastapi import FastAPI, Request
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, JobQueue, CallbackQueryHandler

from config import TELEGRAM_TOKEN

app = FastAPI()

# Construir la aplicación
application = Application.builder().token(TELEGRAM_TOKEN).job_queue(JobQueue()).build()

# Importar y registrar handlers (lazy imports dentro de funciones si es necesario)
from bot.handlers.start import start, help_cmd, menu_callback
from bot.handlers.education import concepto_cmd, education_chat, get_concept_handlers
from bot.handlers.etf import precio_cmd
from bot.handlers.alerts import set_alert, check_alerts
from bot.handlers.history import historico_cmd
from bot.handlers.portfolio import portfolio_cmd, add_asset, clear_portfolio
from bot.handlers.news import noticias_cmd
from bot.handlers.signals import toggle_signals, check_market_signals
from bot.handlers.smart_buy import smartbuy_cmd, estado_cmd, check_smart_buy_signals

# Registrar handlers
application.add_handler(CommandHandler("start", start))
application.add_handler(CommandHandler("help", help_cmd))
application.add_handler(CommandHandler("concepto", concepto_cmd))
application.add_handler(CommandHandler("conceptos", concepto_cmd))
application.add_handler(CommandHandler("precio", precio_cmd))
application.add_handler(CommandHandler("alerta", set_alert))
application.add_handler(CommandHandler("historico", historico_cmd))
application.add_handler(CommandHandler("portfolio", portfolio_cmd))
application.add_handler(CommandHandler("add", add_asset))
application.add_handler(CommandHandler("clear", clear_portfolio))
application.add_handler(CommandHandler("noticias", noticias_cmd))
application.add_handler(CommandHandler("senales", toggle_signals))
application.add_handler(CommandHandler("smartbuy", smartbuy_cmd))
application.add_handler(CommandHandler("estado", estado_cmd))
application.add_handler(CallbackQueryHandler(menu_callback))

for handler in get_concept_handlers():
    application.add_handler(handler)

application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, education_chat))

@app.post("/webhook")
async def webhook(request: Request):
    update = Update.de_json(await request.json(), application.bot)
    await application.process_update(update)
    return {"status": "ok"}

@app.get("/")
@app.head("/")
async def health():
    return {"status": "ok", "message": "ETF Bot is running"}

@app.on_event("startup")
async def startup():
    print("🚀 Iniciando bot...")
    
    # Inicializar aplicación (rápido, sin red)
    await application.initialize()
    print("✅ Aplicación inicializada")
    
    # Configurar webhook (con timeout corto)
    render_url = os.getenv("RENDER_URL", "http://localhost:8000")
    webhook_url = f"{render_url}/webhook"
    
    try:
        await application.bot.set_webhook(webhook_url)
        print(f"✅ Webhook configurado: {webhook_url}")
    except Exception as e:
        print(f"⚠️ Error configurando webhook: {e}")
    
    # Programar trabajos en segundo plano (no se ejecutan hasta que pase el tiempo)
    try:
        application.job_queue.run_repeating(check_alerts, interval=900, first=60)
        application.job_queue.run_repeating(check_market_signals, interval=14400, first=300)
        application.job_queue.run_repeating(check_smart_buy_signals, interval=43200, first=600)
        print("✅ Trabajos en segundo plano programados")
    except Exception as e:
        print(f"⚠️ Error programando trabajos: {e}")
    
    print("🎉 Bot listo para recibir mensajes")

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
