// Theme toggle, shared across every page: light, dark, or follow the system setting.
// One icon button in the footer steps through the three choices. The choice is kept in
// localStorage under "phyla-theme". The tiny script in each page's <head> applies a stored
// light/dark choice before first paint (so there is no flash of the wrong theme); this file
// wires up the button, animates the swap, and keeps open tabs in step.
(function () {
  var KEY = 'phyla-theme';
  var ORDER = ['light', 'dark', 'system'];
  var LABEL = { light: 'light', dark: 'dark', system: 'match system' };
  var root = document.documentElement;
  var button = document.querySelector('[data-theme-toggle]');
  var dark = window.matchMedia('(prefers-color-scheme: dark)');
  var easeTimer;
  var current = stored();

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

  // Let colours ease across for the length of one swap, then drop the transitions again.
  function ease() {
    root.classList.add('theme-easing');
    clearTimeout(easeTimer);
    easeTimer = setTimeout(function () { root.classList.remove('theme-easing'); }, 500);
  }

  function showIcon(choice, animate) {
    var prev = root.getAttribute('data-theme-pref');
    root.setAttribute('data-theme-pref', choice);
    if (!button) return;
    if (animate && prev && prev !== choice) {
      var out = button.querySelector('svg[data-icon="' + prev + '"]');
      if (out) {
        out.classList.add('leaving');
        setTimeout(function () { out.classList.remove('leaving'); }, 450);
      }
    }
    var next = ORDER[(ORDER.indexOf(choice) + 1) % ORDER.length];
    var text = 'Colour theme: ' + LABEL[choice] + '. Switch to ' + LABEL[next] + '.';
    button.setAttribute('aria-label', text);
    button.setAttribute('title', text);
  }

  function apply(choice, animate) {
    current = choice;
    if (animate) ease();
    if (choice === 'light' || choice === 'dark') root.setAttribute('data-theme', choice);
    else root.removeAttribute('data-theme');
    showIcon(choice, animate);
    syncThemeColor();
  }

  if (button) {
    button.addEventListener('click', function () {
      var choice = ORDER[(ORDER.indexOf(current) + 1) % ORDER.length];
      try {
        if (choice === 'system') localStorage.removeItem(KEY);
        else localStorage.setItem(KEY, choice);
      } catch (e) { /* private mode: the choice lasts for this page only */ }
      apply(choice, true);
    });
  }

  // Another tab changed the choice.
  window.addEventListener('storage', function (e) { if (e.key === KEY) apply(stored(), true); });
  // The system setting changed while following it.
  dark.addEventListener('change', function () { if (current === 'system') { ease(); syncThemeColor(); } });

  apply(stored(), false);
})();
