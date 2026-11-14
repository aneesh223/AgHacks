// ponytail: the native disclosure handles setup; only the local service URL needs the current host.
// A hosted copy has no laptop behind it: it keeps the link to the connection details and
// leads with the rehearsal, which is the part that runs without the laptop.
const dispatch = new URL(location.href);
if (dispatch.hostname === 'localhost' || dispatch.hostname.endsWith('.local') || /^[\d.]+$/.test(dispatch.hostname)) {
  dispatch.protocol = 'http:';
  dispatch.port = '8001';
  dispatch.pathname = '/dispatch.html';
  dispatch.search = dispatch.hash = '';
  document.getElementById('dispatch-link').href = dispatch.href;
} else {
  const hero = document.getElementById('hero-action');
  hero.href = '/sim/';
  hero.firstChild.textContent = 'Open the rehearsal ';
}
