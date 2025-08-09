import os
import logging
import threading
import time
from decimal import Decimal, ROUND_DOWN
from dotenv import load_dotenv
from binance.client import Client
from binance.exceptions import BinanceAPIException
from .models import OrderLog

load_dotenv()
logger = logging.getLogger('orders')

API_KEY = os.getenv('BINANCE_API_KEY')
API_SECRET = os.getenv('BINANCE_API_SECRET')
TESTNET = os.getenv('BINANCE_TESTNET', 'true').lower() in ('1', 'true', 'yes')

def get_client():
    client = Client(API_KEY, API_SECRET)
    if TESTNET:
        client.API_URL = "https://testnet.binance.vision"
        client.FUTURES_URL = "https://testnet.binancefuture.com"
    return client

def log_event(event_type: str, details: str):
    logger.info(f"{event_type} | {details}")
    OrderLog.objects.create(event_type=event_type, details=details)

# ---- Validation helpers ----
def get_symbol_info(client, symbol):
    info = client.futures_exchange_info()
    for s in info.get('symbols', []):
        if s['symbol'].upper() == symbol.upper():
            return s
    return None

def round_to_step(value: float, step: str):
    dec = Decimal(str(value))
    stepd = Decimal(str(step))
    quant = (dec // stepd) * stepd
    return float(quant.quantize(stepd.normalize(), rounding=ROUND_DOWN))

def format_price(price: float, tick_size: str):
    return round_to_step(price, tick_size)

def format_quantity(qty: float, step_size: str):
    return round_to_step(qty, step_size)

def validate_symbol_and_sizes(client, symbol, qty, price=None):
    sym = get_symbol_info(client, symbol)
    if not sym:
        return False, f"Symbol {symbol} not found", None
    filters = {f['filterType']: f for f in sym.get('filters', [])}
    lot = filters.get('LOT_SIZE', {})
    minQty = float(lot.get('minQty')) if lot else None
    stepSize = lot.get('stepSize') if lot else '0.000001'
    if qty is not None and minQty is not None and float(qty) < minQty:
        return False, f"Quantity {qty} < minQty {minQty}", sym
    if price is not None:
        tick = filters.get('PRICE_FILTER', {})
        minPrice = float(tick.get('minPrice')) if tick else None
        if minPrice is not None and price < minPrice:
            return False, f"Price {price} < minPrice {minPrice}", sym
    return True, "OK", sym

# ---- Order functions ----
def place_market_order(symbol, side, quantity):
    client = get_client()
    ok, msg, sym_info = validate_symbol_and_sizes(client, symbol, quantity, price=None)
    if not ok:
        log_event('VALIDATION_FAILED', msg)
        raise ValueError(msg)
    try:
        resp = client.futures_create_order(symbol=symbol.upper(), side=side.upper(), type='MARKET', quantity=quantity)
        log_event('ORDER_PLACED', f"MARKET {symbol} {side} {quantity} => {resp.get('orderId')}")
        return resp
    except BinanceAPIException as e:
        log_event('ORDER_ERROR', str(e))
        raise

def place_limit_order(symbol, side, price, quantity, tif='GTC'):
    client = get_client()
    ok, msg, sym_info = validate_symbol_and_sizes(client, symbol, quantity, price=price)
    if not ok:
        log_event('VALIDATION_FAILED', msg)
        raise ValueError(msg)
    filters = {f['filterType']: f for f in sym_info.get('filters', [])}
    tickSize = filters.get('PRICE_FILTER', {}).get('tickSize', '0.01')
    stepSize = filters.get('LOT_SIZE', {}).get('stepSize', '0.000001')
    p = format_price(price, tickSize)
    q = format_quantity(quantity, stepSize)
    try:
        resp = client.futures_create_order(symbol=symbol.upper(), side=side.upper(), type='LIMIT', timeInForce=tif, price=str(p), quantity=str(q))
        log_event('ORDER_PLACED', f"LIMIT {symbol} {side} {q}@{p} => {resp.get('orderId')}")
        return resp
    except BinanceAPIException as e:
        log_event('ORDER_ERROR', str(e))
        raise

# ---- Background OCO (demo) ----
def start_oco_background(symbol, side, quantity, tp_price, sl_price):
    thread = threading.Thread(target=_oco_task, args=(symbol, side, quantity, tp_price, sl_price), daemon=True)
    thread.start()
    return thread

def _oco_task(symbol, side, quantity, tp_price, sl_price):
    client = get_client()
    ok, msg, sym_info = validate_symbol_and_sizes(client, symbol, quantity, price=tp_price)
    if not ok:
        log_event('OCO_VALIDATION_FAILED', msg)
        return
    filters = {f['filterType']: f for f in sym_info.get('filters', [])}
    tickSize = filters.get('PRICE_FILTER', {}).get('tickSize', '0.01')
    stepSize = filters.get('LOT_SIZE', {}).get('stepSize', '0.000001')
    tp_price = format_price(tp_price, tickSize)
    sl_price = format_price(sl_price, tickSize)
    qty = format_quantity(quantity, stepSize)
    tp_side = 'SELL' if side.upper() == 'BUY' else 'BUY'
    try:
        tp = client.futures_create_order(symbol=symbol.upper(), side=tp_side, type='LIMIT', timeInForce='GTC', price=str(tp_price), quantity=str(qty))
        log_event('OCO_PLACED', f"TP {tp.get('orderId')} {symbol} {tp_side} {qty}@{tp_price}")
        sl = client.futures_create_order(symbol=symbol.upper(), side=tp_side, type='STOP_MARKET', stopPrice=str(sl_price), closePosition=False, quantity=str(qty))
        log_event('OCO_PLACED', f"SL {sl.get('orderId')} {symbol} {tp_side} stop@{sl_price}")
        tp_id = tp.get('orderId')
        sl_id = sl.get('orderId')
        # poll
        while True:
            time.sleep(2)
            tp_status = client.futures_get_order(symbol=symbol.upper(), orderId=tp_id)
            sl_status = client.futures_get_order(symbol=symbol.upper(), orderId=sl_id)
            if tp_status.get('status') == 'FILLED':
                log_event('OCO_FILLED', f"TP filled {tp_id}, cancelling SL {sl_id}")
                try:
                    client.futures_cancel_order(symbol=symbol.upper(), orderId=sl_id)
                    log_event('OCO_CANCELLED', f"SL {sl_id} canceled")
                except Exception as e:
                    log_event('OCO_CANCEL_FAILED', str(e))
                break
            if sl_status.get('status') == 'FILLED':
                log_event('OCO_FILLED', f"SL filled {sl_id}, cancelling TP {tp_id}")
                try:
                    client.futures_cancel_order(symbol=symbol.upper(), orderId=tp_id)
                    log_event('OCO_CANCELLED', f"TP {tp_id} canceled")
                except Exception as e:
                    log_event('OCO_CANCEL_FAILED', str(e))
                break
            if tp_status.get('status') in ('CANCELED','EXPIRED') and sl_status.get('status') in ('CANCELED','EXPIRED'):
                log_event('OCO_TERMINATED', f"Both orders canceled/expired")
                break
    except Exception as e:
        log_event('OCO_ERROR', str(e))

# ---- TWAP background (demo) ----
def start_twap_background(symbol, side, total_qty, slices, duration_seconds):
    thread = threading.Thread(target=_twap_task, args=(symbol, side, total_qty, slices, duration_seconds), daemon=True)
    thread.start()
    return thread

def _twap_task(symbol, side, total_qty, slices, duration_seconds):
    client = get_client()
    ok, msg, sym_info = validate_symbol_and_sizes(client, symbol, total_qty, price=None)
    if not ok:
        log_event('TWAP_VALIDATION_FAILED', msg)
        return
    filters = {f['filterType']: f for f in sym_info.get('filters', [])}
    stepSize = filters.get('LOT_SIZE', {}).get('stepSize', '0.000001')
    slice_qty = total_qty / float(slices)
    slice_qty = format_quantity(slice_qty, stepSize)
    interval = float(duration_seconds) / float(slices)
    log_event('TWAP_START', f"{symbol} total={total_qty} slices={slices} slice={slice_qty} interval={interval}s")
    for i in range(slices):
        try:
            resp = client.futures_create_order(symbol=symbol.upper(), side=side.upper(), type='MARKET', quantity=str(slice_qty))
            log_event('TWAP_SLICE', f"slice {i+1}/{slices} orderId={resp.get('orderId')}")
        except Exception as e:
            log_event('TWAP_SLICE_ERROR', f"slice {i+1}/{slices} error={e}")
        if i < slices-1:
            time.sleep(interval)
    log_event('TWAP_DONE', f"executed slices for {symbol}")
