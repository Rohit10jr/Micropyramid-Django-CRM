from django.contrib import admin

from leads.models import Lead


@admin.register(Lead)
class LeadAdmin(admin.ModelAdmin):
    # is_sample marks leads created by the vertical-pack applier's sample
    # data and is the guard `clear_sample_data` uses to decide what it may
    # delete (see common/packs/applier.py). It must never be editable here.
    # A bare ModelAdmin would let a staff user flip it on a real lead,
    # putting that lead in scope for the next clear-sample-data call.
    readonly_fields = ("is_sample",)


# Dev convenience: register any of this app's models not explicitly registered
# above, so every model is browsable in the Django admin during local dev.
from django.apps import apps as _apps  # noqa: E402

for _model in _apps.get_app_config("leads").get_models():
    if not admin.site.is_registered(_model):
        admin.site.register(_model)
