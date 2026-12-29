"""Owner-only, shop-scoped record exports; photos remain separate."""
import csv
from datetime import date, timedelta
from io import BytesIO, StringIO

from django.http import HttpResponse
from openpyxl import Workbook
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from .views import filtered
from .models import Wastage

HEADERS = ["Date", "Item", "Tamil name", "Reason", "Quantity", "Unit", "Purchase price", "Wastage cost", "Recorded by", "Weight source", "OCR kg", "Photo present"]

def safe_text(value):
    value = str(value or "")
    return "'" + value if value.lstrip().startswith(("=", "+", "-", "@")) else value

def rows(queryset):
    for entry in queryset.iterator():
        yield [entry.created_at.isoformat(), safe_text(entry.item.name_en), safe_text(entry.item.name_ta),
               safe_text(entry.wastage_type.name), str(entry.weight_kg), entry.item.unit,
               str(entry.cost_per_unit), str(entry.total_cost), safe_text(entry.entered_by.name),
               entry.weight_source, str(entry.weight_ocr_kg or ""), "Yes" if entry.photo_key else "No"]

class WastageExportView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if request.user.role != "owner":
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied()
        fmt = request.query_params.get("file", "csv")
        if fmt not in ("csv", "xlsx"):
            raise ValidationError({"file": "Choose csv or xlsx."})
        params = request.query_params.copy()
        if params.get("month"):
            try:
                first = date.fromisoformat(params["month"] + "-01")
            except ValueError as exc:
                raise ValidationError({"month": "Use YYYY-MM."}) from exc
            if params.get("date_from") or params.get("date_to"):
                raise ValidationError({"month": "Use either month or date filters."})
            next_month = (first.replace(day=28) + timedelta(days=4)).replace(day=1)
            params["date_from"] = first.isoformat()
            params["date_to"] = (next_month - timedelta(days=1)).isoformat()
        qs = filtered(Wastage.objects.filter(shop_id=request.user.shop_id).select_related("item", "wastage_type", "entered_by"), params).order_by("created_at", "id")
        filename = f"wastage-{params.get('month') or 'records'}"
        if fmt == "csv":
            buffer = StringIO()
            writer = csv.writer(buffer)
            writer.writerow(HEADERS)
            writer.writerows(rows(qs))
            response = HttpResponse("\ufeff" + buffer.getvalue(), content_type="text/csv; charset=utf-8")
        else:
            workbook = Workbook(write_only=True)
            sheet = workbook.create_sheet("Wastage")
            sheet.append(HEADERS)
            for row in rows(qs): sheet.append(row)
            buffer = BytesIO()
            workbook.save(buffer)
            response = HttpResponse(buffer.getvalue(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        response["Content-Disposition"] = f'attachment; filename="{filename}.{fmt}"'
        response["Cache-Control"] = "private, no-store"
        return response
