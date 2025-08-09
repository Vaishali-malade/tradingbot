# orders/order_logic.py
import os
from dotenv import load_dotenv
from binance.client import Client
from django.utils import timezone
from .models import OrderLog

# Load environment variables
load_dotenv()

api_key = os.getenv("BINANCE_API_KEY")
api_secret = os.getenv("BINANCE_API_SECRET")
testnet = os.getenv("BINANCE_TESTNET", "true").lower() == "true"

if not api_key or not api_secret:
    raise ValueError("Missing Binance API Key or Secret in .env file")

# Create Binance client
client = Client(api_key, api_secret)
if testnet:
    client.FUTURES_URL = 'https://testnet.binancefuture.com/fapi'

def log_event(event_type, details):
    OrderLog.objects.create(timestamp=timezone.now(), event_type=event_type, details=details)

def place_market_order(symbol, side, quantity):
    order = client.futures_create_order(
        symbol=symbol,
        side=side,
        type="MARKET",
        quantity=quantity
    )
    log_event("Market Order", str(order))
    return order

def place_limit_order(symbol, side, price, quantity, tif):
    order = client.futures_create_order(
        symbol=symbol,
        side=side,
        type="LIMIT",
        price=price,
        quantity=quantity,
        timeInForce=tif
    )
    log_event("Limit Order", str(order))
    return order

def start_oco_background(symbol, side, quantity, tp_price, sl_price):
    # Placeholder for OCO implementation
    pass

def start_twap_background(symbol, side, total_qty, slices, duration_seconds):
    # Placeholder for TWAP logic
    pass
