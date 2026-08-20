/* Uzbek phone mask for `apps.common.form_fields.UzPhoneInput`.
   Progressive enhancement only — nothing here is load-bearing.

   The server is the single source of truth: `apps/common/phone.py` decides
   what a number is, `UzPhoneField.to_python()` normalizes every submission,
   and the painted `+998` is HTML. With this file removed the field still
   works; only the spaces stop appearing while typing.

   The one rule this file obeys: it never invents a digit and never throws
   one away. It inserts and removes the separators the server ignores, and
   strips a country code under EXACTLY the conditions `normalize_uz_phone()`
   uses. Anything it cannot read is left untouched for the server to reject —
   a mask that silently turned a pasted `+7 701 123 45 67` into a plausible
   Uzbek number would be worse than no mask at all.

   Every listener is delegated from `document`, so fields that HTMX swaps in
   later need no initialisation. */
(function () {
    "use strict";

    var SELECTOR = "[data-uz-phone]";
    var NATIONAL_LENGTH = 9;
    /* Mirrors NATIONAL_GROUPS in apps/common/phone.py — change both. */
    var GROUPS = [2, 3, 2, 2];

    function isDigit(character) {
        return character >= "0" && character <= "9";
    }

    function onlyDigits(text) {
        return String(text == null ? "" : text).replace(/\D/g, "");
    }

    /* The conditions of `normalize_uz_phone()`, in the same order. Nothing is
       stripped from a nine-digit number: `998 12 34 56` is a real national
       number (operator code 99), not a country code. */
    function nationalDigits(raw) {
        var digits = onlyDigits(raw);
        if (digits.length > NATIONAL_LENGTH && digits.indexOf("00") === 0) {
            digits = digits.slice(2);
        }
        if (digits.length === 12 && digits.indexOf("998") === 0) {
            return digits.slice(3);
        }
        if (digits.length === 10 && digits.charAt(0) === "8") {
            return digits.slice(1);
        }
        return digits;
    }

    function group(digits) {
        var parts = [];
        var start = 0;
        for (var i = 0; i < GROUPS.length && start < digits.length; i += 1) {
            parts.push(digits.substr(start, GROUPS[i]));
            start += GROUPS[i];
        }
        return parts.join(" ");
    }

    /* Offset just after the `count`-th digit. Counting digits rather than
       characters is what keeps the caret in place when a separator moves. */
    function caretAfterDigit(text, count) {
        if (count <= 0) {
            return 0;
        }
        var seen = 0;
        for (var i = 0; i < text.length; i += 1) {
            if (isDigit(text.charAt(i))) {
                seen += 1;
                if (seen === count) {
                    return i + 1;
                }
            }
        }
        return text.length;
    }

    function setCaret(input, position) {
        try {
            input.setSelectionRange(position, position);
        } catch (error) {
            /* A detached or hidden field has no caret to place. */
        }
    }

    /* Live feedback without a second copy of the server's rules: the same
       "nine digits, not starting with zero" the server applies. Forms are
       `novalidate`, so this only drives `.input-phone:user-invalid`. */
    function setValidity(input) {
        if (typeof input.setCustomValidity !== "function") {
            return;
        }
        var digits = nationalDigits(input.value);
        var readable =
            input.value === "" ||
            (digits.length === NATIONAL_LENGTH && digits.charAt(0) !== "0");
        input.setCustomValidity(
            readable ? "" : input.getAttribute("data-uz-phone-message") || " "
        );
    }

    function reformat(input) {
        var digits = nationalDigits(input.value);
        if (digits.length > NATIONAL_LENGTH) {
            /* More digits than a national number holds, and no country code
               we recognise. Regrouping would invent a shape, truncating would
               destroy digits — both hide the mistake the server is about to
               name. Leave it exactly as entered and only mark it. */
            setValidity(input);
            return;
        }
        var formatted = group(digits);
        if (formatted !== input.value) {
            var caret = input.selectionStart;
            var before = caret === null ? -1 : onlyDigits(input.value.slice(0, caret)).length;
            input.value = formatted;
            if (before >= 0 && document.activeElement === input) {
                setCaret(input, caretAfterDigit(formatted, Math.min(before, digits.length)));
            }
        }
        setValidity(input);
    }

    function phoneField(node) {
        return node && typeof node.closest === "function" ? node.closest(SELECTOR) : null;
    }

    /* Backspace on a separator would delete a space the reformat puts right
       back: the field would look frozen and the key would need pressing
       twice. Delete the digit in front of it instead. */
    document.addEventListener("beforeinput", function (event) {
        if (event.inputType !== "deleteContentBackward") {
            return;
        }
        var input = phoneField(event.target);
        if (!input) {
            return;
        }
        var start = input.selectionStart;
        if (start === null || start !== input.selectionEnd || start < 2) {
            return;
        }
        if (isDigit(input.value.charAt(start - 1))) {
            return; /* a digit is adjacent: the default behaviour is correct */
        }
        event.preventDefault();
        input.value = input.value.slice(0, start - 2) + input.value.slice(start);
        setCaret(input, start - 2);
        reformat(input);
        /* preventDefault swallowed the native `input` event; anything
           listening for it (HTMX triggers, other scripts) must still hear one.
           Our own handler re-runs `reformat`, which is idempotent. */
        input.dispatchEvent(new Event("input", { bubbles: true }));
    });

    /* Typing, pasting, cutting, undo, drag-and-drop and voice input all
       arrive here — there is no separate `paste` handler to keep in sync. */
    document.addEventListener("input", function (event) {
        var input = phoneField(event.target);
        if (input) {
            reformat(input);
        }
    });

    /* Autofill and password managers sometimes only fire `change`. */
    document.addEventListener("change", function (event) {
        var input = phoneField(event.target);
        if (input) {
            reformat(input);
        }
    });

    /* On arrival the server has already decided what the box shows: a number
       it could read is grouped, one it could not is echoed back untouched.
       So the mask only tidies a value that is readable and merely unspaced —
       otherwise the page would look different with and without JavaScript. */
    function formatAll(root) {
        var scope = root && root.querySelectorAll ? root : document;
        var fields = scope.querySelectorAll(SELECTOR);
        for (var i = 0; i < fields.length; i += 1) {
            if (nationalDigits(fields[i].value).length === NATIONAL_LENGTH) {
                reformat(fields[i]);
            }
        }
    }

    document.addEventListener("DOMContentLoaded", function () {
        formatAll(document);
    });
    /* HTMX-swapped forms: the listeners above already cover them, only the
       value they arrive with needs one pass. */
    document.addEventListener("htmx:afterSwap", function (event) {
        formatAll(event.target);
    });
})();
