// Theme toggle, shared across every page: light, dark, or follow the system setting.
// The choice is kept in localStorage under "phyla-theme". The tiny script in each page's <head>
// applies a stored light/dark choice before first paint (so there is no flash of the wrong
// theme); this file wires up the header buttons and keeps open tabs in step.
(function () {
  var KEY = 'phyla-theme';
  var root = document.documentElement;
  var buttons = document.querySelectorAll('[data-theme-choice]');
  var dark = window.matchMedia('(prefers-color-scheme: dark)');

  function stored() {
    try {
      var v = localStorage.getItem(KEY);
      return v === 'light' || v === 'dark' ? v : 'system';
    } catch (e) { return 'system'; }
  }

  // Browser chrome colour (address bar on mobile) follows the page ground.
  function syncThemeColor() {
    var ground = getComputedStyle(root).getPropertyValue('--paper').trim();
    document.querySelectorAll('meta[name="theme-color"]').forEach(function (m) {
      m.setAttribute('content', ground);
    });
  }

  function apply(choice) {
    if (choice === 'light' || choice === 'dark') root.setAttribute('data-theme', choice);
    else root.removeAttribute('data-theme');
    buttons.forEach(function (b) {
      b.setAttribute('aria-pressed', String(b.getAttribute('data-theme-choice') === choice));
    });
    syncThemeColor();
  }

  buttons.forEach(function (b) {
    b.addEventListener('click', function () {
      var choice = b.getAttribute('data-theme-choice');
      try {
        if (choice === 'system') localStorage.removeItem(KEY);
        else localStorage.setItem(KEY, choice);
      } catch (e) { /* private mode: the choice lasts for this page only */ }
      apply(choice);
    });
  });

  // Another tab changed the choice.
  window.addEventListener('storage', function (e) { if (e.key === KEY) apply(stored()); });
  // The system setting changed while following it.
  dark.addEventListener('change', function () { if (stored() === 'system') syncThemeColor(); });

  apply(stored());
})();
