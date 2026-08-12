from django.apps import apps
from django.contrib import admin

# Expose every model in this app in the Django admin (local-dev convenience).
for _model in apps.get_app_config("business_hours").get_models():
    if not admin.site.is_registered(_model):
        admin.site.register(_model)
