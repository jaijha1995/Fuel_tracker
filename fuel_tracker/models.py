from django.db import models


class FuelStation(models.Model):
    opis_id = models.IntegerField(db_index=True, help_text="OPIS Truckstop ID")
    name = models.CharField(max_length=255, help_text="Truckstop Name")
    address = models.CharField(max_length=255, help_text="Street Address")
    city = models.CharField(max_length=100, db_index=True, help_text="City")
    state = models.CharField(max_length=10, db_index=True, help_text="State / Province Code")
    rack_id = models.IntegerField(null=True, blank=True, help_text="Rack ID")
    price = models.FloatField(db_index=True, help_text="Retail Price per gallon ($)")
    latitude = models.FloatField(db_index=True, help_text="Latitude in degrees")
    longitude = models.FloatField(db_index=True, help_text="Longitude in degrees")

    class Meta:
        ordering = ['price']
        indexes = [
            models.Index(fields=['state', 'city']),
            models.Index(fields=['latitude', 'longitude']),
            models.Index(fields=['price']),
        ]

    def __str__(self):
        return f"{self.name} ({self.city}, {self.state}) - ${self.price:.3f}/gal"
