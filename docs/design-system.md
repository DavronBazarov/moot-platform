# Design system

The interface is adapted from the **Flowbite Admin Dashboard** template (MIT) —
plain HTML, Tailwind 4, vanilla JS, which is exactly our stack. This page is the
reference for writing or converting any template.

Never invent a new visual language. If a pattern below covers the case, use it
verbatim. If it does not, take the nearest pattern from
`/home/dev1/flowbite-admin-dashboard/` and keep its classes.

## Tokens

| Token | Value | Use |
|---|---|---|
| `primary-700` | `#252574` | Primary button background, active icon |
| `primary-800` | `#1d1d5d` | Primary button hover |
| `primary-50` / `primary-100` | tints | Active nav item, badges, soft panels |
| `primary-900` | `#181849` | TSUL brand navy — logo-adjacent surfaces only |
| Page background | `bg-gray-50` | Set by the layout, do not repeat |
| Surface | `bg-white border border-gray-200 rounded-lg shadow-sm` | Every card/panel |
| Body text | `text-gray-500` | Secondary text |
| Headings | `text-gray-900` | Titles, table cell emphasis |
| Radius | `rounded-lg` | Cards, buttons, inputs. `rounded-full` only for pills |
| Font | Inter (`font-sans`, default) | `font-mono` for anonymous codes only |

Colour is carried by `primary-*`, never by `slate-*`. **Any `slate-*` class you
find is old styling — replace it with the `gray-*` equivalent.**

## Page shells

Public page:

```django
{% extends "base.html" %}
{% load i18n ui %}

{% block title %}{% translate "Results" %} — International Digital Law Moot{% endblock %}

{% block content %}
  <h1 class="text-2xl font-bold tracking-tight text-gray-900">{% translate "Results" %}</h1>
  ...
{% endblock %}
```

Admin page — always open with the breadcrumb header:

```django
{% extends "management/base.html" %}
{% load i18n ui %}

{% block title %}{% translate "Teams" %} — {% translate "Management" %}{% endblock %}

{% block management_content %}
  {% translate "Teams" as page_title %}
  {% include "management/includes/page_header.html" with title=page_title %}
  ...
{% endblock %}
```

With a parent level:

```django
{% translate "Teams" as parent_label %}{% url 'teams_mgmt:list' as parent_url %}
{% include "management/includes/page_header.html" with title=team.name parent_url=parent_url parent_label=parent_label %}
```

## Components

### Card

```html
<div class="rounded-lg border border-gray-200 bg-white p-5 shadow-sm sm:p-6">
  <h2 class="text-lg font-semibold text-gray-900">Title</h2>
  <p class="mt-1 text-sm text-gray-500">Supporting copy.</p>
</div>
```

### Buttons

```html
<!-- primary -->
<button class="inline-flex items-center gap-2 rounded-lg bg-primary-700 px-4 py-2.5 text-sm
               font-medium text-white hover:bg-primary-800 focus:outline-none focus:ring-4
               focus:ring-primary-300">…</button>

<!-- secondary -->
<button class="inline-flex items-center gap-2 rounded-lg border border-gray-300 bg-white px-4 py-2.5
               text-sm font-medium text-gray-900 hover:bg-gray-100 focus:outline-none
               focus:ring-4 focus:ring-gray-200">…</button>

<!-- destructive -->
<button class="inline-flex items-center gap-2 rounded-lg bg-red-700 px-4 py-2.5 text-sm font-medium
               text-white hover:bg-red-800 focus:outline-none focus:ring-4 focus:ring-red-300">…</button>

<!-- large call to action (public pages) -->
<a class="inline-flex items-center gap-2 rounded-lg bg-primary-700 px-6 py-3 text-base font-medium
          text-white hover:bg-primary-800 focus:ring-4 focus:ring-primary-300">…</a>
```

Icon-only action inside a table row:

```django
<a class="inline-flex justify-center rounded-lg p-2 text-gray-500 hover:bg-gray-100 hover:text-gray-900"
   title="{% translate 'Edit' %}">{% icon "pencil-alt" "h-4 w-4" %}</a>
```

### Table

```django
<div class="overflow-hidden rounded-lg border border-gray-200 bg-white shadow-sm">
  <div class="overflow-x-auto">
    <table class="w-full text-left text-sm text-gray-500">
      <thead class="bg-gray-50 text-xs uppercase tracking-wide text-gray-700">
        <tr>
          <th scope="col" class="px-4 py-3 font-semibold">{% translate "Name" %}</th>
        </tr>
      </thead>
      <tbody class="divide-y divide-gray-100">
        {% for row in rows %}
          <tr class="hover:bg-gray-50">
            <td class="px-4 py-3">
              <a href="…" class="font-medium text-gray-900 hover:text-primary-700">{{ row.name }}</a>
            </td>
          </tr>
        {% empty %}
          <tr>
            <td colspan="N" class="px-4 py-10 text-center">
              <div class="flex flex-col items-center gap-2 text-gray-400">
                {% icon "user-group" "h-8 w-8" %}
                <span class="text-sm">{% translate "No teams found." %}</span>
              </div>
            </td>
          </tr>
        {% endfor %}
      </tbody>
    </table>
  </div>
</div>
{% include "management/includes/pagination.html" %}
```

The table must stay inside `overflow-x-auto` so the page never scrolls sideways.

### Badges

Use the tag rather than hand-written classes:

```django
<span class="{% badge_class 'green' %}">{% translate "Approved" %}</span>
```

Colours: `gray` (neutral/draft), `primary` (informational), `green` (approved,
published, passed), `red` (rejected, disqualified, revoked, hard deadline),
`amber` (pending, in progress, flagged), `blue`, `purple`.

### Forms

Input classes come from `apps/common/form_styles.py` — **never write input
classes in a template**. Render fields through the shared partials:

```django
<form method="post" class="space-y-5">
  {% csrf_token %}
  {% include "management/includes/form_fields.html" %}
  <button type="submit" class="…primary button…">{% translate "Save" %}</button>
</form>
```

For hand-laid-out forms, wrap each field with the app's `_form_field.html`
partial (`teams/`, `judges/`) or copy this shape:

```django
<label for="{{ field.id_for_label }}" class="mb-2 block text-sm font-medium text-gray-900">
  {{ field.label }}
</label>
{{ field }}
<p class="mt-1 text-xs text-gray-500">{{ field.help_text }}</p>
<p class="mt-1 text-xs font-medium text-red-600">{{ error }}</p>
```

Form card on public pages: `mx-auto max-w-2xl rounded-lg border border-gray-200 bg-white p-6 shadow-sm sm:p-8`.

### Definition list (detail pages)

```html
<dl class="grid grid-cols-1 gap-x-6 gap-y-4 sm:grid-cols-2">
  <div>
    <dt class="text-xs font-medium uppercase tracking-wide text-gray-400">Label</dt>
    <dd class="mt-1 text-sm text-gray-900">Value</dd>
  </div>
</dl>
```

### Alerts

Django messages render through `includes/messages.html` — already styled, do not
duplicate. For inline notices:

```django
<div class="flex items-start gap-3 rounded-lg border border-amber-200 bg-amber-50 p-4 text-sm
            text-amber-800" role="alert">
  <span class="mt-px flex-shrink-0">{% icon "exclamation" %}</span>
  <div class="flex-1 font-medium">{% translate "…" %}</div>
</div>
```

Swap `amber` for `red` / `green` / `primary` with the matching icon
(`x-circle`, `check-circle`, `information-circle`).

### Stat card

```django
<div class="rounded-lg border border-gray-200 bg-white p-5 shadow-sm">
  <div class="flex items-start justify-between">
    <div>
      <p class="text-sm font-medium text-gray-500">{% translate "Teams" %}</p>
      <p class="mt-2 text-3xl font-bold text-gray-900">{{ count }}</p>
    </div>
    <span class="flex h-11 w-11 items-center justify-center rounded-lg bg-primary-50 text-primary-700">
      {% icon "user-group" "h-6 w-6" %}
    </span>
  </div>
</div>
```

### Interactive widgets (Flowbite JS is loaded globally)

Dropdown: `data-dropdown-toggle="id"` on the button, `<div id="id" class="z-50 hidden …">`.
Modal: `data-modal-target="id"` / `data-modal-toggle="id"`.
Collapse: `data-collapse-toggle="id"`.
Tabs, tooltips, drawers: same attribute style — see the Flowbite template.

## Icons

```django
{% load ui %}
{% icon "user-group" %}                    {# default h-5 w-5 #}
{% icon "check-circle" "h-4 w-4 text-green-600" %}
```

Names come from Heroicons v1 solid (`apps/common/templatetags/icons.py`).
An unknown name renders nothing rather than breaking the page. Common picks:
`user-group` teams · `scale` judges · `document-text` memoranda ·
`folder-open` case · `annotation` clarifications · `clock` deadlines/timer ·
`chart-bar` results · `badge-check` certificates · `shield-check` audit ·
`collection` seasons · `office-building` institutions · `newspaper` news ·
`clipboard-list` evaluation · `bell` notifications · `download` / `cloud-upload`
files · `search` `filter` `plus` `pencil-alt` `trash` `check` `x`
`chevron-down` `chevron-right` `arrow-left` `arrow-right` `eye` `external-link`.

## Rules when converting an existing template

1. **Change presentation only.** Every `{% translate %}`, `{% blocktranslate %}`,
   `{% url %}`, `{% if %}`, `{% for %}`, HTMX attribute, form field, CSRF token
   and variable must survive unchanged. Same content, new clothes.
2. **Do not alter English source strings** — they are `msgid`s with translations
   already written. Adding a *new* string is fine; it gets translated later.
3. Replace every `slate-*` with the `gray-*` equivalent; `rounded-md` → `rounded-lg`;
   plain bordered panels → the card pattern with `shadow-sm`.
4. Buttons and links that trigger actions get the button classes above; keep
   `<form method="post">` + `{% csrf_token %}` exactly as they are.
5. **No `dark:` classes.** The platform is light-only; a half-finished dark mode
   is worse than none.
6. Never touch `_base.html`, `base.html`, `management/base.html`,
   `management/includes/sidebar.html`, `includes/messages.html`,
   `includes/language_switcher.html`, `includes/nav_link.html` — they are done.
7. Do not add JavaScript. Flowbite data attributes cover dropdowns/modals/tabs.
8. Keep the page working without images: this project has no stock photography.
