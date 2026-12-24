from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, CommandHandler, CallbackQueryHandler

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [
        [
        InlineKeyboardButton("📊 Precios", callback_data="menu_precio"),
        InlineKeyboardButton("📈 Histórico", callback_data="menu_historico"),
        ],
        [
        InlineKeyboardButton("💼 Cartera", callback_data="menu_portfolio"),
        InlineKeyboardButton("🎯 Smart Buy", callback_data="menu_smartbuy"),
        ],
        [
        InlineKeyboardButton("🔔 Señales", callback_data="menu_senales"),
        InlineKeyboardButton("📰 Noticias", callback_data="menu_noticias"),
        ],
        [
        InlineKeyboardButton("📚 Conceptos", callback_data="menu_conceptos"),
        InlineKeyboardButton("📋 Resumen Diario", callback_data="menu_resumen"),
        ],
        [
        InlineKeyboardButton("❓ Ayuda", callback_data="menu_ayuda"),
        ],
    ]
    
    texto = (
        "👋 *¡Bienvenido al Bot de ETFs!*\n\n"
        "Monitorizo tus inversiones y te ayudo a aprender.\n\n"
        "Selecciona una opción:"
    )
    
    await update.message.reply_text(
        texto,
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    texto = (
        "📖 *Comandos Disponibles:*\n\n"
        "📊 *ETFs:*\n"
        "• /precio - Precios actuales\n"
        "• /historico <ETF> - Gráfico 1 año\n"
        "• /noticias <ETF> - Últimas noticias\n\n"
        "💼 *Cartera:*\n"
        "• /portfolio - Ver cartera\n"
        "• /add <ETF> <cantidad>\n"
        "• /clear - Vaciar cartera\n\n"
        "⚠️ *Alertas:*\n"
        "• /alerta <ETF> <precio>\n"
        "• /senales - Señales automáticas\n\n"
        "🎯 *Smart Buy:*\n"
        "• /smartbuy - Alertas de compra\n"
        "• /estado - Ver oportunidades\n\n"
        "📚 *Educación:*\n"
        "• /conceptos - Lista de conceptos\n\n"
        "❓ *Ayuda:*\n"
        "• /start - Menú principal\n"
        "• /help - Esta ayuda"
    )
    await update.message.reply_text(texto, parse_mode="Markdown")

async def menu_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    
    if data == "menu_principal":
        await start(update, context)
        return
    
    if data == "menu_precio":
        from bot.handlers.etf import precio_cmd
        await query.edit_message_text("📊 *Precios Actuales*", parse_mode="Markdown")
        await precio_cmd(update, context)
        return
    
    if data == "menu_historico":
        keyboard = [
            [InlineKeyboardButton("H4Z3", callback_data="etf_h4z3"),
             InlineKeyboardButton("EUNL", callback_data="etf_eunl")],
            [InlineKeyboardButton("🔙 Volver", callback_data="menu_principal")],
        ]
        await query.edit_message_text(
            "📈 *Gráfico Histórico*\n\nSelecciona un ETF:",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        return
    
    if data == "menu_portfolio":
        from bot.handlers.portfolio import portfolio_cmd
        await query.edit_message_text("💼 *Tu Cartera*", parse_mode="Markdown")
        await portfolio_cmd(update, context)
        return
    
    if data == "menu_smartbuy":
        texto = (
            "🎯 *Smart Buy - Compra Inteligente*\n\n"
            "Analiza cada 12 horas oportunidades:\n"
            "• 🟢 Leve: -5% desde máximos\n"
            "• 🟡 Interesante: -10%\n"
            "• 🟠 Fuerte: -15%\n"
            "• 🔴 Excepcional: -20%+\n\n"
            "Usa /smartbuy para activar\n"
            "Usa /estado para ver ahora"
        )
        keyboard = [[InlineKeyboardButton("🔙 Volver", callback_data="menu_principal")]]
        await query.edit_message_text(
            texto,
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        return
    
    if data == "menu_senales":
        texto = (
            "🔔 *Señales Automáticas*\n\n"
            "Analiza cada 4 horas:\n"
            "• Movimientos >2.5%\n"
            "• RSI sobreventa/sobrecompra\n\n"
            "Usa /senales para activar"
        )
        keyboard = [[InlineKeyboardButton("🔙 Volver", callback_data="menu_principal")]]
        await query.edit_message_text(
            texto,
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        return
    
    if data == "menu_noticias":
        keyboard = [
            [InlineKeyboardButton("H4Z3", callback_data="etf_h4z3"),
             InlineKeyboardButton("EUNL", callback_data="etf_eunl")],
            [InlineKeyboardButton("🔙 Volver", callback_data="menu_principal")],
        ]
        await query.edit_message_text(
            "📰 *Noticias*\n\nSelecciona un ETF:",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        return
    
    if data == "menu_resumen":
        texto = (
            "📋 *Resumen Diario Automático*\n\n"
            "Todos los días a las 21:00 recibirás:\n"
            "• Estado de EUNL y H4Z3\n"
            "• Precio y variación del día\n"
            "• Drawdown y RSI\n"
            "• Noticias relevantes\n\n"
            "Actívalo con /smartbuy\n"
            "O solicítalo manualmente con /resumen"
        )
        keyboard = [[InlineKeyboardButton("🔙 Volver", callback_data="menu_principal")]]
        await query.edit_message_text(
            texto,
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        return
    
    if data == "menu_conceptos":
        keyboard = [
            [InlineKeyboardButton("TER", callback_data="concepto_ter"),
             InlineKeyboardButton("NAV", callback_data="concepto_nav")],
            [InlineKeyboardButton("ETF", callback_data="concepto_etf"),
             InlineKeyboardButton("Acumulación", callback_data="concepto_acumulacion")],
            [InlineKeyboardButton("🔙 Volver", callback_data="menu_principal")],
        ]
        await query.edit_message_text(
            "📚 *Conceptos*\n\nSelecciona uno:",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        return
    
    if data == "menu_ayuda":
        await help_cmd(update, context)
        return
    
    if data.startswith("etf_"):
        etf = data.split("_")[1].upper()
        keyboard = [
            [InlineKeyboardButton("📈 Histórico", callback_data=f"action_historico_{etf}")],
            [InlineKeyboardButton("📰 Noticias", callback_data=f"action_noticias_{etf}")],
            [InlineKeyboardButton("🔙 Volver", callback_data="menu_principal")],
        ]
        await query.edit_message_text(
            f"Has seleccionado *{etf}*\n\n¿Qué quieres ver?",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        return
    
    if data.startswith("action_"):
        parts = data.split("_")
        action = parts[1]
        etf = parts[2]
        
        if action == "historico":
            from bot.handlers.history import historico_cmd
            await query.edit_message_text(f"📈 Generando gráfico para {etf}...")
            await _run_handler(historico_cmd, query, context, [etf])
        elif action == "noticias":
            from bot.handlers.news import noticias_cmd
            await query.edit_message_text(f"📰 Buscando noticias para {etf}...")
            await _run_handler(noticias_cmd, query, context, [etf])
        return
    
    if data.startswith("concepto_"):
        concepto = data.split("_")[1]
        from bot.handlers.education import CONCEPTS
        if concepto in CONCEPTS:
            c = CONCEPTS[concepto]
            texto = (
                f"📖 *{c['titulo']}*\n\n"
                f"{c['definicion']}\n\n"
                f"💡 *Ejemplo:* {c['ejemplo']}\n\n"
                f"🎯 *Por qué importa:* {c['relevancia']}"
            )
        else:
            texto = f"Concepto '{concepto}' no encontrado."
        keyboard = [[InlineKeyboardButton("🔙 Volver", callback_data="menu_principal")]]
        await query.edit_message_text(
            texto,
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        return

async def _run_handler(handler, query, context, args):
    class FakeUpdate:
        message = query.message
        effective_chat = query.message.chat
    class FakeContext:
        def __init__(self, bot):
            self.args = args
            self.bot = bot
    await handler(FakeUpdate(), FakeContext(context.bot))
