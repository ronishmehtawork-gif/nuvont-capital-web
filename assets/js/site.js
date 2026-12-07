/* Nuvont Capital: menu, section rail, reveal-on-scroll, tilting cards, the
   Beacon ring and the principles card stack. No dependencies, no network
   calls, no storage. Everything reads fine without it. */
(function () {
  "use strict";

  var root = document.documentElement;
  root.classList.add("js");

  var reducedQuery = window.matchMedia("(prefers-reduced-motion: reduce)");
  var fineQuery = window.matchMedia("(hover: hover) and (pointer: fine)");

  function each(list, fn) { Array.prototype.forEach.call(list, fn); }

  /* ----- Menu (phones and tablets) ----- */
  function setUpMenu() {
    var button = document.querySelector(".menu-button");
    var nav = document.getElementById("site-nav");
    if (!button || !nav) { return; }
    var label = button.querySelector(".menu-label");

    function setOpen(open) {
      button.setAttribute("aria-expanded", String(open));
      nav.classList.toggle("is-open", open);
      root.classList.toggle("menu-open", open);
      label.textContent = open ? "Close" : "Menu";
      window.dispatchEvent(new CustomEvent("nuvont:menu", { detail: { open: open } }));
    }

    button.addEventListener("click", function () {
      setOpen(button.getAttribute("aria-expanded") !== "true");
    });
    each(nav.querySelectorAll("a"), function (link) {
      link.addEventListener("click", function () { setOpen(false); });
    });
    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape" && button.getAttribute("aria-expanded") === "true") {
        setOpen(false);
        button.focus();
      }
    });
    window.addEventListener("resize", function () {
      if (window.innerWidth > 960 && button.getAttribute("aria-expanded") === "true") { setOpen(false); }
    });
  }

  /* ----- Header state and reading progress ----- */
  function setUpProgress() {
    var header = document.querySelector(".site-header");
    var queued = false;
    function update() {
      queued = false;
      var room = document.documentElement.scrollHeight - window.innerHeight;
      var p = room > 0 ? Math.min(Math.max(window.scrollY / room, 0), 1) : 0;
      root.style.setProperty("--p", p.toFixed(4));
      if (header) { header.classList.toggle("is-scrolled", window.scrollY > 24); }
    }
    window.addEventListener("scroll", function () {
      if (!queued) { queued = true; window.requestAnimationFrame(update); }
    }, { passive: true });
    window.addEventListener("resize", update);
    update();
  }

  /* ----- Reveal as things scroll into view ----- */
  function setUpReveal() {
    var items = document.querySelectorAll(".reveal, .statement-line");
    each(items, function (item) {
      var siblings = item.parentElement ? item.parentElement.children : [];
      item.style.setProperty("--d", String(Math.min(Array.prototype.indexOf.call(siblings, item), 8)));
    });
    if (!("IntersectionObserver" in window)) {
      each(items, function (item) { item.classList.add("in"); });
      return;
    }
    var seen = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) {
          entry.target.classList.add("in");
          seen.unobserve(entry.target);
        }
      });
    }, { rootMargin: "0px 0px -8% 0px", threshold: 0.08 });
    each(items, function (item) { seen.observe(item); });
  }

  /* ----- Section rail: where am I on this page ----- */
  function setUpRail() {
    var sections = document.querySelectorAll("main [data-section]");
    if (sections.length < 2) { return; }
    var nav = document.createElement("nav");
    nav.className = "rail";
    nav.setAttribute("aria-label", "On this page");
    var list = document.createElement("ol");
    var links = [];
    each(sections, function (section, index) {
      if (!section.id) { section.id = "section-" + (index + 1); }
      var item = document.createElement("li");
      var link = document.createElement("a");
      link.href = "#" + section.id;
      var text = document.createElement("span");
      text.className = "rail-label";
      text.textContent = section.getAttribute("data-section");
      var tick = document.createElement("span");
      tick.className = "rail-tick";
      tick.setAttribute("aria-hidden", "true");
      link.appendChild(text);
      link.appendChild(tick);
      item.appendChild(link);
      list.appendChild(item);
      links.push(link);
    });
    nav.appendChild(list);
    document.body.appendChild(nav);

    function mark(index) {
      links.forEach(function (link, i) { link.setAttribute("aria-current", String(i === index)); });
    }
    mark(0);
    if (!("IntersectionObserver" in window)) { return; }
    var watcher = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) { mark(Array.prototype.indexOf.call(sections, entry.target)); }
      });
    }, { rootMargin: "-40% 0px -55% 0px" });
    each(sections, function (section) { watcher.observe(section); });
  }

  /* ----- Cards that tilt towards the pointer ----- */
  function setUpTilt() {
    if (!fineQuery.matches || reducedQuery.matches) { return; }
    each(document.querySelectorAll(".tilt"), function (card) {
      card.addEventListener("pointermove", function (event) {
        if (event.pointerType === "touch") { return; }
        var box = card.getBoundingClientRect();
        var x = (event.clientX - box.left) / box.width;
        var y = (event.clientY - box.top) / box.height;
        card.style.setProperty("--ry", ((x - 0.5) * 10).toFixed(2) + "deg");
        card.style.setProperty("--rx", ((0.5 - y) * 8).toFixed(2) + "deg");
        card.style.setProperty("--mx", (x * 100).toFixed(1) + "%");
        card.style.setProperty("--my", (y * 100).toFixed(1) + "%");
        card.classList.add("is-tilting");
      });
      card.addEventListener("pointerleave", function () { card.classList.remove("is-tilting"); });
    });
  }

  function button(text, label, onClick) {
    var el = document.createElement("button");
    el.type = "button";
    el.className = "arrow";
    el.setAttribute("aria-label", label);
    var span = document.createElement("span");
    span.setAttribute("aria-hidden", "true");
    span.textContent = text;
    el.appendChild(span);
    el.addEventListener("click", onClick);
    return el;
  }

  function swipe(target, onLeft, onRight) {
    var startX = null;
    target.addEventListener("pointerdown", function (event) { startX = event.clientX; });
    window.addEventListener("pointerup", function (event) {
      if (startX === null) { return; }
      var dx = event.clientX - startX;
      startX = null;
      if (dx < -45) { onLeft(); }
      if (dx > 45) { onRight(); }
    });
    target.addEventListener("pointercancel", function () { startX = null; });
  }

  /* ----- The Beacon ring: six lenses on a turning drum ----- */
  function setUpDrum(root) {
    var ring = root.querySelector(".drum-ring");
    var faces = ring ? ring.querySelectorAll(".pillar") : [];
    if (!faces.length) { return; }
    var count = faces.length, turn = 0, built = null;

    function show() {
      ring.style.setProperty("--turn", String(turn));
      var front = ((turn % count) + count) % count;
      each(faces, function (face, i) { face.classList.toggle("is-front", i === front); });
      if (built) { built.counter.textContent = (front + 1) + " of " + count; }
    }
    function go(step) { turn += step; show(); }

    function enable() {
      if (built) { return; }
      var view = document.createElement("div");
      view.className = "drum-view";
      view.tabIndex = 0;
      view.setAttribute("role", "group");
      view.setAttribute("aria-roledescription", "carousel");
      view.setAttribute("aria-label", "Beacon framework, use the left and right arrow keys");
      ring.parentNode.insertBefore(view, ring);
      view.appendChild(ring);

      var controls = document.createElement("div");
      controls.className = "controls";
      var counter = document.createElement("span");
      counter.className = "count";
      counter.setAttribute("aria-live", "polite");
      var prev = button("←", "Previous lens", function () { go(-1); });
      var next = button("→", "Next lens", function () { go(1); });
      controls.appendChild(prev);
      controls.appendChild(counter);
      controls.appendChild(next);
      root.appendChild(controls);

      view.addEventListener("keydown", function (event) {
        if (event.key === "ArrowLeft") { go(-1); event.preventDefault(); }
        if (event.key === "ArrowRight") { go(1); event.preventDefault(); }
      });
      swipe(view, function () { go(1); }, function () { go(-1); });
      each(faces, function (face, i) {
        face.addEventListener("click", function () {
          var front = ((turn % count) + count) % count;
          var diff = i - front;
          if (diff > count / 2) { diff -= count; }
          if (diff < -count / 2) { diff += count; }
          if (diff !== 0) { go(diff); }
        });
      });
      built = { view: view, controls: controls, counter: counter };
      root.classList.add("is-drum");
      show();
    }

    function disable() {
      if (!built) { return; }
      built.view.parentNode.insertBefore(ring, built.view);
      built.view.remove();
      built.controls.remove();
      ring.style.removeProperty("--turn");
      each(faces, function (face) { face.classList.remove("is-front"); });
      root.classList.remove("is-drum");
      built = null;
    }

    function check() {
      if (window.innerWidth >= 960) { enable(); } else { disable(); }
    }
    window.addEventListener("resize", check);
    check();
  }

  /* ----- The principles: a stack of cards ----- */
  function setUpDeck(deck) {
    var slides = deck.querySelectorAll(".slide");
    var count = slides.length;
    if (!count) { return; }
    var current = 0, dots = [];

    var controls = document.createElement("div");
    controls.className = "controls";
    var dotBox = document.createElement("div");
    dotBox.className = "dots";
    for (var i = 0; i < count; i++) {
      (function (index) {
        var dot = document.createElement("button");
        dot.type = "button";
        dot.className = "dot";
        dot.setAttribute("aria-label", "Show principle " + (index + 1));
        dot.addEventListener("click", function () { show(index); });
        dotBox.appendChild(dot);
        dots.push(dot);
      }(i));
    }
    controls.appendChild(button("←", "Previous principle", function () { show(current - 1); }));
    controls.appendChild(dotBox);
    controls.appendChild(button("→", "Next principle", function () { show(current + 1); }));
    deck.appendChild(controls);

    function show(index) {
      current = (index + count) % count;
      each(slides, function (slide, i) {
        var offset = i - current;
        if (offset > count / 2) { offset -= count; }
        if (offset < -count / 2) { offset += count; }
        slide.style.setProperty("--o", String(Math.max(-1.15, Math.min(1.15, offset))));
        slide.style.setProperty("--a", String(Math.min(Math.abs(offset), 2)));
        slide.setAttribute("aria-hidden", String(Math.abs(offset) > 1));
      });
      each(dots, function (dot, i) { dot.setAttribute("aria-current", String(i === current)); });
    }

    deck.addEventListener("keydown", function (event) {
      if (event.key === "ArrowLeft") { show(current - 1); }
      if (event.key === "ArrowRight") { show(current + 1); }
    });
    swipe(deck.querySelector(".deck-slides"), function () { show(current + 1); }, function () { show(current - 1); });
    each(slides, function (slide, i) {
      slide.addEventListener("click", function () { show(i); });
    });
    deck.classList.add("is-deck");
    show(0);
  }

  document.addEventListener("DOMContentLoaded", function () {
    window.requestAnimationFrame(function () { root.classList.add("menu-ready"); });
    setUpMenu();
    setUpProgress();
    setUpReveal();
    setUpRail();
    setUpTilt();
    each(document.querySelectorAll("[data-drum]"), setUpDrum);
    each(document.querySelectorAll("[data-deck]"), setUpDeck);
  });
}());
