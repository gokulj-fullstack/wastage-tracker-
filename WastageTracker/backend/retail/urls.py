from django.urls import path
from rest_framework.routers import DefaultRouter
from . import views
from . import suite_views as suite
router=DefaultRouter()
for prefix,view in [("suppliers",views.Suppliers),("customers",views.Customers),("categories",views.Categories),("stock",views.Stock),("movements",views.Movements),("prices",views.Prices),("documents",views.Documents),("quotations",views.Quotations),("payments",views.Payments),("expenses",views.Expenses),("devices",views.Devices),("jobs",views.Jobs),("tasks",suite.ShopTasksViewSet)]:
    router.register(prefix,view,basename=prefix)
urlpatterns=[path("catalogue-import/",views.CatalogueImport.as_view()),path("returns/",views.CustomerReturnView.as_view()),path("reports/",views.Reports.as_view()),path("reports/statement/",views.BusinessStatementView.as_view()),path("insights/",views.InsightsView.as_view()),path("profit-alerts/",views.ProfitAlertsView.as_view()),path("expiry-alerts/",views.ExpiryAlertsView.as_view()),path("expiry-alerts/<int:batch_id>/markdown/",views.ExpiryMarkdownView.as_view()),path("expiry-alerts/<int:batch_id>/writeoff/",views.ExpiryWriteoffView.as_view()),path("restock-list/",views.RestockListView.as_view()),path("rate-board/",views.RateBoardView.as_view()),path("activity/",views.ShopActivityView.as_view()),path("items/<int:item_id>/tiers/",views.ItemPriceTiersView.as_view()),path("items/<int:item_id>/generate-code/",suite.AutoSkuBarcodeView.as_view()),path("items/<int:item_id>/create-loose/",suite.LooseSkuCreateView.as_view()),path("documents/<uuid:pk>/void/",suite.DocumentVoidView.as_view()),path("cashbook/",suite.CashbookView.as_view()),path("analytics/",suite.AnalyticsSuiteView.as_view()),path("bulk-markup/",suite.BulkCategoryMarkupView.as_view()),path("cycle-count/",suite.CycleCountSheetView.as_view()),path("barcode-stickers/",suite.BarcodeStickersView.as_view()),path("export/",suite.DataExportView.as_view()),path("supplier-compare/",suite.SupplierCostCompareView.as_view()),path("stock/convert/",views.StockConvertView.as_view()),path("agent/<int:device_id>/",views.Agent.as_view()),path("labels/",views.BatchLabels.as_view()),path("labels/<int:pk>/",views.Label.as_view())]+router.urls

from . import daily_views as daily
urlpatterns += [
 path("day/",daily.Day.as_view()),path("days/",daily.Days.as_view()),path("days/<int:pk>/",daily.DayDetail.as_view()),
 path("days/<int:pk>/close/",daily.Close.as_view()),path("days/<int:pk>/reopen/",daily.Reopen.as_view()),
 path("batches/",daily.Batches.as_view()),path("bulk-prices/",daily.BulkPrices.as_view()),path("bulk-thresholds/",daily.BulkThresholds.as_view()),
 path("scheduled-prices/",daily.ScheduledPrices.as_view()),path("scheduled-prices/<int:pk>/",daily.ScheduledPrices.as_view()),
 path("devices/<int:device_id>/mapping/",daily.Mapping.as_view()),
 path("sales-reports/",daily.SalesReports.as_view()),path("devices/<int:device_id>/sales-report/",daily.SalesReports.as_view()),
 path("sales-reports/<uuid:pk>/",daily.SalesDetail.as_view()),path("sales-reports/<uuid:pk>/reject/",daily.SalesReject.as_view()),
 path("agent/<int:device_id>/sales/",daily.AgentSales.as_view()),
]
urlpatterns += [path("sales-reports/<uuid:pk>/void/",daily.SalesVoid.as_view())]
urlpatterns += [path("days/<int:pk>/export/",daily.DayExport.as_view())]
