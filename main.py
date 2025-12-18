import asyncio
import json
import os
import random
import logging
import re
from typing import Dict, List, Optional, Tuple
from datetime import datetime
from enum import Enum

from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.types import (
    InlineKeyboardMarkup, InlineKeyboardButton,
    CallbackQuery, ReplyKeyboardMarkup, KeyboardButton
)
from aiogram.utils.keyboard import InlineKeyboardBuilder, ReplyKeyboardBuilder
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Файлы базы данных
USERS_DB_FILE = 'users.json'
CASES_DB_FILE = 'cases.json'
WITHDRAWALS_DB_FILE = 'withdrawals.json'
ADMINS_FILE = 'admins.json'

# Токен бота (замените на свой)
BOT_TOKEN = "8176128336:AAE7yfPFkJhwPyTki0riifm-xPzEwDzmK38"

# ID админа (замените на свой)
ADMIN_ID = 6539341659  # Ваш Telegram ID

# Классы состояний для FSM
class AdminStates(StatesGroup):
    """Состояния админ-панели"""
    waiting_user_id = State()
    waiting_amount = State()
    waiting_withdrawal_action = State()
    waiting_case_data = State()

class UserWithdrawStates(StatesGroup):
    """Состояния пользователя для вывода"""
    waiting_contact_info = State()

# Классы для работы с данными
class Rarity(Enum):
    COMMON = "common"
    UNCOMMON = "uncommon"
    RARE = "rare"
    EPIC = "epic"
    LEGENDARY = "legendary"

class Database:
    """Класс для работы с JSON базой данных"""
    
    @staticmethod
    def load_users() -> Dict:
        """Загрузить данные пользователей"""
        if os.path.exists(USERS_DB_FILE):
            with open(USERS_DB_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        return {}
    
    @staticmethod
    def save_users(users: Dict) -> None:
        """Сохранить данные пользователей"""
        with open(USERS_DB_FILE, 'w', encoding='utf-8') as f:
            json.dump(users, f, ensure_ascii=False, indent=2)
    
    @staticmethod
    def load_cases() -> Dict:
        """Загрузить кейсы"""
        if os.path.exists(CASES_DB_FILE):
            with open(CASES_DB_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        return {}
    
    @staticmethod
    def save_cases(cases: Dict) -> None:
        """Сохранить кейсы"""
        with open(CASES_DB_FILE, 'w', encoding='utf-8') as f:
            json.dump(cases, f, ensure_ascii=False, indent=2)
    
    @staticmethod
    def load_withdrawals() -> Dict:
        """Загрузить заявки на вывод"""
        if os.path.exists(WITHDRAWALS_DB_FILE):
            with open(WITHDRAWALS_DB_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        return {}
    
    @staticmethod
    def save_withdrawals(withdrawals: Dict) -> None:
        """Сохранить заявки на вывод"""
        with open(WITHDRAWALS_DB_FILE, 'w', encoding='utf-8') as f:
            json.dump(withdrawals, f, ensure_ascii=False, indent=2)
    
    @staticmethod
    def load_admins() -> List[int]:
        """Загрузить список админов"""
        if os.path.exists(ADMINS_FILE):
            with open(ADMINS_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        return [ADMIN_ID]  # По умолчанию основной админ
    
    @staticmethod
    def save_admins(admins: List[int]) -> None:
        """Сохранить список админов"""
        with open(ADMINS_FILE, 'w', encoding='utf-8') as f:
            json.dump(admins, f, ensure_ascii=False, indent=2)

def init_default_cases():
    """Инициализировать кейсы по умолчанию"""
    cases = {
        "common_case": {
            "name": "📦 Обычный кейс",
            "description": "Содержит обычные предметы",
            "price": 100,
            "items": [
                {"id": "sword_common", "name": "🗡️ Обычный меч", "rarity": "common", "chance": 40.0},
                {"id": "shield_common", "name": "🛡️ Обычный щит", "rarity": "common", "chance": 35.0},
                {"id": "helmet_uncommon", "name": "⛑️ Необычный шлем", "rarity": "uncommon", "chance": 15.0},
                {"id": "potion_uncommon", "name": "🧪 Необычное зелье", "rarity": "uncommon", "chance": 9.5},
                {"id": "sword_rare", "name": "⚔️ Редкий меч", "rarity": "rare", "chance": 0.5}
            ]
        },
        "premium_case": {
            "name": "🎁 Премиум кейс",
            "description": "Шанс получить редкие предметы!",
            "price": 500,
            "items": [
                {"id": "sword_uncommon", "name": "🗡️ Необычный меч", "rarity": "uncommon", "chance": 35.0},
                {"id": "shield_uncommon", "name": "🛡️ Необычный щит", "rarity": "uncommon", "chance": 30.0},
                {"id": "armor_rare", "name": "🥋 Редкая броня", "rarity": "rare", "chance": 20.0},
                {"id": "potion_rare", "name": "🧪 Редкое зелье", "rarity": "rare", "chance": 10.0},
                {"id": "sword_epic", "name": "🔪 Эпический меч", "rarity": "epic", "chance": 4.5},
                {"id": "artifact_legendary", "name": "💎 Легендарный артефакт", "rarity": "legendary", "chance": 0.5}
            ]
        },
        "legendary_case": {
            "name": "👑 Легендарный кейс",
            "description": "Шанс на легендарные предметы!",
            "price": 2000,
            "items": [
                {"id": "sword_rare", "name": "⚔️ Редкий меч", "rarity": "rare", "chance": 40.0},
                {"id": "shield_epic", "name": "🛡️ Эпический щит", "rarity": "epic", "chance": 30.0},
                {"id": "armor_epic", "name": "🥋 Эпическая броня", "rarity": "epic", "chance": 20.0},
                {"id": "artifact_legendary", "name": "💎 Легендарный артефакт", "rarity": "legendary", "chance": 8.0},
                {"id": "sword_legendary", "name": "🗡️ Легендарный меч", "rarity": "legendary", "chance": 2.0}
            ]
        }
    }
    
    # Сохраняем кейсы в файл
    with open(CASES_DB_FILE, 'w', encoding='utf-8') as f:
        json.dump(cases, f, ensure_ascii=False, indent=2)
    
    logger.info("База данных кейсов инициализирована")

def generate_withdrawal_id() -> str:
    """Генерация ID заявки без точек"""
    # Вместо timestamp используем целое число миллисекунд
    timestamp_ms = int(datetime.now().timestamp() * 1000)
    # Или используем более простой формат без точек
    withdrawal_id = f"wd{timestamp_ms}{random.randint(100, 999)}"
    return withdrawal_id

def safe_withdrawal_id(withdrawal_id: str) -> str:
    """Создание безопасного ID для команд Telegram (без точек)"""
    # Заменяем точки на подчеркивания
    safe_id = withdrawal_id.replace('.', '_')
    return safe_id

def restore_withdrawal_id(safe_id: str) -> str:
    """Восстановление оригинального ID из безопасного"""
    # Заменяем подчеркивания обратно на точки
    original_id = safe_id.replace('_', '.')
    return original_id

def cleanup_inventory():
    """Очистка инвентаря от старых предметов без необходимых полей"""
    users = Database.load_users()
    cleaned = False
    
    for user_id_str, user_data in users.items():
        if "inventory" in user_data:
            new_inventory = []
            for item in user_data["inventory"]:
                # Проверяем наличие обязательных полей
                if isinstance(item, dict):
                    # Добавляем недостающие поля
                    if "name" not in item:
                        item["name"] = "Неизвестный предмет"
                    if "rarity" not in item:
                        item["rarity"] = "common"
                    if "item_id" not in item:
                        item["item_id"] = f"item_{datetime.now().timestamp()}_{random.randint(1000, 9999)}"
                    if "received_at" not in item:
                        item["received_at"] = datetime.now().isoformat()
                    if "id" not in item:
                        item["id"] = item.get("item_id", f"item_{random.randint(10000, 99999)}")
                    
                    new_inventory.append(item)
                else:
                    # Если item не словарь, пропускаем
                    cleaned = True
            
            if len(new_inventory) != len(user_data["inventory"]):
                user_data["inventory"] = new_inventory
                cleaned = True
    
    if cleaned:
        Database.save_users(users)
        logger.info("Инвентарь очищен от поврежденных предметов")
    
    return cleaned

class UserManager:
    """Менеджер пользователей"""
    
    @staticmethod
    def get_user(user_id: int) -> Dict:
        """Получить данные пользователя"""
        users = Database.load_users()
        return users.get(str(user_id), None)
    
    @staticmethod
    def create_user(user_id: int, username: str = "") -> Dict:
        """Создать нового пользователя"""
        users = Database.load_users()
        
        user_data = {
            "user_id": user_id,
            "username": username,
            "balance": 1000,  # Начальный баланс
            "inventory": [],
            "created_at": datetime.now().isoformat(),
            "cases_opened": 0,
            "withdrawals_count": 0,
            "total_withdrawn": 0
        }
        
        users[str(user_id)] = user_data
        Database.save_users(users)
        return user_data
    
    @staticmethod
    def update_user(user_id: int, data: Dict):
        """Обновить данные пользователя"""
        users = Database.load_users()
        user_id_str = str(user_id)
        
        if user_id_str in users:
            users[user_id_str].update(data)
            Database.save_users(users)
    
    @staticmethod
    def add_balance(user_id: int, amount: int):
        """Добавить баланс пользователю"""
        user = UserManager.get_user(user_id)
        if user:
            user["balance"] += amount
            UserManager.update_user(user_id, {"balance": user["balance"]})
    
    @staticmethod
    def add_to_inventory(user_id: int, item: Dict):
        """Добавить предмет в инвентарь"""
        user = UserManager.get_user(user_id)
        if user:
            # Создаем копию предмета с обязательными полями
            item_with_date = {
                "name": item.get("name", "Неизвестный предмет"),
                "rarity": item.get("rarity", "common"),
                "id": item.get("id", f"item_{random.randint(10000, 99999)}"),
                "item_id": f"item_{datetime.now().timestamp()}_{random.randint(1000, 9999)}",
                "received_at": datetime.now().isoformat(),
                "chance": item.get("chance", 0),
                "original_id": item.get("id", "")  # Сохраняем оригинальный id из кейса
            }
            
            # Копируем остальные поля
            for key, value in item.items():
                if key not in item_with_date:
                    item_with_date[key] = value
            
            user["inventory"].append(item_with_date)
            UserManager.update_user(user_id, {"inventory": user["inventory"]})
            
            logger.info(f"Добавлен предмет в инвентарь пользователя {user_id}: {item_with_date['name']} (ID: {item_with_date['item_id']})")
    
    @staticmethod
    def remove_from_inventory(user_id: int, item_id: str) -> Optional[Dict]:
        """Удалить предмет из инвентаря"""
        user = UserManager.get_user(user_id)
        if user:
            for i, item in enumerate(user["inventory"]):
                # Проверяем все возможные ID
                if (item.get("item_id") == item_id or 
                    item.get("id") == item_id or 
                    str(i) == item_id):  # Также проверяем индекс
                    removed_item = user["inventory"].pop(i)
                    UserManager.update_user(user_id, {"inventory": user["inventory"]})
                    logger.info(f"Удален предмет из инвентаря пользователя {user_id}: {removed_item.get('name')}")
                    return removed_item
        return None
    
    @staticmethod
    def get_item_by_index(user_id: int, index: int) -> Optional[Dict]:
        """Получить предмет по индексу в инвентаре"""
        user = UserManager.get_user(user_id)
        if not user:
            return None
        
        inventory = user.get("inventory", [])
        if 0 <= index < len(inventory):
            return inventory[index]
        return None

class WithdrawalManager:
    """Менеджер заявок на вывод"""
    
    @staticmethod
    def create_withdrawal(user_id: int, item: Dict, contact_info: str) -> str:
        """Создать заявку на вывод"""
        withdrawals = Database.load_withdrawals()
        
        withdrawal_id = generate_withdrawal_id()
        
        withdrawal_data = {
            "id": withdrawal_id,
            "user_id": user_id,
            "item": item,
            "contact_info": contact_info,
            "status": "pending",  # pending, approved, rejected
            "created_at": datetime.now().isoformat(),
            "processed_at": None,
            "admin_id": None,
            "notes": ""
        }
        
        withdrawals[withdrawal_id] = withdrawal_data
        Database.save_withdrawals(withdrawals)
        
        # Обновляем статистику пользователя
        user = UserManager.get_user(user_id)
        if user:
            user["withdrawals_count"] = user.get("withdrawals_count", 0) + 1
            UserManager.update_user(user_id, {"withdrawals_count": user["withdrawals_count"]})
        
        return withdrawal_id
    
    @staticmethod
    def get_withdrawal(withdrawal_id: str) -> Optional[Dict]:
        """Получить заявку по ID"""
        withdrawals = Database.load_withdrawals()
        return withdrawals.get(withdrawal_id)
    
    @staticmethod
    def get_pending_withdrawals() -> List[Dict]:
        """Получить все pending заявки"""
        withdrawals = Database.load_withdrawals()
        return [wd for wd in withdrawals.values() if wd["status"] == "pending"]
    
    @staticmethod
    def update_withdrawal(withdrawal_id: str, data: Dict):
        """Обновить заявку"""
        withdrawals = Database.load_withdrawals()
        if withdrawal_id in withdrawals:
            withdrawals[withdrawal_id].update(data)
            withdrawals[withdrawal_id]["processed_at"] = datetime.now().isoformat()
            Database.save_withdrawals(withdrawals)
            
            # Обновляем статистику пользователя если заявка одобрена
            if data.get("status") == "approved":
                withdrawal = withdrawals[withdrawal_id]
                user = UserManager.get_user(withdrawal["user_id"])
                if user:
                    item_value = {
                        "common": 50,
                        "uncommon": 100,
                        "rare": 500,
                        "epic": 2000,
                        "legendary": 10000
                    }.get(withdrawal["item"].get("rarity", "common"), 0)
                    
                    user["total_withdrawn"] = user.get("total_withdrawn", 0) + item_value
                    UserManager.update_user(withdrawal["user_id"], {"total_withdrawn": user["total_withdrawn"]})
    
    @staticmethod
    def get_user_withdrawals(user_id: int) -> List[Dict]:
        """Получить заявки пользователя"""
        withdrawals = Database.load_withdrawals()
        user_wds = []
        for wd in withdrawals.values():
            if wd["user_id"] == user_id:
                user_wds.append(wd)
        return user_wds

class AdminManager:
    """Менеджер админов"""
    
    @staticmethod
    def is_admin(user_id: int) -> bool:
        """Проверить, является ли пользователь админом"""
        admins = Database.load_admins()
        return user_id in admins
    
    @staticmethod
    def add_admin(user_id: int) -> bool:
        """Добавить админа"""
        admins = Database.load_admins()
        if user_id not in admins:
            admins.append(user_id)
            Database.save_admins(admins)
            return True
        return False
    
    @staticmethod
    def remove_admin(user_id: int) -> bool:
        """Удалить админа"""
        admins = Database.load_admins()
        if user_id in admins:
            admins.remove(user_id)
            Database.save_admins(admins)
            return True
        return False

class CaseManager:
    """Менеджер кейсов"""
    
    @staticmethod
    def get_case(case_id: str) -> Optional[Dict]:
        """Получить кейс по ID"""
        cases = Database.load_cases()
        return cases.get(case_id)
    
    @staticmethod
    def get_all_cases() -> Dict:
        """Получить все кейсы"""
        return Database.load_cases()
    
    @staticmethod
    def open_case(case_id: str, user_id: int) -> Optional[Dict]:
        """Открыть кейс и получить предмет"""
        case = CaseManager.get_case(case_id)
        if not case:
            return None
        
        user = UserManager.get_user(user_id)
        if not user:
            return None
        
        # Проверка баланса
        if user["balance"] < case["price"]:
            return {"error": "Недостаточно средств"}
        
        # Вычитаем стоимость кейса
        UserManager.add_balance(user_id, -case["price"])
        
        # Выбираем случайный предмет на основе шансов
        total_chance = sum(item["chance"] for item in case["items"])
        roll = random.uniform(0, total_chance)
        
        current_chance = 0
        selected_item = None
        
        for item in case["items"]:
            current_chance += item["chance"]
            if roll <= current_chance:
                selected_item = item.copy()
                break
        
        if selected_item:
            # Добавляем предмет в инвентарь
            UserManager.add_to_inventory(user_id, selected_item)
            
            # Обновляем статистику
            user["cases_opened"] = user.get("cases_opened", 0) + 1
            UserManager.update_user(user_id, {"cases_opened": user["cases_opened"]})
            
            return selected_item
        
        return None

# Инициализация бота
storage = MemoryStorage()
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(storage=storage)

# Клавиатуры
def get_main_keyboard():
    """Основная клавиатура"""
    builder = ReplyKeyboardBuilder()
    builder.add(KeyboardButton(text="🎰 Кейсы"))
    builder.add(KeyboardButton(text="🎒 Инвентарь"))
    builder.add(KeyboardButton(text="💰 Баланс"))
    builder.add(KeyboardButton(text="🏆 Топ игроков"))
    builder.adjust(2)
    return builder.as_markup(resize_keyboard=True)

def get_admin_keyboard():
    """Клавиатура админа"""
    builder = ReplyKeyboardBuilder()
    builder.add(KeyboardButton(text="👑 Админ панель"))
    builder.add(KeyboardButton(text="🎰 Кейсы"))
    builder.add(KeyboardButton(text="🎒 Инвентарь"))
    builder.add(KeyboardButton(text="💰 Баланс"))
    builder.add(KeyboardButton(text="📊 Статистика"))
    builder.adjust(2)
    return builder.as_markup(resize_keyboard=True)

def get_admin_panel_keyboard():
    """Клавиатура админ-панели"""
    builder = InlineKeyboardBuilder()
    builder.add(InlineKeyboardButton(text="💰 Пополнить баланс", callback_data="admin_add_balance"))
    builder.add(InlineKeyboardButton(text="📊 Статистика пользователя", callback_data="admin_user_stats"))
    builder.add(InlineKeyboardButton(text="📋 Заявки на вывод", callback_data="admin_withdrawals"))
    builder.add(InlineKeyboardButton(text="👥 Список пользователей", callback_data="admin_users_list"))
    builder.add(InlineKeyboardButton(text="🎰 Управление кейсами", callback_data="admin_cases"))
    builder.add(InlineKeyboardButton(text="➕ Добавить админа", callback_data="admin_add_admin"))
    builder.add(InlineKeyboardButton(text="🔙 В главное меню", callback_data="admin_back_main"))
    builder.adjust(1)
    return builder.as_markup()

def get_cases_keyboard():
    """Клавиатура для выбора кейсов"""
    cases = CaseManager.get_all_cases()
    builder = InlineKeyboardBuilder()
    
    for case_id, case_data in cases.items():
        builder.add(InlineKeyboardButton(
            text=f"{case_data['name']} - {case_data['price']} монет",
            callback_data=f"case_{case_id}"
        ))
    
    builder.add(InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_main"))
    builder.adjust(1)
    return builder.as_markup()

def get_inventory_keyboard(items):
    """Клавиатура для инвентаря - УПРОЩЕННАЯ версия"""
    builder = InlineKeyboardBuilder()
    
    for idx, item in enumerate(items[:10]):  # Ограничиваем 10 предметами
        # Безопасное получение данных
        item_name = item.get('name', 'Неизвестный предмет')[:15]
        rarity = item.get('rarity', 'common')
        emoji = {
            "common": "⚪",
            "uncommon": "🟢",
            "rare": "🔵",
            "epic": "🟣",
            "legendary": "🟡"
        }.get(rarity, "⚫")
        
        # ВАЖНО: Используем индекс в callback_data
        builder.add(InlineKeyboardButton(
            text=f"{emoji} {item_name}",
            callback_data=f"item_{idx}"  # Используем индекс вместо item_id
        ))
    
    if len(items) > 10:
        builder.add(InlineKeyboardButton(
            text="📄 Следующая страница",
            callback_data="inventory_next"
        ))
    
    builder.add(InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_main"))
    builder.adjust(1)
    return builder.as_markup()

def get_item_management_keyboard(item_index: str):
    """Клавиатура управления предметом"""
    builder = InlineKeyboardBuilder()
    builder.add(InlineKeyboardButton(text="📤 Вывести предмет", callback_data=f"withdraw_{item_index}"))
    builder.add(InlineKeyboardButton(text="❌ Удалить предмет", callback_data=f"delete_{item_index}"))
    builder.add(InlineKeyboardButton(text="🔙 Назад в инвентарь", callback_data="open_inventory"))
    builder.adjust(1)
    return builder.as_markup()

def get_withdrawal_action_keyboard(withdrawal_id: str):
    """Клавиатура действий с заявкой на вывод"""
    builder = InlineKeyboardBuilder()
    builder.add(InlineKeyboardButton(text="✅ Одобрить", callback_data=f"approve_wd_{safe_withdrawal_id(withdrawal_id)}"))
    builder.add(InlineKeyboardButton(text="❌ Отклонить", callback_data=f"reject_wd_{safe_withdrawal_id(withdrawal_id)}"))
    builder.add(InlineKeyboardButton(text="📝 Комментарий", callback_data=f"comment_wd_{safe_withdrawal_id(withdrawal_id)}"))
    builder.add(InlineKeyboardButton(text="🔙 Назад", callback_data="admin_withdrawals"))
    builder.adjust(2)
    return builder.as_markup()

def get_back_to_admin_keyboard():
    """Клавиатура возврата в админ-панель"""
    builder = InlineKeyboardBuilder()
    builder.add(InlineKeyboardButton(text="🔙 В админ-панель", callback_data="admin_back_panel"))
    builder.adjust(1)
    return builder.as_markup()

# Обработчики команд пользователя
@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    """Обработчик команды /start"""
    user_id = message.from_user.id
    username = message.from_user.username or ""
    
    user = UserManager.get_user(user_id)
    if not user:
        user = UserManager.create_user(user_id, username)
        welcome_text = (
            "🎮 Добро пожаловать в бот с кейсами!\n\n"
            f"💎 Вы получили стартовый баланс: {user['balance']} монет\n"
            "📦 Открывайте кейсы и собирайте коллекцию предметов!\n"
            "🎒 Предметы можно выводить из инвентаря"
        )
    else:
        welcome_text = (
            "🎮 С возвращением в бот с кейсами!\n\n"
            f"💰 Ваш баланс: {user['balance']} монет\n"
            f"📦 Открыто кейсов: {user.get('cases_opened', 0)}\n"
            f"🎒 Предметов: {len(user.get('inventory', []))}"
        )
    
    # Определяем какую клавиатуру показывать
    if AdminManager.is_admin(user_id):
        await message.answer(welcome_text, reply_markup=get_admin_keyboard())
    else:
        await message.answer(welcome_text, reply_markup=get_main_keyboard())

@dp.message(Command("balance"))
async def cmd_balance(message: types.Message):
    """Показать баланс"""
    user_id = message.from_user.id
    user = UserManager.get_user(user_id)
    
    if user:
        withdrawals = WithdrawalManager.get_user_withdrawals(user_id)
        pending_count = sum(1 for wd in withdrawals if wd["status"] == "pending")
        
        text = (
            f"💰 Ваш баланс: {user['balance']} монет\n"
            f"📦 Открыто кейсов: {user.get('cases_opened', 0)}\n"
            f"🎒 Предметов в инвентаре: {len(user.get('inventory', []))}\n"
            f"📤 Заявок на вывод: {len(withdrawals)} ({pending_count} в ожидании)\n"
            f"💸 Всего выведено: {user.get('total_withdrawn', 0)} монет"
        )
        await message.answer(text)
    else:
        await message.answer("❌ Пользователь не найден")

@dp.message(F.text == "👑 Админ панель")
async def handle_admin_panel(message: types.Message):
    """Обработчик кнопки админ-панели"""
    user_id = message.from_user.id
    
    if not AdminManager.is_admin(user_id):
        await message.answer("⛔ У вас нет прав доступа к админ-панели")
        return
    
    admin_text = (
        "👑 Админ-панель\n\n"
        "Выберите действие:"
    )
    
    await message.answer(admin_text, reply_markup=get_admin_panel_keyboard())

# Обработчики админ-панели
@dp.callback_query(F.data == "admin_back_panel")
async def handle_admin_back_panel(callback: CallbackQuery):
    """Вернуться в админ-панель"""
    await callback.message.edit_text(
        "👑 Админ-панель\n\nВыберите действие:",
        reply_markup=get_admin_panel_keyboard()
    )

@dp.callback_query(F.data == "admin_add_balance")
async def handle_admin_add_balance(callback: CallbackQuery, state: FSMContext):
    """Пополнение баланса пользователю"""
    await callback.message.edit_text(
        "💰 Пополнение баланса\n\n"
        "Введите ID пользователя, которому нужно пополнить баланс:",
        reply_markup=get_back_to_admin_keyboard()
    )
    await state.set_state(AdminStates.waiting_user_id)

@dp.message(AdminStates.waiting_user_id)
async def handle_user_id_input(message: types.Message, state: FSMContext):
    """Обработка ввода ID пользователя"""
    try:
        user_id = int(message.text)
        user = UserManager.get_user(user_id)
        
        if not user:
            await message.answer("❌ Пользователь не найден. Попробуйте еще раз:")
            return
        
        await state.update_data(user_id=user_id)
        await message.answer(
            f"Пользователь найден: @{user.get('username', 'без username')}\n"
            f"Текущий баланс: {user['balance']} монет\n\n"
            "Введите сумму для пополнения (только число):"
        )
        await state.set_state(AdminStates.waiting_amount)
    except ValueError:
        await message.answer("❌ Неверный формат ID. Введите число:")

@dp.message(AdminStates.waiting_amount)
async def handle_amount_input(message: types.Message, state: FSMContext):
    """Обработка ввода суммы"""
    try:
        amount = int(message.text)
        if amount <= 0:
            await message.answer("❌ Сумма должна быть положительной. Попробуйте еще раз:")
            return
        
        data = await state.get_data()
        user_id = data['user_id']
        
        UserManager.add_balance(user_id, amount)
        user = UserManager.get_user(user_id)
        
        # Логируем действие
        logger.info(f"Admin {message.from_user.id} added {amount} coins to user {user_id}")
        
        await message.answer(
            f"✅ Баланс пользователя @{user.get('username', user_id)} пополнен на {amount} монет\n"
            f"💰 Новый баланс: {user['balance']} монет",
            reply_markup=get_admin_panel_keyboard() if AdminManager.is_admin(message.from_user.id) else get_main_keyboard()
        )
        await state.clear()
    except ValueError:
        await message.answer("❌ Неверный формат суммы. Введите число:")

@dp.callback_query(F.data == "admin_withdrawals")
async def handle_admin_withdrawals(callback: CallbackQuery):
    """Показать заявки на вывод"""
    withdrawals = WithdrawalManager.get_pending_withdrawals()
    
    if not withdrawals:
        await callback.message.edit_text(
            "📋 Нет pending заявок на вывод",
            reply_markup=get_back_to_admin_keyboard()
        )
        return
    
    text = f"📋 Заявки на вывод ({len(withdrawals)} pending):\n\n"
    
    for i, wd in enumerate(withdrawals[:10], 1):
        user = UserManager.get_user(wd["user_id"])
        username = user.get("username", "без username") if user else "Пользователь не найден"
        item = wd["item"]
        
        # Используем безопасный ID для команды
        safe_id = safe_withdrawal_id(wd['id'])
        
        text += (
            f"{i}. ID: {wd['id']}\n"
            f"👤 Пользователь: @{username} ({wd['user_id']})\n"
            f"🎁 Предмет: {item.get('name', 'Без имени')}\n"
            f"📅 Дата: {wd['created_at'][:19]}\n"
            f"📞 Контакт: {wd['contact_info'][:30]}...\n"
            f"🔗 Действие: /handlewd_{safe_id}\n\n"  # Команда без точки
        )
    
    await callback.message.edit_text(
        text,
        reply_markup=get_back_to_admin_keyboard()
    )

# Обработчик команды для работы с заявкой (используем безопасный ID)
@dp.message(Command(commands=["handlewd"]))
async def handle_withdrawal_command(message: types.Message):
    """Обработчик команды /handlewd с безопасным ID"""
    if not AdminManager.is_admin(message.from_user.id):
        await message.answer("⛔ У вас нет прав доступа к этой команде")
        return
    
    # Получаем аргументы команды
    args = message.text.split()
    if len(args) < 2:
        await message.answer("❌ Использование: /handlewd <ID_заявки>")
        return
    
    # Получаем безопасный ID и восстанавливаем оригинальный
    safe_id = args[1]
    withdrawal_id = restore_withdrawal_id(safe_id)
    
    withdrawal = WithdrawalManager.get_withdrawal(withdrawal_id)
    
    if not withdrawal:
        await message.answer("❌ Заявка не найдена")
        return
    
    user = UserManager.get_user(withdrawal["user_id"])
    username = user.get("username", "без username") if user else "Пользователь не найден"
    item = withdrawal["item"]
    
    rarity_emoji = {
        "common": "⚪",
        "uncommon": "🟢",
        "rare": "🔵",
        "epic": "🟣",
        "legendary": "🟡"
    }.get(item.get("rarity", "common"), "⚫")
    
    status_emoji = {
        "pending": "⏳",
        "approved": "✅",
        "rejected": "❌"
    }.get(withdrawal["status"], "❓")
    
    text = (
        f"📋 Заявка на вывод #{withdrawal_id}\n\n"
        f"{status_emoji} Статус: {withdrawal['status']}\n"
        f"👤 Пользователь: @{username} ({withdrawal['user_id']})\n"
        f"{rarity_emoji} Предмет: {item.get('name', 'Без имени')}\n"
        f"📊 Редкость: {item.get('rarity', 'common')}\n"
        f"📅 Создана: {withdrawal['created_at'][:19]}\n"
        f"📞 Контакт: {withdrawal['contact_info']}\n"
    )
    
    if withdrawal["processed_at"]:
        text += f"📅 Обработана: {withdrawal['processed_at'][:19]}\n"
    if withdrawal["admin_id"]:
        text += f"👨‍💼 Обработал: {withdrawal['admin_id']}\n"
    if withdrawal["notes"]:
        text += f"📝 Комментарий: {withdrawal['notes']}\n"
    
    await message.answer(
        text,
        reply_markup=get_withdrawal_action_keyboard(withdrawal_id)
    )

# Также оставляем старый обработчик для совместимости (но он будет работать только с безопасными ID)
@dp.callback_query(F.data.startswith("handle_wd_"))
async def handle_withdrawal_detail(callback: CallbackQuery):
    """Показать детали заявки на вывод (для callback)"""
    safe_id = callback.data.replace("handle_wd_", "")
    withdrawal_id = restore_withdrawal_id(safe_id)
    
    withdrawal = WithdrawalManager.get_withdrawal(withdrawal_id)
    
    if not withdrawal:
        await callback.answer("❌ Заявка не найдена")
        return
    
    user = UserManager.get_user(withdrawal["user_id"])
    username = user.get("username", "без username") if user else "Пользователь не найден"
    item = withdrawal["item"]
    
    rarity_emoji = {
        "common": "⚪",
        "uncommon": "🟢",
        "rare": "🔵",
        "epic": "🟣",
        "legendary": "🟡"
    }.get(item.get("rarity", "common"), "⚫")
    
    status_emoji = {
        "pending": "⏳",
        "approved": "✅",
        "rejected": "❌"
    }.get(withdrawal["status"], "❓")
    
    text = (
        f"📋 Заявка на вывод #{withdrawal_id}\n\n"
        f"{status_emoji} Статус: {withdrawal['status']}\n"
        f"👤 Пользователь: @{username} ({withdrawal['user_id']})\n"
        f"{rarity_emoji} Предмет: {item.get('name', 'Без имени')}\n"
        f"📊 Редкость: {item.get('rarity', 'common')}\n"
        f"📅 Создана: {withdrawal['created_at'][:19]}\n"
        f"📞 Контакт: {withdrawal['contact_info']}\n"
    )
    
    if withdrawal["processed_at"]:
        text += f"📅 Обработана: {withdrawal['processed_at'][:19]}\n"
    if withdrawal["admin_id"]:
        text += f"👨‍💼 Обработал: {withdrawal['admin_id']}\n"
    if withdrawal["notes"]:
        text += f"📝 Комментарий: {withdrawal['notes']}\n"
    
    await callback.message.edit_text(
        text,
        reply_markup=get_withdrawal_action_keyboard(withdrawal_id)
    )

@dp.callback_query(F.data.startswith("approve_wd_"))
async def handle_approve_withdrawal(callback: CallbackQuery):
    """Одобрить заявку на вывод"""
    safe_id = callback.data.replace("approve_wd_", "")
    withdrawal_id = restore_withdrawal_id(safe_id)
    
    WithdrawalManager.update_withdrawal(withdrawal_id, {
        "status": "approved",
        "admin_id": callback.from_user.id,
        "notes": "Заявка одобрена"
    })
    
    withdrawal = WithdrawalManager.get_withdrawal(withdrawal_id)
    if withdrawal:
        user_id = withdrawal["user_id"]
        item = withdrawal["item"]
        
        # Удаляем предмет из инвентаря пользователя
        UserManager.remove_from_inventory(user_id, item.get("item_id"))
        
        # Уведомляем пользователя
        try:
            await bot.send_message(
                user_id,
                f"✅ Ваша заявка на вывод одобрена!\n"
                f"🎁 Предмет: {item.get('name', 'Без имени')}\n"
                f"📞 Контактные данные отправлены админу"
            )
        except:
            pass
    
    await callback.answer("✅ Заявка одобрена")
    
    # Обновляем сообщение
    withdrawal = WithdrawalManager.get_withdrawal(withdrawal_id)
    if withdrawal:
        user = UserManager.get_user(withdrawal["user_id"])
        username = user.get("username", "без username") if user else "Пользователь не найден"
        item = withdrawal["item"]
        
        rarity_emoji = {
            "common": "⚪",
            "uncommon": "🟢",
            "rare": "🔵",
            "epic": "🟣",
            "legendary": "🟡"
        }.get(item.get("rarity", "common"), "⚫")
        
        text = (
            f"📋 Заявка на вывод #{withdrawal_id}\n\n"
            f"✅ Статус: {withdrawal['status']}\n"
            f"👤 Пользователь: @{username} ({withdrawal['user_id']})\n"
            f"{rarity_emoji} Предмет: {item.get('name', 'Без имени')}\n"
            f"📊 Редкость: {item.get('rarity', 'common')}\n"
            f"📅 Создана: {withdrawal['created_at'][:19]}\n"
            f"📞 Контакт: {withdrawal['contact_info']}\n"
            f"📅 Обработана: {withdrawal['processed_at'][:19]}\n"
            f"👨‍💼 Обработал: {withdrawal['admin_id']}\n"
            f"📝 Комментарий: {withdrawal['notes']}\n"
        )
        
        await callback.message.edit_text(
            text,
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🔙 Назад к заявкам", callback_data="admin_withdrawals")]
            ])
        )

@dp.callback_query(F.data.startswith("reject_wd_"))
async def handle_reject_withdrawal(callback: CallbackQuery, state: FSMContext):
    """Отклонить заявку на вывод"""
    safe_id = callback.data.replace("reject_wd_", "")
    withdrawal_id = restore_withdrawal_id(safe_id)
    
    await state.update_data(withdrawal_id=withdrawal_id)
    await callback.message.edit_text(
        f"📝 Введите причину отказа для заявки #{withdrawal_id}:",
        reply_markup=get_back_to_admin_keyboard()
    )
    await state.set_state(AdminStates.waiting_withdrawal_action)

@dp.message(AdminStates.waiting_withdrawal_action)
async def handle_reject_reason(message: types.Message, state: FSMContext):
    """Обработка причины отказа"""
    data = await state.get_data()
    withdrawal_id = data['withdrawal_id']
    
    WithdrawalManager.update_withdrawal(withdrawal_id, {
        "status": "rejected",
        "admin_id": message.from_user.id,
        "notes": message.text
    })
    
    withdrawal = WithdrawalManager.get_withdrawal(withdrawal_id)
    if withdrawal:
        user_id = withdrawal["user_id"]
        item = withdrawal["item"]
        
        # Уведомляем пользователя
        try:
            await bot.send_message(
                user_id,
                f"❌ Ваша заявка на вывод отклонена.\n"
                f"🎁 Предмет: {item.get('name', 'Без имени')}\n"
                f"📝 Причина: {message.text}\n"
                f"💡 Предмет остался в вашем инвентаре."
            )
        except:
            pass
    
    await message.answer(
        f"✅ Заявка #{withdrawal_id} отклонена",
        reply_markup=get_admin_panel_keyboard()
    )
    await state.clear()

@dp.callback_query(F.data == "admin_users_list")
async def handle_admin_users_list(callback: CallbackQuery):
    """Показать список пользователей"""
    users = Database.load_users()
    
    if not users:
        await callback.message.edit_text(
            "👥 Нет зарегистрированных пользователей",
            reply_markup=get_back_to_admin_keyboard()
        )
        return
    
    # Сортируем по дате регистрации
    sorted_users = sorted(
        users.values(),
        key=lambda x: x.get("created_at", ""),
        reverse=True
    )[:20]
    
    text = f"👥 Пользователи ({len(users)} всего, показываем {len(sorted_users)}):\n\n"
    
    for i, user in enumerate(sorted_users, 1):
        text += (
            f"{i}. @{user.get('username', 'без username')} (ID: {user['user_id']})\n"
            f"   💰 Баланс: {user.get('balance', 0)} монет\n"
            f"   📦 Кейсов: {user.get('cases_opened', 0)}\n"
            f"   🎒 Предметов: {len(user.get('inventory', []))}\n"
            f"   📤 Выводов: {user.get('withdrawals_count', 0)}\n"
            f"   📅 Регистрация: {user.get('created_at', '')[:10]}\n\n"
        )
    
    await callback.message.edit_text(
        text,
        reply_markup=get_back_to_admin_keyboard()
    )

@dp.callback_query(F.data == "admin_add_admin")
async def handle_admin_add_admin(callback: CallbackQuery, state: FSMContext):
    """Добавление нового админа"""
    await callback.message.edit_text(
        "➕ Добавление админа\n\n"
        "Введите ID пользователя, которого хотите сделать админом:",
        reply_markup=get_back_to_admin_keyboard()
    )
    await state.set_state(AdminStates.waiting_user_id)
    await state.update_data(action="add_admin")

@dp.message(AdminStates.waiting_user_id)
async def handle_admin_user_id_input(message: types.Message, state: FSMContext):
    """Обработка ввода ID для добавления админа"""
    data = await state.get_data()
    action = data.get("action")
    
    try:
        new_admin_id = int(message.text)
        
        if action == "add_admin":
            if AdminManager.add_admin(new_admin_id):
                await message.answer(
                    f"✅ Пользователь {new_admin_id} добавлен в админы",
                    reply_markup=get_admin_panel_keyboard()
                )
            else:
                await message.answer(
                    f"ℹ️ Пользователь {new_admin_id} уже является админом",
                    reply_markup=get_admin_panel_keyboard()
                )
        
        await state.clear()
    except ValueError:
        await message.answer("❌ Неверный формат ID. Введите число:")

# Обработчики для пользователей (остальные функции)
@dp.message(F.text == "🎰 Кейсы")
async def handle_cases_button(message: types.Message):
    """Обработчик кнопки Кейсы"""
    await show_cases_menu(message)

@dp.message(F.text == "🎒 Инвентарь")
async def handle_inventory_button(message: types.Message):
    """Обработчик кнопки Инвентарь"""
    await show_inventory(message)

async def show_cases_menu(message: types.Message):
    """Показать меню кейсов"""
    user_id = message.from_user.id
    user = UserManager.get_user(user_id)
    
    if not user:
        await message.answer("❌ Сначала используйте /start")
        return
    
    cases = CaseManager.get_all_cases()
    
    if not cases:
        await message.answer("❌ Кейсы временно недоступны")
        return
    
    cases_text = "📦 Доступные кейсы:\n\n"
    for case_id, case_data in cases.items():
        cases_text += (
            f"{case_data['name']}\n"
            f"📝 {case_data['description']}\n"
            f"💰 Цена: {case_data['price']} монет\n"
            f"🎁 Предметов: {len(case_data['items'])}\n\n"
        )
    
    cases_text += f"💎 Ваш баланс: {user['balance']} монет"
    
    await message.answer(cases_text, reply_markup=get_cases_keyboard())

async def show_inventory(message: types.Message):
    """Показать инвентарь - ИСПРАВЛЕННАЯ версия"""
    user_id = message.from_user.id
    user = UserManager.get_user(user_id)
    
    if not user:
        await message.answer("❌ Сначала используйте /start")
        return
    
    inventory = user.get("inventory", [])
    
    if not inventory:
        await message.answer(
            "🎒 Ваш инвентарь пуст\n"
            "📦 Откройте кейсы, чтобы получить предметы!",
            reply_markup=get_main_keyboard()
        )
        return
    
    # Группируем предметы по редкости - безопасно
    rarity_count = {}
    for item in inventory:
        if isinstance(item, dict):
            rarity = item.get("rarity", "unknown")
            rarity_count[rarity] = rarity_count.get(rarity, 0) + 1
        else:
            # Если item не словарь, пропускаем
            continue
    
    inventory_text = f"🎒 Ваш инвентарь ({len(inventory)} предметов):\n\n"
    
    for rarity, count in rarity_count.items():
        emoji = {
            "common": "⚪",
            "uncommon": "🟢",
            "rare": "🔵",
            "epic": "🟣",
            "legendary": "🟡"
        }.get(rarity, "⚫")
        inventory_text += f"{emoji} {rarity}: {count} шт.\n"
    
    # Показываем последние 5 предметов - безопасно
    inventory_text += "\n📦 Последние предметы:\n"
    valid_items = [item for item in inventory if isinstance(item, dict)]
    for item in valid_items[-5:]:
        item_name = item.get('name', 'Неизвестный предмет')
        item_rarity = item.get('rarity', 'common')
        inventory_text += f"• {item_name} ({item_rarity})\n"
    
    await message.answer(inventory_text, reply_markup=get_inventory_keyboard(valid_items))

@dp.callback_query(F.data.startswith("item_"))
async def handle_item_selection(callback: CallbackQuery):
    """Обработчик выбора предмета в инвентаре - УПРОЩЕННАЯ версия"""
    user_id = callback.from_user.id
    
    try:
        # Получаем индекс из callback_data
        item_index = int(callback.data.replace("item_", ""))
        
        # Получаем предмет по индексу
        selected_item = UserManager.get_item_by_index(user_id, item_index)
        
        if not selected_item:
            await callback.answer("❌ Предмет не найден в инвентаре")
            return
        
        # Определяем эмодзи для редкости
        rarity_emoji = {
            "common": "⚪",
            "uncommon": "🟢",
            "rare": "🔵",
            "epic": "🟣",
            "legendary": "🟡"
        }.get(selected_item.get("rarity", ""), "🎁")
        
        # Безопасное получение данных
        item_name = selected_item.get('name', 'Неизвестный предмет')
        item_rarity = selected_item.get('rarity', 'common')
        received_at = selected_item.get('received_at', 'Неизвестно')
        item_id = selected_item.get('item_id', selected_item.get('id', str(item_index)))
        
        item_info = (
            f"{rarity_emoji} {item_name}\n"
            f"📊 Редкость: {item_rarity}\n"
            f"📅 Получен: {received_at[:19] if isinstance(received_at, str) else 'Неизвестно'}\n"
            f"🔑 ID: {item_id}\n"
            f"📊 Шанс выпадения: {selected_item.get('chance', 0)}%\n\n"
            "Выберите действие:"
        )
        
        await callback.message.edit_text(
            item_info,
            reply_markup=get_item_management_keyboard(str(item_index))
        )
        
    except ValueError:
        await callback.answer("❌ Неверный формат идентификатора предмета")
    except Exception as e:
        logger.error(f"Ошибка при выборе предмета: {e}")
        await callback.answer("❌ Ошибка при загрузке предмета")

@dp.callback_query(F.data.startswith("withdraw_"))
async def handle_withdraw_item(callback: CallbackQuery, state: FSMContext):
    """Обработчик вывода предмета"""
    try:
        item_index = int(callback.data.replace("withdraw_", ""))
        user_id = callback.from_user.id
        
        # Получаем предмет по индексу
        item_to_withdraw = UserManager.get_item_by_index(user_id, item_index)
        
        if not item_to_withdraw:
            await callback.answer("❌ Предмет не найден в инвентаре")
            return
        
        # Сохраняем данные в состоянии (сохраняем индекс)
        await state.update_data(item_index=item_index, item=item_to_withdraw)
        
        await callback.message.edit_text(
            "📤 Вывод предмета\n\n"
            f"🎁 Предмет: {item_to_withdraw.get('name', 'Неизвестный предмет')}\n"
            f"📊 Редкость: {item_to_withdraw.get('rarity', 'common')}\n\n"
            "📝 Для вывода предмета необходимо связаться с админом.\n"
            "Введите свои контактные данные (Telegram username, номер телефона или другая контактная информация):",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🔙 Отмена", callback_data=f"item_{item_index}")]
            ])
        )
        
        await state.set_state(UserWithdrawStates.waiting_contact_info)
        
    except ValueError:
        await callback.answer("❌ Неверный формат идентификатора предмета")
    except Exception as e:
        logger.error(f"Ошибка при выводе предмета: {e}")
        await callback.answer("❌ Ошибка при выводе предмета")

@dp.message(UserWithdrawStates.waiting_contact_info)
async def handle_contact_info_input(message: types.Message, state: FSMContext):
    """Обработка ввода контактной информации"""
    data = await state.get_data()
    item_index = data.get('item_index')
    item = data.get('item')
    user_id = message.from_user.id
    
    if not item:
        await message.answer("❌ Ошибка: предмет не найден")
        await state.clear()
        return
    
    # Создаем заявку на вывод
    withdrawal_id = WithdrawalManager.create_withdrawal(
        user_id=user_id,
        item=item,
        contact_info=message.text
    )
    
    # Уведомляем админов
    admins = Database.load_admins()
    for admin_id in admins:
        try:
            safe_id = safe_withdrawal_id(withdrawal_id)
            await bot.send_message(
                admin_id,
                f"📋 Новая заявка на вывод!\n\n"
                f"ID: {withdrawal_id}\n"
                f"👤 Пользователь: @{message.from_user.username or 'без username'} ({user_id})\n"
                f"🎁 Предмет: {item.get('name', 'Неизвестный предмет')}\n"
                f"📊 Редкость: {item.get('rarity', 'common')}\n"
                f"📞 Контакт: {message.text}\n\n"
                f"🔗 Для обработки введите команду:\n"
                f"/handlewd_{safe_id}"
            )
        except Exception as e:
            logger.error(f"Failed to notify admin {admin_id}: {e}")
    
    await message.answer(
        f"✅ Заявка на вывод создана!\n"
        f"🎁 Предмет: {item.get('name', 'Неизвестный предмет')}\n"
        f"📋 ID заявки: {withdrawal_id}\n"
        f"⏳ Статус: Ожидание обработки админом\n\n"
        f"📞 Ваши контактные данные отправлены админу.\n"
        f"Админ свяжется с вами для завершения вывода.",
        reply_markup=get_main_keyboard()
    )
    
    await state.clear()

@dp.callback_query(F.data.startswith("delete_"))
async def handle_delete_item(callback: CallbackQuery):
    """Обработчик удаления предмета"""
    try:
        item_index = int(callback.data.replace("delete_", ""))
        user_id = callback.from_user.id
        
        # Получаем предмет по индексу
        item_to_delete = UserManager.get_item_by_index(user_id, item_index)
        
        if not item_to_delete:
            await callback.answer("❌ Предмет не найден в инвентаре")
            return
        
        # Удаляем предмет по item_id
        removed = UserManager.remove_from_inventory(user_id, item_to_delete.get('item_id', str(item_index)))
        
        if removed:
            await callback.answer(f"❌ Удалено: {removed.get('name', 'Неизвестный предмет')}")
            await show_inventory(callback.message)
        else:
            await callback.answer("❌ Ошибка при удалении предмета")
            
    except ValueError:
        await callback.answer("❌ Неверный формат идентификатора предмета")
    except Exception as e:
        logger.error(f"Ошибка при удалении предмета: {e}")
        await callback.answer("❌ Ошибка при удалении предмета")

@dp.callback_query(F.data == "back_to_main")
async def handle_back_to_main(callback: CallbackQuery):
    """Вернуться в главное меню"""
    user_id = callback.from_user.id
    
    if AdminManager.is_admin(user_id):
        await callback.message.edit_text(
            "👑 Админ-панель\nГлавное меню",
            reply_markup=None
        )
        await callback.message.answer(
            "👇 Используйте кнопки для навигации",
            reply_markup=get_admin_keyboard()
        )
    else:
        await callback.message.edit_text(
            "🎮 Главное меню",
            reply_markup=None
        )
        await callback.message.answer(
            "👇 Используйте кнопки для навигации",
            reply_markup=get_main_keyboard()
        )

@dp.callback_query(F.data == "open_inventory")
async def handle_open_inventory(callback: CallbackQuery):
    """Открыть инвентарь из callback"""
    await show_inventory(callback.message)

# Обработчики для кейсов
@dp.callback_query(F.data.startswith("case_"))
async def handle_case_selection(callback: CallbackQuery):
    """Обработчик выбора кейса"""
    case_id = callback.data.split("_", 1)[1]
    user_id = callback.from_user.id
    
    case = CaseManager.get_case(case_id)
    if not case:
        await callback.answer("❌ Кейс не найден")
        return
    
    user = UserManager.get_user(user_id)
    if not user:
        await callback.answer("❌ Пользователь не найден")
        return
    
    if user["balance"] < case["price"]:
        await callback.answer("❌ Недостаточно средств")
        return
    
    # Создаем клавиатуру подтверждения
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Открыть", callback_data=f"confirm_{case_id}"),
            InlineKeyboardButton(text="❌ Отмена", callback_data="back_to_cases")
        ]
    ])
    
    # Показываем информацию о кейсе
    case_info = (
        f"{case['name']}\n"
        f"📝 {case['description']}\n"
        f"💰 Цена: {case['price']} монет\n"
        f"🎁 Ваш баланс: {user['balance']} монет\n\n"
        "📊 Шансы выпадения:\n"
    )
    
    # Добавляем шансы выпадения
    for item in case["items"]:
        rarity_emoji = {
            "common": "⚪",
            "uncommon": "🟢",
            "rare": "🔵",
            "epic": "🟣",
            "legendary": "🟡"
        }.get(item["rarity"], "⚫")
        case_info += f"{rarity_emoji} {item['name']}: {item['chance']}%\n"
    
    await callback.message.edit_text(case_info, reply_markup=keyboard)

@dp.callback_query(F.data.startswith("confirm_"))
async def handle_case_confirmation(callback: CallbackQuery):
    """Обработчик подтверждения открытия кейса"""
    case_id = callback.data.split("_", 1)[1]
    user_id = callback.from_user.id
    
    # Открываем кейс
    result = CaseManager.open_case(case_id, user_id)
    
    if isinstance(result, dict) and "error" in result:
        await callback.answer(result["error"])
        return
    
    if not result:
        await callback.answer("❌ Ошибка при открытии кейса")
        return
    
    # Получаем обновленные данные пользователя
    user = UserManager.get_user(user_id)
    
    # Определяем эмодзи для редкостьи
    rarity_emoji = {
        "common": "⚪",
        "uncommon": "🟢",
        "rare": "🔵",
        "epic": "🟣",
        "legendary": "🟡"
    }.get(result.get("rarity", "common"), "🎁")
    
    # Сообщение о выигрыше
    win_text = (
        f"🎉 Поздравляем!\n\n"
        f"{rarity_emoji} Вы получили: {result.get('name', 'Неизвестный предмет')}\n"
        f"📊 Редкость: {result.get('rarity', 'common')}\n\n"
        f"💰 Ваш баланс: {user['balance']} монет\n"
        f"🎒 Предметов в инвентаре: {len(user['inventory'])}"
    )
    
    # Клавиатура для дальнейших действий
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="📦 Открыть еще", callback_data=f"case_{case_id}"),
            InlineKeyboardButton(text="🎒 Инвентарь", callback_data="open_inventory")
        ],
        [
            InlineKeyboardButton(text="🔙 Назад к кейсам", callback_data="back_to_cases")
        ]
    ])
    
    await callback.message.edit_text(win_text, reply_markup=keyboard)
    await callback.answer()

@dp.callback_query(F.data == "back_to_cases")
async def handle_back_to_cases(callback: CallbackQuery):
    """Вернуться к списку кейсов"""
    user_id = callback.from_user.id
    user = UserManager.get_user(user_id)
    
    cases = CaseManager.get_all_cases()
    cases_text = "📦 Доступные кейсы:\n\n"
    for case_id, case_data in cases.items():
        cases_text += (
            f"{case_data['name']}\n"
            f"📝 {case_data['description']}\n"
            f"💰 Цена: {case_data['price']} монет\n"
            f"🎁 Предметов: {len(case_data['items'])}\n\n"
        )
    
    cases_text += f"💎 Ваш баланс: {user['balance']} монет"
    
    await callback.message.edit_text(cases_text, reply_markup=get_cases_keyboard())

# Команда для тестирования
@dp.message(Command("add_money"))
async def cmd_add_money(message: types.Message):
    """Добавить деньги для тестирования"""
    user_id = message.from_user.id
    UserManager.add_balance(user_id, 1000)
    user = UserManager.get_user(user_id)
    await message.answer(f"✅ Добавлено 1000 монет. Новый баланс: {user['balance']}")

@dp.message(Command("cleanup"))
async def cmd_cleanup(message: types.Message):
    """Очистка инвентаря от поврежденных предметов"""
    if cleanup_inventory():
        await message.answer("✅ Инвентарь очищен от поврежденных предметов")
    else:
        await message.answer("ℹ️ В инвентаре нет поврежденных предметов")

@dp.message(Command("debug_inventory"))
async def cmd_debug_inventory(message: types.Message):
    """Отладочная команда для просмотра инвентаря"""
    user_id = message.from_user.id
    user = UserManager.get_user(user_id)
    
    if not user:
        await message.answer("❌ Пользователь не найден")
        return
    
    inventory = user.get("inventory", [])
    
    if not inventory:
        await message.answer("🎒 Инвентарь пуст")
        return
    
    debug_text = f"📊 Отладочная информация об инвентаре ({len(inventory)} предметов):\n\n"
    
    for idx, item in enumerate(inventory):
        debug_text += f"{idx}. "
        if isinstance(item, dict):
            debug_text += f"ID: {item.get('id', 'нет')}, "
            debug_text += f"ItemID: {item.get('item_id', 'нет')}, "
            debug_text += f"Name: {item.get('name', 'нет')}, "
            debug_text += f"Rarity: {item.get('rarity', 'нет')}\n"
        else:
            debug_text += f"Тип: {type(item)}, Значение: {str(item)[:50]}\n"
    
    await message.answer(debug_text[:4000])  # Ограничение Telegram

@dp.message(Command("fix_withdrawals"))
async def cmd_fix_withdrawals(message: types.Message):
    """Исправить существующие заявки на вывод"""
    if not AdminManager.is_admin(message.from_user.id):
        await message.answer("⛔ У вас нет прав доступа к этой команде")
        return
    
    withdrawals = Database.load_withdrawals()
    fixed = 0
    
    for withdrawal_id in list(withdrawals.keys()):
        # Проверяем есть ли точки в ID
        if '.' in withdrawal_id:
            # Создаем новый ID без точек
            new_id = generate_withdrawal_id()
            # Копируем данные с новым ID
            withdrawals[new_id] = withdrawals[withdrawal_id]
            withdrawals[new_id]["id"] = new_id
            # Удаляем старую запись
            del withdrawals[withdrawal_id]
            fixed += 1
    
    if fixed > 0:
        Database.save_withdrawals(withdrawals)
        await message.answer(f"✅ Исправлено {fixed} заявок с точками в ID")
    else:
        await message.answer("ℹ️ Нет заявок с точками в ID для исправления")

async def main():
    """Основная функция"""
    # Инициализация базы данных кейсов
    if not os.path.exists(CASES_DB_FILE):
        init_default_cases()
        logger.info("Создана база данных кейсов")
    
    # Проверяем, что файлы базы данных существуют
    for file in [USERS_DB_FILE, WITHDRAWALS_DB_FILE, ADMINS_FILE]:
        if not os.path.exists(file):
            if file == ADMINS_FILE:
                # Сохраняем список админов по умолчанию
                Database.save_admins([ADMIN_ID])
            else:
                with open(file, 'w', encoding='utf-8') as f:
                    json.dump({} if file != ADMINS_FILE else [], f, ensure_ascii=False, indent=2)
            logger.info(f"Создан файл: {file}")
    
    # Очищаем инвентарь от поврежденных предметов при запуске
    cleanup_inventory()
    
    logger.info("Бот запускается...")
    logger.info(f"Основной админ: {ADMIN_ID}")
    
    # Запуск бота
    await dp.start_polling(bot)

if __name__ == "__main__":
    # ВАЖНО: Замените эти значения на свои!
    BOT_TOKEN = "8176128336:AAE7yfPFkJhwPyTki0riifm-xPzEwDzmK38"  # Токен бота от @BotFather
    ADMIN_ID = 6539341659  # Ваш Telegram ID (узнать можно у @userinfobot)
    
    if BOT_TOKEN == "YOUR_BOT_TOKEN_HERE" or ADMIN_ID == 123456789:
        print("⚠️  ВНИМАНИЕ: Необходимо настроить бота!")
        print("\n1. Получите токен бота у @BotFather")
        print("2. Узнайте свой Telegram ID через @userinfobot")
        print("3. Замените значения в коде:")
        print(f"   BOT_TOKEN = \"{BOT_TOKEN}\"")
        print(f"   ADMIN_ID = {ADMIN_ID}")
    else:
        asyncio.run(main())