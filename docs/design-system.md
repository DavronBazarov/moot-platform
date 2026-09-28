# Design system

The whole look of the platform is defined in **one file**: `static/src/input.css`,
and inside that file by **one block** — the switchboard at the top. Templates use
semantic classes (`btn`, `card`, `table`) and shape tokens (`rounded-card`,
`shadow-lift`) rather than long utility chains, so swapping the visual direction
is an edit to a dozen values instead of a sweep across 136 templates.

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

## The switchboard

The current direction is **A — institutional**: engraved capitals, serif content,
grotesk interface, 2–4px corners, no gradients, surfaces separated by a line
rather than a shadow. Everything that carries that decision lives in the `@theme`
block at the top of `input.css`, grouped as palette → type → shape → width.

Switching direction means editing those values, nothing else. The alternatives
are written into the comments beside each one:

| | A — institutional (current) | B — law review | C — desk |
|---|---|---|---|
| `--radius-btn` | `3px` | `0` | `6px` |
| `--radius-card` | `4px` | `0` | `8px` |
| `--gradient-primary` | `none` | `none` | a gradient |
| headings | `font-serif` | large serif display | `font-sans` |
| `--shadow-soft` | all but invisible | `none` | a real shadow |

This only holds as long as templates ask for tokens. A hardcoded `rounded-2xl`
in a template is a place the switchboard cannot reach, so `make check` runs
`scripts/check_classes.py`, which fails on any class that has no rule in the
built stylesheet — including tokens that were renamed out from under a template.

## Tokens

The palette comes from the emblem: the laurel and wordmark are violet, the globe
and the outlines are teal. The yellow that used to be `secondary` was not in the
emblem at all and now survives only in `amber-*`, where it means "administrator
tooling" rather than "call to action".

| Token | Value | Use |
|---|---|---|
| `primary-500` | `#4A1A8C` | Accent: primary buttons, active nav. White on it is 11.55 : 1 |
| `primary-700` | `#331060` | Hero and other large violet fields |
| `primary-50/100` | `#F7F4FC` `#EDE5F9` | Soft accent surfaces, badges |
| `secondary-500` | `#17798B` | Secondary action, links (5.07 : 1 on white) |
| `secondary-700` | `#0F5766` | Link text where the contrast has to carry (8.15 : 1) |
| `gray-900 … gray-50` | `#1B1428 … #F8F7FA` | Text, borders, page ground — biased towards the violet |
| `field` | `#8D84A1` | Form borders only: WCAG 1.4.11 wants 3 : 1 and no grey step fits |
| `green-500` `amber-500` `red-500` | `#07BD74` `#FACC15` `#F75555` | Status **fills** |
| `green-800` `amber-800` `red-800` | derived | Status **text** — the fills fail contrast |
| `dark-1/2/3` | `#17131F` `#211B2C` `#372F46` | The operator timer screen only |

Shape and width are tokens too, and templates use them by name:
`rounded-btn` · `rounded-card` · `rounded-input` · `rounded-badge` · `rounded-nav` ·
`shadow-soft` · `shadow-lift` · `container-page` · `max-w-text`.

### Three typefaces, three jobs

| Role | Family | Where |
|---|---|---|
| `font-display` | Cinzel | Capitals only: wordmark, `eyebrow`, section marks. **No Cyrillic** — Russian falls back to the serif, so never set long text in it |
| `font-serif` | Source Serif 4 | Content: headings, rules, the case, news bodies. Cyrillic included, italics included |
| `font-sans` | Inter | Interface: buttons, forms, tables, badges, the management panel |

A document is read; an interface is operated. Serif in a dense management table
slows reading down, and grotesk in the rules text carries no authority — that is
the whole reason the split exists. All three are self-hosted with `unicode-range`
per subset, so the browser picks per glyph and there is no CDN dependency.

Contrast is why the status scale has two halves: `#07BD74` on white is 2.46 : 1
and `#FACC15` is 1.53 : 1, both far below the 4.5 : 1 needed for text. Use the
fill for surfaces and the 800 step for any label sitting on it — `#045E3A` on
`#E1F7EE` is 7.03 : 1.

## Component classes

Buttons — `rounded-btn` corners, flat fills, no hover lift.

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
<div class="card">…</div>              <!-- rounded-card + border, standard panel -->
<div class="card-flat">…</div>         <!-- no padding, for media cards -->
<h2 class="card-title">…</h2><p class="card-sub">…</p>
```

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

Width: `container-page` on the shell (header, `<main>`, footer already carry it —
do not add a second `max-w-*` inside a page), `max-w-text` or `prose-measure` for
long reading text.

Extra utilities: `shadow-soft`, `shadow-lift`, and the `bg-gradient-*` names,
which are kept for compatibility but now resolve to a flat colour through
`--gradient-primary` / `--gradient-danger`.

Corners come from the tokens, never from a raw Tailwind step: `rounded-card` for
panels and tiles, `rounded-btn` for buttons, `rounded-input` for fields,
`rounded-badge` for status pills, `rounded-nav` for sidebar rows. `rounded-full`
stays only where the shape is genuinely a circle — an avatar, a status dot, the
unread counter.

## Admin-authored text

Page bodies, news articles and FAQ answers are written by administrators in
markdown and stored in the database. Render them through the filter, never with
`|safe` — the filter runs the output through an `nh3` allowlist:

```django
{% load ui %}
<div class="prose-page">{{ page.body|markdown }}</div>
```

`prose-page` restores the heading, list, link and table styling that Tailwind's
preflight strips. It is the only place those base styles are defined, so all
admin-written text across the site looks the same.

## The administrator layer

On the public site, an administrator sees a thin bar and a pencil beside each
editable block. These are deliberately yellow and dashed: they are tooling, not
site content, and must never blend into what a visitor sees.

```django
{% edit_link 'content_mgmt:page_edit' 'about' %}
{% edit_link 'content_mgmt:news_edit' news.pk %}
```

The tag renders nothing unless `user.is_management_staff`, and appends the
language being viewed (`?lang=ru`) so the form opens on the matching tab.

Visibility is not protection (TZ §18.2) — the target view enforces the role.
**Never place `edit_link` on a judge-facing or competition page** (`judges/`,
`oral_rounds/`, `written_evaluations/`, `memorandums/`): an editing affordance
there sits directly against the anonymity boundary (TZ §18.3).

Classes: `.admin-bar`, `.btn-edit-inline`. They are built on `amber-*`, not on
`secondary-*`: the accent colour moved to teal, and the administrator layer has to
keep reading as "not site content" whatever the direction does to the palette.

## Icons

```django
{% load ui %}
{% icon "user-group" %}                      {# default h-6 w-6 #}
{% icon "check-circle" "h-4 w-4 text-green-700" %}
```

Iconsax linear, 24×24, drawn as strokes in `currentColor`. Names are the project's
own and stay stable even though the underlying set changed —
`apps/common/templatetags/icons.py` is generated, not hand-edited. An unknown name
renders nothing rather than breaking the page, so `scripts/check_icons.py` runs
inside `make check` to catch typos.

## Reference pages

Copy from these rather than inventing a variation:

- `templates/home.html` — full-bleed violet hero, deadlines card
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
8. **Never hardcode a shape.** No `rounded-2xl`, `rounded-xl`, `rounded-full` on a
   button, no `shadow-lift` on a static surface, no `font-extrabold`. Use the
   tokens; if none fits, add one to the switchboard rather than an exception to a
   template.
9. A heading that *is* the page title gets `page-title`, a section heading gets
   `section-title`, a card heading gets `card-title`. Repeating the utility chain
   instead is how a direction switch stops being a one-file edit.
