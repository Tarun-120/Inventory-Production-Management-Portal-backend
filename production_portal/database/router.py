class PONumberRouter:
    def db_for_read(self, model, **hints):
        if model._meta.app_label == 'purchase_order_app':
            return 'nopa_db'  # Change to match your settings.py database configuration
        return 'default'

    def db_for_write(self, model, **hints):
        if model._meta.app_label == 'purchase_order_app':
            return None  # Prevents any write operations
        return 'default'

    def allow_migrate(self, db, app_label, model_name=None, **hints):
        if app_label == 'purchase_order_app':
            return False  # Prevents migrations for po_app
        return True
