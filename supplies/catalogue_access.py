from django.db.models import Q

from adc_core.rules import RuleError
from clinical.prescription_models import PrescriptionCatalogueItem
from supplies.models import StockItem


def available_items(rows):
    return rows.filter(Q(availability__isnull=True) | Q(availability__is_active=True)).filter(
        Q(prescription_item__isnull=True) | Q(prescription_item__is_active=True))


def require_available_item(item_id, *, lock=False):
    rows = StockItem.objects.filter(pk=item_id)
    if lock:
        drug_id = rows.values_list('prescription_item_id', flat=True).get()
        if drug_id:
            PrescriptionCatalogueItem.objects.select_for_update().get(pk=drug_id)
        rows.select_for_update().get()
    if not available_items(rows).exists():
        raise RuleError('该目录品项已停用，请核对当前目录。')
