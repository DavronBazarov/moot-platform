# Design system

The whole look of the platform is defined in **one file**: `static/src/input.css`.
Templates use semantic classes (`btn`, `card`, `table`) rather than long utility
chains, so changing a button radius or the accent colour is a one-line edit
instead of a sweep across 122 templates.

Read this before writing or changing any template.

## Where things live

| Concern | File |
|---|---|
| Colour, type, shadows, component classes | `static/src/input.css` |
| Form widget classes | `apps/common/form_styles.py` (names only — CSS defines the look) |
| Status badge palette | `apps/common/badges.py` (used by both `{% badge_class %}` and views) |
| Icons | `apps/common/templatetags/icons.py` + the `{% icon %}` tag |

Tailwind scans `templates/**`, `apps/**/templates/**`, `apps/**/*.py` and the
Flowbite package. The Python entry matters: classes coming from `form_styles.py`
and the badge palettes would otherwise never reach the stylesheet.

## Tokens

| Token | Value | Use |
|---|---|---|
| `primary-500` | `#246BFD` | Accent: primary buttons, active nav, links |
| `primary-600` | `#1E58CF` | Hover, and link text where contrast matters |
| `primary-100` | `#E9F0FF` | Soft accent surfaces, badges |
| `secondary-500` | `#FFD300` | Secondary call to action, highlight |
| `gray-900 … gray-50` | `#212121 … #FAFAFA` | Text, borders, page ground |
| `green-500` `amber-500` `red-500` | `#07BD74` `#FACC15` `#F75555` | Status **fills** |
| `green-800` `amber-800` `red-800` | derived | Status **text** — the fills fail contrast |
| `dark-1/2/3` | `#181A20` `#1F222A` `#35383F` | The operator timer screen only |

Fonts: **Urbanist** for Latin, **Inter** for Cyrillic. Urbanist has no Cyrillic
coverage and the interface is served in Russian, so both are declared with
`unicode-range` and the browser switches per glyph.

Contrast is why the status scale has two halves: `#07BD74` on white is 2.46 : 1
and `#FACC15` is 1.53 : 1, both far below the 4.5 : 1 needed for text. Use the
fill for surfaces and the 800 step for any label sitting on it — `#045E3A` on
`#E1F7EE` is 7.03 : 1.

## Component classes

Buttons — pills; the primary one carries the gradient.

```html
<button class="btn btn-primary">Save</button>
<button class="btn btn-outline">Cancel</button>
<button class="btn btn-secondary">Highlighted action</button>
<button class="btn btn-danger">Delete</button>
<a class="btn btn-primary btn-sm">Small</a>
<a class="btn btn-primary btn-lg">Large</a>
<a class="btn-icon" title="Edit">{% icon "pencil-alt" "h-4 w-4" %}</a>
<a class="btn-icon btn-icon-danger" title="Delete">{% icon "trash" "h-4 w-4" %}</a>
```

Surfaces:

```html
<div class="card">…</div>              <!-- rounded-2xl, standard panel -->
<div class="card-signature">…</div>    <!-- 0/32/32/32 — hero and stat surfaces -->
<div class="card-flat">…</div>         <!-- no padding, for media cards -->
<h2 class="card-title">…</h2><p class="card-sub">…</p>
```

The asymmetric radius is the system's signature. Use it on hero panels, stat
tiles and the one thing a page is about — not on every card.

Tables:

```django
<div class="table-wrap"><div class="table-scroll">
  <table class="table">
    <thead><tr><th scope="col">Name</th></tr></thead>
    <tbody>
      <tr><td><a class="cell-strong">…</a></td><td class="cell-code">IDL-2026-A0417</td></tr>
      {% empty %}
      <tr><td colspan="N">
        <div class="empty-state">{% icon "user-group" "h-9 w-9" %}
          <span class="empty-state-text">{% translate "No teams found." %}</span></div>
      </td></tr>
    </tbody>
  </table>
</div></div>
{% include "management/includes/pagination.html" %}
```

Forms — **never write input classes in a template**; `form_styles.py` supplies
them. Add positioning utilities only: `class="input pl-10"`.

```django
<label for="{{ field.id_for_label }}" class="label">{{ field.label }}</label>
{{ field }}
<p class="help">{{ field.help_text }}</p>
<p class="field-error">{{ error }}</p>
```

Other: `dl` / `dl-label` / `dl-value` for detail pages · `alert alert-info|success|warning|error`
· `page-title` / `section-title` / `eyebrow` · `nav-item` / `nav-sub` for the sidebar.

Extra utilities: `rounded-signature`, `rounded-signature-sm`, `bg-gradient-primary`,
`bg-gradient-success`, `bg-gradient-warning`, `bg-gradient-danger`,
`bg-gradient-dark`, `shadow-soft`, `shadow-lift`.

## Icons

```django
{% load ui %}
{% icon "user-group" %}                      {# default h-5 w-5 #}
{% icon "check-circle" "h-4 w-4 text-green-700" %}
```

Iconsax bold, 24×24. Names are the project's own and stay stable even though the
underlying set changed — `apps/common/templatetags/icons.py` is generated, not
hand-edited. An unknown name renders nothing rather than breaking the page, so
`scripts/check_icons.py` runs inside `make check` to catch typos.

## Reference pages

Copy from these rather than inventing a variation:

- `templates/home.html` — gradient hero, deadlines card
- `templates/accounts/login.html` — centred form card
- `templates/management/dashboard.html` — gradient panel, stat tiles, quick links
- `templates/management/teams/list.html` — breadcrumb, filter bar, table, empty state

## Rules

1. **Change presentation only.** Every `{% translate %}`, `{% blocktranslate %}`,
   `{% url %}`, form field, CSRF token and control-flow tag must survive intact.
   Source strings are `msgid`s with translations already written.
2. **Do not touch the JavaScript hooks**: `.criterion-input`, `#eval-total`, the
   `#upload-*` ids, and the entire operator timer contract (`#operator-root`,
   `.segment-*`, `.timer-action-btn`, its `data-*` attributes and script).
3. Flowbite needs its `data-*` ↔ `id` pairs and the initial `class="hidden"`.
4. `<select onchange="this.form.submit()">` must stay inside its `<form>`.
5. **Anonymity** (TZ §18.3): team and institution names never appear on
   judge-facing or public competition pages — not in text, and not in `title`,
   `alt`, `aria-label` or `data-*`. Only the anonymous code, in `cell-code`.
6. No `dark:` classes; the interface is light-only. The operator timer is dark by
   using the `dark-1/2/3` tokens directly, because it is projected in the room.
7. Never re-introduce `slate-*`, `rounded-md`, or hand-written button/card/input
   utility chains.
