(() => {
  const button = document.getElementById('theme');
  const root = document.body.classList.contains('dark') ? document.body : document.documentElement;
  const key = 'revision-lens-theme';
  const shared = document.querySelector('.back, #reports') && location.protocol === 'https:';
  function apply(dark) {
    root.classList.toggle('dark', dark);
    const label = dark ? 'Switch to light mode' : 'Switch to dark mode';
    button.title = label;
    button.setAttribute('aria-label', label);
    button.innerHTML = '<svg aria-hidden="true" viewBox="0 0 24 24">' + (dark
      ? '<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5"/>'
      : '<path d="M21 13A9 9 0 1 1 11 3a7 7 0 0 0 10 10Z"/>') + '</svg>';
  }
  function restore() {
    try { if (shared) apply(sessionStorage.getItem(key) !== 'light'); }
    catch { /* Storage is optional. */ }
  }
  apply(true);
  restore();
  window.addEventListener('pageshow', restore);
  button.onclick = () => {
    const dark = !root.classList.contains('dark');
    apply(dark);
    try { if (shared) sessionStorage.setItem(key, dark ? 'dark' : 'light'); }
    catch { /* The toggle still works for this page. */ }
  };
})();
