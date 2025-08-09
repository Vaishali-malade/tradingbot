from django import forms

class MarketOrderForm(forms.Form):
    symbol = forms.CharField(max_length=20, initial='BTCUSDT')
    side = forms.ChoiceField(choices=[('BUY','BUY'),('SELL','SELL')])
    quantity = forms.FloatField(min_value=0.0000001)

class LimitOrderForm(forms.Form):
    symbol = forms.CharField(max_length=20, initial='BTCUSDT')
    side = forms.ChoiceField(choices=[('BUY','BUY'),('SELL','SELL')])
    price = forms.FloatField(min_value=0.00000001)
    quantity = forms.FloatField(min_value=0.0000001)
    tif = forms.ChoiceField(choices=[('GTC','GTC'),('IOC','IOC'),('FOK','FOK')], initial='GTC')

class OCOForm(forms.Form):
    symbol = forms.CharField(max_length=20, initial='BTCUSDT')
    side = forms.ChoiceField(choices=[('BUY','BUY'),('SELL','SELL')])
    quantity = forms.FloatField(min_value=0.0000001)
    tp_price = forms.FloatField()
    sl_price = forms.FloatField()

class TWAPForm(forms.Form):
    symbol = forms.CharField(max_length=20, initial='BTCUSDT')
    side = forms.ChoiceField(choices=[('BUY','BUY'),('SELL','SELL')])
    total_qty = forms.FloatField(min_value=0.0000001)
    slices = forms.IntegerField(min_value=1, max_value=100)
    duration_seconds = forms.IntegerField(min_value=1)
