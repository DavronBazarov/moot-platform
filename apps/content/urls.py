from django.urls import path

from apps.content import views

app_name = "content"

urlpatterns = [
    path("news/", views.NewsListView.as_view(), name="news_list"),
    path("news/<slug:slug>/", views.NewsDetailView.as_view(), name="news_detail"),
    path("documents/", views.DocumentListView.as_view(), name="documents"),
    path("media/", views.MediaListView.as_view(), name="media"),
    path("sponsors/", views.SponsorListView.as_view(), name="sponsors"),
    path("opportunities/", views.OpportunityListView.as_view(), name="opportunities"),
    path("about/", views.AboutView.as_view(), name="about"),
    path("contact/", views.ContactView.as_view(), name="contact"),
    path("faq/", views.FaqView.as_view(), name="faq"),
    path("calendar/", views.CalendarView.as_view(), name="calendar"),
    path("rules/", views.RulesView.as_view(), name="rules"),
]
