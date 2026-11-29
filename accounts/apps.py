from django.apps import AppConfig

class AccountsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "accounts"

    def ready(self):
        from accounts import auth_config
        import logging
        logging.captureWarnings(True)
        from django.contrib.auth.signals import user_logged_in, user_login_failed, user_logged_out
        from accounts.sessions import mark_login
        from adc_core import request_trace
        user_logged_in.connect(mark_login, dispatch_uid='adc.session_epoch.login')
        for signal, receiver in ((user_logged_in, request_trace.login_success),
                                 (user_login_failed, request_trace.login_failed),
                                 (user_logged_out, request_trace.logout)):
            signal.connect(receiver, dispatch_uid='adc.safe.' + receiver.__name__)
