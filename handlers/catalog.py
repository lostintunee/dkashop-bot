import html
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from database import (
    get_top_categories, get_subcategories, get_category, get_products_by_category,
    get_product, get_manager_username, search_products, add_to_cart, get_cart_items,
    clear_cart
)
from keyboards import (
    top_categories_keyboard, subcategories_keyboard, products_inline_keyboard,
    product_detail_keyboard, cart_inline_keyboard
)

router = Router()

class SearchState(StatesGroup):
    waiting_for_query = State()

@router.message(F.text.in_(["🛍 Каталог", "💎 Каталог", "Каталог", "/catalog"]))
async def show_catalog(message: Message):
    categories = await get_top_categories()
    if not categories:
        await message.answer("🛍 <b>Каталог пуст.</b>", parse_mode="HTML")
        return
    await message.answer(
        "🛍 <b>Выберите раздел:</b>",
        reply_markup=top_categories_keyboard(categories),
        parse_mode="HTML"
    )

@router.callback_query(F.data == "back_to_top_cats")
async def callback_back_to_top_cats(callback: CallbackQuery):
    categories = await get_top_categories()
    await callback.message.edit_text(
        "🛍 <b>Выберите раздел:</b>",
        reply_markup=top_categories_keyboard(categories),
        parse_mode="HTML"
    )

@router.callback_query(F.data.startswith("cat_"))
async def callback_show_category(callback: CallbackQuery):
    category_id = int(callback.data.split("_")[1])
    category = await get_category(category_id)
    if not category:
        await callback.answer("Раздел не найден", show_alert=True)
        return

    cat_id, cat_name, cat_emoji, parent_id = category

    # Check if this category has subcategories
    subcats = await get_subcategories(cat_id)
    if subcats:
        cat_header = f"{cat_emoji} {cat_name}" if cat_emoji else cat_name
        await callback.message.edit_text(
            f"{html.escape(cat_header)}\nВыберите папку:",
            reply_markup=subcategories_keyboard(cat_id, subcats),
            parse_mode="HTML"
        )
        return

    # If no subcategories, load products directly
    products = await get_products_by_category(cat_id)
    cat_header = f"{cat_emoji} {cat_name}" if cat_emoji else cat_name
    
    if not products:
        await callback.message.edit_text(
            f"{html.escape(cat_header)}\nВ этой папке пока нет товаров.",
            reply_markup=products_inline_keyboard(parent_id, []),
            parse_mode="HTML"
        )
        return

    await callback.message.edit_text(
        f"{html.escape(cat_header)}\nВыберите товар:",
        reply_markup=products_inline_keyboard(parent_id, products),
        parse_mode="HTML"
    )

@router.callback_query(F.data.startswith("prod_"))
async def callback_show_product(callback: CallbackQuery):
    product_id = int(callback.data.split("_")[1])
    product = await get_product(product_id)
    if not product:
        await callback.answer("Товар не найден", show_alert=True)
        return

    p_id, cat_id, title, desc, price, stock, badge = product
    manager = await get_manager_username()

    badge_text = f"{badge} " if badge else ""
    stock_text = f"🔥 Много в наличии: {stock}" if stock >= 20 else f"✅ В наличии: {stock}"

    text = (
        f"<b>{badge_text}{html.escape(title)}</b>\n\n"
        f"<b>Описание:</b>\n{html.escape(desc or '')}\n\n"
        f"<b>Цена:</b> {price:.1f}$\n"
        f"<b>Наличие:</b> {stock_text}"
    )

    await callback.message.edit_text(
        text,
        reply_markup=product_detail_keyboard(p_id, cat_id, manager),
        parse_mode="HTML"
    )

@router.callback_query(F.data.startswith("addcart_"))
async def callback_add_cart(callback: CallbackQuery):
    product_id = int(callback.data.split("_")[1])
    user_id = callback.from_user.id
    await add_to_cart(user_id, product_id)
    await callback.answer("✅ Товар добавлен в корзину!", show_alert=True)

@router.message(F.text.in_(["🛒 Корзина", "Корзина"]))
async def show_cart(message: Message):
    user_id = message.from_user.id
    items = await get_cart_items(user_id)
    manager = await get_manager_username()

    if not items:
        await message.answer(
            "🛒 <b>Корзина пустая.</b>",
            reply_markup=cart_inline_keyboard(cart_empty=True),
            parse_mode="HTML"
        )
        return

    total = sum(item[2] for item in items)
    cart_text = "🛒 <b>Ваша корзина:</b>\n\n"
    for idx, (p_id, title, price) in enumerate(items, 1):
        cart_text += f"{idx}. <b>{html.escape(title)}</b> — {price:.1f}$\n"
    cart_text += f"\n💰 <b>Итого:</b> {total:.1f}$"

    await message.answer(
        cart_text,
        reply_markup=cart_inline_keyboard(cart_empty=False, manager_username=manager),
        parse_mode="HTML"
    )

@router.callback_query(F.data == "cart_checkout_empty")
async def callback_cart_empty_checkout(callback: CallbackQuery):
    await callback.answer("Корзина пустая!", show_alert=True)

@router.callback_query(F.data == "clear_cart")
async def callback_clear_cart(callback: CallbackQuery):
    user_id = callback.from_user.id
    await clear_cart(user_id)
    await callback.answer("🗑 Корзина очищена!", show_alert=True)
    await callback.message.edit_text(
        "🛒 <b>Корзина пустая.</b>",
        reply_markup=cart_inline_keyboard(cart_empty=True),
        parse_mode="HTML"
    )

@router.callback_query(F.data == "promocode")
async def callback_promocode(callback: CallbackQuery):
    await callback.answer("🎟 У вас нет активных промокодов.", show_alert=True)

# Search functionality
@router.message(F.text.in_(["🔎 Поиск", "🔍 Поиск", "Поиск"]))
async def start_search(message: Message, state: FSMContext):
    await state.set_state(SearchState.waiting_for_query)
    await message.answer("🔎 <b>Введите название или часть описания товара.</b>", parse_mode="HTML")

@router.message(SearchState.waiting_for_query)
async def process_search(message: Message, state: FSMContext):
    query = message.text.strip()
    await state.clear()

    results = await search_products(query)
    if not results:
        await message.answer(f"🔎 По запросу «<b>{html.escape(query)}</b>» ничего не найдено.", parse_mode="HTML")
        return

    text = f"🔎 <b>Результаты поиска:</b>"
    buttons = []
    for p_id, title, price, stock, badge in results:
        badge_text = f"{badge} " if badge else ""
        btn_text = f"{badge_text}{title} | {price:.1f}$"
        buttons.append([InlineKeyboardButton(text=btn_text, callback_data=f"prod_{p_id}")])
    
    buttons.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="back_to_top_cats")])
    await message.answer(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons), parse_mode="HTML")
