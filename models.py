from django.db import models
from django.db import models

class OrderLog(models.Model):
    timestamp = models.DateTimeField(auto_now_add=True)
    event_type = models.CharField(max_length=50)   # ORDER_PLACED, ORDER_FILLED, ERROR...
    details = models.TextField()

    def __str__(self):
        return f"{self.timestamp} | {self.event_type}"

# Create your models here.
