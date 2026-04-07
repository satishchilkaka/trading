import json
from firebase_functions import https_fn, options
from firebase_admin import initialize_app

initialize_app()

@https_fn.on_request(memory=options.MemoryOption.GB_1, timeout_sec=300, cors=options.CorsOptions(cors_origins="*", cors_methods=["GET", "POST"]))
def refresh_predictions(req: https_fn.Request) -> https_fn.Response:
    import logic
    
    market = req.args.get('market', 'US').upper()
    
    if market == 'INDIA':
        results = logic.run_predictions(
            logic.INDIAN_TICKERS, 
            logic.ACTIVE_GEO_EVENTS_INDIA, 
            market_label='India', 
            currency_symbol='₹', 
            timezone_str='Asia/Kolkata'
        )
    else:
        results = logic.run_predictions(
            logic.US_TICKERS, 
            logic.ACTIVE_GEO_EVENTS_US, 
            market_label='US', 
            currency_symbol='$', 
            timezone_str='America/New_York'
        )

    return https_fn.Response(
        json.dumps(results),
        mimetype="application/json",
        headers={"Access-Control-Allow-Origin": "*"}
    )
