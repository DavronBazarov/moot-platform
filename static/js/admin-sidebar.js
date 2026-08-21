/* Admin yon menyusi: rels holatiga yig'ish, tanlovni eslab qolish va
 * Flowbite'ni to'g'ri holatda ushlab turish.
 *
 * Holatning O'ZI bu yerda emas: `admin_sidebar` cookie'sini Django o'qib
 * `<body>` ga `sidebar-collapsed` sinfini qo'yadi. Ya'ni bu fayl HTML tayyor
 * bo'lgach hech narsani "tuzatmaydi" — sahifa allaqachon to'g'ri kenglikda
 * chizilgan va bu yerdagi kod yuklanishda sakrash BERA OLMAYDI.
 *
 * Hodisalar `document` ga delegatsiya bilan bog'langan va elementlar har safar
 * yangidan qidiriladi — HTMX kontentni almashtirsa ham o'lik tinglovchi
 * qolmaydi va qayta ishga tushirish kerak emas.
 *
 * Yuklanish tartibi (`templates/_base.html`): flowbite.min.js, keyin bu fayl —
 * ikkalasi ham `defer`. Flowbite o'zini `load` hodisasida ishga tushiradi, ya'ni
 * bu fayldagi hamma narsa undan OLDIN bajariladi; `load` tinglovchilarimiz esa
 * Flowbite'nikidan KEYIN (registratsiya tartibi bo'yicha). Ikkala kafolat ham
 * quyida ishlatiladi. */
(function () {
    "use strict";

    var COOKIE = "admin_sidebar";
    var COLLAPSED_CLASS = "sidebar-collapsed";
    var YEAR = 60 * 60 * 24 * 365;
    /* Tailwind `lg` = 64rem. CSS'dagi `@media (width >= 64rem)` bilan bir xil. */
    var desktop = window.matchMedia("(min-width: 64rem)");

    function sidebarEl() {
        return document.getElementById("admin-sidebar");
    }

    function isCollapsed() {
        return document.body.classList.contains(COLLAPSED_CLASS);
    }

    /* Rels = yig'ilgan VA desktop. Mobilda yig'ish tushunchasi yo'q. */
    function isRail() {
        return isCollapsed() && desktop.matches;
    }

    /* `getInstance` yo'q instansiyada console.warn chiqaradi — avval so'raymiz. */
    function flowbite(type, id) {
        var manager = window.FlowbiteInstances;
        if (!manager || !manager.instanceExists(type, id)) {
            return null;
        }
        return manager.getInstance(type, id);
    }

    function groupButtons() {
        var el = sidebarEl();
        if (!el) {
            return [];
        }
        return Array.prototype.slice.call(el.querySelectorAll("[data-collapse-toggle]"));
    }

    function listFor(button) {
        return document.getElementById(button.getAttribute("data-collapse-toggle"));
    }

    /* Flowbite Collapse ishga tushganda boshlang'ich holatni `aria-expanded` dan
     * o'qiydi va uni `hidden` sinfidan USTUN deb biladi (flowbite.min.js,
     * `Collapse.prototype.init`). Noto'g'ri qiymat "birinchi bosish teskari
     * ishlaydi" nuqsonini bergan bo'lardi. Shablon ikkalasini ham to'g'ri
     * chiqaradi; bu yerda ular yana moslanadi, ya'ni shartlardan biri kelajakda
     * o'zgarib ketsa ham xato jonli saytga chiqmaydi. */
    function syncGroupAria() {
        groupButtons().forEach(function (button) {
            var list = listFor(button);
            if (!list) {
                return;
            }
            button.setAttribute("aria-expanded", list.classList.contains("hidden") ? "false" : "true");
        });
    }

    function syncToggleAria() {
        var buttons = document.querySelectorAll("[data-sidebar-toggle]");
        for (var i = 0; i < buttons.length; i++) {
            buttons[i].setAttribute("aria-expanded", isCollapsed() ? "false" : "true");
        }
    }

    /* Faqat ko'rinish sozlamasi — bu cookie'ni hech bir view o'qimaydi, ya'ni
     * soxtalashtirilsa eng yomoni menyu boshqa kenglikda ochiladi. Shu sabab
     * HttpOnly ham kerak emas (uni JS yozadi). */
    function remember(collapsed) {
        var parts = [
            COOKIE + "=" + (collapsed ? "collapsed" : "expanded"),
            "path=/",
            "max-age=" + YEAR,
            "samesite=lax",
        ];
        if (window.location.protocol === "https:") {
            parts.push("secure");
        }
        document.cookie = parts.join("; ");
    }

    function setCollapsed(collapsed) {
        document.body.classList.toggle(COLLAPSED_CLASS, collapsed);
        remember(collapsed);
        syncToggleAria();
    }

    /* Ochish — TOGGLE emas: rels'da bosilgan guruh doim ochilishi kerak. */
    function openGroup(button) {
        var list = listFor(button);
        if (!list) {
            return;
        }
        var api = flowbite("Collapse", list.id);
        if (api) {
            api.expand();
            return;
        }
        list.classList.remove("hidden");
        button.setAttribute("aria-expanded", "true");
    }

    /* Rels holatida guruh ikonkasiga bosish = "men shu bo'limda ishlamoqchiman":
     * menyu yoyiladi va o'sha guruh ochiladi.
     *
     * Hodisa `document` da CAPTURE bosqichida ushlanadi, ya'ni Flowbite'ning
     * tugmaning O'ZIDAGI tinglovchisidan oldin. Capture'da `stopPropagation()`
     * hodisani nishonga umuman yetkazmaydi (DOM spetsifikatsiyasi: bayroq
     * qo'yilgach keyingi obyektga o'tilmaydi). Usiz Flowbite guruhni TOGGLE
     * qilardi — ya'ni foydalanuvchi so'ragan bo'lim ochiq bo'lsa, yopilib
     * qolardi. */
    document.addEventListener(
        "click",
        function (event) {
            if (!isRail()) {
                return;
            }
            var target = event.target;
            if (!target || !target.closest) {
                return;
            }
            var button = target.closest("#admin-sidebar [data-collapse-toggle]");
            if (!button) {
                return;
            }
            event.preventDefault();
            event.stopPropagation();
            setCollapsed(false);
            openGroup(button);
        },
        true
    );

    document.addEventListener("click", function (event) {
        var target = event.target;
        if (!target || !target.closest) {
            return;
        }
        if (!target.closest("[data-sidebar-toggle]")) {
            return;
        }
        setCollapsed(!isCollapsed());
    });

    /* Ochiq panel ichida Escape — fokusni o'z guruh ikonkasiga qaytaradi
     * (panel `:focus-within` yo'qolgani uchun o'zi yopiladi). */
    document.addEventListener("keydown", function (event) {
        if (event.key !== "Escape" || !isRail()) {
            return;
        }
        var target = event.target;
        if (!target || !target.closest) {
            return;
        }
        var list = target.closest(".nav-flyout");
        if (!list || !list.id) {
            return;
        }
        var button = document.querySelector('[data-collapse-toggle="' + list.id + '"]');
        if (button) {
            button.focus();
        }
    });

    /* MAVJUD NUQSONNI TUZATISH.
     * Flowbite `Drawer.prototype.init()` o'z nishoniga `aria-hidden="true"` ni
     * SHARTSIZ qo'yadi — har bir sahifada va har qanday ekran kengligida,
     * jumladan desktopda, u yerda yon menyu doim ko'rinib turgan bo'lsa ham.
     * Natijada butun admin navigatsiyasi ekran o'quvchi uchun yo'q bo'lib
     * qoladi. Drawer faqat `lg` dan pastda mavjud, shuning uchun atribut faqat
     * o'sha yerda turishi mumkin; mobilda uni Flowbite'ning o'zi show/hide da
     * to'g'ri boshqaradi va biz aralashmaymiz. */
    function syncDrawerAria() {
        var el = sidebarEl();
        if (!el) {
            return;
        }
        if (desktop.matches) {
            el.removeAttribute("aria-hidden");
        } else if (!el.classList.contains("transform-none")) {
            el.setAttribute("aria-hidden", "true");
        }
    }

    /* HTMX: yig'ilgan holat `<body>` da yashaydi (uni hech qanday swap
     * almashtirmaydi), tinglovchilar esa delegatsiya bilan — ya'ni kontent
     * almashtirishlari uchun HECH NARSA kerak emas. Yagona istisno — swap
     * YANGI yon menyu olib kelsa: uning Flowbite vidjetlari ulanmagan bo'ladi.
     * Bunda `initFlowbite()` ni shunchaki chaqirish XATO bo'lardi: Flowbite
     * mavjud instansiyani ko'rsa tasodifiy id bilan IKKINCHISINI yaratadi va
     * har bosish ikki marta toggle qilinadi. Shuning uchun avval eskilari
     * yo'q qilinadi. */
    document.addEventListener("htmx:afterSwap", function (event) {
        var node = event.target;
        if (!node || !node.querySelector) {
            return;
        }
        if (node.id !== "admin-sidebar" && !node.querySelector("#admin-sidebar")) {
            return;
        }
        var manager = window.FlowbiteInstances;
        if (manager) {
            if (manager.instanceExists("Drawer", "admin-sidebar")) {
                manager.destroyAndRemoveInstance("Drawer", "admin-sidebar");
            }
            groupButtons().forEach(function (button) {
                var id = button.getAttribute("data-collapse-toggle");
                if (manager.instanceExists("Collapse", id)) {
                    manager.destroyAndRemoveInstance("Collapse", id);
                }
            });
        }
        syncGroupAria();
        if (window.initCollapses) {
            window.initCollapses();
        }
        if (window.initDrawers) {
            window.initDrawers();
        }
        syncDrawerAria();
    });

    /* On the rail a flyout opens on `:hover` and on `:focus-within`, and the
     * two are independent. Hover a group, click it — focus now sits on that
     * button — then slide the mouse down to another group: the first stays
     * open on focus while the second opens on hover, and the lower panel is
     * drawn straight over the upper one.
     *
     * `mouseover` rather than `mouseenter`: the pointer is already inside the
     * sidebar in that sequence, so `mouseenter` never fires again. Focus is
     * dropped only when it sits in a *different* node than the one under the
     * pointer, which leaves keyboard-only use untouched — nothing moves the
     * mouse there. */
    const sidebar = document.getElementById("admin-sidebar");
    if (sidebar) {
        sidebar.addEventListener("mouseover", (event) => {
            const focused = document.activeElement;
            if (!focused || focused === document.body || !sidebar.contains(focused)) {
                return;
            }
            const focusedNode = focused.closest(".nav-node");
            const hoveredNode = event.target.closest?.(".nav-node");
            if (focusedNode && focusedNode !== hoveredNode) {
                focused.blur();
            }
        });
    }

    /* `js` sinfi yig'ish tugmasini ochadi: JS bo'lmasa ishlamaydigan boshqaruv
     * element umuman ko'rsatilmaydi. */
    document.body.classList.add("js");
    syncGroupAria();
    syncToggleAria();
    window.addEventListener("load", syncDrawerAria);
    desktop.addEventListener("change", syncDrawerAria);
})();
