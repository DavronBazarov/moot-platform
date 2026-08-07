"""Tests for the public content pages (TZ FR-PUB-001..006)."""

from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.content.models import (
    DocumentType,
    NewsPost,
    NewsStatus,
    OfficialDocument,
    Opportunity,
    OpportunityCategory,
)
from apps.content.tasks import publish_scheduled_news

pytestmark = pytest.mark.django_db


def _make_news(**overrides) -> NewsPost:
    fields = {
        "title_uz": "Test News",
        "slug": "test-news",
        "body_uz": "Body text",
        "status": NewsStatus.PUBLISHED,
        "published_at": timezone.now() - timedelta(days=1),
    }
    fields.update(overrides)
    return NewsPost.objects.create(**fields)


def _make_document(**overrides) -> OfficialDocument:
    fields = {
        "title_uz": "Competition Regulation",
        "type": DocumentType.REGULATION,
        "file": "documents/regulation.pdf",
        "is_public": True,
    }
    fields.update(overrides)
    return OfficialDocument.objects.create(**fields)


def _make_opportunity(**overrides) -> Opportunity:
    fields = {
        "title_uz": "Summer Internship",
        "category": OpportunityCategory.INTERNSHIP,
        "is_active": True,
    }
    fields.update(overrides)
    return Opportunity.objects.create(**fields)


# -- Home ----------------------------------------------------------------


def test_home_page_renders_for_anonymous_user(client):
    response = client.get(reverse("home"))
    assert response.status_code == 200


# -- News --------------------------------------------------------------------


def test_news_list_shows_only_published(client):
    published = _make_news(title_uz="Published Story", slug="published-story")
    _make_news(
        title_uz="Draft Story", slug="draft-story", status=NewsStatus.DRAFT, published_at=None
    )

    response = client.get(reverse("content:news_list"))

    assert response.status_code == 200
    titles = [item.title for item in response.context["news_list"]]
    assert published.title in titles
    assert "Draft Story" not in titles


def test_news_detail_returns_200_for_published(client):
    news = _make_news(title_uz="Published Story", slug="published-story")

    response = client.get(reverse("content:news_detail", kwargs={"slug": news.slug}))

    assert response.status_code == 200
    assert response.context["news"] == news


def test_news_detail_returns_404_for_draft(client):
    news = _make_news(
        title_uz="Draft Story", slug="draft-story", status=NewsStatus.DRAFT, published_at=None
    )

    response = client.get(reverse("content:news_detail", kwargs={"slug": news.slug}))

    assert response.status_code == 404


# -- Documents -----------------------------------------------------------


def test_documents_page_renders(client):
    _make_document()

    response = client.get(reverse("content:documents"))

    assert response.status_code == 200


# -- Opportunities -------------------------------------------------------


def test_opportunities_page_renders_active_only(client):
    active = _make_opportunity(title_uz="Active Grant", is_active=True)
    _make_opportunity(title_uz="Inactive Grant", is_active=False)

    response = client.get(reverse("content:opportunities"))

    assert response.status_code == 200
    opportunities = list(response.context["opportunities"])
    assert active in opportunities
    assert len(opportunities) == 1


# -- Celery task -----------------------------------------------------------


def test_publish_scheduled_news_flips_status_when_due():
    due = _make_news(
        title_uz="Due Story",
        slug="due-story",
        status=NewsStatus.SCHEDULED,
        published_at=timezone.now() - timedelta(minutes=1),
    )
    not_due = _make_news(
        title_uz="Future Story",
        slug="future-story",
        status=NewsStatus.SCHEDULED,
        published_at=timezone.now() + timedelta(days=1),
    )

    count = publish_scheduled_news()

    due.refresh_from_db()
    not_due.refresh_from_db()
    assert count == 1
    assert due.status == NewsStatus.PUBLISHED
    assert not_due.status == NewsStatus.SCHEDULED
