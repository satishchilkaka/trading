import yfinance as yf
import pandas as pd
from sklearn.linear_model import LinearRegression
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
from statsmodels.tsa.arima.model import ARIMA
from statsmodels.tsa.holtwinters import ExponentialSmoothing
from xgboost import XGBRegressor
import warnings
import numpy as np
import json
import os
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

# Suppress noisy warnings
warnings.filterwarnings('ignore')

# ============================================================
# CONFIGURATION
# ============================================================
US_TICKERS = ['SPOT', 'TD', 'RY', 'MSTR', 'ANET', 'APP', 'AVGO', 'PLTR', 'CRML', 'ONDS', 'AMD', 'CSCO', 'AMAT', 'ARM', 'MRVL', 'NVDA', 'MU']

INDIAN_TICKERS = [
    'VEDL.NS', 'BEL.NS', 'BANKINDIA.NS', 'ASHOKLEY.NS', 'HINDCOPPER.NS',
    'HINDZINC.NS', 'NATIONALUM.NS', 'SAIL.NS', 'SBIN.NS', 'FEDERALBNK.NS',
    'TATAPOWER.NS', 'TATASTEEL.NS', 'UNIONBANK.NS', 'RELIANCE.NS',
    'CANBK.NS'
]

# ============================================================
# GEOPOLITICAL FACTORS
# ============================================================
# Score 1-10: 1-3 (bearish), 4-6 (neutral), 7-10 (bullish)
GEOPOLITICAL_FACTORS = {
    # US Stocks
    'SPOT': 5,      # Streaming services - neutral
    'TD': 5,        # Canadian banking - stable
    'RY': 5,        # Canadian banking - stable
    'MSTR': 8,      # Bitcoin/blockchain - benefits from economic uncertainty
    'ANET': 6,      # Cloud networking - resilient
    'APP': 5,       # AppLovin - neutral
    'AVGO': 3,      # Semiconductors - HIGH EXPORT RISK to China
    'PLTR': 8,      # Defense contractor - benefits from geopolitical tension
    'CRML': 5,      # Carmelo - neutral
    'ONDS': 5,      # Onds - neutral
    'AMD': 2,       # Semiconductors - CRITICAL EXPORT CONTROL RISK
    'CSCO': 4,      # Networking - moderate export exposure
    'AMAT': 2,      # Semiconductor equipment - CRITICAL China exposure
    'ARM': 6,       # Semi IP provider - arm's length from export controls
    'MRVL': 3,      # Storage semiconductors - moderate China exposure
    'NVDA': 3,      # AI semiconductors - CRITICAL export restrictions
    'MU': 3,        # Memory chips - moderate China export exposure
    # Indian Stocks
    'VEDL.NS': 6,       # Vedanta - commodities, benefits from infra spending
    'BEL.NS': 8,        # Bharat Electronics - defense, benefits from defense budget
    'BANKINDIA.NS': 5,  # Bank of India - PSU banking, stable
    'ASHOKLEY.NS': 6,   # Ashok Leyland - auto, benefits from infra push
    'HINDCOPPER.NS': 7, # Hindustan Copper - benefits from commodity rally
    'HINDZINC.NS': 6,   # Hindustan Zinc - commodity metals
    'NATIONALUM.NS': 7, # National Aluminium - commodity metals, infra
    'SAIL.NS': 6,       # SAIL - steel, benefits from infra spending
    'SBIN.NS': 6,       # SBI - largest PSU bank, stable
    'FEDERALBNK.NS': 5, # Federal Bank - private banking, neutral
    'TATAPOWER.NS': 7,  # Tata Power - renewable energy push
    'TATASTEEL.NS': 5,  # Tata Steel - global exposure, trade sensitive
    'UNIONBANK.NS': 5,  # Union Bank - PSU banking, stable
    'TATAMOTORS.NS': 6, # Tata Motors - EV push, JLR global exposure (currently delisted on yfinance)
    'RELIANCE.NS': 7,   # Reliance Industries - conglomerate, strong cash flow
    'CANBK.NS': 5       # Canara Bank - PSU banking, stable
}

# Sector classification for market analysis
SECTOR_MAP = {
    # US
    'SPOT': 'Technology/Streaming',
    'TD': 'Banking',
    'RY': 'Banking',
    'MSTR': 'Crypto/Bitcoin',
    'ANET': 'Cloud Networking',
    'APP': 'Ad Tech',
    'AVGO': 'Semiconductors',
    'PLTR': 'Defense/AI',
    'CRML': 'Technology',
    'ONDS': 'Technology',
    'AMD': 'Semiconductors',
    'CSCO': 'Networking',
    'AMAT': 'Semiconductor Equipment',
    'ARM': 'Semiconductor IP',
    'MRVL': 'Semiconductors',
    'NVDA': 'AI/Semiconductors',
    'MU': 'Memory/Semiconductors',
    # Indian
    'VEDL.NS': 'Mining/Metals',
    'BEL.NS': 'Defense Electronics',
    'BANKINDIA.NS': 'PSU Banking',
    'ASHOKLEY.NS': 'Automobiles',
    'HINDCOPPER.NS': 'Mining/Copper',
    'HINDZINC.NS': 'Mining/Zinc',
    'NATIONALUM.NS': 'Mining/Aluminium',
    'SAIL.NS': 'Steel',
    'SBIN.NS': 'PSU Banking',
    'FEDERALBNK.NS': 'Private Banking',
    'TATAPOWER.NS': 'Power/Energy',
    'TATASTEEL.NS': 'Steel',
    'UNIONBANK.NS': 'PSU Banking',
    'TATAMOTORS.NS': 'Automobiles',
    'RELIANCE.NS': 'Conglomerate',
    'CANBK.NS': 'PSU Banking'
}

GEO_EVENT_IMPACTS = {
    'semiconductor_export_ban_china': {
        'affected_sectors': ['AVGO', 'AMD', 'AMAT', 'NVDA', 'MU', 'ARM', 'CSCO'],
        'impact_change': -4.5,
        'duration_days': 30,
        'description': 'Semiconductor export ban to China'
    },
    'us_china_trade_war': {
        'affected_sectors': ['AVGO', 'AMD', 'AMAT', 'NVDA', 'MU', 'CSCO', 'APP'],
        'impact_change': -6.0,
        'duration_days': 60,
        'description': 'US-China trade escalation'
    },
    'global_war_conflict': {
        'affected_sectors': None,
        'impact_change': -8.0,
        'duration_days': 90,
        'description': 'Global military conflict or war'
    },
    'export_import_restrictions': {
        'affected_sectors': ['AVGO', 'AMD', 'AMAT', 'NVDA', 'MU', 'CSCO'],
        'impact_change': -5.5,
        'duration_days': 45,
        'description': 'Import/Export restrictions'
    },
    'defense_spending_increase': {
        'affected_sectors': ['PLTR', 'CSCO', 'ARM'],
        'impact_change': +3.5,
        'duration_days': 60,
        'description': 'Increased defense spending'
    },
    'peace_agreement': {
        'affected_sectors': None,
        'impact_change': +2.5,
        'duration_days': 30,
        'description': 'Peace agreement reduces tensions'
    },
    'india_defense_budget_increase': {
        'affected_sectors': ['BEL.NS'],
        'impact_change': +4.0,
        'duration_days': 90,
        'description': 'India defense budget increase'
    },
    'india_infra_spending': {
        'affected_sectors': ['SAIL.NS', 'TATASTEEL.NS', 'VEDL.NS', 'HINDCOPPER.NS', 'NATIONALUM.NS', 'ASHOKLEY.NS', 'TATAPOWER.NS'],
        'impact_change': +3.0,
        'duration_days': 120,
        'description': 'India infrastructure spending push'
    },
    'global_commodity_rally': {
        'affected_sectors': ['VEDL.NS', 'HINDCOPPER.NS', 'HINDZINC.NS', 'NATIONALUM.NS', 'SAIL.NS', 'TATASTEEL.NS'],
        'impact_change': +3.5,
        'duration_days': 60,
        'description': 'Global commodity price rally'
    }
}

ACTIVE_GEO_EVENTS_US = [
    {
        'name': 'semiconductor_export_ban_china',
        'severity': 0.9,
        'date_started': datetime(2026, 3, 15),
        'status': 'active'
    }
]

ACTIVE_GEO_EVENTS_INDIA = [
    {
        'name': 'india_defense_budget_increase',
        'severity': 0.7,
        'date_started': datetime(2026, 2, 1),
        'status': 'active'
    },
    {
        'name': 'india_infra_spending',
        'severity': 0.8,
        'date_started': datetime(2026, 2, 1),
        'status': 'active'
    },
    {
        'name': 'global_commodity_rally',
        'severity': 0.6,
        'date_started': datetime(2026, 3, 1),
        'status': 'active'
    }
]

# ============================================================
# TECHNICAL INDICATOR FUNCTIONS
# ============================================================

def calculate_rsi(prices, period=14):
    """Relative Strength Index - momentum oscillator (0-100)"""
    delta = prices.diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
    rs = gain / loss
    rsi = 100 - (100 / (1 + rs))
    return rsi

def calculate_macd(prices, fast=12, slow=26, signal=9):
    """MACD - trend following momentum indicator"""
    ema_fast = prices.ewm(span=fast, adjust=False).mean()
    ema_slow = prices.ewm(span=slow, adjust=False).mean()
    macd_line = ema_fast - ema_slow
    signal_line = macd_line.ewm(span=signal, adjust=False).mean()
    macd_histogram = macd_line - signal_line
    return macd_line, signal_line, macd_histogram

def calculate_bollinger_bands(prices, period=20, num_std=2):
    """Bollinger Bands - volatility indicator"""
    sma = prices.rolling(window=period).mean()
    std = prices.rolling(window=period).std()
    upper_band = sma + (std * num_std)
    lower_band = sma - (std * num_std)
    bb_width = (upper_band - lower_band) / sma
    bb_position = (prices - lower_band) / (upper_band - lower_band)
    return upper_band, lower_band, bb_width, bb_position

def calculate_atr(high, low, close, period=14):
    """Average True Range - measures market volatility"""
    tr1 = high - low
    tr2 = abs(high - close.shift())
    tr3 = abs(low - close.shift())
    true_range = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    atr = true_range.rolling(window=period).mean()
    return atr

def calculate_obv(close, volume):
    """On-Balance Volume - volume-based momentum indicator"""
    obv = (np.sign(close.diff()) * volume).fillna(0).cumsum()
    return obv

def calculate_stochastic(close, high, low, period=14, smooth=3):
    """Stochastic Oscillator - momentum indicator"""
    lowest_low = low.rolling(window=period).min()
    highest_high = high.rolling(window=period).max()
    k = 100 * ((close - lowest_low) / (highest_high - lowest_low))
    d = k.rolling(window=smooth).mean()
    return k, d

# ============================================================
# GEOPOLITICAL SENTIMENT
# ============================================================

def calculate_geo_sentiment_from_news(ticker, active_events):
    """Convert geopolitical events into sentiment scores (0-1)"""
    base_sentiment = GEOPOLITICAL_FACTORS.get(ticker, 5) / 10.0
    sentiment_adjustment = 0.0

    for event in active_events:
        if event['status'] != 'active':
            continue
        event_config = GEO_EVENT_IMPACTS.get(event['name'], {})
        affected_tickers = event_config.get('affected_sectors')
        impact_change = event_config.get('impact_change', 0) / 100.0
        severity = event['severity']

        if affected_tickers is None or ticker in affected_tickers:
            sentiment_adjustment += (impact_change * severity)

    return np.clip(base_sentiment + sentiment_adjustment, 0, 1)

# ============================================================
# COMPANY FUNDAMENTALS
# ============================================================

def get_company_fundamentals(ticker_symbol):
    """Fetch company fundamentals from yfinance"""
    try:
        stock = yf.Ticker(ticker_symbol)
        info = stock.info
        return {
            'market_cap': info.get('marketCap', 0),
            'pe_ratio': info.get('trailingPE', None),
            'forward_pe': info.get('forwardPE', None),
            'profit_margin': info.get('profitMargins', None),
            'revenue_growth': info.get('revenueGrowth', None),
            'free_cash_flow': info.get('freeCashflow', None),
            'debt_to_equity': info.get('debtToEquity', None),
            'current_ratio': info.get('currentRatio', None),
            'sector': info.get('sector', SECTOR_MAP.get(ticker_symbol, 'Unknown')),
            'company_name': info.get('shortName', ticker_symbol),
            'fifty_two_week_high': info.get('fiftyTwoWeekHigh', None),
            'fifty_two_week_low': info.get('fiftyTwoWeekLow', None),
            'beta': info.get('beta', None),
            'dividend_yield': info.get('dividendYield', None),
        }
    except Exception:
        return {
            'market_cap': 0, 'pe_ratio': None, 'forward_pe': None,
            'profit_margin': None, 'revenue_growth': None, 'free_cash_flow': None,
            'debt_to_equity': None, 'current_ratio': None,
            'sector': SECTOR_MAP.get(ticker_symbol, 'Unknown'),
            'company_name': ticker_symbol,
            'fifty_two_week_high': None, 'fifty_two_week_low': None,
            'beta': None, 'dividend_yield': None
        }

# ============================================================
# FEATURE ENGINEERING
# ============================================================

def engineer_features(data, ticker, active_events):
    """Build comprehensive feature set for ML models"""
    df = data.copy()

    # Moving Averages
    df['MA_5'] = df['Close'].rolling(window=5).mean()
    df['MA_10'] = df['Close'].rolling(window=10).mean()
    df['MA_20'] = df['Close'].rolling(window=20).mean()
    df['MA_50'] = df['Close'].rolling(window=50).mean()

    # EMA
    df['EMA_12'] = df['Close'].ewm(span=12, adjust=False).mean()
    df['EMA_26'] = df['Close'].ewm(span=26, adjust=False).mean()

    # Volatility
    df['Volatility_5'] = df['Close'].rolling(window=5).std()
    df['Volatility_20'] = df['Close'].rolling(window=20).std()

    # Momentum
    df['Price_Momentum_5'] = df['Close'].pct_change(5)
    df['Price_Momentum_10'] = df['Close'].pct_change(10)

    # RSI
    df['RSI_14'] = calculate_rsi(df['Close'], 14)

    # MACD
    macd_line, signal_line, macd_hist = calculate_macd(df['Close'])
    df['MACD'] = macd_line
    df['MACD_Signal'] = signal_line
    df['MACD_Hist'] = macd_hist

    # Bollinger Bands
    _, _, bb_width, bb_position = calculate_bollinger_bands(df['Close'])
    df['BB_Width'] = bb_width
    df['BB_Position'] = bb_position

    # ATR
    df['ATR_14'] = calculate_atr(df['High'], df['Low'], df['Close'], 14)

    # Volume indicators
    df['Volume_MA_20'] = df['Volume'].rolling(window=20).mean()
    df['Volume_Ratio'] = df['Volume'] / df['Volume_MA_20']
    df['OBV'] = calculate_obv(df['Close'], df['Volume'])

    # Stochastic
    stoch_k, stoch_d = calculate_stochastic(df['Close'], df['High'], df['Low'])
    df['Stoch_K'] = stoch_k
    df['Stoch_D'] = stoch_d

    # Price relative to moving averages
    df['Price_vs_MA20'] = (df['Close'] - df['MA_20']) / df['MA_20']
    df['Price_vs_MA50'] = (df['Close'] - df['MA_50']) / df['MA_50']

    # Day of week (0=Monday, 4=Friday)
    df['DayOfWeek'] = df.index.dayofweek

    # Geopolitical sentiment
    geo_score = calculate_geo_sentiment_from_news(ticker, active_events)
    df['Geo_Sentiment'] = geo_score

    return df

# ============================================================
# PREDICTION ENGINE
# ============================================================

FEATURE_COLUMNS = [
    'Close', 'MA_5', 'MA_10', 'MA_20', 'MA_50',
    'EMA_12', 'EMA_26',
    'Volatility_5', 'Volatility_20',
    'Price_Momentum_5', 'Price_Momentum_10',
    'RSI_14', 'MACD', 'MACD_Signal', 'MACD_Hist',
    'BB_Width', 'BB_Position',
    'ATR_14',
    'Volume_Ratio', 'OBV',
    'Stoch_K', 'Stoch_D',
    'Price_vs_MA20', 'Price_vs_MA50',
    'DayOfWeek',
    'Geo_Sentiment'
]

def train_and_predict(ml_data, features, target_col, today_features, forecast_steps=1):
    """Train multiple ML models and return weighted ensemble prediction"""
    y = ml_data[target_col]
    X = ml_data[features].fillna(0)

    # Replace inf with 0
    X = X.replace([np.inf, -np.inf], 0)
    today_X = today_features[features].fillna(0).replace([np.inf, -np.inf], 0)

    predictions = {}
    weights = {}

    # 1. Linear Regression
    try:
        lr = LinearRegression()
        lr.fit(X, y)
        predictions['LinearRegression'] = lr.predict(today_X)[0]
        weights['LinearRegression'] = 0.10  # Lower weight - simple model
    except Exception:
        pass

    # 2. XGBoost
    try:
        xgb = XGBRegressor(
            n_estimators=200,
            max_depth=6,
            learning_rate=0.05,
            subsample=0.8,
            colsample_bytree=0.8,
            random_state=42,
            verbosity=0
        )
        xgb.fit(X, y)
        predictions['XGBoost'] = xgb.predict(today_X)[0]
        weights['XGBoost'] = 0.30  # High weight - best for tabular data
    except Exception:
        pass

    # 3. Random Forest
    try:
        rf = RandomForestRegressor(
            n_estimators=200,
            max_depth=10,
            min_samples_split=5,
            random_state=42,
            n_jobs=-1
        )
        rf.fit(X, y)
        predictions['RandomForest'] = rf.predict(today_X)[0]
        weights['RandomForest'] = 0.20
    except Exception:
        pass

    # 4. Gradient Boosting
    try:
        gb = GradientBoostingRegressor(
            n_estimators=200,
            max_depth=5,
            learning_rate=0.05,
            subsample=0.8,
            random_state=42
        )
        gb.fit(X, y)
        predictions['GradientBoosting'] = gb.predict(today_X)[0]
        weights['GradientBoosting'] = 0.15
    except Exception:
        pass

    # 5. ARIMA
    try:
        arima_model = ARIMA(ml_data['Close'], order=(2, 1, 2))
        arima_fit = arima_model.fit()
        arima_forecast = arima_fit.get_forecast(steps=forecast_steps)
        arima_values = arima_forecast.predicted_mean.values
        if len(arima_values) >= forecast_steps:
            predictions['ARIMA'] = arima_values[forecast_steps - 1]
            weights['ARIMA'] = 0.15
    except Exception:
        pass

    # 6. Exponential Smoothing
    try:
        if len(ml_data['Close']) > 12:
            exp_model = ExponentialSmoothing(
                ml_data['Close'], trend='add', seasonal=None, damped_trend=True
            )
            exp_fit = exp_model.fit(optimized=True, disp=False)
            exp_forecast = exp_fit.get_forecast(steps=forecast_steps)
            exp_values = exp_forecast.predicted_mean.values
            if len(exp_values) >= forecast_steps:
                predictions['ExpSmoothing'] = exp_values[forecast_steps - 1]
                weights['ExpSmoothing'] = 0.10
        pass
    except Exception:
        pass

    if not predictions:
        return None, {}, None

    # Weighted ensemble
    total_weight = sum(weights[m] for m in predictions)
    ensemble_pred = sum(predictions[m] * weights[m] / total_weight for m in predictions)

    return ensemble_pred, predictions, weights


# ============================================================
# MAIN EXECUTION
# ============================================================

def get_next_business_day(date):
    """Helper to skip weekends (Saturday=5, Sunday=6)"""
    next_day = date + timedelta(days=1)
    while next_day.weekday() >= 5:
        next_day += timedelta(days=1)
    return next_day

def run_predictions(tickers, active_geo_events, market_label='US', currency_symbol='$', timezone_str='America/New_York'):
    """Run all predictions for a given ticker list and return results as a dictionary"""
    results = []

    tz = ZoneInfo(timezone_str)
    today = datetime.now(tz)
    tomorrow = get_next_business_day(today)
    day_after = get_next_business_day(tomorrow)
    
    # Next week can just be 7 days from now, but if it falls on a weekend, shift to Monday.
    # Since today + 7 days is the same weekday, it usually only hits weekend if today is a weekend.
    next_week = today + timedelta(days=7)
    if next_week.weekday() >= 5:
        next_week = get_next_business_day(next_week - timedelta(days=1))

    print(f"\n{'='*80}")
    print(f"  STOCK PREDICTION ENGINE v2.0 - {market_label} Market Analysis")
    print(f"{'='*80}")
    print(f"  Today:              {today.strftime('%A, %B %d, %Y')}")
    print(f"  Tomorrow:           {tomorrow.strftime('%A, %B %d, %Y')}")
    print(f"  Day After Tomorrow: {day_after.strftime('%A, %B %d, %Y')}")
    print(f"  Next Week:          {next_week.strftime('%A, %B %d, %Y')}")
    print(f"  Tickers:            {len(tickers)} stocks")
    print(f"{'='*80}")

    print(f"\n  🌍 ACTIVE GEOPOLITICAL EVENTS ({market_label}):")
    for event in active_geo_events:
        if event['status'] == 'active':
            event_config = GEO_EVENT_IMPACTS.get(event['name'], {})
            desc = event_config.get('description', 'Unknown event')
            severity_pct = int(event['severity'] * 100)
            print(f"    ⚠️  {desc} ({severity_pct}% severity)")
    print(f"{'='*80}\n")

    print(f"  Models: LinearRegression, XGBoost, RandomForest, GradientBoosting, ARIMA, ExpSmoothing")
    print(f"  Features: RSI, MACD, Bollinger Bands, ATR, OBV, Stochastic, Volume Analysis")
    print(f"{'='*80}\n")

    for i, ticker in enumerate(tickers, 1):
        try:
            print(f"  [{i}/{len(tickers)}] Processing {ticker}...", end=" ")

            data = yf.download(ticker, period="1y", progress=False)

            if data.empty:
                print("⚠️ No data available")
                continue

            if isinstance(data.columns, pd.MultiIndex):
                data.columns = [col[0] for col in data.columns]

            data = engineer_features(data, ticker, active_geo_events)

            data['Target_1d'] = data['Close'].shift(-1)
            data['Target_2d'] = data['Close'].shift(-2)
            data['Target_5d'] = data['Close'].shift(-5)

            ml_data = data.dropna().copy()

            if len(ml_data) < 30:
                print("⚠️ Insufficient data")
                continue

            current_price = float(data['Close'].iloc[-1])
            if isinstance(data['Close'].iloc[-1], pd.Series):
                current_price = float(data['Close'].iloc[-1].iloc[0])

            today_features = data[FEATURE_COLUMNS].iloc[-1:].copy()
            fundamentals = get_company_fundamentals(ticker)

            pred_1d, models_1d, _ = train_and_predict(
                ml_data, FEATURE_COLUMNS, 'Target_1d', today_features, forecast_steps=1
            )
            pred_2d, models_2d, _ = train_and_predict(
                ml_data, FEATURE_COLUMNS, 'Target_2d', today_features, forecast_steps=2
            )
            pred_5d, models_5d, _ = train_and_predict(
                ml_data, FEATURE_COLUMNS, 'Target_5d', today_features, forecast_steps=5
            )

            def pct_change(pred, base):
                if pred is None or base == 0:
                    return None
                return round(((pred - base) / base) * 100, 2)

            geo_score = calculate_geo_sentiment_from_news(ticker, active_geo_events)

            recent_prices = data['Close'].tail(30).tolist()
            recent_prices = [round(float(p), 2) for p in recent_prices]

            # Display ticker without .NS suffix for cleaner UI
            display_ticker = ticker.replace('.NS', '')

            result = {
                'ticker': display_ticker,
                'yf_ticker': ticker,
                'company_name': fundamentals.get('company_name', display_ticker),
                'sector': fundamentals.get('sector', SECTOR_MAP.get(ticker, 'Unknown')),
                'current_price': round(current_price, 2),
                'currency': currency_symbol,

                'pred_tomorrow': round(float(pred_1d), 2) if pred_1d else None,
                'change_tomorrow_pct': pct_change(pred_1d, current_price),
                'models_tomorrow': {k: round(float(v), 2) for k, v in models_1d.items()} if models_1d else {},

                'pred_day_after': round(float(pred_2d), 2) if pred_2d else None,
                'change_day_after_pct': pct_change(pred_2d, current_price),
                'models_day_after': {k: round(float(v), 2) for k, v in models_2d.items()} if models_2d else {},

                'pred_next_week': round(float(pred_5d), 2) if pred_5d else None,
                'change_next_week_pct': pct_change(pred_5d, current_price),
                'models_next_week': {k: round(float(v), 2) for k, v in models_5d.items()} if models_5d else {},

                'geo_sentiment': round(geo_score * 100, 1),
                'fundamentals': {
                    'market_cap': fundamentals.get('market_cap'),
                    'pe_ratio': round(fundamentals['pe_ratio'], 2) if fundamentals.get('pe_ratio') else None,
                    'forward_pe': round(fundamentals['forward_pe'], 2) if fundamentals.get('forward_pe') else None,
                    'profit_margin': round(fundamentals['profit_margin'] * 100, 2) if fundamentals.get('profit_margin') else None,
                    'revenue_growth': round(fundamentals['revenue_growth'] * 100, 2) if fundamentals.get('revenue_growth') else None,
                    'free_cash_flow': fundamentals.get('free_cash_flow'),
                    'debt_to_equity': round(fundamentals['debt_to_equity'], 2) if fundamentals.get('debt_to_equity') else None,
                    'beta': round(fundamentals['beta'], 2) if fundamentals.get('beta') else None,
                    'fifty_two_week_high': fundamentals.get('fifty_two_week_high'),
                    'fifty_two_week_low': fundamentals.get('fifty_two_week_low'),
                },

                'price_history': recent_prices,

                'technicals': {
                    'rsi': round(float(data['RSI_14'].iloc[-1]), 2) if not pd.isna(data['RSI_14'].iloc[-1]) else None,
                    'macd': round(float(data['MACD'].iloc[-1]), 2) if not pd.isna(data['MACD'].iloc[-1]) else None,
                    'bb_position': round(float(data['BB_Position'].iloc[-1]), 2) if not pd.isna(data['BB_Position'].iloc[-1]) else None,
                    'atr': round(float(data['ATR_14'].iloc[-1]), 2) if not pd.isna(data['ATR_14'].iloc[-1]) else None,
                    'volume_ratio': round(float(data['Volume_Ratio'].iloc[-1]), 2) if not pd.isna(data['Volume_Ratio'].iloc[-1]) else None,
                }
            }

            results.append(result)

            direction_1d = "🟢" if (pred_1d and pred_1d > current_price) else "🔴"
            direction_5d = "🟢" if (pred_5d and pred_5d > current_price) else "🔴"
            print(f"✅  {currency_symbol}{current_price:.2f} → Tomorrow: {direction_1d} {currency_symbol}{pred_1d:.2f} ({pct_change(pred_1d, current_price):+.2f}%)  |  Next Week: {direction_5d} {currency_symbol}{pred_5d:.2f} ({pct_change(pred_5d, current_price):+.2f}%)")

        except Exception as e:
            print(f"❌ Error: {e}")

    results.sort(key=lambda x: x.get('change_next_week_pct') or 0, reverse=True)

    today = datetime.now(tz)
    tomorrow = get_next_business_day(today)
    day_after = get_next_business_day(tomorrow)
    
    next_week = today + timedelta(days=7)
    if next_week.weekday() >= 5:
        next_week = get_next_business_day(next_week - timedelta(days=1))

    output = {
        'generated_at': datetime.now(tz).isoformat(),
        'market': market_label,
        'currency': currency_symbol,
        'timezone': timezone_str,
        'prediction_dates': {
            'today': today.strftime('%Y-%m-%d'),
            'tomorrow': tomorrow.strftime('%Y-%m-%d'),
            'day_after_tomorrow': day_after.strftime('%Y-%m-%d'),
            'next_week': next_week.strftime('%Y-%m-%d'),
            'today_display': today.strftime('%A, %B %d, %Y'),
            'tomorrow_display': tomorrow.strftime('%A, %B %d, %Y'),
            'day_after_display': day_after.strftime('%A, %B %d, %Y'),
            'next_week_display': next_week.strftime('%A, %B %d, %Y'),
        },
        'active_geo_events': [
            {
                'name': evt['name'],
                'description': GEO_EVENT_IMPACTS.get(evt['name'], {}).get('description', ''),
                'severity': evt['severity'],
                'impact_pct': GEO_EVENT_IMPACTS.get(evt['name'], {}).get('impact_change', 0),
                'affected': GEO_EVENT_IMPACTS.get(evt['name'], {}).get('affected_sectors', []),
                'status': evt['status']
            }
            for evt in active_geo_events if evt['status'] == 'active'
        ],
        'models_used': [
            'Linear Regression', 'XGBoost', 'Random Forest',
            'Gradient Boosting', 'ARIMA', 'Exponential Smoothing'
        ],
        'features_used': [
            'RSI', 'MACD', 'Bollinger Bands', 'ATR', 'OBV',
            'Stochastic Oscillator', 'Volume Analysis', 'Moving Averages',
            'Geopolitical Sentiment', 'Company Fundamentals'
        ],
        'stocks': results
    }

    return output


def save_results(output, json_filename, label):
    """Save results to JSON"""
    os.makedirs('public/data', exist_ok=True)
    json_path = f'public/data/{json_filename}'
    with open(json_path, 'w') as f:
        json.dump(output, f, indent=2, default=str)
    print(f"\n  📄 JSON saved to: {json_path}")

    stocks = output['stocks']
    cs = output.get('currency', '$')

    # Print summary table
    print(f"\n{'='*100}")
    print(f"  📈 {label} PREDICTION SUMMARY (Sorted by Next Week Gain)")
    print(f"{'='*100}")
    print(f"  {'Ticker':<12} {'Price':>10} {'Tomorrow':>12} {'Chg%':>8} {'Day After':>12} {'Chg%':>8} {'Next Wk':>12} {'Chg%':>8} {'Geo%':>6}")
    print(f"  {'-'*12:<12} {'-'*10:>10} {'-'*12:>12} {'-'*8:>8} {'-'*12:>12} {'-'*8:>8} {'-'*12:>12} {'-'*8:>8} {'-'*6:>6}")

    for s in stocks:
        t_dir = "🟢" if (s['change_tomorrow_pct'] or 0) > 0 else "🔴"
        w_dir = "🟢" if (s['change_next_week_pct'] or 0) > 0 else "🔴"
        print(f"  {s['ticker']:<12} {cs}{s['current_price']:>8.2f}  {t_dir}{cs}{s['pred_tomorrow'] or 0:>9.2f} {s['change_tomorrow_pct'] or 0:>+7.2f}%  {cs}{s['pred_day_after'] or 0:>9.2f} {s['change_day_after_pct'] or 0:>+7.2f}%  {w_dir}{cs}{s['pred_next_week'] or 0:>9.2f} {s['change_next_week_pct'] or 0:>+7.2f}%  {s['geo_sentiment']:>5.1f}")

    print(f"{'='*100}")
    print(f"\n  ✅ {label} analysis complete! {len(stocks)} stocks processed.\n")


def save_excel(us_output, india_output):
    """Save US and Indian stocks to separate sheets in Excel"""
    excel_path = 'Stock_Predictions_Data.xlsx'
    
    with pd.ExcelWriter(excel_path, engine='openpyxl') as writer:
        for output, sheet_name in [(us_output, 'US Stocks'), (india_output, 'Indian Stocks')]:
            rows = []
            for s in output['stocks']:
                rows.append({
                    'Market': output['market'],
                    'Ticker': s['ticker'],
                    'Company': s['company_name'],
                    'Sector': s['sector'],
                    'Current Price': s['current_price'],
                    'Currency': s.get('currency', '$'),
                    'Tomorrow Predicted': s['pred_tomorrow'],
                    'Tomorrow Change (%)': s['change_tomorrow_pct'],
                    'Day After Predicted': s['pred_day_after'],
                    'Day After Change (%)': s['change_day_after_pct'],
                    'Next Week Predicted': s['pred_next_week'],
                    'Next Week Change (%)': s['change_next_week_pct'],
                    'Geo Sentiment (%)': s['geo_sentiment'],
                    'RSI': s['technicals']['rsi'],
                    'MACD': s['technicals']['macd'],
                    'P/E Ratio': s['fundamentals']['pe_ratio'],
                    'Market Cap': s['fundamentals']['market_cap'],
                    'Free Cash Flow': s['fundamentals']['free_cash_flow'],
                })
            if rows:
                df = pd.DataFrame(rows)
                df.to_excel(writer, sheet_name=sheet_name, index=False)
    print(f"  📊 Excel saved to: {excel_path} (Separate sheets)")


if __name__ == '__main__':
    # Run US stocks (Eastern Time)
    us_output = run_predictions(US_TICKERS, ACTIVE_GEO_EVENTS_US, market_label='US', currency_symbol='$', timezone_str='America/New_York')
    save_results(us_output, 'predictions_us.json', 'US')

    # Run Indian stocks (India Standard Time)
    india_output = run_predictions(INDIAN_TICKERS, ACTIVE_GEO_EVENTS_INDIA, market_label='India', currency_symbol='₹', timezone_str='Asia/Kolkata')
    save_results(india_output, 'predictions_india.json', 'INDIA')

    # Save combined Excel
    save_excel(us_output, india_output)

    print(f"\n  🎉 ALL DONE! US ({len(us_output['stocks'])}) + India ({len(india_output['stocks'])}) stocks processed.")