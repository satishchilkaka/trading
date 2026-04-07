/* ============================================================
   StockPulse AI - Frontend Application Logic
   Supports US & Indian Stock Markets with Tab Navigation
   ============================================================ */

const DATA_URLS = {
    us: 'data/predictions_us.json',
    india: 'data/predictions_india.json'
};

let marketData = {};  // { us: {...}, india: {...} }
let currentTab = localStorage.getItem('activeMarketTab') || 'us';
let stockData = null;

// ============================================================
// Initialization
// ============================================================

document.addEventListener('DOMContentLoaded', () => {
    loadAllData();
});

async function loadAllData() {
    showLoading(true);
    try {
        const [usRes, indiaRes] = await Promise.all([
            fetch(DATA_URLS.us + '?t=' + Date.now()).then(r => r.ok ? r.json() : null).catch(() => null),
            fetch(DATA_URLS.india + '?t=' + Date.now()).then(r => r.ok ? r.json() : null).catch(() => null)
        ]);

        if (usRes) marketData.us = usRes;
        if (indiaRes) marketData.india = indiaRes;

        if (!usRes && !indiaRes) {
            throw new Error('No data');
        }

        // Default to saved tab if available, else US, else India
        if (currentTab === 'india' && marketData.india) {
            switchTab('india');
        } else if (currentTab === 'us' && marketData.us) {
            switchTab('us');
        } else if (marketData.us) {
            switchTab('us');
        } else {
            switchTab('india');
        }
        
        // Fetch real-time prices right after initializing the static predictions
        fetchLivePrices();

    } catch (err) {
        console.error('Error loading data:', err);
        showError(`Error occurred: ${err.message}<br><small>${err.stack}</small>`);
        showLoading(false);
    }
}

function switchTab(tab) {
    currentTab = tab;
    localStorage.setItem('activeMarketTab', tab);
    stockData = marketData[tab];

    // Update tab button styles
    document.querySelectorAll('.tab-btn').forEach(btn => btn.classList.remove('active'));
    const activeBtn = document.getElementById(`tab-${tab}`);
    if (activeBtn) activeBtn.classList.add('active');

    if (stockData) {
        showLoading(false);
        renderCurrentTab();
    } else {
        showLoading(false);
        const label = tab === 'us' ? 'US' : 'Indian';
        showError(`No ${label} stock prediction data available. Run main.py to generate predictions.`);
    }
}

async function fetchLivePrices() {
    if (!stockData || !stockData.stocks) return;

    try {
        // Collect all tickers for the current tab
        const tickers = stockData.stocks.map(s => s.yf_ticker || s.ticker).join(',');
        if (!tickers) return;

        const yfUrl = `https://query1.finance.yahoo.com/v7/finance/quote?symbols=${tickers}`;
        // Using a reliable public CORS proxy to bypass browser security for Yahoo API
        const proxyUrl = `https://corsproxy.io/?url=${encodeURIComponent(yfUrl)}`;

        const res = await fetch(proxyUrl);
        if (res.ok) {
            const data = await res.json();
            const quotes = data.quoteResponse.result;

            if (quotes && quotes.length > 0) {
                let updated = false;
                for (let quote of quotes) {
                    const stock = stockData.stocks.find(s => (s.yf_ticker || s.ticker) === quote.symbol);
                    if (stock && quote.regularMarketPrice) {
                        if (stock.current_price !== quote.regularMarketPrice) {
                            stock.current_price = quote.regularMarketPrice;
                            updated = true;
                        }
                    }
                }
                
                // If prices changed, re-render the view
                if (updated) {
                    renderCurrentTab();
                }
            }
        }
    } catch (err) {
        console.warn("Failed to fetch live prices silently:", err);
    }
}

// Automatically poll for live prices every 30 seconds
setInterval(fetchLivePrices, 30000);

async function refreshData() {
    const btn = document.getElementById('refreshBtn');
    btn.classList.add('loading');
    btn.disabled = true;
    showLoading(true);

    try {
        await fetchLivePrices();
        showLoading(false);
    } catch (err) {
        console.error('Error refreshing data:', err);
        showError(`Failed to fetch live market data from Yahoo API: ${err.message}`);
        showLoading(false);
    } finally {
        btn.classList.remove('loading');
        btn.disabled = false;
    }
}

// ============================================================
// Rendering
// ============================================================

function renderCurrentTab() {
    if (!stockData) return;
    
    // Get sort preference
    const sortSelect = document.getElementById('sortSelect');
    const sortVal = sortSelect ? sortSelect.value : 'performance_desc';
    
    // Create sorted copy of stocks
    const sortedStocks = [...stockData.stocks].sort((a, b) => {
        if (sortVal === 'performance_desc') {
            const aPerf = a.change_next_week_pct || 0;
            const bPerf = b.change_next_week_pct || 0;
            return bPerf - aPerf;
        } else if (sortVal === 'market_cap_desc') {
            const aCap = (a.fundamentals && a.fundamentals.market_cap) ? a.fundamentals.market_cap : 0;
            const bCap = (b.fundamentals && b.fundamentals.market_cap) ? b.fundamentals.market_cap : 0;
            return bCap - aCap;
        }
        return 0; // fallback
    });

    renderDates(stockData.prediction_dates, stockData.timezone);
    renderGeoEvents(stockData.active_geo_events);
    renderInfoBar(stockData);
    renderStockCards(sortedStocks, stockData.currency || '$');
    updateLastUpdated(stockData.generated_at, stockData.timezone);
}

function renderDates(dates, timezone) {
    const tzLabel = timezone === 'Asia/Kolkata' ? ' (IST)' : timezone === 'America/New_York' ? ' (ET)' : '';
    document.getElementById('dateToday').textContent = dates.today_display + tzLabel;
    document.getElementById('dateTomorrow').textContent = dates.tomorrow_display;
    document.getElementById('dateDayAfter').textContent = dates.day_after_display;
    document.getElementById('dateNextWeek').textContent = dates.next_week_display;
}

function renderGeoEvents(events) {
    const container = document.getElementById('geoEventsList');
    if (!events || events.length === 0) {
        container.innerHTML = '<div class="geo-event-card" style="border-color: rgba(6, 214, 160, 0.2); background: var(--accent-green-dim); color: var(--accent-green);">✅ No major geopolitical risks active</div>';
        return;
    }

    container.innerHTML = events.map(evt => {
        const impactColor = evt.impact_pct > 0 ? 'var(--accent-green)' : 'var(--accent-red)';
        return `
            <div class="geo-event-card">
                <span>⚠️ ${evt.description}</span>
                <span class="geo-severity">${Math.round(evt.severity * 100)}% severity</span>
                <span class="geo-impact" style="color: ${impactColor}">${evt.impact_pct > 0 ? '+' : ''}${evt.impact_pct}%</span>
            </div>
        `;
    }).join('');
}

function renderInfoBar(data) {
    const tzShort = data.timezone === 'Asia/Kolkata' ? 'IST' : data.timezone === 'America/New_York' ? 'ET' : '';
    document.getElementById('featuresUsed').textContent = `${data.features_used.length} Features`;
    document.getElementById('stocksCount').textContent = `${data.stocks.length} Stocks (${data.market || 'US'}${tzShort ? ' · ' + tzShort : ''})`;
}

function updateLastUpdated(timestamp) {
    const date = new Date(timestamp);
    const now = new Date();
    const diffMs = now - date;
    const diffMin = Math.floor(diffMs / 60000);

    let text;
    if (diffMin < 1) text = 'Just now';
    else if (diffMin < 60) text = `${diffMin}m ago`;
    else if (diffMin < 1440) text = `${Math.floor(diffMin / 60)}h ago`;
    else text = date.toLocaleDateString();

    document.getElementById('lastUpdated').textContent = `Updated ${text}`;
}

// ============================================================
// Stock Cards
// ============================================================

function renderStockCards(stocks, currency) {
    const grid = document.getElementById('stocksGrid');
    grid.innerHTML = '';

    stocks.forEach((stock, index) => {
        const card = createStockCard(stock, index, currency);
        grid.appendChild(card);
    });
}

function createStockCard(stock, index, defaultCurrency) {
    const card = document.createElement('div');
    card.className = `stock-card ${getCardDirection(stock)}`;
    card.style.animationDelay = `${index * 60}ms`;
    card.id = `stock-card-${stock.ticker}`;

    const cs = stock.currency || defaultCurrency || '$';
    const changeTomorrow = stock.change_tomorrow_pct || 0;
    const changeDayAfter = stock.change_day_after_pct || 0;
    const changeWeek = stock.change_next_week_pct || 0;

    card.innerHTML = `
        <!-- Header -->
        <div class="card-header">
            <div class="card-ticker-group">
                <span class="card-ticker">${stock.ticker}</span>
                <span class="card-company">${stock.company_name}</span>
                <span class="card-sector">${stock.sector}</span>
            </div>
            <div class="card-price-section">
                <div class="card-current-price">${cs}${stock.current_price.toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2})}</div>
                <div class="card-price-label">Current Price</div>
            </div>
        </div>

        <!-- Sparkline -->
        <div class="card-sparkline">
            <canvas id="sparkline-${stock.ticker}" width="400" height="50"></canvas>
        </div>

        <!-- Predictions -->
        <div class="predictions-grid">
            <div class="prediction-cell">
                <div class="pred-label">Tomorrow</div>
                <div class="pred-price" style="color: ${changeTomorrow >= 0 ? 'var(--accent-green)' : 'var(--accent-red)'}">
                    ${cs}${stock.pred_tomorrow ? stock.pred_tomorrow.toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2}) : 'N/A'}
                </div>
                <span class="pred-change ${changeTomorrow >= 0 ? 'positive' : 'negative'}">
                    ${changeTomorrow >= 0 ? '+' : ''}${changeTomorrow.toFixed(2)}%
                </span>
            </div>
            <div class="prediction-cell">
                <div class="pred-label">Day After</div>
                <div class="pred-price" style="color: ${changeDayAfter >= 0 ? 'var(--accent-green)' : 'var(--accent-red)'}">
                    ${cs}${stock.pred_day_after ? stock.pred_day_after.toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2}) : 'N/A'}
                </div>
                <span class="pred-change ${changeDayAfter >= 0 ? 'positive' : 'negative'}">
                    ${changeDayAfter >= 0 ? '+' : ''}${changeDayAfter.toFixed(2)}%
                </span>
            </div>
            <div class="prediction-cell">
                <div class="pred-label">Next Week</div>
                <div class="pred-price" style="color: ${changeWeek >= 0 ? 'var(--accent-green)' : 'var(--accent-red)'}">
                    ${cs}${stock.pred_next_week ? stock.pred_next_week.toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2}) : 'N/A'}
                </div>
                <span class="pred-change ${changeWeek >= 0 ? 'positive' : 'negative'}">
                    ${changeWeek >= 0 ? '+' : ''}${changeWeek.toFixed(2)}%
                </span>
            </div>
        </div>

        <!-- Footer -->
        <div class="card-footer">
            <div class="card-indicators">
                ${stock.technicals.rsi !== null ? `
                <div class="indicator">
                    <span class="indicator-label">RSI</span>
                    <span class="indicator-value" style="color: ${getRSIColor(stock.technicals.rsi)}">${stock.technicals.rsi}</span>
                </div>` : ''}
                ${stock.technicals.macd !== null ? `
                <div class="indicator">
                    <span class="indicator-label">MACD</span>
                    <span class="indicator-value">${stock.technicals.macd.toFixed(2)}</span>
                </div>` : ''}
                ${stock.technicals.volume_ratio !== null ? `
                <div class="indicator">
                    <span class="indicator-label">Vol</span>
                    <span class="indicator-value">${stock.technicals.volume_ratio.toFixed(2)}x</span>
                </div>` : ''}
            </div>
            <div class="geo-gauge">
                <div class="geo-bar-container">
                    <div class="geo-bar-fill ${getGeoClass(stock.geo_sentiment)}" style="width: ${stock.geo_sentiment}%"></div>
                </div>
                <span class="geo-score-text" style="color: ${getGeoColor(stock.geo_sentiment)}">${stock.geo_sentiment}%</span>
            </div>
            <button class="details-btn" onclick="event.stopPropagation(); showDetails('${stock.ticker}')">Details</button>
        </div>
    `;

    // Draw sparkline after card is added to DOM
    requestAnimationFrame(() => {
        drawSparkline(stock.ticker, stock.price_history, getCardDirection(stock) === 'bullish');
    });

    return card;
}

// ============================================================
// Sparkline Chart
// ============================================================

function drawSparkline(ticker, prices, isBullish) {
    const canvas = document.getElementById(`sparkline-${ticker}`);
    if (!canvas || !prices || prices.length < 2) return;

    const ctx = canvas.getContext('2d');
    const dpr = window.devicePixelRatio || 1;

    canvas.width = canvas.offsetWidth * dpr;
    canvas.height = canvas.offsetHeight * dpr;
    ctx.scale(dpr, dpr);

    const w = canvas.offsetWidth;
    const h = canvas.offsetHeight;
    const padding = 4;

    const min = Math.min(...prices);
    const max = Math.max(...prices);
    const range = max - min || 1;

    const stepX = (w - padding * 2) / (prices.length - 1);

    // Gradient fill
    const gradient = ctx.createLinearGradient(0, 0, 0, h);
    if (isBullish) {
        gradient.addColorStop(0, 'rgba(6, 214, 160, 0.15)');
        gradient.addColorStop(1, 'rgba(6, 214, 160, 0)');
    } else {
        gradient.addColorStop(0, 'rgba(239, 68, 68, 0.15)');
        gradient.addColorStop(1, 'rgba(239, 68, 68, 0)');
    }

    // Draw fill
    ctx.beginPath();
    ctx.moveTo(padding, h);
    prices.forEach((price, i) => {
        const x = padding + i * stepX;
        const y = h - padding - ((price - min) / range) * (h - padding * 2);
        ctx.lineTo(x, y);
    });
    ctx.lineTo(padding + (prices.length - 1) * stepX, h);
    ctx.closePath();
    ctx.fillStyle = gradient;
    ctx.fill();

    // Draw line
    ctx.beginPath();
    prices.forEach((price, i) => {
        const x = padding + i * stepX;
        const y = h - padding - ((price - min) / range) * (h - padding * 2);
        if (i === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
    });
    ctx.strokeStyle = isBullish ? '#06d6a0' : '#ef4444';
    ctx.lineWidth = 1.5;
    ctx.stroke();

    // Draw endpoint dot
    const lastX = padding + (prices.length - 1) * stepX;
    const lastY = h - padding - ((prices[prices.length - 1] - min) / range) * (h - padding * 2);
    ctx.beginPath();
    ctx.arc(lastX, lastY, 3, 0, Math.PI * 2);
    ctx.fillStyle = isBullish ? '#06d6a0' : '#ef4444';
    ctx.fill();
}

// ============================================================
// Modal / Details View
// ============================================================

function showDetails(ticker) {
    const stock = stockData.stocks.find(s => s.ticker === ticker);
    if (!stock) return;

    const cs = stock.currency || stockData.currency || '$';
    const modal = document.getElementById('modalOverlay');
    const body = document.getElementById('modalBody');

    body.innerHTML = `
        <div class="modal-header">
            <div class="modal-ticker">${stock.ticker}</div>
            <div class="modal-company">${stock.company_name} · ${stock.sector}</div>
        </div>

        <!-- Current Price -->
        <div class="modal-section">
            <div class="modal-section-title">Current Price</div>
            <div style="font-size: 32px; font-weight: 800; font-family: 'JetBrains Mono', monospace; color: var(--text-primary);">
                ${cs}${stock.current_price.toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2})}
            </div>
        </div>

        <!-- Tomorrow Model Breakdown -->
        <div class="modal-section">
            <div class="modal-section-title">Tomorrow — Model Breakdown</div>
            <div class="model-breakdown">
                ${Object.entries(stock.models_tomorrow || {}).map(([model, price]) => `
                    <div class="model-item">
                        <span class="model-name">${model}</span>
                        <span class="model-value" style="color: ${price >= stock.current_price ? 'var(--accent-green)' : 'var(--accent-red)'}">${cs}${price.toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2})}</span>
                    </div>
                `).join('')}
            </div>
            <div style="margin-top: 12px; padding: 12px; background: var(--bg-glass); border-radius: var(--radius-sm); border: 1px solid var(--border-subtle); text-align: center;">
                <div style="font-size: 11px; color: var(--text-dim); font-weight: 600; text-transform: uppercase; margin-bottom: 4px;">Ensemble Prediction</div>
                <div style="font-size: 24px; font-weight: 800; font-family: 'JetBrains Mono', monospace; color: ${(stock.change_tomorrow_pct || 0) >= 0 ? 'var(--accent-green)' : 'var(--accent-red)'}">
                    ${cs}${stock.pred_tomorrow ? stock.pred_tomorrow.toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2}) : 'N/A'}
                    <span style="font-size: 14px;">(${(stock.change_tomorrow_pct || 0) >= 0 ? '+' : ''}${(stock.change_tomorrow_pct || 0).toFixed(2)}%)</span>
                </div>
            </div>
        </div>

        <!-- Day After Model Breakdown -->
        <div class="modal-section">
            <div class="modal-section-title">Day After Tomorrow — Model Breakdown</div>
            <div class="model-breakdown">
                ${Object.entries(stock.models_day_after || {}).map(([model, price]) => `
                    <div class="model-item">
                        <span class="model-name">${model}</span>
                        <span class="model-value" style="color: ${price >= stock.current_price ? 'var(--accent-green)' : 'var(--accent-red)'}">${cs}${price.toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2})}</span>
                    </div>
                `).join('')}
            </div>
            <div style="margin-top: 12px; padding: 12px; background: var(--bg-glass); border-radius: var(--radius-sm); border: 1px solid var(--border-subtle); text-align: center;">
                <div style="font-size: 11px; color: var(--text-dim); font-weight: 600; text-transform: uppercase; margin-bottom: 4px;">Ensemble Prediction</div>
                <div style="font-size: 24px; font-weight: 800; font-family: 'JetBrains Mono', monospace; color: ${(stock.change_day_after_pct || 0) >= 0 ? 'var(--accent-green)' : 'var(--accent-red)'}">
                    ${cs}${stock.pred_day_after ? stock.pred_day_after.toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2}) : 'N/A'}
                    <span style="font-size: 14px;">(${(stock.change_day_after_pct || 0) >= 0 ? '+' : ''}${(stock.change_day_after_pct || 0).toFixed(2)}%)</span>
                </div>
            </div>
        </div>

        <!-- Next Week Model Breakdown -->
        <div class="modal-section">
            <div class="modal-section-title">Next Week — Model Breakdown</div>
            <div class="model-breakdown">
                ${Object.entries(stock.models_next_week || {}).map(([model, price]) => `
                    <div class="model-item">
                        <span class="model-name">${model}</span>
                        <span class="model-value" style="color: ${price >= stock.current_price ? 'var(--accent-green)' : 'var(--accent-red)'}">${cs}${price.toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2})}</span>
                    </div>
                `).join('')}
            </div>
            <div style="margin-top: 12px; padding: 12px; background: var(--bg-glass); border-radius: var(--radius-sm); border: 1px solid var(--border-subtle); text-align: center;">
                <div style="font-size: 11px; color: var(--text-dim); font-weight: 600; text-transform: uppercase; margin-bottom: 4px;">Ensemble Prediction</div>
                <div style="font-size: 24px; font-weight: 800; font-family: 'JetBrains Mono', monospace; color: ${(stock.change_next_week_pct || 0) >= 0 ? 'var(--accent-green)' : 'var(--accent-red)'}">
                    ${cs}${stock.pred_next_week ? stock.pred_next_week.toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2}) : 'N/A'}
                    <span style="font-size: 14px;">(${(stock.change_next_week_pct || 0) >= 0 ? '+' : ''}${(stock.change_next_week_pct || 0).toFixed(2)}%)</span>
                </div>
            </div>
        </div>

        <!-- Technical Indicators -->
        <div class="modal-section">
            <div class="modal-section-title">Technical Indicators</div>
            <div class="fundamentals-grid">
                ${stock.technicals.rsi !== null ? `
                <div class="fund-item">
                    <div class="fund-label">RSI (14)</div>
                    <div class="fund-value" style="color: ${getRSIColor(stock.technicals.rsi)}">${stock.technicals.rsi}</div>
                </div>` : ''}
                ${stock.technicals.macd !== null ? `
                <div class="fund-item">
                    <div class="fund-label">MACD</div>
                    <div class="fund-value">${stock.technicals.macd.toFixed(2)}</div>
                </div>` : ''}
                ${stock.technicals.bb_position !== null ? `
                <div class="fund-item">
                    <div class="fund-label">BB Position</div>
                    <div class="fund-value">${stock.technicals.bb_position.toFixed(2)}</div>
                </div>` : ''}
                ${stock.technicals.atr !== null ? `
                <div class="fund-item">
                    <div class="fund-label">ATR (14)</div>
                    <div class="fund-value">${cs}${stock.technicals.atr.toFixed(2)}</div>
                </div>` : ''}
                ${stock.technicals.volume_ratio !== null ? `
                <div class="fund-item">
                    <div class="fund-label">Volume Ratio</div>
                    <div class="fund-value">${stock.technicals.volume_ratio.toFixed(2)}x</div>
                </div>` : ''}
                <div class="fund-item">
                    <div class="fund-label">Geo Sentiment</div>
                    <div class="fund-value" style="color: ${getGeoColor(stock.geo_sentiment)}">${stock.geo_sentiment}%</div>
                </div>
            </div>
        </div>

        <!-- Company Fundamentals -->
        <div class="modal-section">
            <div class="modal-section-title">Company Fundamentals</div>
            <div class="fundamentals-grid">
                ${stock.fundamentals.market_cap ? `
                <div class="fund-item">
                    <div class="fund-label">Market Cap</div>
                    <div class="fund-value">${formatMarketCap(stock.fundamentals.market_cap, cs)}</div>
                </div>` : ''}
                ${stock.fundamentals.pe_ratio ? `
                <div class="fund-item">
                    <div class="fund-label">P/E Ratio</div>
                    <div class="fund-value">${stock.fundamentals.pe_ratio}</div>
                </div>` : ''}
                ${stock.fundamentals.forward_pe ? `
                <div class="fund-item">
                    <div class="fund-label">Forward P/E</div>
                    <div class="fund-value">${stock.fundamentals.forward_pe}</div>
                </div>` : ''}
                ${stock.fundamentals.profit_margin !== null ? `
                <div class="fund-item">
                    <div class="fund-label">Profit Margin</div>
                    <div class="fund-value">${stock.fundamentals.profit_margin}%</div>
                </div>` : ''}
                ${stock.fundamentals.revenue_growth !== null ? `
                <div class="fund-item">
                    <div class="fund-label">Revenue Growth</div>
                    <div class="fund-value" style="color: ${stock.fundamentals.revenue_growth >= 0 ? 'var(--accent-green)' : 'var(--accent-red)'}">${stock.fundamentals.revenue_growth}%</div>
                </div>` : ''}
                ${stock.fundamentals.free_cash_flow ? `
                <div class="fund-item">
                    <div class="fund-label">Free Cash Flow</div>
                    <div class="fund-value">${formatMarketCap(stock.fundamentals.free_cash_flow, cs)}</div>
                </div>` : ''}
                ${stock.fundamentals.debt_to_equity !== null ? `
                <div class="fund-item">
                    <div class="fund-label">Debt/Equity</div>
                    <div class="fund-value">${stock.fundamentals.debt_to_equity}</div>
                </div>` : ''}
                ${stock.fundamentals.beta !== null ? `
                <div class="fund-item">
                    <div class="fund-label">Beta</div>
                    <div class="fund-value">${stock.fundamentals.beta}</div>
                </div>` : ''}
                ${stock.fundamentals.fifty_two_week_high ? `
                <div class="fund-item">
                    <div class="fund-label">52W High</div>
                    <div class="fund-value">${cs}${stock.fundamentals.fifty_two_week_high.toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2})}</div>
                </div>` : ''}
                ${stock.fundamentals.fifty_two_week_low ? `
                <div class="fund-item">
                    <div class="fund-label">52W Low</div>
                    <div class="fund-value">${cs}${stock.fundamentals.fifty_two_week_low.toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2})}</div>
                </div>` : ''}
            </div>
        </div>
    `;

    modal.classList.add('active');
    document.body.style.overflow = 'hidden';
}

function closeModal() {
    const modal = document.getElementById('modalOverlay');
    modal.classList.remove('active');
    document.body.style.overflow = '';
}

// Close on Escape key
document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') closeModal();
});

// ============================================================
// Helper Functions
// ============================================================

function getCardDirection(stock) {
    const weekChange = stock.change_next_week_pct || stock.change_tomorrow_pct || 0;
    return weekChange >= 0 ? 'bullish' : 'bearish';
}

function getRSIColor(rsi) {
    if (rsi >= 70) return 'var(--accent-red)';      // Overbought
    if (rsi <= 30) return 'var(--accent-green)';     // Oversold (buying opportunity)
    return 'var(--text-secondary)';                   // Neutral
}

function getGeoClass(score) {
    if (score <= 30) return 'bearish';
    if (score >= 70) return 'bullish';
    return 'neutral';
}

function getGeoColor(score) {
    if (score <= 30) return 'var(--accent-red)';
    if (score >= 70) return 'var(--accent-green)';
    return 'var(--accent-amber)';
}

function formatMarketCap(value, currencySymbol) {
    const cs = currencySymbol || '$';
    if (!value) return 'N/A';
    const abs = Math.abs(value);
    const sign = value < 0 ? '-' : '';
    if (abs >= 1e12) return sign + cs + (abs / 1e12).toFixed(2) + 'T';
    if (abs >= 1e9) return sign + cs + (abs / 1e9).toFixed(2) + 'B';
    if (abs >= 1e6) return sign + cs + (abs / 1e6).toFixed(2) + 'M';
    if (abs >= 1e3) return sign + cs + (abs / 1e3).toFixed(1) + 'K';
    return sign + cs + value.toFixed(2);
}

function showLoading(show) {
    const overlay = document.getElementById('loadingOverlay');
    const grid = document.getElementById('stocksGrid');

    if (show) {
        overlay.classList.add('active');
        grid.style.display = 'none';
    } else {
        overlay.classList.remove('active');
        grid.style.display = 'grid';
    }
}

function showError(message) {
    const grid = document.getElementById('stocksGrid');
    grid.innerHTML = `
        <div style="grid-column: 1 / -1; text-align: center; padding: 80px 24px;">
            <div style="font-size: 48px; margin-bottom: 16px;">📊</div>
            <h2 style="font-size: 20px; font-weight: 700; color: var(--text-primary); margin-bottom: 8px;">No Prediction Data Available</h2>
            <p style="color: var(--text-muted); max-width: 500px; margin: 0 auto; line-height: 1.8;">
                ${message}
            </p>
            <div style="margin-top: 24px; padding: 16px; background: var(--bg-glass); border: 1px solid var(--border-subtle); border-radius: var(--radius-md); display: inline-block; text-align: left;">
                <p style="font-family: 'JetBrains Mono', monospace; font-size: 13px; color: var(--accent-green);">
                    $ python main.py
                </p>
            </div>
        </div>
    `;
    grid.style.display = 'grid';
}
