/* Menu and principles carousel. No dependencies, no network calls, no storage. */
(function () {
  "use strict";

  document.documentElement.classList.add("js");

  function setUpMenu() {
    var button = document.querySelector(".menu-button");
    var nav = document.getElementById("site-nav");
    if (!button || !nav) { return; }
    var label = button.querySelector(".menu-label");

    function setOpen(open) {
      button.setAttribute("aria-expanded", String(open));
      nav.classList.toggle("is-open", open);
      label.textContent = open ? "Close" : "Menu";
    }

    button.addEventListener("click", function () {
      setOpen(button.getAttribute("aria-expanded") !== "true");
    });

    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape" && button.getAttribute("aria-expanded") === "true") {
        setOpen(false);
        button.focus();
      }
    });
  }

  function setUpCarousel(root) {
    var slides = root.querySelectorAll(".slide");
    var dots = root.querySelectorAll(".dot");
    var current = 0;
    if (!slides.length) { return; }

    function show(index) {
      current = (index + slides.length) % slides.length;
      slides.forEach(function (slide, i) { slide.hidden = i !== current; });
      dots.forEach(function (dot, i) {
        dot.setAttribute("aria-current", String(i === current));
      });
    }

    root.querySelector("[data-prev]").addEventListener("click", function () { show(current - 1); });
    root.querySelector("[data-next]").addEventListener("click", function () { show(current + 1); });
    dots.forEach(function (dot) {
      dot.addEventListener("click", function () { show(Number(dot.getAttribute("data-dot"))); });
    });
    root.addEventListener("keydown", function (event) {
      if (event.key === "ArrowLeft") { show(current - 1); }
      if (event.key === "ArrowRight") { show(current + 1); }
    });
    show(0);
  }

  document.addEventListener("DOMContentLoaded", function () {
    setUpMenu();
    document.querySelectorAll("[data-carousel]").forEach(setUpCarousel);
  });
}());
