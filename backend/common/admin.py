from django.contrib import admin

from common.models import Address, Comment, CommentFiles, User

# Register your models here.

admin.site.register(User)
admin.site.register(Address)
admin.site.register(Comment)
admin.site.register(CommentFiles)

# Dev convenience: register any of this app's models not explicitly registered
# above, so every model is browsable in the Django admin during local dev.
from django.apps import apps as _apps  # noqa: E402

for _model in _apps.get_app_config("common").get_models():
    if not admin.site.is_registered(_model):
        admin.site.register(_model)
