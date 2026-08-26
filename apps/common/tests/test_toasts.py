"""Toast xabarlar — o'ng yuqori burchakdagi qalqib chiquvchi bildirishnoma.

Shakl `includes/messages.html` da, xulq-atvor `static/js/toasts.js` da.
Bu yerda faqat shablon tekshiriladi: JS ishlamay qolsa ham xabar ekranda
ko'rinib turishi kerak, shuning uchun matn HTML ichida bo'lishi shart.
"""

from __future__ import annotations

from django.template.loader import render_to_string


class _Message:
    """`django.contrib.messages` beradigan obyektning kerakli qismi."""

    def __init__(self, tags: str, text: str) -> None:
        self.tags = tags
        self.text = text

    def __str__(self) -> str:
        return self.text


def _render(*messages: _Message) -> str:
    return render_to_string("includes/messages.html", {"messages": list(messages)})


def test_no_messages_renders_no_container():
    """Xabar bo'lmasa bo'sh konteyner ham chiqmaydi — ekran ustida osilib turmasin."""
    assert "toast-stack" not in _render()


def test_success_message_renders_as_a_toast():
    html = _render(_Message("success", "Judge approved."))

    assert "toast-stack" in html
    assert "alert-success" in html
    assert "Judge approved." in html
    assert "data-toast-close" in html


def test_error_toast_is_sticky_and_assertive():
    """Xatoni o'qib ulgurmasdan yo'qolib qolmasin."""
    html = _render(_Message("error", "Something went wrong."))

    assert 'data-toast-sticky="1"' in html
    assert 'role="alert"' in html
    assert 'aria-live="assertive"' in html


def test_success_toast_auto_hides_and_is_polite():
    html = _render(_Message("success", "Saved."))

    assert "data-toast-sticky" not in html
    assert 'role="status"' in html
    assert 'aria-live="polite"' in html


def test_several_messages_all_render():
    html = _render(
        _Message("success", "First done."),
        _Message("error", "Second failed."),
    )

    assert html.count("data-toast\n") >= 2 or html.count("data-toast") >= 2
    assert "First done." in html
    assert "Second failed." in html
