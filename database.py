import sqlite3
from typing import Optional, List, Dict, Tuple
from datetime import datetime


class Database:
    def __init__(self, db_file: str = 'travel_wallet.db'):
        self.db_file = db_file
        self.init_db()
    
    def get_connection(self):
        """Создает соединение с базой данных"""
        return sqlite3.connect(self.db_file)
    
    def init_db(self):
        """Инициализация базы данных с таблицами"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        # Таблица пользователей
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                first_name TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Таблица путешествий
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS trips (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                from_country TEXT NOT NULL,
                to_country TEXT NOT NULL,
                from_currency TEXT NOT NULL,
                to_currency TEXT NOT NULL,
                exchange_rate REAL NOT NULL,
                initial_amount_home REAL NOT NULL,
                initial_amount_foreign REAL NOT NULL,
                current_balance_home REAL NOT NULL,
                current_balance_foreign REAL NOT NULL,
                is_active INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users (user_id)
            )
        ''')
        
        # Таблица расходов
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS expenses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                trip_id INTEGER NOT NULL,
                amount_foreign REAL NOT NULL,
                amount_home REAL NOT NULL,
                description TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (trip_id) REFERENCES trips (id)
            )
        ''')
        
        conn.commit()
        conn.close()
    
    # === РАБОТА С ПОЛЬЗОВАТЕЛЯМИ ===
    
    def add_user(self, user_id: int, username: str = None, first_name: str = None):
        """Добавляет нового пользователя или обновляет существующего"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT OR REPLACE INTO users (user_id, username, first_name)
            VALUES (?, ?, ?)
        ''', (user_id, username, first_name))
        conn.commit()
        conn.close()
    
    def get_user(self, user_id: int) -> Optional[Dict]:
        """Получает данные пользователя"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM users WHERE user_id = ?', (user_id,))
        row = cursor.fetchone()
        conn.close()
        
        if row:
            return {
                'user_id': row[0],
                'username': row[1],
                'first_name': row[2],
                'created_at': row[3]
            }
        return None
    
    # === РАБОТА С ПУТЕШЕСТВИЯМИ ===
    
    def create_trip(self, user_id: int, name: str, from_country: str, to_country: str,
                   from_currency: str, to_currency: str, exchange_rate: float,
                   initial_amount_home: float, initial_amount_foreign: float) -> int:
        """Создает новое путешествие"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        # Деактивируем все предыдущие активные путешествия пользователя
        cursor.execute('UPDATE trips SET is_active = 0 WHERE user_id = ?', (user_id,))
        
        # Создаем новое путешествие
        cursor.execute('''
            INSERT INTO trips (user_id, name, from_country, to_country, from_currency, 
                             to_currency, exchange_rate, initial_amount_home, 
                             initial_amount_foreign, current_balance_home, 
                             current_balance_foreign, is_active)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
        ''', (user_id, name, from_country, to_country, from_currency, to_currency,
              exchange_rate, initial_amount_home, initial_amount_foreign,
              initial_amount_home, initial_amount_foreign))
        
        trip_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return trip_id
    
    def get_trip(self, trip_id: int) -> Optional[Dict]:
        """Получает данные путешествия по ID"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM trips WHERE id = ?', (trip_id,))
        row = cursor.fetchone()
        conn.close()
        
        if row:
            return self._row_to_trip_dict(row)
        return None
    
    def get_user_trips(self, user_id: int) -> List[Dict]:
        """Получает все путешествия пользователя"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT * FROM trips WHERE user_id = ? 
            ORDER BY is_active DESC, created_at DESC
        ''', (user_id,))
        rows = cursor.fetchall()
        conn.close()
        
        return [self._row_to_trip_dict(row) for row in rows]
    
    def get_active_trip(self, user_id: int) -> Optional[Dict]:
        """Получает активное путешествие пользователя"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT * FROM trips WHERE user_id = ? AND is_active = 1
        ''', (user_id,))
        row = cursor.fetchone()
        conn.close()
        
        if row:
            return self._row_to_trip_dict(row)
        return None
    
    def set_active_trip(self, user_id: int, trip_id: int) -> bool:
        """Устанавливает активное путешествие"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        # Проверяем, что путешествие принадлежит пользователю
        cursor.execute('SELECT id FROM trips WHERE id = ? AND user_id = ?', (trip_id, user_id))
        if not cursor.fetchone():
            conn.close()
            return False
        
        # Деактивируем все путешествия пользователя
        cursor.execute('UPDATE trips SET is_active = 0 WHERE user_id = ?', (user_id,))
        
        # Активируем выбранное
        cursor.execute('UPDATE trips SET is_active = 1 WHERE id = ?', (trip_id,))
        
        conn.commit()
        conn.close()
        return True
    
    def update_trip_balance(self, trip_id: int, new_balance_home: float, 
                           new_balance_foreign: float):
        """Обновляет баланс путешествия"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            UPDATE trips 
            SET current_balance_home = ?, current_balance_foreign = ?
            WHERE id = ?
        ''', (new_balance_home, new_balance_foreign, trip_id))
        conn.commit()
        conn.close()
    
    def update_exchange_rate(self, trip_id: int, new_rate: float):
        """Обновляет курс обмена для путешествия"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            UPDATE trips SET exchange_rate = ? WHERE id = ?
        ''', (new_rate, trip_id))
        conn.commit()
        conn.close()
    
    def delete_trip(self, trip_id: int, user_id: int) -> bool:
        """Удаляет путешествие"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        # Проверяем, что путешествие принадлежит пользователю
        cursor.execute('SELECT id FROM trips WHERE id = ? AND user_id = ?', (trip_id, user_id))
        if not cursor.fetchone():
            conn.close()
            return False
        
        # Удаляем расходы путешествия
        cursor.execute('DELETE FROM expenses WHERE trip_id = ?', (trip_id,))
        
        # Удаляем путешествие
        cursor.execute('DELETE FROM trips WHERE id = ?', (trip_id,))
        
        conn.commit()
        conn.close()
        return True
    
    # === РАБОТА С РАСХОДАМИ ===
    
    def add_expense(self, trip_id: int, amount_foreign: float, 
                   amount_home: float, description: str = None) -> int:
        """Добавляет расход"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO expenses (trip_id, amount_foreign, amount_home, description)
            VALUES (?, ?, ?, ?)
        ''', (trip_id, amount_foreign, amount_home, description))
        
        expense_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return expense_id
    
    def get_trip_expenses(self, trip_id: int, limit: int = 50) -> List[Dict]:
        """Получает расходы путешествия"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT * FROM expenses 
            WHERE trip_id = ? 
            ORDER BY created_at DESC
            LIMIT ?
        ''', (trip_id, limit))
        rows = cursor.fetchall()
        conn.close()
        
        return [self._row_to_expense_dict(row) for row in rows]
    
    def get_trip_total_expenses(self, trip_id: int) -> Tuple[float, float]:
        """Получает общую сумму расходов (в иностранной и домашней валюте)"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT SUM(amount_foreign), SUM(amount_home)
            FROM expenses
            WHERE trip_id = ?
        ''', (trip_id,))
        row = cursor.fetchone()
        conn.close()
        
        if row and row[0] is not None:
            return (row[0], row[1])
        return (0.0, 0.0)
    
    # === ВСПОМОГАТЕЛЬНЫЕ МЕТОДЫ ===
    
    def _row_to_trip_dict(self, row) -> Dict:
        """Преобразует строку из БД в словарь путешествия"""
        return {
            'id': row[0],
            'user_id': row[1],
            'name': row[2],
            'from_country': row[3],
            'to_country': row[4],
            'from_currency': row[5],
            'to_currency': row[6],
            'exchange_rate': row[7],
            'initial_amount_home': row[8],
            'initial_amount_foreign': row[9],
            'current_balance_home': row[10],
            'current_balance_foreign': row[11],
            'is_active': row[12],
            'created_at': row[13]
        }
    
    def _row_to_expense_dict(self, row) -> Dict:
        """Преобразует строку из БД в словарь расхода"""
        return {
            'id': row[0],
            'trip_id': row[1],
            'amount_foreign': row[2],
            'amount_home': row[3],
            'description': row[4],
            'created_at': row[5]
        }

