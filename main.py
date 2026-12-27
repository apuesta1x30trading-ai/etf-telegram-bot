import os
import asyncio
import traceback
from fastapi import FastAPI, Request
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, JobQueue, CallbackQueryHandler

from config import TELEGRAM_TOKEN

app = FastAPI()

# Construir la aplicación con JobQueue habilitado
application = Application.builder().token(TELEGRAM_TOKEN).job_queue(JobQueue()).build()

# Importar handlers
from bot.handlers.start import start, help_cmd, menu_callback
from bot.handlers.education import concepto_cmd, education_chat, get_concept_handlers
from bot.handlers.etf import precio_cmd
from bot.handlers.alerts import set_alert, check_alerts
from bot.handlers.history import historico_cmd
from bot.handlers.portfolio import portfolio_cmd, add_asset, clear_portfolio
from bot.handlers.news import noticias_cmd
from bot.handlers.signals import toggle_signals, check_market_signals
from bot.handlers.smart_buy import (
    smartbuy_cmd,
    estado_cmd,
    send_daily_summary,
    daily_summary_cmd,
    test_auto_cmd,
    myid_cmd,
    check_daily_schedule,
)

print(f"✅ check_daily_schedule importado: {check_daily_schedule}")

# Registrar handlers de comandos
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
application.add_handler(CommandHandler("resumen", daily_summary_cmd))
application.add_handler(CommandHandler("testauto", test_auto_cmd))
application.add_handler(CommandHandler("myid", myid_cmd))

# Handler para los botones del menú inline
application.add_handler(CallbackQueryHandler(menu_callback))

# Handlers dinámicos de conceptos
for handler in get_concept_handlers():
    application.add_handler(handler)

# Handler para chat libre (asistente educativo con IA)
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


@app.get("/cron/daily")
async def cron_daily():
    """Endpoint para cron job externo (UptimeRobot/cron-job.org)."""
    print("🔔 cron/daily: recibido")
    
    try:
        from bot.handlers.smart_buy import check_daily_schedule
        
        # Crear un contexto falso para ejecutar el job
        class FakeContext:
            def __init__(self, bot):
                self.bot = bot
                self.job_queue = None  # No necesitamos job_queue aquí
        
        context = FakeContext(application.bot)
        
        print(f"📤 cron/daily: ejecutando check_daily_schedule...")
        
        # Ejecutar el job directamente (no con create_task, que puede perderse)
        await check_daily_schedule(context)
        
        print(f"✅ cron/daily: check_daily_schedule completado")
        
        return {"status": "ok", "message": "Daily schedule executed"}
    
    except Exception as e:
        print(f"❌ cron/daily: ERROR - {e}")
        traceback.print_exc()
        return {"status": "error", "message": str(e)}


@app.on_event("startup")
async def startup():
    print("🚀 Iniciando bot...")

    # Inicializar aplicación
    await application.initialize()
    print("✅ Aplicación inicializada")

    # Configurar webhook
    render_url = os.getenv("RENDER_URL", "http://localhost:8000")
    webhook_url = f"{render_url}/webhook"

    try:
        await application.bot.set_webhook(webhook_url)
        print(f"✅ Webhook configurado: {webhook_url}")
    except Exception as e:
        print(f"⚠️ Error configurando webhook: {e}")

    # Programar trabajos en segundo plano (solo los que NO dependen del cron externo)
    try:
        # Alertas de precio manuales: cada 15 minutos
        application.job_queue.run_repeating(check_alerts, interval=900, first=60)
        print("✅ Job alertas programado (cada 15 min)")

        # Señales técnicas automáticas: cada 4 horas
        application.job_queue.run_repeating(check_market_signals, interval=14400, first=300)
        print("✅ Job señales programado (cada 4h)")

        # NOTA: check_daily_schedule se ejecuta vía /cron/daily (endpoint HTTP)
        # No usamos job_queue.run_repeating porque Render free tier reinicia el contenedor
        print("📅 Job diario: ejecutado vía /cron/daily (cron externo)")

        print("✅ Trabajos en segundo plano programados")
    except Exception as e:
        print(f"⚠️ Error programando trabajos: {e}")
        traceback.print_exc()

    print("🎉 Bot listo para recibir mensajes")


if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
