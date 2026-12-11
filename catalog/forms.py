import re

from django import forms

from .models import Region


class LeadForm(forms.Form):
    shop = forms.IntegerField(widget=forms.HiddenInput)
    client_name = forms.CharField(label="Ismingiz", max_length=150, required=False)
    client_phone = forms.CharField(label="Telefon raqamingiz", max_length=30)
    region = forms.ModelChoiceField(label="Hududingiz", queryset=Region.objects.all())
    note = forms.CharField(label="Izoh (o'lcham, istak)", required=False, widget=forms.Textarea)

    def clean_client_phone(self):
        raw = self.cleaned_data["client_phone"].strip()
        digits = re.sub(r"\D", "", raw)
        if len(digits) < 9:
            raise forms.ValidationError("Telefon raqamini to'g'ri kiriting.")
        return raw
