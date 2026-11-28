from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, CommandHandler, CallbackQueryHandler
from bot.keyboards import get_main_menu_keyboard, get_back_keyboard, get_conceptos_keyboard, get_etf_selection_keyboard

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    texto = (
        "👋 *¡Bienvenido al Bot de ETFs!*\n\n"
        "Monitorizo tus inversiones y te ayudo a aprender sobre ellas.\n\n"
        "Selecciona una opción del menú:"
    )
    
    await update.message.reply_text(
        texto, 
        parse_mode="Markdown",
        reply_markup=get_main_menu_keyboard()
    )

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    texto = (
        "📖 *Comandos Disponibles:*\n\n"
        "📊 *ETFs y Precios:*\n"
        "• /precio - Precios actuales\n"
        "• /historico <ETF> - Gráfico 1 año\n"
        "• /noticias <ETF> - Últimas noticias\n\n"
        "💼 *Cartera:*\n"
        "• /portfolio - Ver cartera\n"
        "• /add <ETF> <cantidad> - Añadir\n"
        "• /clear - Vaciar cartera\n\n"
        "⚠️ *Alertas:*\n"
        "• /alerta <ETF> <precio>\n"
        "• /senales - Señales automáticas\n\n"
        "🎯 *Smart Buy:*\n"
        "• /smartbuy - Alertas de compra inteligente\n"
        "• /estado - Ver estado de oportunidades\n\n"
        "📚 *Educación:*\n"
        "• /conceptos - Lista de conceptos\n"
        "• Escribe cualquier duda y te responderé\n\n"
        "❓ *Ayuda:*\n"
        "• /start - Menú principal\n"
        "• /help - Esta ayuda"
    )
    
    await update.message.reply_text(texto, parse_mode="Markdown")

async def menu_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Maneja los clicks en los botones del menú."""
    query = update.callback_query
    await query.answer()
    
    data = query.data
    
    if data == "menu_principal":
        await start(update, context)
    
    elif data == "menu_precio":
        from bot.handlers.etf import precio_cmd
        await query.edit_message_text("📊 *Precios Actuales de tus ETFs*", parse_mode="Markdown")
        await precio_cmd(update, context)
    
    elif data == "menu_historico":
        await query.edit_message_text(
            "📈 *Gráfico Histórico*\n\nSelecciona un ETF:",
            parse_mode="Markdown",
            reply_markup=get_etf_selection_keyboard()
        )
    
    elif data == "menu_portfolio":
        from bot.handlers.portfolio import portfolio_cmd
        await query.edit_message_text("💼 *Tu Cartera de Inversión*", parse_mode="Markdown")
        await portfolio_cmd(update, context)
    
    elif data == "menu_alertas":
        await query.edit_message_text(
            "⚠️ *Configurar Alerta de Precio*\n\n"
            "Usa: /alerta <ETF> <precio>\n"
            "Ejemplo: /alerta EUNL 130",
            parse_mode="Markdown",
            reply_markup=get_back_keyboard()
        )
    
    elif data == "menu_senales":
        await query.edit_message_text(
            "🔔 *Señales Automáticas de Mercado*\n\n"
            "El bot analizará H4Z3 y EUNL cada 4 horas.\n"
            "Te avisará si hay:\n"
            "• Movimientos bruscos (>2.5%)\n"
            "• RSI en sobreventa (<30) o sobrecompra (>70)\n\n"
            "Usa el comando /senales para activarlo o desactivarlo.",
            parse_mode="Markdown",
            reply_markup=get_back_keyboard()
        )
    
    elif data == "menu_smartbuy":
        await query.edit_message_text(
            "🎯 *Smart Buy - Compra Inteligente*\n\n"
            "El bot analiza cada 12 horas si hay oportunidades:\n"
            "• 🟢 Leve: -5% desde máximos\n"
            "• 🟡 Interesante: -10% desde máximos\n"
            "• 🟠 Fuerte: -15% desde máximos\n"
            "• 🔴 Excepcional: -20%+ desde máximos\n\n"
            "Usa /smartbuy para activar alertas\n"
            "Usa /estado para ver el estado actual",
            parse_mode="Markdown",
            reply_markup=get_back_keyboard()
        )
    
    elif data == "menu_noticias":
        await query.edit_message_text(
            "📰 *Noticias de ETFs*\n\nSelecciona un ETF:",
            parse_mode="Markdown",
            reply_markup=get_etf_selection_keyboard()
        )
    
    elif data == "menu_conceptos":
        await query.edit_message_text(
            "📚 *Conceptos de Inversión*\n\nSelecciona un concepto:",
            parse_mode="Markdown",
            reply_markup=get_conceptos_keyboard()
        )
    
    elif data == "menu_ayuda":
        await help_cmd(update, context)
    
    elif data.startswith("etf_"):
        etf = data.split("_")[1].upper()
        keyboard = [
            [InlineKeyboardButton("📈 Ver Histórico", callback_data=f"action_historico_{etf}")],
            [InlineKeyboardButton("📰 Ver Noticias", callback_data=f"action_noticias_{etf}")],
            [InlineKeyboardButton("🔙 Volver", callback_data="menu_principal")],
        ]
        await query.edit_message_text(
            f"Has seleccionado *{etf}*\n\n¿Qué quieres ver?",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
    
    elif data.startswith("action_"):
        action = data.split("_")[1]
        etf = data.split("_")[2]
        
        if action == "historico":
            from bot.handlers.history import historico_cmd
            await query.edit_message_text(f"📈 Generando gráfico para {etf}...")
            await _dispatch_with_args(historico_cmd, query, context, [etf])
        elif action == "noticias":
            from bot.handlers.news import noticias_cmd
            await query.edit_message_text(f"📰 Buscando noticias para {etf}...")
            await _dispatch_with_args(noticias_cmd, query, context, [etf])
    
    elif data.startswith("concepto_"):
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
            await query.edit_message_text(texto, parse_mode="Markdown", reply_markup=get_back_keyboard())
        else:
            await query.edit_message_text(f"Concepto '{concepto}' no encontrado.", reply_markup=get_back_keyboard())

async def _dispatch_with_args(handler, query, context, args):
    """Helper para ejecutar handlers que requieren context.args."""
    class FakeUpdate:
        def __init__(self):
            self.message = query.message
            self.effective_chat = query.message.chat
    class FakeContext:
        def __init__(self):
            self.args = args
            self.bot = context.bot
    await handler(FakeUpdate(), FakeContext())
