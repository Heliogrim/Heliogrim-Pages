// Puts a rounded colour swatch before every inline code span that holds only a hex colour (#rgb, #rrggbb, #rrggbbaa).
(function () {
  var hex = /^#(?:[0-9a-f]{3}|[0-9a-f]{6}|[0-9a-f]{8})$/i;
  function run() {
    document.querySelectorAll(".md-typeset code").forEach(function (c) {
      if (c.closest("pre") || c.parentNode.classList.contains("hg-colour")) return;
      var t = c.textContent.trim();
      if (!hex.test(t)) return;
      var s = document.createElement("span");
      s.className = "hg-swatch";
      s.style.backgroundColor = t;
      s.setAttribute("aria-hidden", "true");
      var w = document.createElement("span");
      w.className = "hg-colour"; // keeps swatch and code on one line
      c.parentNode.insertBefore(w, c);
      w.appendChild(s);
      w.appendChild(c);
    });
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", run); else run();
})();
