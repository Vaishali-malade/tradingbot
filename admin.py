from django.contrib import admin

# Register your models here.
from django.contrib import admin
from .models import OrderLog

@admin.register(OrderLog)
class OrderLogAdmin(admin.ModelAdmin):
    list_display = ('timestamp', 'event_type')
    readonly_fields = ('timestamp','event_type','details')
