/* Runs first, before the page is drawn: tells the stylesheet that scripts are on,
   so the phone menu never flashes open while the page loads. */
(function () {
  var root = document.documentElement;
  root.classList.add("js");
  root.setAttribute("data-motion", window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "reduced" : "full");
}());
