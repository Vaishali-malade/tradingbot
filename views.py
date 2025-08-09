from django.shortcuts import render

# Create your views here.
from django.shortcuts import render, redirect
from django.urls import reverse
from .forms import MarketOrderForm, LimitOrderForm, OCOForm, TWAPForm
from .binance_client import place_market_order, place_limit_order, start_oco_background, start_twap_background
from .models import OrderLog
from django.contrib import messages

from django.shortcuts import render, redirect
from django.urls import reverse
from django.contrib import messages
from .forms import MarketOrderForm, LimitOrderForm, OCOForm, TWAPForm
from .models import OrderLog
from .order_logic import place_market_order, place_limit_order, start_oco_background, start_twap_background

def dashboard(request):
    # Always initialize forms first
    mform = MarketOrderForm()
    lform = LimitOrderForm()
    oform = OCOForm()
    tform = TWAPForm()

    if request.method == 'POST':
        if 'market_submit' in request.POST:
            mform = MarketOrderForm(request.POST)
            if mform.is_valid():
                cd = mform.cleaned_data
                try:
                    place_market_order(cd['symbol'], cd['side'], cd['quantity'])
                    messages.success(request, "Market order placed (check logs).")
                    return redirect(reverse('dashboard'))
                except Exception as e:
                    messages.error(request, f"Error placing market order: {e}")

        elif 'limit_submit' in request.POST:
            lform = LimitOrderForm(request.POST)
            if lform.is_valid():
                cd = lform.cleaned_data
                try:
                    place_limit_order(cd['symbol'], cd['side'], cd['price'], cd['quantity'], cd['tif'])
                    messages.success(request, "Limit order placed (check logs).")
                    return redirect(reverse('dashboard'))
                except Exception as e:
                    messages.error(request, f"Error placing limit order: {e}")

        elif 'oco_submit' in request.POST:
            oform = OCOForm(request.POST)
            if oform.is_valid():
                cd = oform.cleaned_data
                start_oco_background(cd['symbol'], cd['side'], cd['quantity'], cd['tp_price'], cd['sl_price'])
                messages.success(request, "OCO started in background (monitor logs).")
                return redirect(reverse('dashboard'))

        elif 'twap_submit' in request.POST:
            tform = TWAPForm(request.POST)
            if tform.is_valid():
                cd = tform.cleaned_data
                start_twap_background(cd['symbol'], cd['side'], cd['total_qty'], cd['slices'], cd['duration_seconds'])
                messages.success(request, "TWAP started in background (monitor logs).")
                return redirect(reverse('dashboard'))

    logs = OrderLog.objects.order_by('-timestamp')[:200]
    context = {
        'market_form': mform,
        'limit_form': lform,
        'oco_form': oform,
        'twap_form': tform,
        'logs': logs
    }
    return render(request, 'orders/dashboard.html', context)

def logs_view(request):
    logs = OrderLog.objects.order_by('-timestamp')
    return render(request, 'orders/logs.html', {'logs': logs})
