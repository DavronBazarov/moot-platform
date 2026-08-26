/*
 * Toast xabarlarni yopish va o'zi yo'qolishi.
 *
 * Bezak qatlami: JS o'chirilgan bo'lsa ham xabar ekranda ko'rinib turadi,
 * faqat o'zi yo'qolmaydi va yopish tugmasi ishlamaydi.
 */
(function () {
  "use strict";

  var AUTO_HIDE_MS = 6000;
  var REMOVE_AFTER_MS = 300; // `.toast-hiding` o'tishi tugashini kutamiz

  function hide(toast) {
    if (toast.classList.contains("toast-hiding")) {
      return;
    }
    toast.classList.add("toast-hiding");
    window.setTimeout(function () {
      var stack = toast.parentNode;
      toast.remove();
      // Bo'sh konteyner ekranda joy egallab turmasin.
      if (stack && !stack.querySelector("[data-toast]")) {
        stack.remove();
      }
    }, REMOVE_AFTER_MS);
  }

  function setup(toast) {
    var closer = toast.querySelector("[data-toast-close]");
    if (closer) {
      closer.addEventListener("click", function () {
        hide(toast);
      });
    }

    // Xato va ogohlantirish qolib turadi — foydalanuvchi o'zi yopadi.
    if (toast.dataset.toastSticky === "1") {
      return;
    }

    var timer = window.setTimeout(function () {
      hide(toast);
    }, AUTO_HIDE_MS);

    // Sichqoncha ustida turganda hisob to'xtaydi: o'qiyotgan xabar yo'qolmasin.
    toast.addEventListener("mouseenter", function () {
      window.clearTimeout(timer);
    });
    toast.addEventListener("mouseleave", function () {
      timer = window.setTimeout(function () {
        hide(toast);
      }, AUTO_HIDE_MS);
    });
  }

  document.addEventListener("DOMContentLoaded", function () {
    document.querySelectorAll("[data-toast]").forEach(setup);
  });
})();
