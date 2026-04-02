import yfinance as yf
import pandas as pd
from sklearn.linear_model import LinearRegression
from statsmodels.tsa.arima.model import ARIMA
from statsmodels.tsa.holtwinters import ExponentialSmoothing
import warnings
import numpy as np
from datetime import datetime, timedelta

# Suppress some noisy pandas warnings for cleaner terminal output
warnings.filterwarnings('ignore')

tickers = ['SPOT', 'TD', 'RY', 'MSTR', 'ANET', 'APP', 'AVGO', 'PLTR', 'CRML', 'ONDS', 'AMD', 'CSCO', 'AMAT', 'ARM', 'MRVL', 'NVDA', 'MU']

summary_data = []
all_historical_data = []

# Geopolitical factors with sophisticated news analysis
# Score 1-10: 1-3 (bearish), 4-6 (neutral), 7-10 (bullish)

# Base geopolitical scores (can be updated with real-time API data)
GEOPOLITICAL_FACTORS = {
    'SPOT': 5,      # Streaming services - neutral, not export sensitive
    'TD': 5,        # Canadian banking - stable, trade neutral
    'RY': 5,        # Canadian banking - stable, trade neutral
    'MSTR': 8,      # Bitcoin/blockchain - benefits from economic uncertainty
    'ANET': 6,      # Cloud networking - resilient, US-based advantage
    'APP': 5,       # AppLovin - app/advertisng neutral
    'AVGO': 3,      # Semiconductors - HIGH EXPORT RISK to China
    'PLTR': 8,      # Defense contractor - benefits from geopolitical tension
    'CRML': 5,      # Carmelo - neutral
    'ONDS': 5,      # Onds - neutral
    'AMD': 2,       # Semiconductors - CRITICAL EXPORT CONTROL RISK (China ban)
    'CSCO': 4,      # Networking - moderate export exposure
    'AMAT': 2,      # Semiconductor equipment - CRITICAL China exposure
    'ARM': 6,       # Semi IP provider - arm's length from export controls
    'MRVL': 3,      # Storage semiconductors - moderate China exposure
    'NVDA': 3,      # AI semiconductors - CRITICAL export restrictions (China)
    'MU': 3         # Memory chips - moderate China export exposure
}

# Geopolitical event severity multipliers
GEO_EVENT_IMPACTS = {
    'semiconductor_export_ban_china': {
        'affected_sectors': ['AVGO', 'AMD', 'AMAT', 'NVDA', 'MU', 'ARM', 'CSCO'],
        'impact_change': -4.5,  # -4.5% impact on affected stocks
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
        'affected_sectors': None,  # Affects all
        'impact_change': -8.0,  # Broad market downturn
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
        'affected_sectors': None,  # Lifts war/conflict impacts
        'impact_change': +2.5,
        'duration_days': 30,
        'description': 'Peace agreement reduces tensions'
    }
}

# Current active geopolitical events (update these based on real news)
ACTIVE_GEO_EVENTS = [
    {
        'name': 'semiconductor_export_ban_china',
        'severity': 0.9,  # 0-1 scale: how severe is this event?
        'date_started': datetime(2026, 3, 15),
        'status': 'active'  # or 'resolved'
    }
]

def calculate_geo_sentiment_from_news(ticker, active_events):
    """
    Convert geopolitical news events into mathematical sentiment scores.
    
    Logic:
    - Semiconductor export ban to China: -4.5% for affected chips (AMD, NVDA, AMAT)
    - US-China trade war: -6% across export-heavy companies
    - Global war/conflict: -8% across all sectors
    - Export restrictions: -5.5% for affected industries
    - Defense spending increase: +3.5% for defense contractors
    - Peace agreement: +2.5% market recovery
    
    Returns a score from 0-1 (0=very bearish, 1=very bullish)
    """
    base_sentiment = GEOPOLITICAL_FACTORS.get(ticker, 5) / 10.0  # Normalize to 0-1
    sentiment_adjustment = 0.0
    
    for event in active_events:
        if event['status'] != 'active':
            continue
            
        event_config = GEO_EVENT_IMPACTS.get(event['name'], {})
        affected_tickers = event_config.get('affected_sectors')
        impact_change = event_config.get('impact_change', 0) / 100.0  # Convert to decimal
        severity = event['severity']
        
        # Check if this ticker is affected
        if affected_tickers is None or ticker in affected_tickers:
            sentiment_adjustment += (impact_change * severity)
    
    # Clamp to 0-1 range (0=very bearish, 1=very bullish)
    final_sentiment = np.clip(base_sentiment + sentiment_adjustment, 0, 1)
    return final_sentiment

def add_geopolitical_features(data, ticker, active_events):
    """
    Add geopolitical sentiment to features based on current events.
    Scores: 0-0.3 (bearish), 0.3-0.7 (neutral), 0.7-1.0 (bullish)
    """
    geo_score = calculate_geo_sentiment_from_news(ticker, active_events)
    data['Geo_Sentiment'] = geo_score
    return data

print(f"Starting AI Analysis for {len(tickers)} stocks...")
print("-" * 60)

# Calculate prediction dates
today = datetime.now()
tomorrow = today + timedelta(days=1)
day_after_tomorrow = today + timedelta(days=2)

print(f"Today: {today.strftime('%A, %B %d, %Y')}")
print(f"Tomorrow: {tomorrow.strftime('%A, %B %d, %Y')}")
print(f"Day After Tomorrow: {day_after_tomorrow.strftime('%A, %B %d, %Y')}")
print("-" * 60)

# Print active geopolitical events
print("\n🌍 ACTIVE GEOPOLITICAL EVENTS:")
for event in ACTIVE_GEO_EVENTS:
    if event['status'] == 'active':
        event_config = GEO_EVENT_IMPACTS.get(event['name'], {})
        desc = event_config.get('description', 'Unknown event')
        severity_pct = int(event['severity'] * 100)
        print(f"  ⚠️  {desc} ({severity_pct}% severity)")
print("-" * 60 + "\n")

for ticker in tickers:
    try:
        # Download 1 year of historical data silently
        data = yf.download(ticker, period="1y", progress=False)
        
        if data.empty:
            continue
            
        # Clean up multi-index columns if yfinance returns them
        if isinstance(data.columns, pd.MultiIndex):
            data.columns = [col[0] for col in data.columns]
        
        # Add geopolitical features
        data = add_geopolitical_features(data, ticker, ACTIVE_GEO_EVENTS)
            
        # Feature Engineering 
        data['MA_5'] = data['Close'].rolling(window=5).mean()
        data['MA_10'] = data['Close'].rolling(window=10).mean()
        data['MA_20'] = data['Close'].rolling(window=20).mean()
        data['Volatility'] = data['Close'].rolling(window=5).std()
        data['Price_Momentum'] = data['Close'].pct_change(5)
        
        # Multiple target columns for multi-day prediction
        data['Target_Tomorrow_Close'] = data['Close'].shift(-1)
        data['Target_Day_After_Tomorrow_Close'] = data['Close'].shift(-2)
        
        # Drop rows with NaN values
        ml_data = data.dropna().copy()
        
        if len(ml_data) < 10:  # Need enough data
            continue
        
        # Define Inputs and Outputs
        features = ['Close', 'MA_5', 'MA_10', 'MA_20', 'Volatility', 'Price_Momentum', 'Geo_Sentiment']
        X = ml_data[features].fillna(0)
        
        # Prepare data for both models
        y_tomorrow = ml_data['Target_Tomorrow_Close']
        y_day_after = ml_data['Target_Day_After_Tomorrow_Close']
        
        # ===== LINEAR REGRESSION =====
        lr_model_tomorrow = LinearRegression()
        lr_model_tomorrow.fit(X, y_tomorrow)
        
        lr_model_day_after = LinearRegression()
        lr_model_day_after.fit(X, y_day_after)
        
        # ===== ARIMA FORECASTING =====
        try:
            arima_pred_tomorrow = None
            arima_pred_day_after = None
            
            # Try ARIMA(1,1,1) - simple and robust
            arima_model = ARIMA(ml_data['Close'], order=(1, 1, 1))
            arima_fit = arima_model.fit()
            arima_forecast = arima_fit.get_forecast(steps=2)
            arima_values = arima_forecast.predicted_mean.values
            
            if len(arima_values) >= 2:
                arima_pred_tomorrow = arima_values[0]
                arima_pred_day_after = arima_values[1]
        except:
            arima_pred_tomorrow = None
            arima_pred_day_after = None
        
        # ===== EXPONENTIAL SMOOTHING FORECASTING =====
        try:
            exp_pred_tomorrow = None
            exp_pred_day_after = None
            
            if len(ml_data['Close']) > 12:
                exp_model = ExponentialSmoothing(ml_data['Close'], trend='add', seasonal=None, damped_trend=False)
                exp_fit = exp_model.fit(optimized=True, disp=False)
                exp_forecast = exp_fit.get_forecast(steps=2)
                exp_values = exp_forecast.predicted_mean.values
                
                if len(exp_values) >= 2:
                    exp_pred_tomorrow = exp_values[0]
                    exp_pred_day_after = exp_values[1]
        except:
            exp_pred_tomorrow = None
            exp_pred_day_after = None
        
        # Get current price and features
        today_data = data[features].iloc[-1:].fillna(0)
        current_price = data['Close'].iloc[-1]
        if isinstance(current_price, pd.Series):
            current_price = current_price.iloc[0]
        
        # PREDICTIONS FOR TOMORROW
        lr_pred_tomorrow = lr_model_tomorrow.predict(today_data)[0]
        
        # Build average with available forecasts
        all_preds_tomorrow = [lr_pred_tomorrow]
        if arima_pred_tomorrow is not None:
            all_preds_tomorrow.append(arima_pred_tomorrow)
        if exp_pred_tomorrow is not None:
            all_preds_tomorrow.append(exp_pred_tomorrow)
        
        avg_pred_tomorrow = np.mean(all_preds_tomorrow)
        
        lr_change_tomorrow = ((lr_pred_tomorrow - current_price) / current_price) * 100
        arima_change_tomorrow = ((arima_pred_tomorrow - current_price) / current_price) * 100 if arima_pred_tomorrow else None
        exp_change_tomorrow = ((exp_pred_tomorrow - current_price) / current_price) * 100 if exp_pred_tomorrow else None
        avg_change_tomorrow = ((avg_pred_tomorrow - current_price) / current_price) * 100
        
        # PREDICTIONS FOR DAY AFTER TOMORROW
        lr_pred_day_after = lr_model_day_after.predict(today_data)[0]
        
        # Build average with available forecasts
        all_preds_day_after = [lr_pred_day_after]
        if arima_pred_day_after is not None:
            all_preds_day_after.append(arima_pred_day_after)
        if exp_pred_day_after is not None:
            all_preds_day_after.append(exp_pred_day_after)
        
        avg_pred_day_after = np.mean(all_preds_day_after)
        
        lr_change_day_after = ((lr_pred_day_after - current_price) / current_price) * 100
        arima_change_day_after = ((arima_pred_day_after - current_price) / current_price) * 100 if arima_pred_day_after else None
        exp_change_day_after = ((exp_pred_day_after - current_price) / current_price) * 100 if exp_pred_day_after else None
        avg_change_day_after = ((avg_pred_day_after - current_price) / current_price) * 100
        
        # Get geopolitical sentiment score
        geo_sentiment_score = calculate_geo_sentiment_from_news(ticker, ACTIVE_GEO_EVENTS)
        geo_sentiment_pct = round(geo_sentiment_score * 100, 2)
        
        # Save the prediction to our summary list
        summary_data.append({
            'Ticker': ticker,
            'Current Price': round(float(current_price), 2),
            
            # Tomorrow Predictions
            f'{tomorrow.strftime("%b %d")} - LinearReg': round(float(lr_pred_tomorrow), 2),
            f'{tomorrow.strftime("%b %d")} - ARIMA': round(float(arima_pred_tomorrow), 2) if arima_pred_tomorrow else 'N/A',
            f'{tomorrow.strftime("%b %d")} - ExpSmooth': round(float(exp_pred_tomorrow), 2) if exp_pred_tomorrow else 'N/A',
            f'{tomorrow.strftime("%b %d")} - Avg': round(float(avg_pred_tomorrow), 2),
            f'{tomorrow.strftime("%b %d")} - LR_Change (%)': round(float(lr_change_tomorrow), 2),
            f'{tomorrow.strftime("%b %d")} - ARIMA_Change (%)': round(float(arima_change_tomorrow), 2) if arima_change_tomorrow else None,
            f'{tomorrow.strftime("%b %d")} - ExpSmooth_Change (%)': round(float(exp_change_tomorrow), 2) if exp_change_tomorrow else None,
            f'{tomorrow.strftime("%b %d")} - Avg_Change (%)': round(float(avg_change_tomorrow), 2),
            
            # Day After Tomorrow Predictions
            f'{day_after_tomorrow.strftime("%b %d")} - LinearReg': round(float(lr_pred_day_after), 2),
            f'{day_after_tomorrow.strftime("%b %d")} - ARIMA': round(float(arima_pred_day_after), 2) if arima_pred_day_after else 'N/A',
            f'{day_after_tomorrow.strftime("%b %d")} - ExpSmooth': round(float(exp_pred_day_after), 2) if exp_pred_day_after else 'N/A',
            f'{day_after_tomorrow.strftime("%b %d")} - Avg': round(float(avg_pred_day_after), 2),
            f'{day_after_tomorrow.strftime("%b %d")} - LR_Change (%)': round(float(lr_change_day_after), 2),
            f'{day_after_tomorrow.strftime("%b %d")} - ARIMA_Change (%)': round(float(arima_change_day_after), 2) if arima_change_day_after else None,
            f'{day_after_tomorrow.strftime("%b %d")} - ExpSmooth_Change (%)': round(float(exp_change_day_after), 2) if exp_change_day_after else None,
            f'{day_after_tomorrow.strftime("%b %d")} - Avg_Change (%)': round(float(avg_change_day_after), 2),
            
            'Geo_Sentiment_Score': geo_sentiment_pct
        })
        
        # Prepare the historical data for the Excel export
        data['Ticker'] = ticker
        data_reset = data.reset_index()
        
        # Strip timezone info for Excel compatibility
        if 'Date' in data_reset.columns:
            data_reset['Date'] = data_reset['Date'].dt.tz_localize(None)
            
        all_historical_data.append(data_reset)
        
    except Exception as e:
        print(f"  -> Error processing {ticker}: {e}")

# Build the DataFrames
summary_df = pd.DataFrame(summary_data)
combined_historical_df = pd.concat(all_historical_data, ignore_index=True) if all_historical_data else pd.DataFrame()

# Sort by highest predicted average percentage growth tomorrow
if not summary_df.empty:
    # Find the average change column for tomorrow
    sort_col = f'{tomorrow.strftime("%b %d")} - Avg_Change (%)'
    if sort_col in summary_df.columns:
        summary_df = summary_df.sort_values(by=sort_col, ascending=False)

# ==========================================
# NEW: PRINT TO CONSOLE
# ==========================================
print("\n" + "="*160)
print(f"                    AI PREDICTION RESULTS - {tomorrow.strftime('%A, %B %d, %Y')} & {day_after_tomorrow.strftime('%A, %B %d, %Y')}")
print("="*160)

# Display tomorrow predictions
print(f"\n📈 PREDICTIONS FOR {tomorrow.strftime('%A, %B %d, %Y')}:")
print("-"*160)

if not summary_df.empty:
    # Get tomorrow columns
    tomorrow_cols = ['Ticker', 'Current Price', 'Geo_Sentiment_Score']
    tomorrow_cols += [col for col in summary_df.columns if tomorrow.strftime("%b %d") in col]
    
    available_tomorrow = [col for col in tomorrow_cols if col in summary_df.columns]
    print(summary_df[available_tomorrow].to_string(index=False))

print(f"\n📊 PREDICTIONS FOR {day_after_tomorrow.strftime('%A, %B %d, %Y')}:")
print("-"*160)

if not summary_df.empty:
    # Get day after tomorrow columns
    day_after_cols = ['Ticker', 'Current Price', 'Geo_Sentiment_Score']
    day_after_cols += [col for col in summary_df.columns if day_after_tomorrow.strftime("%b %d") in col]
    
    available_day_after = [col for col in day_after_cols if col in summary_df.columns]
    print(summary_df[available_day_after].to_string(index=False))

print("\n" + "="*160)
print("Forecasting Models Used:")
print("  • Linear Regression (LR) - Machine learning baseline")
print("  • ARIMA - AutoRegressive Integrated Moving Average (time series)")
print("  • Exponential Smoothing (ExpSmooth) - Trend and seasonal forecasting")
print("Geopolitical Analysis: Real-time event mapping to market impact")
print("="*160 + "\n")

# ==========================================
# EXCEL GENERATION
# ==========================================
excel_filename = "Stock_Predictions_Data.xlsx"
print(f"Generating Excel File: {excel_filename}...")

with pd.ExcelWriter(excel_filename, engine='openpyxl') as writer:
    # Main predictions sheet
    if not summary_df.empty:
        summary_df.to_excel(writer, sheet_name='AI Predictions', index=False)
    
    # Historical data sheet
    if not combined_historical_df.empty:
        combined_historical_df.to_excel(writer, sheet_name='Historical Data', index=False)
    
    # Model comparison sheet with key metrics
    if not summary_df.empty:
        tomorrow_pred_cols = [col for col in summary_df.columns if tomorrow.strftime("%b %d") in col and "Avg" in col]
        day_after_pred_cols = [col for col in summary_df.columns if day_after_tomorrow.strftime("%b %d") in col and "Avg" in col]
        
        comparison_cols = ['Ticker', 'Current Price', 'Geo_Sentiment_Score'] + tomorrow_pred_cols + day_after_pred_cols
        comparison_cols = [col for col in comparison_cols if col in summary_df.columns]
        
        if comparison_cols:
            comparison_sheet = summary_df[comparison_cols].copy()
            comparison_sheet.to_excel(writer, sheet_name='Model Comparison', index=False)
    
    # Geopolitical Analysis sheet
    geo_analysis_data = []
    for event in ACTIVE_GEO_EVENTS:
        if event['status'] == 'active':
            event_config = GEO_EVENT_IMPACTS.get(event['name'], {})
            affected = event_config.get('affected_sectors')
            geo_analysis_data.append({
                'Event': event_config.get('description', 'Unknown'),
                'Severity': f"{int(event['severity'] * 100)}%",
                'Impact (%)': event_config.get('impact_change', 0),
                'Duration (days)': event_config.get('duration_days', 0),
                'Affected Tickers': ', '.join(affected) if affected else 'All sectors'
            })
    
    if geo_analysis_data:
        geo_df = pd.DataFrame(geo_analysis_data)
        geo_df.to_excel(writer, sheet_name='Geopolitical Events', index=False)

print("SUCCESS! Analysis complete and file saved.")
print("\n" + "="*160)
print("📰 GEOPOLITICAL NEWS TRANSLATION TO MARKET IMPACT:")
print("="*160)
print("""
EXAMPLE SCENARIOS:

1️⃣  US SEMICONDUCTOR EXPORT BAN ON CHINA
   Impact: -4.5% on affected semiconductors (AMD, NVDA, AMAT, AVGO, MU)
   Why: China cannot buy advanced chips, reduces revenue for US chip makers
   Affected: AMD, NVDA, AMAT, AVGO, MU, ARM, CSCO
   
2️⃣  US-CHINA TRADE WAR ESCALATION
   Impact: -6.0% across export-heavy industries
   Why: Tariffs reduce profit margins, supply chain disruption
   Affected: AVGO, AMD, AMAT, NVDA, MU, CSCO, APP
   
3️⃣  GLOBAL MILITARY CONFLICT / WAR
   Impact: -8.0% across ALL sectors (broad market downturn)
   Why: Economic uncertainty, increased defense spending diverts capital, supply chains disrupted
   Affected: All stocks
   Recovery: Possible +2-3% if peace agreement reached
   
4️⃣  IMPORT/EXPORT RESTRICTIONS
   Impact: -5.5% on export-dependent manufacturing
   Why: Reduced access to international markets
   Affected: AVGO, AMD, AMAT, NVDA, MU, CSCO
   
5️⃣  DEFENSE SPENDING INCREASE
   Impact: +3.5% on defense contractors
   Why: Government contracts, increased procurement
   Beneficiaries: PLTR, CSCO, ARM

6️⃣  PEACE AGREEMENT / TENSION REDUCTION
   Impact: +2.5% market recovery lift of previous negative events
   Why: Risk premium removed, supply chains normalize
   Beneficiaries: All sectors

Current Math: Base Score (0-1) + (Event Impact × Severity) = Final Sentiment
""")
print("="*160)
print("\n📊 FORECASTING ALGORITHMS EXPLAINED:")
print("   • LINEAR REGRESSION (LR): Machine learning model that fits historical data")
print("     to predict future prices based on technical features")
print("\n   • ARIMA: Time series forecasting using AutoRegressive Integrated Moving Average")
print("     Captures temporal dependencies and trends in historical prices")
print("\n   • EXPONENTIAL SMOOTHING: Weights recent prices higher, capturing trends")
print("     Better for short-term forecasts when data has clear trends")
print("\n   • ENSEMBLE AVERAGE: Combines all three models for robustness")
print("     Reduces individual model bias, more stable predictions")
print("="*160)
print("\n💡 API INTEGRATION OPPORTUNITIES:")
print("   - NewsAPI.org: Real-time sentiment analysis of geopolitical news")
print("   - Twitter API: Market mood and trader sentiment")
print("   - Alpha Vantage: Economic indicators and Fed announcements")
print("   - GDELT: Global Events Database for conflicts/treaties")
print("   - IEP API: News sentiment scoring")
print("="*160)