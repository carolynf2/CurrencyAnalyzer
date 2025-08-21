import sqlite3
import pandas as pd
import numpy as np
from datetime import datetime, date, timedelta
from typing import Dict, List, Any, Tuple, Optional
from dataclasses import dataclass
from enum import Enum
import json
import math

class CurrencyType(Enum):
    MAJOR = "major"  # USD, EUR, GBP, JPY, CHF, CAD, AUD
    MINOR = "minor"  # NZD, SEK, NOK, DKK
    EXOTIC = "exotic"  # Emerging market currencies
    CRYPTO = "crypto"  # Cryptocurrencies

class TrendDirection(Enum):
    BULLISH = "bullish"
    BEARISH = "bearish"
    SIDEWAYS = "sideways"

@dataclass
class CurrencyInfo:
    code: str
    name: str
    symbol: str
    currency_type: CurrencyType
    country: str
    decimal_places: int = 4

@dataclass
class ExchangeRate:
    base_currency: str
    quote_currency: str
    rate: float
    bid: float
    ask: float
    timestamp: datetime
    source: str

@dataclass
class ArbitrageOpportunity:
    currencies: List[str]
    rates: List[float]
    profit_pct: float
    investment_amount: float
    profit_amount: float
    path: str

class CurrencyAnalyzer:
    def __init__(self, db_path: str = "currency_data.db"):
        self.db_path = db_path
        self.conn = sqlite3.connect(db_path)
        self.create_tables()
        self.initialize_currencies()
    
    def create_tables(self):
        """Create database tables for currency analysis"""
        cursor = self.conn.cursor()
        
        # Currency information table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS currencies (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT NOT NULL UNIQUE,
                name TEXT NOT NULL,
                symbol TEXT,
                currency_type TEXT NOT NULL,
                country TEXT,
                decimal_places INTEGER DEFAULT 4,
                is_active BOOLEAN DEFAULT TRUE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Exchange rates table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS exchange_rates (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                base_currency TEXT NOT NULL,
                quote_currency TEXT NOT NULL,
                rate REAL NOT NULL,
                bid REAL,
                ask REAL,
                spread REAL,
                timestamp DATETIME NOT NULL,
                source TEXT DEFAULT 'manual',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Create index separately
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_exchange_rates_lookup 
            ON exchange_rates(base_currency, quote_currency, timestamp)
        ''')
        
        # Historical rates table (daily aggregates)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS daily_rates (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                base_currency TEXT NOT NULL,
                quote_currency TEXT NOT NULL,
                date DATE NOT NULL,
                open_rate REAL NOT NULL,
                high_rate REAL NOT NULL,
                low_rate REAL NOT NULL,
                close_rate REAL NOT NULL,
                volume REAL DEFAULT 0,
                volatility REAL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(base_currency, quote_currency, date)
            )
        ''')
        
        # Currency correlations table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS currency_correlations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                currency1 TEXT NOT NULL,
                currency2 TEXT NOT NULL,
                correlation REAL NOT NULL,
                period_days INTEGER NOT NULL,
                calculation_date DATE NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Arbitrage opportunities table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS arbitrage_opportunities (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                currencies TEXT NOT NULL, -- JSON array
                rates TEXT NOT NULL, -- JSON array
                profit_pct REAL NOT NULL,
                profit_amount REAL NOT NULL,
                investment_amount REAL NOT NULL,
                path TEXT NOT NULL,
                detection_time DATETIME NOT NULL,
                is_valid BOOLEAN DEFAULT TRUE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Economic indicators table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS economic_indicators (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                country TEXT NOT NULL,
                currency TEXT NOT NULL,
                indicator_name TEXT NOT NULL,
                value REAL NOT NULL,
                period TEXT NOT NULL,
                announcement_date DATE NOT NULL,
                impact_level TEXT, -- high, medium, low
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        self.conn.commit()
    
    def initialize_currencies(self):
        """Initialize common currencies in the database"""
        currencies = [
            # Major currencies
            ('USD', 'US Dollar', '$', 'major', 'United States', 2),
            ('EUR', 'Euro', '€', 'major', 'European Union', 4),
            ('GBP', 'British Pound', '£', 'major', 'United Kingdom', 4),
            ('JPY', 'Japanese Yen', '¥', 'major', 'Japan', 2),
            ('CHF', 'Swiss Franc', 'CHF', 'major', 'Switzerland', 4),
            ('CAD', 'Canadian Dollar', 'C$', 'major', 'Canada', 4),
            ('AUD', 'Australian Dollar', 'A$', 'major', 'Australia', 4),
            
            # Minor currencies
            ('NZD', 'New Zealand Dollar', 'NZ$', 'minor', 'New Zealand', 4),
            ('SEK', 'Swedish Krona', 'kr', 'minor', 'Sweden', 4),
            ('NOK', 'Norwegian Krone', 'kr', 'minor', 'Norway', 4),
            ('DKK', 'Danish Krone', 'kr', 'minor', 'Denmark', 4),
            
            # Exotic currencies
            ('CNY', 'Chinese Yuan', '¥', 'exotic', 'China', 4),
            ('INR', 'Indian Rupee', '₹', 'exotic', 'India', 4),
            ('BRL', 'Brazilian Real', 'R$', 'exotic', 'Brazil', 4),
            ('MXN', 'Mexican Peso', '$', 'exotic', 'Mexico', 4),
            ('ZAR', 'South African Rand', 'R', 'exotic', 'South Africa', 4),
            
            # Cryptocurrencies
            ('BTC', 'Bitcoin', '₿', 'crypto', 'Digital', 8),
            ('ETH', 'Ethereum', 'Ξ', 'crypto', 'Digital', 8),
        ]
        
        cursor = self.conn.cursor()
        
        for code, name, symbol, currency_type, country, decimal_places in currencies:
            cursor.execute('''
                INSERT OR IGNORE INTO currencies 
                (code, name, symbol, currency_type, country, decimal_places)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (code, name, symbol, currency_type, country, decimal_places))
        
        self.conn.commit()
    
    def add_exchange_rate(self, base_currency: str, quote_currency: str, 
                         rate: float, bid: float = None, ask: float = None,
                         timestamp: datetime = None, source: str = 'manual') -> int:
        """Add an exchange rate to the database"""
        if timestamp is None:
            timestamp = datetime.now()
        
        if bid is None:
            bid = rate * 0.9995  # Approximate bid
        if ask is None:
            ask = rate * 1.0005  # Approximate ask
        
        spread = ask - bid
        
        cursor = self.conn.cursor()
        cursor.execute('''
            INSERT INTO exchange_rates 
            (base_currency, quote_currency, rate, bid, ask, spread, timestamp, source)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (base_currency, quote_currency, rate, bid, ask, spread, timestamp, source))
        
        self.conn.commit()
        return cursor.lastrowid
    
    def get_current_rate(self, base_currency: str, quote_currency: str) -> Optional[float]:
        """Get the most recent exchange rate"""
        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT rate FROM exchange_rates 
            WHERE base_currency = ? AND quote_currency = ?
            ORDER BY timestamp DESC LIMIT 1
        ''', (base_currency, quote_currency))
        
        result = cursor.fetchone()
        return result[0] if result else None
    
    def convert_currency(self, amount: float, from_currency: str, 
                        to_currency: str) -> Dict[str, Any]:
        """Convert currency amount with current rates"""
        if from_currency == to_currency:
            return {
                'amount': amount,
                'from_currency': from_currency,
                'to_currency': to_currency,
                'rate': 1.0,
                'converted_amount': amount,
                'timestamp': datetime.now()
            }
        
        # Try direct rate
        rate = self.get_current_rate(from_currency, to_currency)
        
        if rate is None:
            # Try inverse rate
            inverse_rate = self.get_current_rate(to_currency, from_currency)
            if inverse_rate:
                rate = 1.0 / inverse_rate
        
        if rate is None:
            # Try cross rate through USD
            usd_from = self.get_current_rate(from_currency, 'USD')
            usd_to = self.get_current_rate('USD', to_currency)
            
            if usd_from and usd_to:
                rate = usd_from * usd_to
            else:
                # Try alternative cross rate
                from_usd = self.get_current_rate('USD', from_currency)
                to_usd = self.get_current_rate(to_currency, 'USD')
                
                if from_usd and to_usd:
                    rate = to_usd / from_usd
        
        if rate is None:
            raise ValueError(f"Cannot find exchange rate for {from_currency}/{to_currency}")
        
        converted_amount = amount * rate
        
        return {
            'amount': amount,
            'from_currency': from_currency,
            'to_currency': to_currency,
            'rate': rate,
            'converted_amount': converted_amount,
            'timestamp': datetime.now()
        }
    
    def calculate_volatility(self, base_currency: str, quote_currency: str, 
                           days: int = 30) -> Optional[float]:
        """Calculate historical volatility for a currency pair"""
        cursor = self.conn.cursor()
        
        end_date = date.today()
        start_date = end_date - timedelta(days=days)
        
        cursor.execute('''
            SELECT close_rate FROM daily_rates 
            WHERE base_currency = ? AND quote_currency = ? 
            AND date BETWEEN ? AND ?
            ORDER BY date
        ''', (base_currency, quote_currency, start_date, end_date))
        
        rates = [row[0] for row in cursor.fetchall()]
        
        if len(rates) < 2:
            return None
        
        # Calculate daily returns
        returns = []
        for i in range(1, len(rates)):
            daily_return = (rates[i] - rates[i-1]) / rates[i-1]
            returns.append(daily_return)
        
        # Calculate annualized volatility
        volatility = np.std(returns) * np.sqrt(252)  # 252 trading days
        return volatility
    
    def detect_arbitrage_opportunities(self, min_profit_pct: float = 0.1) -> List[ArbitrageOpportunity]:
        """Detect triangular arbitrage opportunities"""
        cursor = self.conn.cursor()
        
        # Get latest rates for major currency pairs
        cursor.execute('''
            SELECT DISTINCT base_currency, quote_currency 
            FROM exchange_rates 
            WHERE timestamp > datetime('now', '-1 hour')
        ''')
        
        pairs = cursor.fetchall()
        
        # Build rate matrix
        rates = {}
        for base, quote in pairs:
            rate = self.get_current_rate(base, quote)
            if rate:
                rates[(base, quote)] = rate
                rates[(quote, base)] = 1.0 / rate
        
        opportunities = []
        
        # Check triangular arbitrage for major currencies
        major_currencies = ['USD', 'EUR', 'GBP', 'JPY', 'CHF', 'CAD', 'AUD']
        
        for c1 in major_currencies:
            for c2 in major_currencies:
                for c3 in major_currencies:
                    if c1 != c2 != c3 != c1:
                        # Check if all three rates exist
                        if ((c1, c2) in rates and (c2, c3) in rates and (c3, c1) in rates):
                            
                            rate_12 = rates[(c1, c2)]
                            rate_23 = rates[(c2, c3)]
                            rate_31 = rates[(c3, c1)]
                            
                            # Calculate arbitrage
                            final_amount = 1.0 * rate_12 * rate_23 * rate_31
                            profit_pct = (final_amount - 1.0) * 100
                            
                            if profit_pct > min_profit_pct:
                                investment_amount = 100000  # $100K example
                                profit_amount = investment_amount * (final_amount - 1.0)
                                
                                opportunity = ArbitrageOpportunity(
                                    currencies=[c1, c2, c3],
                                    rates=[rate_12, rate_23, rate_31],
                                    profit_pct=profit_pct,
                                    investment_amount=investment_amount,
                                    profit_amount=profit_amount,
                                    path=f"{c1} → {c2} → {c3} → {c1}"
                                )
                                
                                opportunities.append(opportunity)
        
        # Sort by profit potential
        opportunities.sort(key=lambda x: x.profit_pct, reverse=True)
        
        # Store opportunities in database
        for opp in opportunities[:10]:  # Store top 10
            self._store_arbitrage_opportunity(opp)
        
        return opportunities[:10]
    
    def _store_arbitrage_opportunity(self, opportunity: ArbitrageOpportunity):
        """Store arbitrage opportunity in database"""
        cursor = self.conn.cursor()
        
        cursor.execute('''
            INSERT INTO arbitrage_opportunities 
            (currencies, rates, profit_pct, profit_amount, investment_amount, path, detection_time)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (
            json.dumps(opportunity.currencies),
            json.dumps(opportunity.rates),
            opportunity.profit_pct,
            opportunity.profit_amount,
            opportunity.investment_amount,
            opportunity.path,
            datetime.now()
        ))
        
        self.conn.commit()
    
    def analyze_currency_trends(self, base_currency: str, quote_currency: str, 
                               days: int = 30) -> Dict[str, Any]:
        """Analyze currency pair trends and patterns"""
        cursor = self.conn.cursor()
        
        end_date = date.today()
        start_date = end_date - timedelta(days=days)
        
        cursor.execute('''
            SELECT date, open_rate, high_rate, low_rate, close_rate 
            FROM daily_rates 
            WHERE base_currency = ? AND quote_currency = ? 
            AND date BETWEEN ? AND ?
            ORDER BY date
        ''', (base_currency, quote_currency, start_date, end_date))
        
        data = cursor.fetchall()
        
        if len(data) < 10:
            return {'error': 'Insufficient data for trend analysis'}
        
        df = pd.DataFrame(data, columns=['date', 'open', 'high', 'low', 'close'])
        df['date'] = pd.to_datetime(df['date'])
        
        # Calculate technical indicators
        df['sma_5'] = df['close'].rolling(window=5).mean()
        df['sma_20'] = df['close'].rolling(window=20).mean()
        df['ema_12'] = df['close'].ewm(span=12).mean()
        
        # Calculate RSI
        delta = df['close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
        rs = gain / loss
        df['rsi'] = 100 - (100 / (1 + rs))
        
        # Determine trend
        latest_close = df['close'].iloc[-1]
        sma_20_latest = df['sma_20'].iloc[-1]
        
        if latest_close > sma_20_latest * 1.02:
            trend = TrendDirection.BULLISH
        elif latest_close < sma_20_latest * 0.98:
            trend = TrendDirection.BEARISH
        else:
            trend = TrendDirection.SIDEWAYS
        
        # Calculate statistics
        price_change = df['close'].iloc[-1] - df['close'].iloc[0]
        price_change_pct = (price_change / df['close'].iloc[0]) * 100
        
        volatility = self.calculate_volatility(base_currency, quote_currency, days)
        
        # Support and resistance levels
        recent_highs = df['high'].rolling(window=5).max()
        recent_lows = df['low'].rolling(window=5).min()
        
        resistance = recent_highs.max()
        support = recent_lows.min()
        
        analysis = {
            'currency_pair': f"{base_currency}/{quote_currency}",
            'period_days': days,
            'current_rate': latest_close,
            'price_change': price_change,
            'price_change_pct': price_change_pct,
            'trend_direction': trend.value,
            'volatility': volatility,
            'rsi': df['rsi'].iloc[-1] if not pd.isna(df['rsi'].iloc[-1]) else None,
            'support_level': support,
            'resistance_level': resistance,
            'sma_5': df['sma_5'].iloc[-1] if not pd.isna(df['sma_5'].iloc[-1]) else None,
            'sma_20': sma_20_latest if not pd.isna(sma_20_latest) else None,
            'data_points': len(data)
        }
        
        return analysis
    
    def calculate_currency_correlation(self, currency1: str, currency2: str, 
                                     base_currency: str = 'USD', days: int = 30) -> Optional[float]:
        """Calculate correlation between two currencies"""
        cursor = self.conn.cursor()
        
        end_date = date.today()
        start_date = end_date - timedelta(days=days)
        
        # Get rates for both currencies against base currency
        cursor.execute('''
            SELECT date, close_rate FROM daily_rates 
            WHERE base_currency = ? AND quote_currency = ? 
            AND date BETWEEN ? AND ?
            ORDER BY date
        ''', (currency1, base_currency, start_date, end_date))
        
        rates1 = dict(cursor.fetchall())
        
        cursor.execute('''
            SELECT date, close_rate FROM daily_rates 
            WHERE base_currency = ? AND quote_currency = ? 
            AND date BETWEEN ? AND ?
            ORDER BY date
        ''', (currency2, base_currency, start_date, end_date))
        
        rates2 = dict(cursor.fetchall())
        
        # Find common dates
        common_dates = set(rates1.keys()) & set(rates2.keys())
        
        if len(common_dates) < 10:
            return None
        
        values1 = [rates1[date] for date in sorted(common_dates)]
        values2 = [rates2[date] for date in sorted(common_dates)]
        
        # Calculate daily returns
        returns1 = [values1[i] / values1[i-1] - 1 for i in range(1, len(values1))]
        returns2 = [values2[i] / values2[i-1] - 1 for i in range(1, len(values2))]
        
        # Calculate correlation
        correlation = np.corrcoef(returns1, returns2)[0, 1]
        
        # Store correlation
        cursor.execute('''
            INSERT OR REPLACE INTO currency_correlations 
            (currency1, currency2, correlation, period_days, calculation_date)
            VALUES (?, ?, ?, ?, ?)
        ''', (currency1, currency2, correlation, days, date.today()))
        
        self.conn.commit()
        
        return correlation
    
    def get_currency_strength_index(self, currencies: List[str] = None) -> Dict[str, float]:
        """Calculate relative strength index for currencies"""
        if currencies is None:
            currencies = ['USD', 'EUR', 'GBP', 'JPY', 'CHF', 'CAD', 'AUD']
        
        strength_scores = {}
        base_currency = 'USD'
        
        for currency in currencies:
            if currency == base_currency:
                continue
            
            # Get recent performance against multiple currencies
            total_score = 0
            comparisons = 0
            
            for other_currency in currencies:
                if other_currency != currency:
                    try:
                        # Get 30-day performance
                        analysis = self.analyze_currency_trends(currency, other_currency, 30)
                        if 'price_change_pct' in analysis:
                            total_score += analysis['price_change_pct']
                            comparisons += 1
                    except:
                        continue
            
            if comparisons > 0:
                strength_scores[currency] = total_score / comparisons
            else:
                strength_scores[currency] = 0
        
        # Include base currency
        strength_scores[base_currency] = 0  # Neutral baseline
        
        return dict(sorted(strength_scores.items(), key=lambda x: x[1], reverse=True))
    
    def generate_daily_summary(self, target_date: date = None) -> Dict[str, Any]:
        """Generate daily currency market summary"""
        if target_date is None:
            target_date = date.today()
        
        cursor = self.conn.cursor()
        
        # Get major currency pairs performance
        major_pairs = [
            ('EUR', 'USD'), ('GBP', 'USD'), ('USD', 'JPY'),
            ('USD', 'CHF'), ('USD', 'CAD'), ('AUD', 'USD')
        ]
        
        pair_performance = []
        
        for base, quote in major_pairs:
            analysis = self.analyze_currency_trends(base, quote, 1)  # 1-day change
            if 'price_change_pct' in analysis:
                pair_performance.append({
                    'pair': f"{base}/{quote}",
                    'current_rate': analysis['current_rate'],
                    'change_pct': analysis['price_change_pct'],
                    'trend': analysis['trend_direction'],
                    'volatility': analysis.get('volatility', 0)
                })
        
        # Get currency strength rankings
        strength_index = self.get_currency_strength_index()
        
        # Check for arbitrage opportunities
        arbitrage_opportunities = self.detect_arbitrage_opportunities(0.05)
        
        # Market volatility indicator
        total_volatility = sum(pair['volatility'] for pair in pair_performance if pair['volatility'])
        avg_volatility = total_volatility / len(pair_performance) if pair_performance else 0
        
        summary = {
            'date': target_date.strftime('%Y-%m-%d'),
            'major_pairs_performance': pair_performance,
            'currency_strength_rankings': strength_index,
            'arbitrage_opportunities_count': len(arbitrage_opportunities),
            'top_arbitrage_opportunity': arbitrage_opportunities[0] if arbitrage_opportunities else None,
            'market_volatility': avg_volatility,
            'strongest_currency': max(strength_index.items(), key=lambda x: x[1])[0] if strength_index else None,
            'weakest_currency': min(strength_index.items(), key=lambda x: x[1])[0] if strength_index else None,
            'summary_generated_at': datetime.now().isoformat()
        }
        
        return summary
    
    def close(self):
        """Close database connection"""
        self.conn.close()